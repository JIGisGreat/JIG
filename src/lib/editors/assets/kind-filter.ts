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

/** What the shipped Workflows workspace hid up to 0.8.0, to show Workflows and Behaviours alone:
    there were no other kinds then but these and the two. */
const OLD_WORKFLOWS: ResourceKind[] = ['agent', 'skill', 'prompt', 'dashboard', 'layout'];

/** A filter kept as the kinds it hides, made one of the kinds it shows, in place: every kind of
    `every` but those it hid. But for the shipped Workflows filter, exactly, which shows Workflows
    and Behaviours, as it was meant to. */
export function readOldFilter(filter: KindFilter, every: readonly ResourceKind[]): void {
	const hidden = filter.kinds_hidden;
	if (hidden === undefined) return;
	delete filter.kinds_hidden;
	if (filter.kinds_shown || !Array.isArray(hidden)) return;
	const shipped = hidden.length === OLD_WORKFLOWS.length && OLD_WORKFLOWS.every((k) => hidden.includes(k));
	keepShown(filter, shipped ? ['workflow', 'behaviour'] : every.filter((k) => !hidden.includes(k)), every);
}
