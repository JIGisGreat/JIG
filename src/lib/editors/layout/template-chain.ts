/* The Web Templates a layout is drawn in
   (docs/library/sites/building-a-site.md#templates-in-templates): a Web Template may name a parent
   (`template`), drawn around it as a Page's template is, and that one another, however many.
   Followed with a loop, never recursion, ending at one with none, one that's missing or isn't a Web
   Template, or one already in it, a loop, which the engine refuses to save but a draft may hold for
   a moment. Without the page, so `npm run test:editor` runs it (./template-chain.test.ts). */

/** What the chain needs of a layout. */
export interface ChainLayout {
	key: string;
	name?: string;
	type: string;
	template?: string | null;
}

/** A Page's `template` that's none. */
const NONE = 'none';

/** The Web Template `start` and those it's drawn in, innermost first, by key. */
export function chainOf(start: string | null | undefined, get: (key: string) => ChainLayout | undefined): ChainLayout[] {
	const out: ChainLayout[] = [];
	const seen = new Set<string>();
	let key = start && start !== NONE ? start : null;
	while (key && !seen.has(key)) {
		const w = get(key);
		if (w?.type !== 'web_template') break;
		out.push(w);
		seen.add(key);
		key = w.template && w.template !== NONE ? w.template : null;
	}
	return out;
}

/** Whether making `w` drawn in `parent` would draw it in itself: `parent` is `w`, or drawn in it
    however far out. */
export const wouldLoop = (w: string, parent: string, get: (key: string) => ChainLayout | undefined): boolean =>
	chainOf(parent, get).some((t) => t.key === w);

/** What a level's parameters are given by the layout drawn in it, by name (case, spaces, `_` and
    `-` aside), as the engine's `_template_values` gives them: its `values`, or else its defaults,
    so a Page's List set by hand shows in its templates
    (docs/library/sites/building-a-site.md#templates-in-templates). */
export function givenByName(
	from: { id: string; name: string; default?: unknown }[],
	values: Record<string, unknown>,
	to: { id: string; name: string }[]
): Record<string, unknown> {
	const plain = (x: string) => x.replace(/[\s_-]+/g, '').toLowerCase();
	const named = new Map<string, unknown>();
	for (const p of from) {
		const v = p.id in values ? values[p.id] : p.default;
		if (v !== undefined && v !== null) named.set(plain(p.name), v);
	}
	return Object.fromEntries(to.filter((p) => named.has(plain(p.name))).map((p) => [p.id, named.get(plain(p.name))]));
}
