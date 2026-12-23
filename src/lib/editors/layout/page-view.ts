/* The Layout Editor's view of a page (docs/editors/layout-editor/web-pages.md#widths-and-zoom):
   View's zoom items and keys, a sized page's and a flowing one's, a flowing page's widths, in
   View and the header, and the side shown of a site drawn on both. View state, never an undo
   step. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { SegmentOption } from '#lib/components/SegmentedControl.svelte';
import { PREVIEW_WIDTHS, previewWidth, type PreviewWidth } from './flow-view.ts';
import type { LayoutInfo } from './layout-types.ts';
import type { LayoutSpace } from './layouts.svelte.ts';
import { drawnLook } from '../sites/page-template.ts';
import { sidePreview } from './side-preview.svelte.ts';

/** What the canvas showing a page zooms by: ./PageCanvas.svelte or ./SlottedCanvas.svelte. */
export interface Zoomable {
	zoomIn(): unknown;
	zoomOut(): unknown;
	zoomTo(next: number | null): unknown;
}

const WIDTHS: { value: PreviewWidth | null; icon: string; label: () => string }[] = [
	{ value: null, icon: 'lucide:move-horizontal', label: () => t('Area’s Width') },
	{ value: 'phone', icon: 'lucide:smartphone', label: () => t('Phone') },
	{ value: 'tablet', icon: 'lucide:tablet', label: () => t('Tablet') },
	{ value: 'desktop', icon: 'lucide:monitor', label: () => t('Desktop') }
];

const about = (v: PreviewWidth | null) => (v ? tip('{n} pixels wide', { n: PREVIEW_WIDTHS[v] }) : tip('As wide as the area, wider zoomed out'));

/** Choose a width: fitted at first, as a new width is seen whole. */
export function setWidth(space: LayoutSpace, v: string | null): void {
	space.width = previewWidth(v);
	space.flow_zoom = null;
}

/** The header's widths, icons alone, each its name and size as its tooltip. */
export const widthChoices = (): SegmentOption[] =>
	WIDTHS.map((w) => ({ value: w.value ?? 'area', icon: w.icon, label: t('{label}: {value}', { label: w.label(), value: about(w.value) }) }));

/** View's widths, for a page that flows. */
export const widthItems = (space: LayoutSpace): MenuButtonItem[] =>
	WIDTHS.map((w, i) => ({
		id: `width-${w.value ?? 'area'}`, label: w.label(), icon: w.icon, separator: i === 0, description: about(w.value),
		checked: previewWidth(space.width) === w.value, onclick: () => setWidth(space, w.value)
	}));

/** View's zoom items; `flows` for a page that flows, whose Fit fits its width. */
export const zoomItems = (canvas: Zoomable | undefined, flows: boolean): MenuButtonItem[] => [
	{ id: 'zoom-in', label: t('Zoom In'), icon: 'lucide:zoom-in', keys: t('+', null, 'key'), separator: true, onclick: () => void canvas?.zoomIn() },
	{ id: 'zoom-out', label: t('Zoom Out'), icon: 'lucide:zoom-out', keys: t('−', null, 'key'), onclick: () => void canvas?.zoomOut() },
	{ id: 'fit', label: flows ? t('Fit Width') : t('Fit Page'), icon: 'lucide:scan', keys: t('Home', null, 'key'), onclick: () => void canvas?.zoomTo(null) },
	{ id: 'actual', label: t('Actual Size'), keys: t('1', null, 'key'), onclick: () => void canvas?.zoomTo(1) }
];

/** The zoom keys, `Home`, `+`, `−` and `1`: whether `key` was one. */
export function zoomKey(key: string, canvas: Zoomable | undefined): boolean {
	if (key === 'home') void canvas?.zoomTo(null);
	else if (key === '+' || key === '=') void canvas?.zoomIn();
	else if (key === '-') void canvas?.zoomOut();
	else if (key === '1') void canvas?.zoomTo(1);
	else return false;
	return true;
}

/** View's Dark Side, for a Page or Web Template of a site drawn on both sides of its theme
    (docs/library/sites/publishing-basics.md#light-and-dark): the canvas on its dark side, as a reader whose
    system is dark sees it. */
export const sideItems = (w: LayoutInfo | undefined): MenuButtonItem[] =>
	drawnLook(w)?.side === 'both'
		? [{ id: 'dark-side', label: t('Dark Side'), icon: 'lucide:moon', separator: true, checked: sidePreview.dark, description: tip('The site is drawn on both sides of its theme: show its dark side'), onclick: () => (sidePreview.dark = !sidePreview.dark) }]
		: [];
