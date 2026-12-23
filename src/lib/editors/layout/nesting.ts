/* A widget inside a widget
   (docs/editors/layout-editor/interface-and-bindings.md#a-widget-in-a-widget): which widgets one
   can show without holding itself, however deep, walked with a stack. The engine refuses a loop as
   it's saved; the editor doesn't offer one. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { showsWidget } from './components.ts';
import { tooDeep } from './nesting-depth.ts';
import { everyComponent, findLayout, isWidget, layouts, type LayoutComponent, type LayoutInfo, type WidgetInstance } from './layouts.svelte.ts';

/** The widgets its Widget and Repeat components show, by key. */
export const shownBy = (components: LayoutComponent[]): string[] => components.flatMap((c) => (showsWidget(c.type) && c.widget ? [c.widget] : []));

/** Whether the widget `key` holds `host`, itself or inside what it shows. */
export function holds(key: string, host: string): boolean {
	const seen = new Set<string>();
	const stack = [key];
	while (stack.length) {
		const at = stack.pop()!;
		if (at === host) return true;
		if (seen.has(at)) continue;
		seen.add(at);
		const found = findLayout(at);
		stack.push(...shownBy(found ? everyComponent(found) : []));
	}
	return false;
}

/** The widgets `host` can show: every widget but those that would hold it. */
export const nestable = (host: LayoutInfo): LayoutInfo[] => layouts.list.filter((w) => isWidget(w) && !holds(w.key, host.key));

/** Whether Refresh has anything to run: a data source of its own, or of a widget it shows,
    however deep. */
export function hasSources(w: LayoutInfo | undefined): boolean {
	if (!w) return false;
	if (w.sources.length) return true;
	const seen = new Set([w.key]);
	const stack = shownBy(everyComponent(w));
	while (stack.length) {
		const key = stack.pop()!;
		if (seen.has(key)) continue;
		seen.add(key);
		const inner = findLayout(key);
		if (!inner) continue;
		if (inner.sources.length) return true;
		stack.push(...shownBy(everyComponent(inner)));
	}
	return false;
}

/** Why a Widget or Repeat component doesn't draw its widget, or '' when it does: none chosen (said
    in Edit mode only), missing, not a widget, or holding itself (an unsaved loop, or one
    imported), which is named rather than drawn again, or nested past `NESTED_WIDGETS`. */
export function nestedNote(inst: WidgetInstance, c: LayoutComponent, edit: boolean): string {
	if (!c.widget) return edit ? t('No widget chosen: choose one in the sidebar.') : '';
	const found = findLayout(c.widget);
	if (!found) return layouts.loaded ? t('The widget is missing') : t('Loading…');
	if (!isWidget(found)) return t('“{name}” isn’t a widget', { name: found.name });
	if (inst.within.includes(c.widget) || inst.def?.key === c.widget) return t('“{name}” holds itself here, so it isn’t drawn again', { name: found.name });
	if (tooDeep(inst.within)) return t('“{name}” is nested too deep to be drawn here: open it to see it', { name: found.name });
	return '';
}
