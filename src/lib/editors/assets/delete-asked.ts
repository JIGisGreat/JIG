/* What the Resource Manager's dialog asks before deleting one resource (docs/editors/resource-manager.md#deleting):
   its title and what it says goes with it, for each kind, so a kind without words of its own never
   borrows another's. Home's dashboard asks its own question (`dashboard-home.svelte.ts`). */

import { appearance } from '#lib/app/appearance.svelte.ts';
import { listOf } from '#lib/utils/list.ts';
import { themes } from '#lib/editors/theme/themes.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { imageDeleteSays } from './several.ts';
import type { Resource, ResourceKind } from './resources.svelte.ts';

/** The themes whose font families name the font `family`. */
export function themesUsingFont(family: string): string[] {
	const named = (v: unknown) => (Array.isArray(v) ? v : typeof v === 'string' ? v.split(',') : []).some((n) => typeof n === 'string' && n.trim() === family);
	return themes.list.filter((x) => Object.entries(x.tokens).some(([k, v]) => k.startsWith('font-family-') && named(v))).map((x) => x.name);
}

const UNDO = () => tip('Undo brings it back.');

const SAYS: Record<ResourceKind, (r: Resource) => [string, string]> = {
	workflow: (r) => [t('Delete the workflow “{name}”?', { name: r.name }), UNDO()],
	behaviour: (r) => [t('Delete the behaviour “{name}”?', { name: r.name }), UNDO()],
	agent: (r) => [t('Delete the agent “{name}”?', { name: r.name }), tip('Its chats stay, and ask for another agent. Undo brings it back.')],
	dashboard: (r) => [t('Delete the dashboard “{name}”?', { name: r.name }), tip('Areas showing it show nothing. Undo brings it back.')],
	layout: (r) => [t('Delete the widget “{name}”?', { name: r.name }), tip('Dashboards placing it say it’s missing. Undo brings it back.')],
	workspace: (r) => [t('Delete the saved workspace “{name}”?', { name: r.name }), tip('Tabs added from it stay as they are. Undo brings it back.')],
	prompt: (r) => [t('Delete the prompt “{name}”?', { name: r.name }), tip('Its file goes. Workflows that use it keep its sockets until it’s back or made local. This can’t be undone.')],
	image: (r) => [t('Delete the image “{name}”?', { name: r.name }), imageDeleteSays(r)],
	skill: (r) => [t('Delete the skill “{name}”?', { name: r.name }), tip('Its folder and SKILL.md go with it. This can’t be undone.')],
	theme: (r) => [
		t('Delete the theme “{name}”?', { name: r.name }),
		r.theme && appearance.theme_id === r.theme.id ? tip('The window is drawn in it, and goes back to JIG Default. Undo brings it back.') : UNDO()
	],
	font: (r) => {
		const using = themesUsingFont(r.name);
		return [
			t('Delete the font “{name}”?', { name: r.name }),
			using.length
				? tip(['Its files go with it. The theme {themes} names it, and falls back to its next font. Undo brings it back.', 'Its files go with it. The themes {themes} name it, and fall back to their next fonts. Undo brings it back.'], { n: using.length, themes: listOf(using.map((n) => `“${n}”`)) })
				: tip('Its files go with it. Undo brings it back.')
		];
	}
};

/** The dialog's title and description for deleting `r`. */
export function deleteAsked(r: Resource): { title: string; description: string } {
	const [title, description] = SAYS[r.kind](r);
	return { title, description };
}
