/* Looking a key up in a catalogue and filling in its values (docs/architecture/i18n/keys.md#keys),
   without state, so `i18n.svelte.ts` and the tests share it. */

/** A key: the Canadian English text, or for plural forms its singular and plural. */
export type Key = string | readonly [string, string];

/** A key's values, by name: `{ name }` for `{name}`. A number is formatted for the locale, `n`
    also picks a plural form. */
export type Values = Readonly<Record<string, unknown>> | null | undefined;

/** A translation: the text, or for a plural key its forms by `Intl.PluralRules`' categories. */
export type Translation = string | Partial<Record<Intl.LDMLPluralRule, string>>;

/** A language's catalogue: each key, after its context and `\u0004`, to its translation. */
export type Catalogue = Readonly<Record<string, Translation>>;

/** What's between a context and its key in a catalogue, as in gettext's files. */
export const CONTEXT_SEPARATOR = '\u0004';

/** Where a key is found in a catalogue. */
export function catalogueKey(key: Key, context?: string): string {
	const singular = typeof key === 'string' ? key : key[0];
	return context ? `${context}${CONTEXT_SEPARATOR}${singular}` : singular;
}

const plurals = new Map<string, Intl.PluralRules>();
const numbers = new Map<string, Intl.NumberFormat>();

function pluralRules(locale: string): Intl.PluralRules {
	let rules = plurals.get(locale);
	if (!rules) plurals.set(locale, (rules = new Intl.PluralRules(locale)));
	return rules;
}

function numberFormat(locale: string): Intl.NumberFormat {
	let format = numbers.get(locale);
	if (!format) numbers.set(locale, (format = new Intl.NumberFormat(locale)));
	return format;
}

/** The text a key reads as: its translation in `catalogue` when it has one, else the English,
    the plural form picked by `values.n`. `language` is the catalogue's, whose plural rules its
    forms follow; English's are used for the English. Values aren't filled in yet. */
export function lookUp(catalogue: Catalogue | null, language: string, key: Key, values: Values, context?: string): string {
	const n = Number(values?.n);
	const found = catalogue?.[catalogueKey(key, context)];
	if (typeof found === 'string') return found;
	if (found && typeof key !== 'string') {
		const form = found[pluralRules(language).select(n)] ?? found.other;
		if (form !== undefined) return form;
	}
	if (typeof key === 'string') return key;
	return pluralRules('en').select(n) === 'one' ? key[0] : key[1];
}

/** `text` with its values filled in: `{name}` by `values.name`, a number formatted for `locale`,
    a name with no value left as it is; `{{` and `}}` are braces, unless `escapes` is false, for
    the engine's text, which isn't written as a key is (docs/architecture/i18n/keys.md#keys). */
export function fill(text: string, values: Values, locale: string, escapes = true): string {
	if (!text.includes('{') && !text.includes('}')) return text;
	return text.replace(escapes ? /\{\{|\}\}|\{([^{}]*)\}/g : /\{([^{}]*)\}/g, (whole, name: string | undefined) => {
		if (name === undefined) return whole[0];
		if (!values || !(name in values)) return whole;
		return shown(values[name], locale);
	});
}

/** A value as text in `locale`. */
export function shown(value: unknown, locale: string): string {
	return typeof value === 'number' ? numberFormat(locale).format(value) : String(value ?? '');
}

/** A part of a translation `t.parts()` gives: text, or the place a value goes. */
export type Part = string | { name: string; value: unknown };

/** `text` split at its values, for markup that puts an element where one goes: text with its
    braces unescaped, and `{ name, value }` where each `{name}` was. */
export function split(text: string, values: Values): Part[] {
	const out: Part[] = [];
	let plain = '';
	const re = /\{\{|\}\}|\{([^{}]*)\}/g;
	let at = 0;
	for (let m = re.exec(text); m; m = re.exec(text)) {
		plain += text.slice(at, m.index);
		at = m.index + m[0].length;
		if (m[1] === undefined) plain += m[0][0];
		else {
			if (plain) out.push(plain);
			plain = '';
			out.push({ name: m[1], value: values?.[m[1]] });
		}
	}
	plain += text.slice(at);
	if (plain) out.push(plain);
	return out;
}

/** The language of `have` the browser's languages, most wanted first, match: for each in turn,
    one exactly, else one in the same language (fr-FR finds fr-CA). */
export function matchLanguage(wanted: readonly string[], have: readonly string[]): string | undefined {
	const lower = have.map((h) => h.toLowerCase());
	for (const w of wanted) {
		const exact = lower.indexOf(w.toLowerCase());
		if (exact >= 0) return have[exact];
		const base = w.toLowerCase().split('-')[0];
		const same = lower.findIndex((h) => h.split('-')[0] === base);
		if (same >= 0) return have[same];
	}
	return undefined;
}

const ACCENTED: Record<string, string> = Object.fromEntries(
	[...'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'].map((c, i) => [c, [...'åƀçðéƒĝĥîĵķļɱñöþǫŕšţûṽŵẋýžÅƁÇÐÉƑĜĤÎĴĶĻṀÑÖÞǪŔŠŢÛṼŴẊÝŽ'][i]])
);

/** The pseudo-language's text for the English
    (docs/architecture/i18n/language.md#the-pseudo-language): its letters accented, a third longer,
    and bracketed, its values and doubled braces kept. */
export function pseudo(text: string): string {
	let out = '';
	let at = 0;
	for (const m of text.matchAll(/\{\{|\}\}|\{[^{}]*\}/g)) {
		out += [...text.slice(at, m.index)].map((c) => ACCENTED[c] ?? c).join('') + m[0];
		at = m.index + m[0].length;
	}
	out += [...text.slice(at)].map((c) => ACCENTED[c] ?? c).join('');
	return `[${out} ${'·'.repeat(Math.max(1, Math.round(text.length / 3)))}]`;
}

/** A description the engine sent, its docstring's wrapping undone: a single line break joins
    its lines with a space, and a blank line stays, between paragraphs. */
export function unwrapped(text: string): string {
	return text.replace(/[ \t]*(?<!\n)\n(?!\n)[ \t]*/g, ' ');
}
