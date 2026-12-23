/* The Layout Editor's Add menu (docs/editors/layout-editor/the-editor.md), from the
   component descriptors (./components.ts): a submenu per group, one per category in it, then
   Widget, the widgets the one being built can show. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { CATEGORIES, COMPONENT, COMPONENTS, GROUPS, type ComponentDesc, type ComponentGroup } from './components.ts';
import { widgetMark } from './page-marks.ts';
import { SLOT } from './slots.ts';

/** A group's name and icon, as the Add menu has them. */
export const groupLabel = (g: ComponentGroup): string => (g === 'Layout' ? t('Layout') : g === 'Display' ? t('Display') : t('Controls'));
const GROUP_ICON: Record<ComponentGroup, string> = { Layout: 'lucide:layout-dashboard', Display: 'lucide:eye', Controls: 'lucide:sliders-horizontal' };

/** A widget the Add menu offers to show inside the one being built. */
export interface NestableWidget {
	key: string;
	name: string;
	icon: string | null;
}

/** The Add menu: a submenu per group, and in it one per category (a flat one's components the
    group's own, first), searched through
    (docs/editors/layout-editor/the-editor.md), then Widget, the widgets it can show; for a
    `page`, each saying what of it does nothing once published (./page-marks.ts). A Slot only in
    a `template`, a Web Template (docs/library/sites/building-a-site.md#slots). */
export function componentItems(onpick: (type: string, widget?: string) => void, widgets: NestableWidget[] = [], page = false, template = false): MenuButtonItem[] {
	const leaf = (c: ComponentDesc): MenuButtonItem =>
		c.type === SLOT && !template
			? { id: c.type, label: c.label, icon: c.icon, disabled: true, description: tip('Only in a web template: where a page’s own components go') }
			: { id: c.type, label: c.label, icon: c.icon, description: c.description, onclick: () => onpick(c.type) };
	const nested: MenuButtonItem = {
		id: 'group:widget',
		label: t('Widget'),
		icon: COMPONENT.widget.icon,
		children: widgets.length
			? widgets.map((w) => ({ id: `widget:${w.key}`, label: w.name, icon: w.icon || COMPONENT.widget.icon, description: (page && widgetMark(w.key)) || undefined, keywords: t('Widget'), onclick: () => onpick('widget', w.key) }))
			: [{ id: 'widget:none', label: t('No other widget to show'), disabled: true }]
	};
	return [...GROUPS.map((g): MenuButtonItem => {
		const mine = COMPONENTS.filter((c) => c.group === g && !c.nested);
		const known = new Set(CATEGORIES[g].map((cat) => cat.id));
		// A flat category's components first, in the group's own menu; then a submenu per category.
		const flat = new Set(CATEGORIES[g].filter((cat) => cat.flat).map((cat) => cat.id));
		const first = mine.filter((c) => flat.has(c.category)).map(leaf);
		const menus = CATEGORIES[g]
			.filter((cat) => !cat.flat)
			.map((cat, i): MenuButtonItem => ({ id: `category:${g}/${cat.id}`, label: cat.label(), separator: i === 0 && first.length > 0, children: mine.filter((c) => c.category === cat.id).map(leaf) }))
			.filter((m) => m.children!.length);
		// One whose category its group doesn't list is still offered, after the categories.
		const rest = mine.filter((c) => !known.has(c.category)).map((c, i) => ({ ...leaf(c), separator: i === 0 }));
		return { id: `group:${g}`, label: groupLabel(g), icon: GROUP_ICON[g], children: [...first, ...menus, ...rest] };
	}), nested];
}
