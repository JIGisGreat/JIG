/* The Resource Manager's kind filter (docs/editors/resource-manager.md): it's kept as the kinds it
   shows (`kinds_shown`, unset meaning every kind), so a kind added later stays out of a narrowed
   one. Plain data with no page or runes, so `npm run test:editor` runs it. */

import type { ResourceKind } from './resources.svelte.ts';

export interface KindFilter {
	/** The kinds the filter shows, whichever tree is chosen; unset is every kind. */
	kinds_shown?: ResourceKind[];
	/** As filters were kept up to 0.8.0, the kinds hidden; read once, by `readOldFilter`. */
	kinds_hidden?: ResourceKind[];
}

/** The filter showing `shown` of `every` kind: nothing kept when that's all of them. */
export function keepShown(filter: KindFilter, shown: ResourceKind[], every: readonly ResourceKind[]): void {
	if (every.every((k) => shown.includes(k))) delete filter.kinds_shown;
	else filter.kinds_shown = shown;
}

/** The kinds there were while filters kept what they hid, in the order they came. A fixed list:
    a kind added since is in no old filter, so it's never added here. */
const OLD_KINDS: ResourceKind[][] = [
	['workflow', 'behaviour', 'agent', 'skill', 'prompt', 'dashboard', 'layout'],
	['image'],
	['theme', 'font'],
	['workspace']
];

/** A filter kept as the kinds it hides, made one of the kinds it shows, in place.

    It could have known the kinds up to the newest it names; a later one isn't hidden only because
    it wasn't there to hide. So one that hides most of what it knew shows just what's left of
    those, and one that hides half or less shows the later kinds too. One that hides everything it
    knew shows the later kinds, as they're all it can have been left showing. */
export function readOldFilter(filter: KindFilter): void {
	const hidden = filter.kinds_hidden;
	if (hidden === undefined) return;
	delete filter.kinds_hidden;
	if (filter.kinds_shown || !Array.isArray(hidden) || !hidden.length) return;
	const newest = OLD_KINDS.findLastIndex((added) => added.some((k) => hidden.includes(k)));
	const known = OLD_KINDS.slice(0, newest + 1).flat();
	const later = OLD_KINDS.slice(newest + 1).flat();
	const left = known.filter((k) => !hidden.includes(k));
	const narrowed = left.length > 0 && left.length < known.length - left.length;
	keepShown(filter, narrowed ? left : [...left, ...later], OLD_KINDS.flat());
}
