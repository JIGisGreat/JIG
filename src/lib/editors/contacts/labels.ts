/* A contact's labels as the sidebar shows them (docs/communication/contacts.md#contacts): those
   JIG knows, translated, and any of the user's own as written. */

import type { SelectOption } from '#lib/components/Select.svelte';
import { t } from '#lib/i18n/i18n.svelte.ts';

/** The Select's choice that lets the user type a label of their own. */
export const CUSTOM = '__custom';

const KNOWN: Record<'emails' | 'phones' | 'addresses', string[]> = {
	emails: ['home', 'work', 'other'],
	phones: ['mobile', 'home', 'work', 'fax', 'pager', 'other'],
	addresses: ['home', 'work', 'other']
};

const NAMES: Record<string, () => string> = {
	home: () => t('Home', null, 'label'),
	work: () => t('Work', null, 'label'),
	other: () => t('Other', null, 'label'),
	mobile: () => t('Mobile'),
	fax: () => t('Fax'),
	pager: () => t('Pager')
};

/** A label's name as shown: one JIG knows in the language shown, the user's own as it is. */
export const labelName = (label: string) => NAMES[label]?.() ?? label;

/** The labels to choose from for an entry labelled `current`, its own among them. */
export function labelOptions(kind: keyof typeof KNOWN, current: string): SelectOption[] {
	const known = KNOWN[kind];
	return [
		...known.map((l) => ({ value: l, label: labelName(l) })),
		...(current && !known.includes(current) ? [{ value: current, label: current }] : []),
		{ value: CUSTOM, label: t('Custom…') }
	];
}

/** An attachment: the field inside takes the focus as it's drawn. */
export function focused(el: HTMLElement): void {
	el.querySelector<HTMLElement>('input, textarea')?.focus();
}
