/* The Widgets skill's components (docs/ai/skills/features.md#the-widgets-skill), and the Layouts
   skill's, those a page is mostly made of (#the-layouts-skill): the part of each SKILL.md between
   the markers, made from the Layout Editor's component descriptors
   (src/lib/editors/layout/components.ts), so what a model is taught is what the editor draws. Run
   as a script (`npm run widget-skill`), it writes them; `checks.mjs` asks `widgetSkillProblems()`
   whether a committed part is out of date, as translation's template is checked.

   The descriptors are TypeScript, read as Node strips its types. What they import from a
   `.svelte.ts` module (translation's `t()` and `tip()`, the files' and images' addresses) can't
   run outside the page, so each is read as a stand-in with its exported names: `t()` and `tip()`
   give the English, and the rest nothing, which the descriptors only call while drawing. */

import { readFileSync, writeFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

/** Each skill, and the components and Layout properties it lists (all, when not said). */
const SKILLS = [
	{ skill: 'engine/jig/defaults/skills/widgets/SKILL.md' },
	{
		skill: 'engine/jig/defaults/skills/layouts/SKILL.md',
		only: ['column', 'row', 'divider', 'text', 'markdown', 'badge', 'callout', 'stat', 'progress', 'chart', 'table', 'list', 'image', 'icon', 'qrcode', 'shape'],
		// On a page a component's box is its size and place: only how it looks.
		layout: ['padding', 'custom_padding', 'background', 'background_picture', 'background_dim', 'background_blur', 'effects', 'radius', 'custom_radius', 'border', 'border_colour', 'shadow']
	}
];
const DESCRIPTORS = 'src/lib/editors/layout/components.ts';
const START = '<!-- The components, made from the Layout Editor’s descriptors by `npm run widget-skill`: not edited by hand. -->';
const END = '<!-- The end of the components. -->';

/** `t()` and `tip()`'s English, their `{name}` filled. */
const ENGLISH = '(s, v) => v ? s.replace(/\\{(\\w+)\\}/g, (m, k) => (k in v ? String(v[k]) : m)) : s';

let hooked = false;
function standIns() {
	if (hooked) return;
	hooked = true;
	registerHooks({
		load(url, context, next) {
			if (!url.startsWith('file:') || !url.endsWith('.svelte.ts')) return next(url, context);
			const src = readFileSync(fileURLToPath(url), 'utf8');
			const i18n = url.endsWith('/i18n/i18n.svelte.ts');
			const names = [...src.matchAll(/^export (?:async )?(?:const|let|function|class) (\w+)/gm)].map((m) => m[1]);
			const source = names.map((n) => `export const ${n} = ${i18n && ['t', 'tip', 'rpt'].includes(n) ? ENGLISH : '() => undefined'};`).join('\n');
			return { format: 'module', source, shortCircuit: true };
		}
	});
}

const code = (s) => `\`${s}\``;
const shown = (v) => v !== undefined && v !== '' && !(Array.isArray(v) && !v.length);

/** A property on a line: its id, type, options, default, when it's shown and what it's for. */
function property(p) {
	let s = `${code(p.id)} ${p.type}`;
	if (p.options) s += ` (${p.options.map((o) => JSON.stringify(o.value)).join(' | ')})`;
	if (shown(p.default)) s += ` = ${JSON.stringify(p.default)}`;
	if (p.when) s += `, while ${code(p.when.prop)} is ${p.when.is ? JSON.stringify(p.when.is) : `not ${[p.when.not].flat().map((v) => JSON.stringify(v)).join(' or ')}`}`;
	if (p.within) s += `, in a ${p.within.join(' or ')}`;
	if (p.description) s += `: ${p.description}`;
	return s;
}

/** The part between the markers, of `only` the components named and `layout` the Layout
    properties (every one, when not given). */
export async function componentsPart({ only, layout: shownLayout } = {}) {
	standIns();
	const { CATEGORIES, COMPONENTS: every, GROUPS } = await import(pathToFileURL(DESCRIPTORS).href);
	const COMPONENTS = only ? every.filter((c) => only.includes(c.type)) : every;
	const out = [START, ''];
	for (const group of GROUPS) {
		const cats = [...CATEGORIES[group], { id: '', label: () => (group === 'Layout' ? 'Another widget' : group) }];
		for (const cat of cats) {
			const here = COMPONENTS.filter((c) => c.group === group && c.category === cat.id);
			if (!here.length) continue;
			out.push(`### ${group} › ${cat.label()}`, '');
			for (const c of here) {
				let line = `- ${code(c.type)}, ${c.label}${c.container ? ', a container' : ''}: ${c.description}.`;
				if (c.value) line += ` Its value: ${c.value}.`;
				if (c.events?.length) line += ` Events: ${c.events.map((e) => code(e.id)).join(', ')}.`;
				const own = c.props.filter((p) => !p.layout);
				if (own.length) line += `\n  ${own.map(property).join('; ')}.`;
				out.push(line);
			}
			out.push('');
		}
	}
	// Layout's properties, the same for nearly every component: each once, with those it isn't on.
	const layout = new Map();
	for (const c of COMPONENTS) for (const p of c.props) if (p.layout && !layout.has(p.id) && (!shownLayout || shownLayout.includes(p.id))) layout.set(p.id, p);
	out.push('### Every component’s Layout', '');
	for (const p of layout.values()) {
		const on = COMPONENTS.filter((c) => c.props.some((q) => q.id === p.id && q.layout)).map((c) => code(c.type));
		const off = COMPONENTS.filter((c) => !c.props.some((q) => q.id === p.id && q.layout)).map((c) => code(c.type));
		const which = !off.length ? '' : on.length <= off.length ? ` Only on ${on.join(', ')}.` : ` Not on ${off.join(', ')}.`;
		out.push(`- ${property(p)}.${which}`);
	}
	out.push('', END);
	return out.join('\n');
}

const between = (text) => {
	const a = text.indexOf(START);
	const b = text.indexOf(END);
	return a < 0 || b < a ? null : [a, b + END.length];
};

/** What's wrong with the committed skills' components, for `checks.mjs`. */
export async function widgetSkillProblems() {
	const found = [];
	for (const s of SKILLS) {
		const text = readFileSync(s.skill, 'utf8');
		const at = between(text);
		if (!at) found.push(`${s.skill}  widget-skill: its components' markers are missing.`);
		else if (text.slice(...at) !== (await componentsPart(s)))
			found.push(`${s.skill}  widget-skill: its components are out of date with the Layout Editor's: run \`npm run widget-skill\`.`);
	}
	return found;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
	for (const s of SKILLS) {
		const text = readFileSync(s.skill, 'utf8');
		const at = between(text);
		if (!at) throw new Error(`${s.skill} has no components' markers.`);
		writeFileSync(s.skill, text.slice(0, at[0]) + (await componentsPart(s)) + text.slice(at[1]));
		console.log(`Wrote ${s.skill}'s components.`);
	}
}
