/* An Automations editor's area state (docs/editors/automations.md), and on a phone the page it
   shows over its list (docs/editors/automations.md#on-a-phone). */

import { space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { pushBack } from '#lib/app/open-editor.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

export type AutomationFilter = 'all' | 'enabled' | 'disabled' | 'failing';

export interface AutomationSpace extends Record<string, unknown> {
	query:    string;
	filter:   AutomationFilter;
	selected: string | null;
	/** With `selected`, what else is selected. */
	picked?:  string[];
	sidebar:  boolean;
	/** The Runs panel's height as dragged, in kept pixels; unset, as tall as its runs. */
	runs_height?: number;
	all_projects?: boolean;
	/** On a phone, what's shown in the list's place: the selected automation, or New
	    Automation's form; the list while unset. */
	page?:    'automation' | 'new';
}

export const automationsSpace = (area: AreaLeaf) =>
	space<AutomationSpace>(area, 'automations', () => ({ query: '', filter: 'all', selected: null, sidebar: true }));

/** On a phone, open a page over the list, with Back to it. Each opens from the list, so Back
    always leads there; one opened from another (the form, once it's made one) takes its place.
    Called on a phone only. */
export function openPage(area: AreaLeaf, page: NonNullable<AutomationSpace['page']>, selected?: string): void {
	const sp = automationsSpace(area);
	if (!sp.page) pushBack(area, t('Automations'));
	if (selected !== undefined) sp.selected = selected;
	sp.page = page;
	// Shown with its settings closed: they slide in from the page.
	sp.sidebar = false;
}
