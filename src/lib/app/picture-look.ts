/* How a picture is shown over what's behind it (docs/editors/window/backgrounds.md): its Dim and
   Blur, the same for a background (an area's, a dashboard's, a chat's: `Backdrop.svelte`; a
   page's or a component's, `layout-style.ts`) and a widget's Image, which has an Opacity in place
   of the Dim (docs/editors/layout-editor/components/pictures.md#pictures).
   No runes, so the publish page's CSS and the window's both take it. */

/** Dim's and Opacity's range, in percent, and Blur's, in pixels. */
export const MAX_DIM = 100;
export const MAX_BLUR = 40;

/** A number kept in 0 to `max`, rounded; nothing for what isn't one. */
export const within = (v: unknown, max: number): number | undefined =>
	typeof v === 'number' && Number.isFinite(v) ? Math.round(Math.min(max, Math.max(0, v))) : undefined;

/** Blur as a CSS filter. */
export const blurFilter = (blur: number): string => {
	const px = within(blur, MAX_BLUR) ?? 0;
	return px ? `blur(${px}px)` : 'none';
};

/** How far a blurred picture reaches past its edges, in pixels, so the blur doesn't soften
    them: a background drawn that much larger than its box. */
export const blurReach = (blur: number): number => (within(blur, MAX_BLUR) ?? 0) * 2;

/** An Image's look as CSS: its Opacity, in percent (100 for all of it), and its Blur kept inside
    its box (`clip-path`), so it doesn't spread over what's beside it. */
export function pictureLook(opacity: number, blur: number): string {
	const css: string[] = [];
	const shown = within(opacity, MAX_DIM) ?? MAX_DIM;
	if (shown < MAX_DIM) css.push(`opacity: ${shown / 100}`);
	const filter = blurFilter(blur);
	if (filter !== 'none') css.push(`filter: ${filter}`, 'clip-path: inset(0 round var(--radius-sm))');
	return css.join('; ');
}

/** A background picture's Dim as a layer over it, fading it into the page's own colour as an
    editor's background fades into the editor's (docs/editors/layout-editor/components/pictures.md#pictures);
    '' for none. A CSS background's layer, so a published page needs nothing else. */
export function dimLayer(dim: number): string {
	const d = within(dim, MAX_DIM) ?? 0;
	if (!d) return '';
	const c = `color-mix(in srgb, var(--colour-bg-base) ${d}%, transparent)`;
	return `linear-gradient(${c}, ${c})`;
}

/** A background picture's Blur, on what it's the background of: the custom property
    `styles/utilities/background.css` blurs it by, under what's inside; '' for none. */
export function blurVar(blur: number): string {
	const px = within(blur, MAX_BLUR) ?? 0;
	return px ? `${PICTURE_BLUR}: ${px}px` : '';
}

export const PICTURE_BLUR = '--picture-blur';
