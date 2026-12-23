/* Items in a sentence, “a, b and c”, joined as the language joins them (`Intl.ListFormat`), since
   a list joined by hand is a sentence made of pieces (docs/architecture/i18n/keys.md#keys). */

import { locale } from '#lib/i18n/i18n.svelte.ts';

/** “a, b and c”; `or` for “a, b or c”. */
export function listOf(items: readonly string[], or = false): string {
	return new Intl.ListFormat(locale(), { type: or ? 'disjunction' : 'conjunction' }).format(items);
}

/** Amounts in a line, “3 points, 2 faces”, as the language lists measures (`unit`). */
export function amountsOf(items: readonly string[]): string {
	return new Intl.ListFormat(locale(), { type: 'unit' }).format(items);
}
