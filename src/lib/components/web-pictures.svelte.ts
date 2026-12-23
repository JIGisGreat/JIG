/* Pictures from the web (docs/editors/preferences/interface.md): whether one in Markdown or a
   widget's Image shows at once or waits for a click on its *Show picture from …*. Text a model
   wrote could put what it read in a picture's address, which fetching it would send to that
   server, so by default each one asks. The app sets these from Preferences › Interface and saves
   them with the layout (`interface.svelte.ts`). */

/** Always Ask: each picture waits for a click. Ask Once per Site: a click shows that site's
    pictures from then on, the site kept in `sites`. Never Ask: every picture shows at once. */
export type WebPicturesAsk = 'ask' | 'site' | 'never';

export interface WebPictures {
	ask: WebPicturesAsk;
	/** The sites allowed, by host (`pictures.example`, with a port if it has one). */
	sites: string[];
}

export const WEB_PICTURES_ASK: readonly WebPicturesAsk[] = ['ask', 'site', 'never'];

export const webPictures = $state<WebPictures>({ ask: 'ask', sites: [] });

/** A picture's site, as it's named and kept; the address itself when it isn't one. */
export const pictureHost = (href: string): string => {
	try {
		return new URL(href.trim()).host.toLowerCase();
	} catch {
		return href;
	}
};

/** Drawing for Render Layout (the print page,
    docs/editors/layout-editor/running-and-rendering.md#rendering): nothing from the web is fetched
    or asked for, but drawn as an empty frame, and its address kept in `skipped` for Render
    Layout's answer. Not reactive: set once, as the page starts. */
export const printing = { on: false, skipped: new Set<string>() };

/** A skipped one's frame: the size of the box it's placed in, as what it shows would be. */
export const PRINTED = 'width: 100%; height: 100%;';

/** A skipped picture drawn as an empty frame where only a picture's address fits (an avatar's):
    a faint square with a dashed edge, drawn from the page itself. */
export const PRINTED_PICTURE =
	"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 40'%3E%3Crect x='0.5' y='0.5' width='39' height='39' fill='%23808080' fill-opacity='0.08' stroke='%23808080' stroke-dasharray='3 2'/%3E%3C/svg%3E";

/** Whether a picture from the web shows without asking. Read while rendering. While printing,
    never: it's noted as skipped. */
export function pictureAllowed(href: string): boolean {
	if (printing.on) {
		printing.skipped.add(href.trim());
		return false;
	}
	if (webPictures.ask === 'never') return true;
	return webPictures.ask === 'site' && webPictures.sites.includes(pictureHost(href));
}

/** A picture's Show was clicked: with Ask Once per Site, its site is allowed from now on. */
export function pictureShown(href: string): void {
	const host = pictureHost(href);
	if (webPictures.ask === 'site' && host && !webPictures.sites.includes(host)) webPictures.sites = [...webPictures.sites, host];
}

/** Take saved settings, keeping the defaults for what's missing or unknown. */
export function setWebPictures(saved: { web_pictures?: unknown; picture_sites?: unknown } | null | undefined): void {
	const ask = saved?.web_pictures;
	webPictures.ask = WEB_PICTURES_ASK.includes(ask as WebPicturesAsk) ? (ask as WebPicturesAsk) : 'ask';
	const sites = Array.isArray(saved?.picture_sites) ? saved.picture_sites : [];
	webPictures.sites = [...new Set(sites.filter((s): s is string => typeof s === 'string' && !!s.trim()).map((s) => s.trim().toLowerCase()))];
}
