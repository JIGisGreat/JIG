/* The web templates a site's Settings offers for each of its templates
   (docs/editors/sites/settings.md): None, each web template, and the one it has if it isn't one: a
   Document Template from before they were told apart, still drawn in until another is chosen, or
   one deleted. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { layouts } from '../layout/layouts.svelte.ts';

export const NONE = '';

export function templateOptions(now: string | null | undefined, none: string = t('None')): { value: string; label: string }[] {
	const web = layouts.list.filter((w) => w.type === 'web_template');
	const known = !now || web.some((w) => w.key === now);
	const other = known ? undefined : layouts.list.find((w) => w.key === now);
	return [
		{ value: NONE, label: none },
		...web.map((w) => ({ value: w.key, label: w.name })),
		...(!known && now ? [{ value: now, label: other ? t('{name} (Document Template)', { name: other.name }) : t('Missing') }] : [])
	];
}
