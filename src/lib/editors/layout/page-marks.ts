/* What the Layout Editor says a published page can't use
   (docs/editors/layout-editor/web-pages.md#on-a-published-page): in a Page or a Web Template, a
   mark on each control drawn as it starts there and each data source that never runs
   (./page-still.ts), and on each widget it shows or offers that has either. It marks and never
   refuses: the page is drawn with them, as they start. */

import { tip } from '#lib/i18n/i18n.svelte.ts';
import { describe } from './components.ts';
import { findLayout } from './layouts.svelte.ts';
import type { DataSource, LayoutComponent, LayoutInfo } from './layout-types.ts';
import { PAGE_TYPES, sourceOnPage, stillControls, unusedOnPage } from './page-still.ts';
import { everyComponent } from './tree.ts';
import { POST_LISTS } from './post-list.ts';

/** A Posts list set by hand to list more than published posts, which the engine refuses to
    publish (docs/library/sites/building-a-site.md#posts-lists). */
function unpublishedList(c: LayoutComponent): boolean {
	const set = (id: string) => (c.props[id]?.kind === 'static' ? c.props[id]?.value : undefined);
	const status = set('posts_status');
	return POST_LISTS.has(c.type) && set('source') === 'posts' && !!status && status !== 'published';
}

/** What marks something a published page can't use: a pointer crossed out, apart from the eyes
    that hide and show (docs/editors/layout-editor/web-pages.md#on-a-published-page). */
export const STILL_ICON = 'lucide:pointer-off';

/** Whether a layout is drawn as a site's page, so what it can't use there is marked. */
export const onPage = (w: LayoutInfo | undefined): boolean => !!w && PAGE_TYPES.has(w.type);

const control = (type: string) => describe(type).group === 'Controls';

/** The controls of a Page drawn as they start when it's published, by id; none for another type. */
export function stillOf(w: LayoutInfo): Set<string> {
	return new Set(onPage(w) ? stillControls(everyComponent(w), control).map((c) => c.id) : []);
}

/** Why a widget shown on a page isn't all of use there, or '': its controls drawn as they start
    and its data sources that never run, its own and those of the widgets it shows. */
export function widgetMark(key: string | null | undefined): string {
	const w = findLayout(key);
	if (!w) return '';
	const unused = unusedOnPage(w, findLayout, control);
	const controls = unused.filter((u) => u.component).length;
	const sources = unused.length - controls;
	if (controls && sources) return tip('On a published page, {controls} of its controls do nothing and {sources} of its data sources never run', { controls, sources });
	if (controls) return tip(['On a published page, a control in it does nothing: it’s drawn as it starts', 'On a published page, {n} controls in it do nothing: they’re drawn as they start'], { n: controls });
	if (sources) return tip(['On a published page, a data source of it never runs, so what it feeds is empty', 'On a published page, {n} of its data sources never run, so what they feed is empty'], { n: sources });
	return '';
}

/** Why a component of a Page isn't of use when it's published, or '': a control, drawn as it
    starts (`still`, from `stillOf`), or a Widget or Repeat component whose widget isn't all. */
export function componentMark(w: LayoutInfo, c: LayoutComponent, still: Set<string>): string {
	if (!onPage(w)) return '';
	if (unpublishedList(c)) return tip('A page with this list isn’t published: its Status lists posts that aren’t, which only JIG shows. Set it to Published.');
	if (still.has(c.id)) return tip('Does nothing on a published page: it’s drawn as it starts. Only a Search and the controls in a Form work there.');
	return c.type === 'widget' || c.type === 'repeat' ? widgetMark(c.widget) : '';
}

/** Why a data source of a Page doesn't run on a published page as it would elsewhere, or ''. */
export function sourceMark(w: LayoutInfo, s: DataSource): string {
	if (!onPage(w)) return '';
	const fares = sourceOnPage(s);
	if (fares === 'never') return tip('Never runs on a published page: only a control or Refresh runs it, and a page has neither. What it feeds is empty.');
	if (fares === 'once') return tip('Runs once, as the page is published: a published page shows what it gave then, until it’s published again.');
	return '';
}
