/* Translation (docs/architecture/i18n/README.md): the language and what it affects, the catalogue
   loaded for it, the four calls that wrap text, and the one locale dates and numbers are formatted
   in. Preferences › Interface › Translation sets it; the layout saves it, and this browser keeps a
   copy for setup and sign-in, drawn before the layout loads. */

import { ALL, AUTOMATIC, ENGLISH, Loader, PSEUDO, PSEUDO_RTL, automatic, directionOf, isPseudo, savedTranslation, type Affect, type Direction, type TranslationPrefs } from './language.ts';
import { fill, lookUp, pseudo, split, unwrapped, type Catalogue, type Key, type Part, type Values } from './translate.ts';

export { AUTOMATIC, ENGLISH, PSEUDO, PSEUDO_RTL, type Affect, type Direction, type TranslationPrefs } from './language.ts';
const PSEUDO_OFFERED = import.meta.env.DEV;

export const translation = $state<TranslationPrefs>({ language: AUTOMATIC, translate: { ...ALL } });

const files = import.meta.glob<Catalogue>('./catalogues/*.json', { import: 'default' });
const fileOf = new Map(Object.keys(files).map((path) => [path.slice(path.lastIndexOf('/') + 1, -'.json'.length), path]));

/** The languages there are catalogues for, by their BCP 47 tags. */
export const CATALOGUES: readonly string[] = [...fileOf.keys()].sort();

/** The languages the Language menu offers besides Automatic: English (Canada), each catalogue,
    and while developing the pseudo-languages. */
export const LANGUAGES: readonly string[] = [ENGLISH, ...CATALOGUES, ...(PSEUDO_OFFERED ? [PSEUDO, PSEUDO_RTL] : [])];

/** Each tag's name in itself, made once: `Intl.DisplayNames` costs too much to make per row. */
const native_names = new Map<string, string>();

/** A language's name in itself, as Blender's menu gives them: "Français (Canada)". */
export function nativeName(tag: string): string {
	if (tag === ENGLISH) return 'English (Canada)';
	if (tag === PSEUDO) return 'Pseudo-language';
	if (tag === PSEUDO_RTL) return 'Pseudo-language (right to left)';
	const known = native_names.get(tag);
	if (known !== undefined) return known;
	let name = tag;
	try {
		name = new Intl.DisplayNames([tag], { type: 'language' }).of(tag) ?? tag;
	} catch {
		/* not a tag the browser knows */
	}
	const said = name.charAt(0).toLocaleUpperCase(tag) + name.slice(1);
	native_names.set(tag, said);
	return said;
}

/** The browser's languages, most wanted first. */
const browserLanguages = (): readonly string[] =>
	typeof navigator === 'undefined' ? [] : navigator.languages?.length ? navigator.languages : [navigator.language];

/** The language the text is in: the one chosen, or Automatic's match; English (Canada) when
    there's no catalogue for it. */
export function textLanguage(language: string = translation.language): string {
	if (language === AUTOMATIC) return automatic(browserLanguages(), [ENGLISH, ...CATALOGUES]).text;
	return fileOf.has(language) || (PSEUDO_OFFERED && isPseudo(language)) ? language : ENGLISH;
}

/** The locale dates, times and numbers are formatted in
    (docs/architecture/i18n/language.md#dates-and-numbers): the language's, or with Automatic the
    browser's language it matched, else its first, even where the text is English. */
export const locale = (): string => current.locale;

/** Which way the text's language is written, the page's `dir`
 * (docs/architecture/i18n/language.md#right-to-left). */
export const direction = (): Direction => current.direction;

function localeOf(language: string): string {
	if (language === AUTOMATIC) return automatic(browserLanguages(), [ENGLISH, ...CATALOGUES]).locale;
	return isPseudo(textLanguage(language)) ? ENGLISH : textLanguage(language);
}

/** The catalogue in use and its language, null while it's English or loading. */
let active = $state.raw<{ language: string; catalogue: Catalogue | null }>({ language: ENGLISH, catalogue: null });
const loader = new Loader<Catalogue>(
	ENGLISH,
	(language) => {
		const path = fileOf.get(language); // none for English, or the pseudo-language
		return path ? files[path]() : undefined;
	},
	(language, catalogue) => (active = { language, catalogue })
);

/** What each kind of text is translated with, and the locale: worked out once as the choice or
    the catalogue changes, so each call reads one value rather than the preferences' several. A
    node makes dozens of calls, and each value read is a dependency to track (B52). */
const current = $derived.by(() => {
	const use = (affect: keyof Affect) => (translation.translate[affect] ? active : null);
	return {
		interface: use('interface'),
		tooltips: use('tooltips'),
		messages: use('messages'),
		new_data: use('new_data'),
		locale: localeOf(translation.language),
		direction: directionOf(textLanguage())
	};
});

/** Load the language's catalogue, which redraws whatever is translated, and keep the choice in
    this browser. Call from an effect. */
