/* The Node Editor's Quick Menu (docs/editors/node-editor/editing.md#quick-menu): Alt+Q's pie, the
   window's (`app/quick-menu.svelte.ts`), whose wedges here may be node types as well as commands,
   placed where the pie opened as Shift+A places; and Add to and Remove from Quick Menu for a node
   type, on a node's right-click and every Add menu's node items'; and the node types Preferences'
   picker offers. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { QuickEntry, Point } from '#lib/app/quick-menu.svelte.ts';
import { quickToggleItems } from '#lib/app/quick-menu.svelte.ts';
import { nodeWedge, wedgeNodeType, type QuickItem } from '#lib/app/pies.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import type { GraphEditor } from './editor.svelte.ts';
import { nodeIcon } from './icons.ts';
import { nodeDef, offered, registry, searchWords } from './registry.svelte.ts';
import type { MenuEntry } from './types.ts';

/** Whether a node type can be in the Quick Menu: one placed by its type alone, so not the group's
    Input and Output or a group instance, which is a definition's. */
export function quickAddable(type: string): boolean {
	const kind = nodeDef(type)?.kind;
	return !!kind && kind !== 'group_input' && kind !== 'group_output' && kind !== 'group';
}

/** A node type's wedge as this group's pie shows it, greyed where it can't be placed (a locked
    workflow, a type no longer installed or not offered here); undefined for a command's. */
export function nodeEntry(editor: GraphEditor, w: QuickItem, at: Point, place: (type: string, at: Point) => void): QuickEntry | undefined {
	const type = wedgeNodeType(w.id);
	if (type === undefined) return undefined;
	const def = nodeDef(type);
	const usable = !!def && quickAddable(type) && offered(editor, def) && !editor.readonly;
	return {
		item: { id: w.id, label: def ? editor.typeLabel(def) : w.label, icon: def ? nodeIcon(def) : w.icon, disabled: !usable },
		run: () => place(type, at)
	};
}

/** Add to Quick Menu or Remove from it, for a node type that can be in it, in the Node Editor's
    (started from Global's): a preference, so a locked workflow's nodes offer it too. Also every
    Add menu's node items' right-click (`add-items.ts`). */
export function quickAddItem(type: string): MenuButtonItem[] {
	if (!quickAddable(type)) return [];
	const def = nodeDef(type)!;
	return quickToggleItems('node', { id: nodeWedge(type), label: def.label, ...(nodeIcon(def) && { icon: nodeIcon(def) }) });
}

/** A node type Preferences' picker offers for the Node Editor's Quick Menu
    (docs/editors/preferences/interface.md#pies). */
export interface NodeChoice {
	type: string;
	label: string;
	icon: string;
	/** The Add menu's menus it's in, translated ("Text › Operations"). */
	path: string;
	keywords?: string;
}

/** Every node type the Quick Menu can hold, in the Add menu's order and by its menus, found by
    the words Shift+A finds it by; each once, though the menu may list it twice. Walked with a
    stack. */
export function nodeChoices(): NodeChoice[] {
	const out: NodeChoice[] = [];
	const seen = new Set<string>();
	const stack: { entry: MenuEntry; path: string[] }[] = [];
	const push = (entries: MenuEntry[], path: string[]) => {
		for (let i = entries.length - 1; i >= 0; i--) stack.push({ entry: entries[i], path });
	};
	push(registry.menu, []);
	while (stack.length) {
		const { entry, path } = stack.pop()!;
		if (entry === null) continue;
		if (typeof entry !== 'string') {
			push(entry.items, [...path, t.node(entry.label)]);
			continue;
		}
		const def = nodeDef(entry);
		if (!def || seen.has(entry) || !quickAddable(entry)) continue;
		seen.add(entry);
		const label = def.zone ? t.node(def.zone) : t.node(def.label, undefined, def.label_context);
		out.push({ type: entry, label, icon: nodeIcon(def), path: path.join(' › '), keywords: searchWords(def, label) });
	}
	return out;
}
