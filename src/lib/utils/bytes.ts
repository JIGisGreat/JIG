/* A size in bytes as people read it, "4.3 GB", its units the locale's
 * (docs/architecture/i18n/language.md#dates-and-numbers). */

import { locale } from '#lib/i18n/i18n.svelte.ts';

const UNITS = ['byte', 'kilobyte', 'megabyte', 'gigabyte', 'terabyte'];

/** Bytes in words: "4.3 GB", "512 B"; "—" for none. */
export function bytes(n: number | null | undefined): string {
	if (n == null) return '—';
	let i = 0;
	let v = n;
	while (v >= 1024 && i < UNITS.length - 1) {
		v /= 1024;
		i++;
	}
	const digits = v >= 100 || i === 0 ? 0 : 1;
	return new Intl.NumberFormat(locale(), { style: 'unit', unit: UNITS[i], unitDisplay: 'short', minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v);
}
