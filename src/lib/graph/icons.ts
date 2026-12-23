/* The icon at the left of a node's header, which says what kind of node it is
   (docs/editors/node-editor/nodes-and-links.md#nodes): a group's own icon, else the node type's
   (`icon` in its descriptor), else its category's. Categories get their header colours from
   `node-editor.css` the same way (`defaultColour`). Also the icons offered for groups. */

import { effectColour } from '#lib/app/appearance.svelte.ts';
import { cssHex } from '#lib/utils/css_colour.ts';
import { contrast } from '#lib/utils/contrast.ts';
import type { DocGroup, NodeDescriptor } from './types.ts';

/** A category's icon, by lower-case category name. */
const CATEGORY_ICONS: Record<string, string> = {
	input: 'lucide:text-cursor-input',
	math: 'lucide:calculator',
	text: 'lucide:type',
	logic: 'lucide:split',
	convert: 'lucide:arrow-right-left',
	json: 'lucide:braces',
	list: 'lucide:list',
	csv: 'lucide:table',
	chart: 'lucide:chart-column',
	date: 'lucide:calendar',
	file: 'lucide:file',
	document: 'lucide:file-text',
	web: 'lucide:globe',
	git: 'lucide:git-branch',
	media: 'lucide:clapperboard',
	shader: 'lucide:circle-dot',
	texture: 'lucide:grid-3x3',
	material: 'lucide:palette',
	ai: 'lucide:sparkles',
	utility: 'lucide:wrench',
	assets: 'lucide:library',
	workflows: 'lucide:workflow',
	sharing: 'lucide:package',
	system: 'lucide:cpu',
	database: 'lucide:database',
	agents: 'lucide:bot',
	chats: 'lucide:messages-square',
	dashboards: 'lucide:layout-dashboard',
	layout: 'lucide:layout',
	group: 'lucide:layers'
};

export const GROUP_ICON = 'lucide:layers';
const FALLBACK = 'lucide:box';

/** A node's header colour when it has none of its own (`ui.colour`), as CSS: a group instance's,
    a frame's, or its category's. */
export function defaultColour(def: NodeDescriptor | undefined): string {
	if (def?.kind === 'group') return 'var(--ne-header-instance)';
	if (def?.kind === 'frame') return 'var(--colour-text-tertiary)';
	return `var(--ne-header-${(def?.category ?? 'default').toLowerCase()}, var(--ne-header-default))`;
}

/** The header icon for a node of type `def`; `group` is a group instance's definition. */
export function nodeIcon(def: NodeDescriptor | undefined, group?: DocGroup): string {
	if (!def) return 'lucide:circle-help';
	if (def.kind === 'group') return group?.icon || def.icon || GROUP_ICON;
	return def.icon || CATEGORY_ICONS[def.category.toLowerCase()] || FALLBACK;
}

/** What the group icon picker offers (any Iconify name works; these are a start). */
export const GROUP_ICONS: string[] = [
	'lucide:layers', 'lucide:box', 'lucide:package', 'lucide:puzzle', 'lucide:workflow', 'lucide:zap',
	'lucide:sparkles', 'lucide:bot', 'lucide:brain', 'lucide:message-square', 'lucide:mail', 'lucide:file-text',
	'lucide:folder', 'lucide:database', 'lucide:table', 'lucide:list', 'lucide:filter', 'lucide:search',
	'lucide:code', 'lucide:terminal', 'lucide:braces', 'lucide:variable', 'lucide:calculator', 'lucide:type',
	'lucide:image', 'lucide:music', 'lucide:camera', 'lucide:globe', 'lucide:link', 'lucide:cloud',
	'lucide:calendar', 'lucide:clock', 'lucide:map', 'lucide:tag', 'lucide:bookmark', 'lucide:flag',
	'lucide:star', 'lucide:heart', 'lucide:key', 'lucide:lock', 'lucide:shield', 'lucide:user',
	'lucide:users', 'lucide:settings', 'lucide:wrench', 'lucide:rocket', 'lucide:sun', 'lucide:moon'
];

/** The icon for a workflow by what it's for, the same in browsers, menus and the Resource
    Manager, so kinds tell apart at a glance: a workflow, a behaviour, a group asset, or
    a lock while it's locked. */
export function workflowIcon(w: { usage?: string; root?: boolean; locked?: boolean }): string {
	if (w.locked) return 'lucide:lock';
	if (w.usage === 'behaviour') return 'lucide:bot-message-square';
	return w.root === false ? 'lucide:boxes' : 'lucide:workflow';
}

// What each header colour, icon colour and theme came to: every instance of a group asks the same.
const checked = new Map<string, string>();

/** A group's icon colour (`primary`, `accent`, hex) as CSS on a header of colour `header`, or
    `currentColor`, the header's text, where it wouldn't stand out: under 3:1, WCAG's contrast for
    what isn't text (docs/editors/window/forms.md#icons). `theme` names what the colours were
    resolved under; `el` is a header, where the node editor's tokens are. */
export function headerIconColour(colour: string, header: string, theme: string, el: Element): string {
	const key = `${colour}|${header}|${theme}`;
	let out = checked.get(key);
	if (out === undefined) {
		const css = effectColour(colour);
		const on = cssHex(`color-mix(in srgb, ${header} 75%, var(--ne-node-bg))`, el);
		out = contrast(cssHex(css, el), on) >= 3 ? css : 'currentColor';
		checked.set(key, out);
	}
	return out;
}
