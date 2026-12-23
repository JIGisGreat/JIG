/* Translation's template and its checks (docs/architecture/i18n/keys.md#the-template). Run as a
   script (`npm run i18n:template`), it writes `src/lib/i18n/template.json` from the editor's `t()`,
   `tip()`, `rpt()` and `newName()` calls and the engine's strings (`python -m jig.i18n`).
   `checks.mjs` asks `translationProblems()` what's wrong without Python: the editor's part is found
   again and the engine's taken from the template as committed, which an engine test keeps up to
   date (engine/tests/test_i18n.py). */

import { execFileSync } from 'node:child_process';
import { existsSync, globSync, readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { parse } from 'svelte/compiler';
import ts from 'typescript';

export const TEMPLATE = 'src/lib/i18n/template.json';
const CATALOGUES = 'src/lib/i18n/catalogues/*.json';
const SEPARATOR = '\u0004';
const CALLS = new Set(['t', 'tip', 'rpt', 'newName']);
const FROM = /(^|\/)i18n\/i18n\.svelte(\.ts)?$/;

/** Where markup is all translated, so text left in it unwrapped is a problem (#the-check): all of
    the editor since F6i, as F6d–F6h added it a part at a time. */
export const TRANSLATED = ['src'];


/** The attributes whose value is shown as text, the DOM's and the design system's. */
const SHOWN = new Set([
	'title', 'placeholder', 'aria-label', 'alt', 'data-tooltip', 'label', 'tooltip', 'description', 'helper', 'hint',
	'heading', 'subtitle', 'caption', 'text', 'message', 'aria_label', 'ariaLabel', 'search_placeholder',
]);
const shownAttribute = (name) => SHOWN.has(name) || name.endsWith('_label');
/** Names, which aren't translated (#what-isnt-translated): text that's only one of them is left. */
const NAMES = new Set(['JIG', 'SKILL.md']);
const words = (s) => /\p{L}/u.test(s) && !NAMES.has(s.trim());

/** An icon's name, `lucide:rocket`, which is shown as an icon. */
const ICON = /^[a-z]+:[a-z0-9-]+$/;

/* ── The editor's calls ─────────────────────────────────────────────────────────────── */

/** A call's argument, ESTree's (Svelte's) or TypeScript's, as `{ text }`, `{ pair }`, `{ none }`
    for nothing, `null` or `undefined`, or `{}` for anything that isn't a literal. */
function literalOf(node, isTs) {
	if (!node) return { none: true };
	if (isTs) {
		if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) return { text: node.text };
		if (node.kind === ts.SyntaxKind.NullKeyword || (ts.isIdentifier(node) && node.text === 'undefined')) return { none: true };
		if (ts.isArrayLiteralExpression(node) && node.elements.length === 2) {
			const [a, b] = node.elements.map((e) => literalOf(e, true));
			if (a.text !== undefined && b.text !== undefined) return { pair: [a.text, b.text] };
		}
		if (ts.isAsExpression(node) || ts.isParenthesizedExpression(node)) return literalOf(node.expression, true);
		return {};
	}
	if (node.type === 'Literal' && typeof node.value === 'string') return { text: node.value };
	if (node.type === 'Literal' && node.value === null) return { none: true };
	if (node.type === 'Identifier' && node.name === 'undefined') return { none: true };
	if (node.type === 'TemplateLiteral' && node.expressions.length === 0) return { text: node.quasis[0].value.cooked };
	if (node.type === 'ArrayExpression' && node.elements.length === 2) {
		const [a, b] = node.elements.map((e) => literalOf(e, false));
		if (a.text !== undefined && b.text !== undefined) return { pair: [a.text, b.text] };
	}
	if (node.type === 'TSAsExpression') return literalOf(node.expression, false);
	return {};
}

/** Every node of an ESTree or Svelte tree, walked with a stack. */
function* walk(root) {
	const stack = [root];
	while (stack.length) {
		const n = stack.pop();
		if (!n || typeof n !== 'object') continue;
		if (Array.isArray(n)) {
			stack.push(...n);
			continue;
		}
		if (typeof n.type === 'string') yield n;
		for (const [k, v] of Object.entries(n)) if (k !== 'parent' && v && typeof v === 'object') stack.push(v);
	}
}

/** A Svelte component's calls: `{ call, args, line }`, the names imported from i18n followed. */
function svelteCalls(src) {
	const ast = parse(src, { modern: true });
	const local = new Map();
	for (const n of walk([ast.instance, ast.module])) {
		if (n.type === 'ImportDeclaration' && FROM.test(n.source.value))
			for (const s of n.specifiers) if (s.type === 'ImportSpecifier' && CALLS.has(s.imported.name)) local.set(s.local.name, s.imported.name);
	}
	const out = [];
	if (!local.size) return out;
	for (const n of walk([ast.instance, ast.module, ast.fragment])) {
		if (n.type !== 'CallExpression') continue;
		const c = n.callee;
		const name =
			c.type === 'Identifier' ? local.get(c.name)
			: c.type === 'MemberExpression' && c.object.type === 'Identifier' && local.get(c.object.name) === 't' && c.property.name === 'parts' ? 't.parts'
			: undefined;
		if (name) out.push({ call: name, args: n.arguments.map((a) => literalOf(a, false)), line: src.slice(0, n.start).split('\n').length });
	}
	return out;
}

