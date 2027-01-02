/* What a published page can't use (docs/library/sites/forms.md#what-a-visitor-can-use): a page runs
   no workflow, so a control does nothing there but a Search and those a Form sends, and a data
   source runs only as it's published, never when a control or Refresh would run it. The publish
   page names them in Still, and the Layout Editor marks them in a Page or a Web Template and the
   widgets it offers one. Without the page, so `npm run test:editor` runs it (./page-still.test.ts). */

import type { DataSource, LayoutComponent, LayoutInfo } from './layout-types.ts';
import { fieldKind, pageForm } from './page-forms.ts';
import { everyComponent } from './tree.ts';

/** The controls a published page makes work: a Search and a Theme Switch with a script of the
    site's (docs/library/sites/publishing-basics.md#light-and-dark), and a Language Switcher, links
    (docs/library/sites/languages.md#the-language-switcher). */
const WORKS = new Set(['search', 'themeswitch', 'languageswitch']);
/** Those a published page makes a link of, when they have a Link
 * (docs/library/sites/publishing.md#links-to-the-sites-pages). */
const LINKED = new Set(['button', 'iconbutton']);

/** The controls a published page lets show and hide what's bound to them, by the site's script
    (docs/editors/layout-editor/layout.md#visible): their inputs are the browser's own. */
export const SHOWS = new Set(['switch', 'choice']);

/** The controls among `components` that a component's Visible is bound to, by id. */
export function showing(components: LayoutComponent[]): Set<string> {
	const out = new Set<string>();
	for (const c of components) {
		const b = c.props.visible as { kind?: string; component?: string } | undefined;
		if (b?.kind === 'control' && b.component) out.add(b.component);
	}
	return out;
}

/** The layout types drawn as a site's pages. */
export const PAGE_TYPES = new Set(['page', 'web_template']);

/** A component's property's value, as an instance gives it or as it's typed. */
export type Prop = (c: LayoutComponent, id: string) => unknown;

/** A property as it's typed: a binding to anything else has no value until it's drawn. */
export const typed: Prop = (c, id) => {
	const b = c.props[id] as { kind?: string; value?: unknown } | undefined;
	return b?.kind === 'static' ? b.value : undefined;
};

/** The controls among `components` that a published page draws as they start: all but a Search,
    those a Form sends, a Button with a Link (or one bound to a Repeat's item), and a Switch or a Choice that shows or hides
    something. `isControl` says which types are controls (the descriptors' group). */
export function stillControls(components: LayoutComponent[], isControl: (type: string) => boolean, prop: Prop = typed): LayoutComponent[] {
	const sent = new Set(components.filter((c) => c.type === 'form').flatMap((f) => Object.keys(pageForm(components, f, prop).names)));
	const shows = showing(components);
	// A Link bound to a Repeat's item is each item's own, known only as the items are drawn.
	const itemLink = (c: LayoutComponent) => (c.props.link as { kind?: string } | undefined)?.kind === 'item';
	const linked = (c: LayoutComponent) => LINKED.has(c.type) && (itemLink(c) || !!String(prop(c, 'link') ?? '').trim());
	const works = (c: LayoutComponent) =>
		WORKS.has(c.type) || linked(c) || (SHOWS.has(c.type) && shows.has(c.id)) || (sent.has(c.id) && !!fieldKind(c.type, (id) => prop(c, id)));
	return components.filter((c) => isControl(c.type) && !works(c));
}

/** How a data source fares on a published page: run as it's published (`shown`), run then and
    never again, where a timer would run it again (`once`), or never, as only a control or
    Refresh runs it (`never`). */
export function sourceOnPage(s: Pick<DataSource, 'update'>): 'shown' | 'once' | 'never' {
	return s.update === 'manual' ? 'never' : s.update === 'timer' ? 'once' : 'shown';
}

/** What a page can't use in a layout it shows, or in one of the widgets that one shows. */
export interface Unused {
	/** The widget it's in, by key; the layout's own for what's its. */
	widget: LayoutInfo;
	component?: LayoutComponent;
	source?: DataSource;
}

/** What a page can't use in `top` and the widgets its Widget and Repeat components show, however
    deep, walked with a stack (each widget once): its controls drawn as they start and its data
    sources that never run. `prop` reads `top`'s own properties; the widgets inside, as typed. */
export function unusedOnPage(top: LayoutInfo, find: (key: string) => LayoutInfo | undefined, isControl: (type: string) => boolean, prop: Prop = typed): Unused[] {
	const out: Unused[] = [];
	const seen = new Set<string>();
	const stack: LayoutInfo[] = [top];
	while (stack.length) {
		const w = stack.pop()!;
		if (seen.has(w.key)) continue;
		seen.add(w.key);
		const all = everyComponent(w);
		for (const c of stillControls(all, isControl, w === top ? prop : typed)) out.push({ widget: w, component: c });
		for (const s of w.sources) if (sourceOnPage(s) === 'never') out.push({ widget: w, source: s });
		for (const c of all) {
			const inner = c.widget ? find(c.widget) : undefined;
			if (inner && (c.type === 'widget' || c.type === 'repeat')) stack.push(inner);
		}
	}
	return out;
}