export function applyLanguage(): void {
	const language = textLanguage();
	if (typeof document !== 'undefined') {
		document.documentElement.lang = language;
		document.documentElement.dir = directionOf(language);
	}
	try {
		localStorage.setItem(STORAGE, JSON.stringify($state.snapshot(translation)));
	} catch {
		/* storage is off: the layout still keeps it */
	}
	loader.want(language);
}

/** Resolves once the catalogue of the language shown is in use, for text made once that must be
    in it: a new install's workspace names (docs/editors/window/workspaces.md#workspaces). */
export async function catalogueReady(): Promise<void> {
	const language = textLanguage();
	const path = fileOf.get(language);
	if (!path || active.language === language) return;
	try {
		const catalogue = await files[path]();
		if (active.language !== language && textLanguage() === language) active = { language, catalogue };
	} catch {
		/* it couldn't be loaded: English it is */
	}
}

/** A key's text in the language `affect` is translated into, its values not filled in yet. */
function text(affect: keyof Affect, key: Key, values: Values, context?: string): string {
	const use = current[affect];
	if (use && isPseudo(use.language)) return pseudo(lookUp(null, ENGLISH, key, values));
	return lookUp(use?.catalogue ?? null, use?.language ?? ENGLISH, key, values, context);
}

function caller(affect: keyof Affect) {
	return (key: Key, values?: Values, context?: string): string => filled(text(affect, key, values, context), values);
}

/** A text with its values filled in, the locale asked for only when there's a value to fill. */
const filled = (shown: string, values: Values | undefined): string => (values && shown.includes('{') ? fill(shown, values, locale()) : fill(shown, values, ENGLISH));

/** The contexts of the engine's text and its messages, as its part of the template has them
    (`engine/jig/i18n.py`). */
const NODE = 'node';
const ENGINE = 'engine';

/** The engine's text as it's drawn (docs/architecture/i18n/keys.md#keys): its English is the key,
    with the context `node` (or `engine` for its messages), or `node-<own>` for a node's text the
    engine gave a context of its own (a descriptor's `context` or `label_context`). A message's
    key may be a plural pair. Nothing, or text the engine didn't send, is shown as it is. Its
    braces are its own: `{{` stays `{{`, and only a value given is filled in. */
function engineCaller(affect: keyof Affect, context = NODE, shape: (text: string) => string = (text) => text) {
	function node(english: Key, values?: Values, own?: string | null): string;
	function node(english: Key | null | undefined, values?: Values, own?: string | null): string | undefined;
	function node(english: Key | null | undefined, values?: Values, own?: string | null): string | undefined {
		if (!english) return english ?? undefined;
		const shown = shape(text(affect, english, values, own ? `${context}-${own}` : context));
		return values ? fill(shown, values, locale(), false) : shown;
	}
	return node;
}

/** The interface's text (Blender's `IFACE_`): `t('Send')`, `t('Deleted {name}', { name })`,
    `t(['{n} tool', '{n} tools'], { n })`, `t('Open', null, 'state')`. */
export const t = Object.assign(caller('interface'), {
	/** The translation split at its values, for markup that puts an element where one goes. */
	parts: (key: Key, values?: Values, context?: string): Part[] => split(text('interface', key, values, context), values),
	/** A name the engine sent: a node's, a socket's, an option's, the Add menu's. */
	node: engineCaller('interface'),
	/** What else the engine says of itself, as the interface shows it: a setting's label, a
	    trigger in words (docs/architecture/i18n/engine.md#the-engines-messages). */
	engine: engineCaller('interface', ENGINE)
});

/** A tooltip or a description (Blender's `TIP_`). */
export const tip = Object.assign(caller('tooltips'), {
	/** A description the engine sent, a node's or a socket's, its docstring's lines joined. */
	node: engineCaller('tooltips', NODE, unwrapped),
	/** A description the engine says of itself: a model setting's, an account kind's. */
	engine: engineCaller('tooltips', ENGINE)
});

/** A message the editor shows: a toast, the status bar's (Blender's `RPT_`). */
export const rpt = Object.assign(caller('messages'), {
	/** A message the engine sent, by its id with its values
	 * (docs/architecture/i18n/engine.md#the-engines-messages). */
	engine: engineCaller('messages', ENGINE)
});

/** The name given to something as it's made (Blender's `DATA_`); once given it's the user's. */
export const newName = caller('new_data');

/** Take saved settings, keeping what's there for what's missing. */
export function setTranslation(saved: Partial<TranslationPrefs> | null | undefined): void {
	const taken = savedTranslation(saved, translation, (language) => textLanguage(language) === language);
	translation.language = taken.language;
	for (const k of Object.keys(ALL) as (keyof Affect)[]) translation.translate[k] = taken.translate[k];
}

const STORAGE = 'jig-translation';

// Before the layout loads: this browser's copy, so setup and sign-in are in the right language.
if (typeof localStorage !== 'undefined') {
	try {
		setTranslation(JSON.parse(localStorage.getItem(STORAGE) ?? 'null'));
	} catch {
		/* ignore */
	}
}
