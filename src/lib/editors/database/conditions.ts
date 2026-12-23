/* The Database editor's Records view's conditions (docs/editors/database.md): one field compared
   with a value, and the comparisons offered. Re-exported by ./database.svelte.ts. */

import { t } from '#lib/i18n/i18n.svelte.ts';

export interface Condition {
	field: string;
	op: string;
	value: string;
}

export const COMPARISONS: { value: string; label: string }[] = [
	{ value: '=', get label() { return t('is'); } },
	{ value: '!=', get label() { return t('is not'); } },
	{ value: '<', get label() { return t('less than'); } },
	{ value: '<=', get label() { return t('at most'); } },
	{ value: '>', get label() { return t('more than'); } },
	{ value: '>=', get label() { return t('at least'); } },
	{ value: 'contains', get label() { return t('contains'); } },
	{ value: 'not contains', get label() { return t("doesn't contain"); } },
	{ value: 'exists', get label() { return t('exists'); } },
	{ value: 'missing', get label() { return t('is missing'); } }
];
