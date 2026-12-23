/* The language chosen and the catalogue shown for it
   (docs/architecture/i18n/language.md#the-language), without state, so `i18n.svelte.ts` and the
   tests share it: Automatic's match, the saved settings taken, and the catalogues loaded a language
   at a time. */

import { matchLanguage } from './translate.ts';

/** The language JIG is written in, which needs no catalogue. */
export const ENGLISH = 'en-CA';
/** The browser's language when there's a catalogue for it, else English (Canada). */
export const AUTOMATIC = 'auto';
/** The pseudo-language, for testing (docs/architecture/i18n/language.md#the-pseudo-language): made
    from the English as it's looked up, and offered only while developing and in the browser suite.
    */
export const PSEUDO = 'qps-ploc';
/** The pseudo-language written right to left, Windows' `qps-plocm`, for testing the mirrored
    layout (docs/architecture/i18n/language.md#right-to-left). */
export const PSEUDO_RTL = 'qps-plocm';
/** Either pseudo-language: its text is made from the English. */
export const isPseudo = (language: string): boolean => language === PSEUDO || language === PSEUDO_RTL;

export type Direction = 'ltr' | 'rtl';

/** The scripts written right to left, by their ISO 15924 codes. */
const RTL_SCRIPTS = new Set(['Adlm', 'Arab', 'Hebr', 'Mand', 'Nkoo', 'Rohg', 'Samr', 'Syrc', 'Thaa']);
/** Languages written right to left, for a browser that can't tell a tag's likely script. */
const RTL_LANGUAGES = new Set(['ar', 'arc', 'ckb', 'dv', 'fa', 'he', 'iw', 'ks', 'ps', 'sd', 'ug', 'ur', 'yi']);

/** Which way a language is written (docs/architecture/i18n/language.md#right-to-left): by its
    script, or its likely one (`ar` is Arabic's, `az-Arab` too), and left to right for a tag that
    isn't one. */
export function directionOf(tag: string): Direction {
	if (tag === PSEUDO_RTL) return 'rtl';
	try {
		const script = new Intl.Locale(tag).maximize().script;
		if (script) return RTL_SCRIPTS.has(script) ? 'rtl' : 'ltr';
	} catch {
		return 'ltr';
	}
	return RTL_LANGUAGES.has(tag.split('-')[0].toLowerCase()) ? 'rtl' : 'ltr';
}

/** What's translated, Blender's Affect: tooltips (`tip()`), the interface (`t()`), the editor's
    messages (`rpt()`, Blender's Reports) and the names of things made (`newName()`). */
export interface Affect {
	tooltips: boolean;
	interface: boolean;
	messages: boolean;
	new_data: boolean;
}

export interface TranslationPrefs {
	language: string;
	translate: Affect;
}

export const ALL: Affect = { tooltips: true, interface: true, messages: true, new_data: true };

/** Automatic's choice from the browser's languages, most wanted first, and the languages there's
    text in: the language matched and the locale dates are formatted in, the browser's language
    it was matched from, so the two agree. With no match it's English (Canada), in the locale of
    the browser's first language. */
export function automatic(browser: readonly string[], have: readonly string[]): { text: string; locale: string } {
	for (const wanted of browser) {
		const text = matchLanguage([wanted], have);
		if (text) return { text, locale: canonical(wanted) };
	}
	return { text: ENGLISH, locale: browser.length ? canonical(browser[0]) : ENGLISH };
}

/** A browser's language tag as `Intl` writes it, or English (Canada) for one it doesn't know. */
function canonical(tag: string): string {
	try {
		return Intl.getCanonicalLocales(tag)[0] ?? ENGLISH;
	} catch {
		return ENGLISH;
	}
}

/** Saved settings taken over `now`, keeping what's there for what's missing: a language there's
    no text in becomes Automatic, and each kind of text is translated unless saved as not. */
export function savedTranslation(saved: Partial<TranslationPrefs> | null | undefined, now: TranslationPrefs, known: (language: string) => boolean): TranslationPrefs {
	const language = saved?.language;
	const affect = saved?.translate;
	return {
		language: typeof language === 'string' ? (language === AUTOMATIC || known(language) ? language : AUTOMATIC) : now.language,
		translate:
			affect && typeof affect === 'object'
				? (Object.fromEntries(Object.keys(ALL).map((k) => [k, affect[k as keyof Affect] !== false])) as unknown as Affect)
				: { ...now.translate }
	};
}

/** The catalogue shown, a load at a time: a language with none is shown at once, one with a
    catalogue once it's loaded, unless another was asked for in the meantime. */
export class Loader<C> {
	private loading = '';
	private shown: string;
	/** The language's catalogue loading, or nothing when it has none. */
	private readonly load: (language: string) => Promise<C> | undefined;
	private readonly show: (language: string, catalogue: C | null) => void;

	constructor(shown: string, load: (language: string) => Promise<C> | undefined, show: (language: string, catalogue: C | null) => void) {
		this.shown = shown;
		this.load = load;
		this.show = show;
	}

	want(language: string): void {
		if (language === this.shown) {
			this.loading = ''; // back to the one shown: a catalogue still loading isn't wanted now
			return;
		}
		if (language === this.loading) return;
		const pending = this.load(language);
		if (!pending) {
			this.loading = '';
			this.set(language, null);
			return;
		}
		this.loading = language;
		pending.then(
			(catalogue) => {
				if (this.loading !== language) return;
				this.loading = '';
				this.set(language, catalogue);
			},
			() => {
				if (this.loading === language) this.loading = '';
			}
		);
	}

	private set(language: string, catalogue: C | null): void {
		this.shown = language;
		this.show(language, catalogue);
	}
}
