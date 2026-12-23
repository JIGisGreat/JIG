/* Assignments whose value is used (H57), checked by scripts/checks.mjs. An arrow that returns an
   assignment to a property of state, `() => (draft.tags = [...tags, tag])`, gives back the plain
   array, not the proxy the state now holds, and Svelte warns `assignment_value_stale` the first time
   one runs in development, which fails the browser suite (e2e/CLAUDE.md). Svelte decides which
   assignments can be stale as it compiles, wrapping each in `$.assign` in a development build, so
   this compiles every component and rune module as Vite does (in runes mode, development) and
   names each one wrapped: put the assignment in a statement of its own
   (`() => { draft.tags = [...tags, tag]; }`). It finds just what Svelte wraps, so not an assignment
   through `this`, in an arrow passed straight to a component, or of a plain number or text, none
   of which Svelte warns about. */

import { readFileSync, globSync } from 'node:fs';
import { compile } from 'svelte/compiler';

const WHY = 'uses the value of an assignment to a property, which can be the plain value, not the state\'s proxy (`assignment_value_stale`): put the assignment in a statement of its own, `{ a.b = c; }`.';

/** A rune module compiled as a component's module script, its lines kept; its constructor's
    parameter properties, which Svelte's parser doesn't take, are blanked, as they assign nothing
    the check looks for. */
function asComponent(src) {
	const blanked = src.replace(/\b(?:private|protected|public|readonly)\s+(?=(?:readonly\s+)?\w+\s*[?:,)])/g, (m) => ' '.repeat(m.length));
	return '<script lang="ts" module>' + blanked + '\n</script>';
}

export function staleAssignments() {
	const found = [];
	for (const file of globSync('src/**/*.{svelte,svelte.ts,svelte.js}').sort()) {
		const src = readFileSync(file, 'utf8');
		const component = file.endsWith('.svelte') ? src : asComponent(src);
		let js;
		try {
			js = compile(component, { dev: true, runes: true, filename: file, generate: 'client' }).js.code;
		} catch (e) {
			found.push(`${file}  stale-assignment: Svelte couldn't compile it to check: ${e.message.split('\n')[0]}`);
			continue;
		}
		// `$.assign(object, 'property', '=', value, 'file:line:column')`; the location's
		// slashes come with zero-width spaces.
		const sites = [...js.matchAll(/\$\.assign(?:_async)?\([^]*?:(\d+):\d+'\)/g)];
		for (const m of sites) found.push(`${file}:${m[1]}  stale-assignment: ${WHY}`);
		// If Svelte changes how it writes the location, say so rather than find nothing.
		const calls = js.match(/\$\.assign(?:_async)?\(/g)?.length ?? 0;
		if (calls !== sites.length)
			found.push(`${file}  stale-assignment: Svelte wraps ${calls} assignments here but ${sites.length} were read with their lines: update the pattern in scripts/stale-assignments.mjs.`);
	}
	return found;
}
