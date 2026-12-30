/* What a layout is, as the engine gives it (docs/editors/layout-editor/layout-document.md):
   its type, interface, data sources, components and a Layout's pages. */

import type { FormTarget } from '#lib/editors/dashboard/dashboards.svelte.ts';
import type { Binding } from '#lib/graph/bindings.ts';
import type { ListItemField } from '#lib/graph/list-items.ts';

/** What a layout is for: a Widget; a Layout, a document of pages; a Document Template, what its pages
    are based on; a Page (F34); a Web Template, what a site's pages, posts and tag pages are drawn in (b82b). */
export type LayoutType = 'widget' | 'layout' | 'page' | 'web_template' | 'page_template';

/** A fixed-size page's size, or a component's place on one, in CSS pixels
 * (docs/editors/layout-editor/pages.md#fixed-size-pages). */
export interface PageSize {
	w: number;
	h: number;
}

export interface LayoutParameter {
	id: string;
	name: string;
	type: string;
	default: unknown;
	description: string;
	/** A List's items' fields (docs/editors/layout-editor/interface-and-bindings.md#list-parameters);
	 * none, text. */
	fields?: ListItemField[];
}

/** A value a widget gives where it's placed, bound to what gives it
 * (docs/editors/layout-editor/interface-and-bindings.md#its-interface). */
export interface LayoutOutput {
	id: string;
	name: string;
	type: string;
	description: string;
	/** Unbound, it gives nothing. */
	value: Binding | null;
}

/** That something happened in a widget: a control's event, or a data source's run finishing. All unset, it never happens. */
export interface LayoutEvent {
	id: string;
	name: string;
	description: string;
	component: string | null;
	event: string | null;
	source: string | null;
}

export type UpdateMode = 'manual' | 'load' | 'timer';

export interface DataSource {
	id: string;
	name: string;
	/** A workflow key, `lib:<workflow>:<group>`; empty when it runs a node. */
	workflow: string;
	/** A node's type id, run as a workflow of that one node
	    (docs/editors/layout-editor/layout-document.md#a-node-as-a-data-source); left out when it runs
	    a workflow. */
	node?: string;
	inputs: Record<string, Binding>;
	update: UpdateMode;
	every: number;
	/** Only from Get Widget. */
	target?: FormTarget;
}

export interface LayoutComponent {
	id: string;
	type: string;
	/** The container it's in; null is the widget's own column. */
	parent: string | null;
	props: Record<string, Binding>;
	on: Record<string, { run: string[] }>;
	/** Its place on a fixed-size page, for one on the page itself. */
	box?: PageSize & { x: number; y: number };
	/** On a Page's own: the slot of its Web Template it fills, by name; none fills Content, or
	    the first (./slots.ts). */
	slot?: string | null;
	/** A Widget component's widget, by key, and its parameters' bindings by their ids. */
	widget?: string | null;
	params?: Record<string, Binding>;
}

/** One page of a Layout (docs/editors/layout-editor/pages.md#pages): its components, its notes, and
    the Document Template it's based on, whose components are drawn under its own. */
export interface LayoutPage {
	id: string;
	components: LayoutComponent[];
	notes: string;
	/** A Document Template's key; null for none. */
	template: string | null;
}

export interface LayoutInfo {
	key: string;
	id: string;
	type: LayoutType;
	name: string;
	description: string;
	catalogue: string | null;
	icon: string | null;
	w: number;
	h: number;
	/** Its height fits its content where it's placed, rather than `h` rows. */
	fit: boolean;
	/** A fixed-size page's size; null for a layout that flows, as a widget always does. */
	page: PageSize | null;
	/** The theme it's drawn in, a key, and its side (./page-look.ts); null is JIG Default's, or a
	    Document Template's its page's, a Web Template's its site's. A widget has none: it's drawn in the window's. */
	theme: string | null;
	side: 'light' | 'dark';
	parameters: LayoutParameter[];
	outputs: LayoutOutput[];
	events: LayoutEvent[];
	sources: DataSource[];
	/** Its components; a Layout's are on its pages. */
	components: LayoutComponent[];
	/** A Layout's pages, all its page size; none for another type. */
	pages: LayoutPage[];
	/** A Page's Web Template, drawn around it, its own components in its slots; null is its
	    site's Page Template (docs/library/sites/building-a-site.md#slots). */
	template?: string | null;
	/** Its own Background and Padding (./layout.ts), bound as a component's properties are. */
	surface: Record<string, Binding>;
	asset: boolean;
	tags: string[];
	author: string;
	licence: string;
	copyright: string;
	/** Its preview picture, while it's an asset (docs/library/assets.md#previews). */
	preview?: string;
	updated: string;
	/** The saved file's revision, which a save sends back as `expect`; not listed. */
	revision?: string;
	/** The project its data sources run in, a key; null for none (docs/library/projects.md#runs-carry-their-project). */
	project: string | null;
	/** As the Layout Editor has it, from its draft: changes go there (`editedLayout`). */
	editing?: boolean;
	/** A Layout's page the Layout Editor shows, by id: `components` are that page's, and a
	    change to them is a change to it (`updateLayout`). */
	onPage?: string;
}

/** What a data source runs, as a key the engine's targets know: its workflow's, or `node:<type>`. */
export const sourceKey = (s: Pick<DataSource, 'workflow' | 'node'>): string => (s.node ? `node:${s.node}` : s.workflow);