/** A TypeScript module's calls, as `svelteCalls`. */
function tsCalls(file, src) {
	const sf = ts.createSourceFile(file, src, ts.ScriptTarget.Latest, true);
	const local = new Map();
	for (const s of sf.statements) {
		if (!ts.isImportDeclaration(s) || !FROM.test(s.moduleSpecifier.text)) continue;
		const named = s.importClause?.namedBindings;
		if (named && ts.isNamedImports(named))
			for (const e of named.elements) {
				const imported = (e.propertyName ?? e.name).text;
				if (CALLS.has(imported)) local.set(e.name.text, imported);
			}
	}
	const out = [];
	if (!local.size) return out;
	const stack = [sf];
	while (stack.length) {
		const n = stack.pop();
		if (ts.isCallExpression(n)) {
			const c = n.expression;
			const name =
				ts.isIdentifier(c) ? local.get(c.text)
				: ts.isPropertyAccessExpression(c) && ts.isIdentifier(c.expression) && local.get(c.expression.text) === 't' && c.name.text === 'parts' ? 't.parts'
				: undefined;
			if (name) out.push({ call: name, args: n.arguments.map((a) => literalOf(a, true)), line: sf.getLineAndCharacterOfPosition(n.getStart()).line + 1 });
		}
		ts.forEachChild(n, (child) => void stack.push(child));
	}
	return out;
}

/** The editor's strings, `{ entries, errors }`: each catalogue key to `{ plural?, used }`, and a
    line for each call whose key or context isn't written out. */
export function editorStrings() {
	const entries = new Map();
	const errors = [];
	const files = globSync('src/**/*.{svelte,ts}', { exclude: ['src/**/*.test.ts', 'src/lib/i18n/**'] }).sort();
	for (const file of files) {
		const src = readFileSync(file, 'utf8');
		if (!src.includes('i18n')) continue;
		for (const { call, args, line } of file.endsWith('.svelte') ? svelteCalls(src) : tsCalls(file, src)) {
			const [key, , context = { none: true }] = args;
			const english = key.text ?? key.pair?.[0];
			if (english === undefined || (context.text === undefined && !context.none)) {
				errors.push(`${file}:${line}  i18n-literal: ${call}()'s key or context isn't written out, so the template can't find it (docs/architecture/i18n/keys.md#the-template).`);
				continue;
			}
			const id = context.text ? `${context.text}${SEPARATOR}${english}` : english;
			const entry = entries.get(id) ?? { used: new Set() };
			if (key.pair) entry.plural = key.pair[1];
			entry.used.add(file);
			entries.set(id, entry);
		}
	}
	return { entries, errors };
}

/* ── The template ─────────────────────────────────────────────────────────────────────── */

/** Where an entry is used in the engine: a node, a type or the menu, not a file. */
const inEngine = (where) => !where.startsWith('src/');

/** The engine's part of a template: its keys to where the engine uses them, a message with
    plural forms to `{ plural, used }` (docs/architecture/i18n/engine.md#plurals). */
export function enginePart(template) {
	const out = {};
	for (const [key, entry] of Object.entries(template)) {
		const used = entry.used.filter(inEngine);
		if (used.length) out[key] = entry.plural && key.startsWith(`engine${SEPARATOR}`) ? { plural: entry.plural, used } : used;
	}
	return out;
}

/** The template from the editor's strings and the engine's, keys sorted, as committed. */
export function templateText(entries, engine) {
	const all = new Map();
	for (const [key, e] of entries) all.set(key, { ...(e.plural ? { plural: e.plural } : {}), used: [...e.used] });
	for (const [key, given] of Object.entries(engine)) {
		const e = all.get(key) ?? { used: [] };
		if (Array.isArray(given)) e.used.push(...given);
		else {
			e.plural = given.plural;
			e.used.push(...given.used);
		}
		all.set(key, e);
	}
	const sorted = [...all.keys()].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
	const out = {};
	for (const key of sorted) {
		const e = all.get(key);
		out[key] = { ...(e.plural ? { plural: e.plural } : {}), used: [...new Set(e.used)].sort() };
	}
	return JSON.stringify(out, null, '\t') + '\n';
}

/** A text's values, by name: `{name}`, not `{{`, nor braces around anything but a name (the JSON
    in a node's description). */
export function valuesOf(text) {
	const names = new Set();
	for (const m of text.matchAll(/\{\{|\}\}|\{(\w+)\}/g)) if (m[1] !== undefined) names.add(m[1]);
	return names;
}

/** What's wrong with a catalogue: keys the template hasn't, and translations whose values aren't
    their key's. A plural form may leave out `n` (French's "un outil") or add it where the English
    leaves it out ("{names} are here"), and nothing else. */
