/* The area tree's building blocks (../layout.svelte.ts): new ids, areas and splits, walking a
   tree, and replacing a part of it. */

import type { AreaLeaf, AreaSplit, AreaTree, EditorType, TreeHolder } from '../layout.svelte.ts';

export const uid = (prefix: string) => `${prefix}_${Math.random().toString(36).slice(2, 10)}`;

export const area = (type: EditorType, spaces: AreaLeaf['spaces'] = {}): AreaLeaf => ({ kind: 'area', id: uid('a'), type, spaces });

export const split = (dir: AreaSplit['dir'], ratio: number, a: AreaTree, b: AreaTree): AreaSplit => ({
	kind: 'split',
	id: uid('s'),
	dir,
	ratio,
	a,
	b
});

/** Walks the tree with a stack; layouts are shallow, but no need for recursion. */
export function* nodes(root: AreaTree): Generator<{ node: AreaTree; parent: AreaSplit | null }> {
	const stack: { node: AreaTree; parent: AreaSplit | null }[] = [{ node: root, parent: null }];
	while (stack.length) {
		const item = stack.pop()!;
		yield item;
		if (item.node.kind === 'split') {
			stack.push({ node: item.node.b, parent: item.node }, { node: item.node.a, parent: item.node });
		}
	}
}

/** Replace `node` (found under `parent`, or the root of `holder`) with `next`. */
export function replace(holder: TreeHolder, parent: AreaSplit | null, node: AreaTree, next: AreaTree): void {
	if (!parent) holder.root = next;
	else if (parent.a === node || parent.a.id === node.id) parent.a = next;
	else parent.b = next;
}

/** A new area showing the same editor as `leaf`, with a copy of its state. */
export function copyOf(leaf: AreaLeaf): AreaLeaf {
	return {
		...area(leaf.type),
		spaces: $state.snapshot(leaf.spaces) as AreaLeaf['spaces'],
		settings: $state.snapshot(leaf.settings ?? {}) as AreaLeaf['settings']
	};
}

/** A `canvas` area is only a canvas's own (`Canvas.area`), never one in a tree: one that an
    imported or hand-edited layout puts in a tiled workspace or a window is read as a Node Editor,
    and Back doesn't return to one (B88). */
export function settleCanvasAreas(root: AreaTree): AreaTree {
	for (const { node } of nodes(root)) {
		if (node.kind !== 'area') continue;
		if (node.type === 'canvas') node.type = 'node';
		if (node.back?.some((b) => b.type === 'canvas')) node.back = node.back.filter((b) => b.type !== 'canvas');
	}
	return root;
}

/** New ids throughout a copied tree, so areas stay unique. */
export function relabel(root: AreaTree): AreaTree {
	for (const { node } of nodes(root)) node.id = uid(node.kind === 'area' ? 'a' : 's');
	return root;
}
