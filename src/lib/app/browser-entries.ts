/* What the editors' data-block browsers share (a `BrowserMenu`,
   docs/editors/window/area-header.md#the-data-block-selector): how many Recent lists, when
   something was last saved as shown, sorting by name and the latest first, files opened this
   session, and a catalogued kind's. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { BrowserEntry, BrowserItem, BrowserKind, BrowserMenu } from '#lib/components/data-block-browser.ts';
import { cataloguePath } from '#lib/editors/assets/library.svelte.ts';
import { baseName } from '#lib/editors/files/files.svelte.ts';
import { locale, t } from '#lib/i18n/i18n.svelte.ts';
import { when } from './when.ts';

/** How many Recent lists. */
export const RECENT = 8;

/** When it was saved (an ISO time, or the engine's seconds), as shown, worked out only when asked:
    formatting hundreds of dates would slow opening the browser. */
export const savedAt = (at: string | number | null | undefined) => (): string | undefined => {
	const s = typeof at === 'number' ? at : at ? Date.parse(at) / 1000 : NaN;
	return Number.isNaN(s) ? undefined : when(s);
};

/** By name, as the language sorts, numbers by value; one collator for the sort, as making one per
    comparison is slow with hundreds. */
export function byName<T extends { label: string }>(list: T[]): T[] {
	const order = new Intl.Collator(locale(), { numeric: true });
	return [...list].sort((a, b) => order.compare(a.label, b.label));
}

/** The `n` most recent by `at` (ISO times or seconds), most recent first. */
export function latest<T>(list: T[], at: (x: T) => string | number | null | undefined, n = RECENT): T[] {
	return [...list].sort((a, b) => {
		const x = at(a) ?? '';
		const y = at(b) ?? '';
		return x < y ? 1 : x > y ? -1 : 0;
	}).slice(0, n);
}

/** The browser of an editor that shows files opened this session (`paths`, newest first): Recent
    in that order, All by name. */
export function openedFiles(paths: string[], o: {
	icon: string;
	shown: string | null | undefined;
	show: (path: string) => void;
	context?: (path: string) => MenuButtonItem[];
	empty?: string;
	create?: BrowserItem[];
}): BrowserMenu {
	const entries = paths.map((p): BrowserEntry => ({
		id: p,
		label: baseName(p),
		icon: o.icon,
		description: p,
		checked: p === o.shown,
		onclick: () => o.show(p),
		context: o.context && (() => o.context!(p))
	}));
	return { create: o.create ?? [], recent: entries.slice(0, RECENT), all: byName(entries), empty: o.empty };
}

/** What a catalogued browser lists: an agent, a skill, a prompt, a theme. */
interface Catalogued {
	id?: string;
	key: string;
	name: string;
	description?: string | null;
	catalogue?: string | null;
	updated?: string | null;
}

/** The browser of a catalogued kind: Recent, the last saved; All by catalogue, each by name; and
    Assets, those `asset` says are. */
export function cataloguedBrowser<T extends Catalogued>(list: T[], o: {
	icon: (x: T) => string;
	shown: string | null | undefined;
	show: (x: T) => void;
	context?: (x: T) => MenuButtonItem[];
	create: BrowserItem[];
	/** Its name as shown, an unsaved one's (`name` otherwise). */
	label?: (x: T) => string;
	hint?: (x: T) => string | undefined;
	asset?: (x: T) => boolean;
}): BrowserMenu {
	const entry = (x: T): BrowserEntry => ({
		id: x.key,
		label: o.label?.(x) ?? x.name,
		icon: o.icon(x),
		hint: o.hint?.(x),
		description: x.description || undefined,
		checked: x.key === o.shown,
		catalogue: cataloguePath(x.catalogue),
		saved: savedAt(x.updated),
		onclick: () => o.show(x),
		context: o.context && (() => o.context!(x))
	});
	const all = byName(list.map(entry));
	const byKey = new Map(all.map((e) => [e.id, e]));
	return {
		create: o.create,
		recent: latest(list, (x) => x.updated).map((x) => byKey.get(x.key)!),
		all,
		assets: o.asset ? list.filter(o.asset).map((x) => byKey.get(x.key)!) : undefined
	};
}

/** The kinds a viewer's browser lists (the Image Viewer's, the Media Player's, the 3D Viewer's):
    what was opened, the runs' results and resources. */
export const viewerKinds = (): BrowserKind[] => [
	{ id: 'opened', label: t('Opened', null, 'state'), name: t('Opened', null, 'state'), icon: 'lucide:folder-open' },
	{ id: 'result', label: t('Run Results'), name: t('Run Result'), icon: 'lucide:square-arrow-out-up-right' },
	{ id: 'resource', label: t('Resources'), name: t('Resource'), icon: 'lucide:library' }
];
