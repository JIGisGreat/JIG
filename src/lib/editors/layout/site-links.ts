/* A widget's links (docs/library/sites/publishing.md#links-to-the-sites-pages): an http(s) or
   mailto address, opened in a new tab, anywhere; and on a published page, the site's own pages too,
   opened in the same tab. A page of the site is kept by what it is, a **target** (`page:<layout
   key>`, a post's `post:<record id>`, a tag page's `tag:<tag>`), never its address, so a page that
   moves is followed: the engine gives the publish page where it's published (`at`) and where each
   of the site's pages is (`links`), and a target is made relative to the page it's on, so the site
   works under any path. `/about/` is the site's own address, made relative the same way, and a
   relative one (`../about/`, `about/`, `#top`) is kept as it is. In the app, a target links
   nowhere: it's a page of a site, not of the app.
   Kept without runes or the page, so it's tested beside it (site-links.test.ts). */

/** Where a published page is, and the site's pages it can link to, each at its address; what it
    used is noted in `used`, for the engine to draw it again once one moves. */
export interface SitePlace {
	at: string;
	links: Record<string, string>;
	used: Set<string>;
	/** Its language's home (`/`, `/fr/`), where its Search reads its language's index, and its
	    versions in the site's languages, each tag's address, its own among them, for a Language
	    Switcher (docs/library/sites/languages.md#published-in-each-language). */
	home?: string;
	versions?: Record<string, string>;
}

/** What a page that draws a Language Switcher tells the engine it used, so it's drawn again once
    one of its versions is published, moved or unpublished. */
export const VERSIONS = 'versions';

/** A published page's versions as a Language Switcher links them, each language's tag and the way
    to it from the page, its own marked; none in the app. */
export function versionLinks(place: SitePlace | null): { tag: string; href: string; current: boolean }[] {
	if (!place) return [];
	place.used.add(VERSIONS);
	return Object.entries(place.versions ?? {}).map(([tag, to]) => ({ tag, href: relative(place.at, to), current: to === place.at }));
}

/** "Languages", what a Language Switcher with no Label is read out as, in the page's language:
    its words by primary subtag. A published page is read in its own language, whatever JIG's, so
    this isn't the window's catalogue; '' for one not here, and the switcher is then named by its
    languages' own names. */
const LANGUAGES_WORD: Record<string, string> = {
	ar: 'اللغات', bg: 'Езици', ca: 'Idiomes', cs: 'Jazyky', da: 'Sprog', de: 'Sprachen', el: 'Γλώσσες', en: 'Languages',
	es: 'Idiomas', et: 'Keeled', fa: 'زبان‌ها', fi: 'Kielet', fr: 'Langues', he: 'שפות', hi: 'भाषाएँ', hr: 'Jezici',
	hu: 'Nyelvek', id: 'Bahasa', it: 'Lingue', ja: '言語', ko: '언어', lt: 'Kalbos', lv: 'Valodas', nb: 'Språk',
	nl: 'Talen', no: 'Språk', pl: 'Języki', pt: 'Idiomas', ro: 'Limbi', ru: 'Языки', sk: 'Jazyky', sl: 'Jeziki',
	sr: 'Језици', sv: 'Språk', th: 'ภาษา', tr: 'Diller', uk: 'Мови', vi: 'Ngôn ngữ', zh: '语言'
};
export function languagesWord(tag: string): string {
	const [first, ...rest] = tag.toLowerCase().split('-');
	if (first === 'zh' && (rest.includes('hant') || rest.includes('tw') || rest.includes('hk'))) return '語言';
	return LANGUAGES_WORD[first] ?? '';
}

export interface Linked {
	/** Where it goes, or '' for nowhere: drawn, not linked. */
	href: string;
	/** It leaves the site, in a new tab. */
	external: boolean;
}

const WEB = /^(https?:\/\/|mailto:)/i;
const TARGET = /^(page|post|tag|index):\S/;
const SCHEME = /^[a-z][a-z0-9+.-]*:/i;
const NOWHERE: Linked = { href: '', external: false };

/** Whether a link value is a page of a site, kept by target. */
export const isTarget = (value: string): boolean => TARGET.test(value.trim());

/** The way from the page at `at` to the site's top: `../` for each of its parts, `./` at the top. */
export function up(at: string): string {
	const parts = at.split('/').filter(Boolean).length;
	return parts ? '../'.repeat(parts) : './';
}

/** The site's address `to` (`/about/`) as a link from the page at `at` (`../about/`). */
export const relative = (at: string, to: string): string => up(at) + to.replace(/^\/+/, '');

/** A link value as it's drawn on a page: `place` a published page's, or null in the app, where
    only the web's and email's are links. Anything else, a script's included, links nowhere. */
export function siteLink(raw: unknown, place: SitePlace | null): Linked {
	const s = String(raw ?? '').trim();
	if (!s || /[\s\\<>"]/.test(s)) return NOWHERE;
	if (WEB.test(s)) return { href: s, external: true };
	if (!place) return NOWHERE;
	if (TARGET.test(s)) {
		place.used.add(s);
		const to = place.links[s];
		return to ? { href: relative(place.at, to), external: false } : NOWHERE;
	}
	if (s.startsWith('//') || SCHEME.test(s)) return NOWHERE;
	if (s.startsWith('/')) return { href: relative(place.at, s), external: false };
	return { href: s, external: false };
}

/** Where a Form sends a visitor once it's sent, its Then Go To (docs/library/sites/forms.md#forms):
    a page of the site by target, as its address in the site (`/about/`), which the public server
    sends them on to under the site's own path, so it's followed as a link is; one not published, or
    in the app, goes nowhere (''), the Form's Thank You shown instead. Anything else is kept as it's
    typed, a site's address or the web's, for the engine to check. */
export function goesTo(raw: unknown, place: SitePlace | null): string {
	const s = String(raw ?? '').trim();
	if (!TARGET.test(s)) return s;
	place?.used.add(s);
	return place?.links[s] ?? '';
}

/** How a Markdown text's link is made on a published page: its own address, or null for none,
    the design system's Markdown then making only the web's and email's. */
export const markdownLink = (place: SitePlace | null) =>
	place ? (href: string): string | null => {
		const got = siteLink(href, place);
		return got.href && !got.external ? got.href : null;
	} : undefined;

/** The published page being drawn, set by the publish page before it draws (src/routes/publish/),
    and whether it's drawn on both sides of its theme, which a Theme Switch needs to be there
    (docs/library/sites/publishing-basics.md#light-and-dark). */
export const publishing: { place: SitePlace | null; both?: boolean } = { place: null };

/** Where an instance's links go: the published page's, for one drawn there, or null in the app. */
export const placeOf = (scope: string): SitePlace | null => (scope.startsWith('publish') ? publishing.place : null);
