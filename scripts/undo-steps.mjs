/* The delete sound's flag (docs/editors/window/tray.md#sounds): an undo step that deletes sets
   `deletes: true`, since the sound isn't found by the step's name, which another language puts
   the verb last in. A step named “Delete…”, a `t('Delete…')` that names one, must say so. It names
   one when it is
   - the `name:` of an object, which must then have a `deletes` property;
   - an argument to a helper that makes steps (`edit`, `change`, `updateLayout`, `regroup` and the
     like, `STEP_HELPERS`), whose arguments must then include `true` or `deletes`;
   - a `const` read by either of those, as `const name = … t('Delete Rows')` then `change(view, name, …)`.
   `together` is left out, since a step of several is a deleting one when one of its steps is; so is a
   default parameter (`name = t('Delete Project')`), whose function pushes the step and sets it.
   What the check can't see: a step whose name isn't a `t('Delete…')` literal (Remove Widget, Cut),
   which are flagged by hand, and a helper not in the list. `checks.mjs` asks `deleteStepProblems()`. */

import { readFileSync, globSync } from 'node:fs';
import ts from 'typescript';

/** The helpers whose argument is a step's name, and which take `deletes`. */
const STEP_HELPERS = /^(edit|change|changeNotes|noteStep|planeStep|strokeStep|arrangeStep|setCells|update[A-Z]\w*|regroup|set_parents|patchStep|changeChat|step)$/;

const calleeName = (call) => (ts.isIdentifier(call.expression) ? call.expression.text : ts.isPropertyAccessExpression(call.expression) ? call.expression.name.text : '');

/** The expression a name sits in, up through a condition's branches and brackets. */
function outermost(node) {
	let n = node;
	while (n.parent && (ts.isConditionalExpression(n.parent) && n.parent.condition !== n || ts.isParenthesizedExpression(n.parent) || ts.isAsExpression(n.parent))) n = n.parent;
	return n;
}

/** Whether a call's arguments say it deletes: a `true`, or `deletes` as a name or property. */
const saysDeletes = (call) =>
	call.arguments.some((a) => a.kind === ts.SyntaxKind.TrueKeyword || (ts.isIdentifier(a) && a.text === 'deletes') || (ts.isObjectLiteralExpression(a) && hasDeletes(a)));

const hasDeletes = (obj) => obj.properties.some((p) => p.name?.getText() === 'deletes' || ts.isSpreadAssignment(p));

/** What each place a `Delete…` name is used says, as a message, or null when it's fine or isn't a step. */
function judge(use) {
	const parent = use.parent;
	if (ts.isPropertyAssignment(parent) && parent.name.getText() === 'name' && ts.isObjectLiteralExpression(parent.parent))
		return hasDeletes(parent.parent) ? null : 'a step named Delete… without `deletes`';
	if (ts.isCallExpression(parent) && parent.arguments.includes(use) && STEP_HELPERS.test(calleeName(parent)))
		return saysDeletes(parent) ? null : `a step named Delete… passed to ${calleeName(parent)}() without \`deletes\``;
	return null;
}

/** Problems in one file's TypeScript. */
function inFile(file, code, base = 0) {
	const out = [];
	const sf = ts.createSourceFile(file, code, ts.ScriptTarget.Latest, true);
	const lineOf = (node) => base + sf.getLineAndCharacterOfPosition(node.getStart()).line + 1;
	const names = (node) => {
		const found = [];
		if (ts.isCallExpression(node) && ts.isIdentifier(node.expression) && node.expression.text === 't' && node.arguments.length && ts.isStringLiteralLike(node.arguments[0]) && /^Delete\b/.test(node.arguments[0].text)) found.push(node);
		node.forEachChild((c) => void found.push(...names(c)));
		return found;
	};
	const readers = (scope, id) => {
		const found = [];
		const walk = (n) => {
			if (ts.isIdentifier(n) && n.text === id && n.parent !== undefined && !ts.isVariableDeclaration(n.parent)) found.push(n);
			n.forEachChild((c) => void walk(c));
		};
		walk(scope);
		return found;
	};
	for (const call of names(sf)) {
		const use = outermost(call);
		let problem = judge(use);
		const decl = use.parent;
		if (ts.isVariableDeclaration(decl) && ts.isIdentifier(decl.name) && decl.initializer === use) {
			let scope = decl;
			while (scope.parent && !ts.isBlock(scope.parent) && !ts.isSourceFile(scope.parent)) scope = scope.parent;
			for (const r of readers(scope.parent, decl.name.text)) {
				// `name,` as a property of a step, or the name as a helper's argument.
				const p = r.parent;
				const bad = ts.isShorthandPropertyAssignment(p) && p.name.text === 'name' && ts.isObjectLiteralExpression(p.parent) ? (hasDeletes(p.parent) ? null : 'a step named Delete… without `deletes`') : judge(r);
				problem ||= bad;
			}
		}
		if (problem) out.push(`${file}:${lineOf(call)}  undo-deletes: ${problem}; the delete sound follows the flag, not the name (docs/editors/window/tray.md#sounds).`);
	}
	return out;
}

export function deleteStepProblems() {
	const out = [];
	for (const file of globSync('src/**/*.ts', { exclude: (f) => f.endsWith('.test.ts') }).sort()) out.push(...inFile(file, readFileSync(file, 'utf8')));
	for (const file of globSync('src/**/*.svelte').sort()) {
		const src = readFileSync(file, 'utf8');
		for (const m of src.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g))
			out.push(...inFile(file, m[1], src.slice(0, m.index + m[0].indexOf(m[1])).split('\n').length - 1));
	}
	return [...new Set(out)];
}
