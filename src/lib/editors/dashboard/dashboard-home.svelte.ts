/* Which dashboard Home shows, and showing one in an area (docs/editors/dashboard/home.md). */

import { embedded, homeWorkspace, isHomeArea } from '#lib/app/layout.svelte.ts';
import { areasOf, takeArea } from '#lib/app/open-editor.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { dashboardSpace, type DashboardSpace } from './dashboards.svelte.ts';

/** The dashboard Home shows (docs/editors/dashboard/home.md). */
export function homeDashboard(): string | null {
	const root = homeWorkspace()?.root;
	return root?.kind === 'area' ? ((root.spaces.dashboard as DashboardSpace | undefined)?.dashboard ?? null) : null;
}

/** Set as Home: window state, saved with the layout, not an undo step. `null` shows nothing, and
    Home lists the dashboards. */
export function setHome(key: string | null): void {
	const root = homeWorkspace()?.root;
	if (root?.kind === 'area') dashboardSpace(root).dashboard = key;
}

/** Show a dashboard in this workspace's Dashboard editor, or one opened as Preferences ›
    Interface says (docs/editors/window/editor-types.md#opening-editors). Never in Home's area, or a
    widget's: what Home shows changes only by choosing it there, or Set as Home, and a widget is
    part of its dashboard. */
export async function showDashboard(key: string): Promise<void> {
	const a = areasOf('dashboard').find((x) => !isHomeArea(x.id) && !embedded[x.id]) ?? (await takeArea('dashboard'));
	if (!a) return;
	const s = dashboardSpace(a);
	s.dashboard = key;
	s.selected = null;
}

/** What deleting Home's dashboard asks first (docs/editors/dashboard/home.md). */
export const homeAsked = (name: string) => ({
	title: t('Delete “{name}”, the dashboard Home shows?', { name }),
	description: t('Home has nothing to show until another dashboard is set as Home. Undo brings it back.'),
	label: t('Delete'),
	danger: true
});
