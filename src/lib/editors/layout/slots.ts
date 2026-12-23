/* A Web Template's slots (docs/library/sites/building-a-site.md#slots): where a Page's own
   components, or a post's Body, go when it's drawn in the template. A Slot is named (Content at
   first); each of a Page's own components names the slot it fills, and one naming none, or a slot
   the template hasn't, fills Content, or the template's first slot. Without the page, so `npm run
   test:editor` runs it (./slots.test.ts). */

import type { LayoutComponent } from './layout-types.ts';
import { walk } from './tree.ts';

/** The component type of a slot. */
export const SLOT = 'slot';

/** The name a slot has at first, and the one a component naming none fills. */
export const CONTENT = 'Content';

/** A slot's name as slots are matched by it: case and spaces aside. */
export const slotKey = (name: string | null | undefined): string => String(name ?? '').replace(/\s+/g, '').toLowerCase();

/** A Slot's name as it's typed, Content when it's left empty. */
export function slotName(c: LayoutComponent): string {
	const b = c.props.name as { kind?: string; value?: unknown } | undefined;
	const v = b?.kind === 'static' ? String(b.value ?? '').trim() : '';
	return v || CONTENT;
}

/** A template's slots' names, in the order they're drawn, each once. */
export function slotsIn(components: LayoutComponent[]): string[] {
	const out: string[] = [];
	const seen = new Set<string>();
	for (const { c } of walk(components)) {
		if (c.type !== SLOT) continue;
		const name = slotName(c);
		if (seen.has(slotKey(name))) continue;
		seen.add(slotKey(name));
		out.push(name);
	}
	return out;
}

/** The slot a component goes in, by its key, among `slots`: the one it names, else Content,
    else the first; '' when there are none. */
export function slotOf(named: string | null | undefined, slots: string[]): string {
	const keys = slots.map(slotKey);
	const want = slotKey(named);
	if (want && keys.includes(want)) return want;
	if (keys.includes(slotKey(CONTENT))) return slotKey(CONTENT);
	return keys[0] ?? '';
}

/** A Page's own components (`roots`, in order) by the key of the slot each fills. With no slots,
    nothing is filled: the page's components are drawn after the template's. */
export function slotFills(roots: LayoutComponent[], slots: string[]): Map<string, LayoutComponent[]> {
	const out = new Map<string, LayoutComponent[]>(slots.map((s) => [slotKey(s), []]));
	if (!slots.length) return out;
	for (const c of roots) out.get(slotOf(c.slot, slots))!.push(c);
	return out;
}

/** The slot a post's Body goes in: Content, or the first. */
export const bodySlot = (slots: string[]): string => slotOf(CONTENT, slots);