export function catalogueProblems(file, catalogue, template) {
	const out = [];
	for (const [key, translation] of Object.entries(catalogue)) {
		const entry = template[key];
		if (!entry) {
			out.push(`${file}  i18n-catalogue: "${key.replace(SEPARATOR, '|')}" isn't in the template; run \`npm run i18n:template\`, or drop it.`);
			continue;
		}
		const english = key.slice(key.indexOf(SEPARATOR) + 1);
		const want = new Set([...valuesOf(english), ...valuesOf(entry.plural ?? ''), ...(entry.plural && typeof translation !== 'string' ? ['n'] : [])]);
		const forms = typeof translation === 'string' ? { '': translation } : translation;
		for (const [form, text] of Object.entries(forms)) {
			const have = valuesOf(text);
			const extra = [...have].filter((v) => !want.has(v));
			const missing = [...want].filter((v) => !have.has(v) && !(form && v === 'n'));
			if (extra.length || missing.length)
				out.push(`${file}  i18n-values: "${english}"${form ? ` (${form})` : ''} ${missing.length ? `drops {${missing.join('}, {')}}` : ''}${missing.length && extra.length ? ' and ' : ''}${extra.length ? `adds {${extra.join('}, {')}}` : ''}.`);
		}
	}
	return out;
}

/** Text in a component's markup, or a shown prop's default, that isn't wrapped, as
    `file:line  i18n-unwrapped: …`. */
export function unwrapped(file, src) {
	const out = [];
	const at = (n) => `${file}:${src.slice(0, n.start).split('\n').length}  i18n-unwrapped`;
	const literal = (e) =>
		(e.type === 'Literal' && typeof e.value === 'string' && words(e.value) && !ICON.test(e.value)) ||
		(e.type === 'TemplateLiteral' && e.quasis.some((q) => words(q.value.cooked))) ||
		(e.type === 'ConditionalExpression' && (literal(e.consequent) || literal(e.alternate))) ||
		(e.type === 'LogicalExpression' && (literal(e.left) || literal(e.right)));
	// An attribute's or directive's own value, a class's or a style's say, read with it.
	const valued = new Set();
	const ast = parse(src, { modern: true });
	for (const n of walk(ast.instance?.content)) {
		if (n.type !== 'VariableDeclarator' || n.init?.callee?.name !== '$props' || n.id.type !== 'ObjectPattern') continue;
		for (const p of n.id.properties)
			if (p.value?.type === 'AssignmentPattern' && shownAttribute(p.key.name) && literal(p.value.right))
				out.push(`${at(p)}: ${p.key.name}'s default is shown as it is; leave it out and show \`${p.key.name} ?? t(…)\`.`);
	}
	for (const n of walk(ast.fragment)) {
		if ((n.type === 'Attribute' || n.type.endsWith('Directive')) && n.value && n.value !== true)
			for (const p of Array.isArray(n.value) ? n.value : [n.value]) valued.add(p);
		if (n.type === 'Text' && !valued.has(n) && words(n.data)) out.push(`${at(n)}: "${n.data.trim().slice(0, 40)}" is shown as it is; wrap it in t().`);
		else if (n.type === 'ExpressionTag' && !valued.has(n) && literal(n.expression)) out.push(`${at(n)}: a string in the markup; wrap it in t().`);
		else if (n.type === 'Attribute' && shownAttribute(n.name) && n.value !== true) {
			const parts = Array.isArray(n.value) ? n.value : [n.value];
			if (parts.some((p) => (p.type === 'Text' && words(p.data)) || (p.type === 'ExpressionTag' && literal(p.expression))))
				out.push(`${at(n)}: ${n.name}'s text is shown as it is; wrap it in t() or tip().`);
		}
	}
	return out;
}

/** Everything wrong with translation, for `npm run check` (#the-check). */
export function translationProblems() {
	const { entries, errors } = editorStrings();
	const out = [...errors];
	const committed = existsSync(TEMPLATE) ? readFileSync(TEMPLATE, 'utf8') : '{}';
	const template = JSON.parse(committed);
	if (templateText(entries, enginePart(template)) !== committed)
		out.push(`${TEMPLATE}  i18n-template: out of date with the editor's calls; run \`npm run i18n:template\`.`);
	for (const file of globSync(CATALOGUES).sort()) out.push(...catalogueProblems(file, JSON.parse(readFileSync(file, 'utf8')), template));
	for (const folder of TRANSLATED)
		for (const file of globSync(`${folder}/**/*.svelte`).sort()) out.push(...unwrapped(file, readFileSync(file, 'utf8')));
	return out;
}

/** Write the template, the engine's part asked of the engine. */
function main() {
	const { entries, errors } = editorStrings();
	if (errors.length) {
		console.error(errors.join('\n'));
		process.exit(1);
	}
	const engine = JSON.parse(execFileSync('uv', ['run', '--project', 'engine', 'python', '-m', 'jig.i18n'], { encoding: 'utf8', maxBuffer: 64 << 20 }));
	writeFileSync(TEMPLATE, templateText(entries, engine));
	console.log(`${TEMPLATE}: ${entries.size} from the editor, ${Object.keys(engine).length} from the engine`);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) main();
