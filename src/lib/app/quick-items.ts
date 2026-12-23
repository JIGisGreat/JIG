/* Add to Quick Menu and Remove from Quick Menu on a menu item's right-click, as Blender's Add to
   Quick Favourites (docs/editors/preferences/interface.md#pies): every command of an area's header
   menus and its right-click, and of the top bar's. Each is named by the command palette's id for it
   (`palette.svelte.ts`), so the pie runs it as the palette does. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { quickToggleItems } from './quick-menu.svelte.ts';

/** `items` with Add to or Remove from Quick Menu on each command's right-click, after any it
    has. `prefix` is the palette's for them (an editor type, or `top`), `ids` the menus they're
    in, and `scope` the quick menu they go in. An Area submenu's are `area:` ids, as the palette
    names an area's options. */
export function withQuickItems(items: MenuButtonItem[], prefix: string, scope: string, ids: string[] = [], path: string[] = []): MenuButtonItem[] {
	const out: MenuButtonItem[] = [];
	// Walked with a stack, each level's copies put back into its parent once its items are done.
	const stack: { from: MenuButtonItem[]; to: MenuButtonItem[]; prefix: string; ids: string[]; path: string[]; i: number }[] = [
		{ from: items, to: out, prefix, ids, path, i: 0 }
	];
	while (stack.length) {
		const level = stack.at(-1)!;
		if (level.i >= level.from.length) {
			stack.pop();
			continue;
		}
		const item = level.from[level.i++];
		if (item.children?.length) {
			const children: MenuButtonItem[] = [];
			level.to.push({ ...item, children });
			const area = item.id === 'area';
			stack.push({
				from: item.children,
				to: children,
				prefix: area ? 'area' : level.prefix,
				ids: area ? [] : [...level.ids, item.id],
				path: [...level.path, item.label],
				i: 0
			});
			continue;
		}
		if (!item.onclick) {
			level.to.push(item);
			continue;
		}
		const quick = {
			id: `${level.prefix}:${[...level.ids, item.id].join('/')}`,
			label: item.label,
			...(item.icon && { icon: item.icon }),
			...((item.keys ?? item.hint) && { hint: item.keys ?? item.hint }),
			...(level.path.length ? { path: level.path.join(' › ') } : {})
		};
		const own = item.context;
		// A node type in an Add menu has its own, for its node rather than the command.
		const context = (): MenuButtonItem[] => {
			const mine = own?.() ?? [];
			if (mine.some((m) => m.id === 'quick-menu')) return mine;
			return [...mine, ...quickToggleItems(scope, quick).map((q) => ({ ...q, separator: mine.length > 0 }))];
		};
		level.to.push({ ...item, context });
	}
	return out;
}
