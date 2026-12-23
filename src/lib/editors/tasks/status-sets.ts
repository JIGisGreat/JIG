/* Lists' statuses without the page (docs/automation/tasks.md#statuses-per-list): the five
   categories, a status named by its key, and All Lists' statuses merged by name
   (docs/editors/tasks.md#statuses), run by `npm run test:editor` (`status-sets.test.ts`). */

export type Category = 'planned' | 'open' | 'active' | 'done' | 'cancelled';

export const CATEGORIES: readonly Category[] = ['planned', 'open', 'active', 'done', 'cancelled'];

/** A list's status, as the engine gives it (`task_statuses.Status`). */
export interface TaskStatus {
	id: string;
	name: string;
	icon?: string;
	/** An icon's colour (`primary`, `accent`, `#rrggbb`) or the theme's (`success`, `tertiary`…). */
	colour?: string;
	category: Category;
}

/** Done and cancelled are finished; every other category is open. */
export const finished = (c: string | undefined) => c === 'done' || c === 'cancelled';

/** What All Lists merges statuses by, and the filter and the closed groups name them by: the name,
    case aside, as the engine compares names. */
export const statusKey = (name: string) => name.toLowerCase();

/** Several lists' statuses as one set, merged by name (`key`, a `statusKey`): the first list's in
    its order, and a name only a later list has placed after the last of its category or of the
    categories before it. Each is the first list's status of that name. */
export function mergeSets<S extends { key: string; category: Category }>(sets: readonly (readonly S[])[]): S[] {
	const out: S[] = [];
	const seen = new Set<string>();
	sets.forEach((set, n) => {
		for (const s of set) {
			if (seen.has(s.key)) continue;
			seen.add(s.key);
			let at = out.length;
			if (n > 0) {
				const rank = CATEGORIES.indexOf(s.category);
				at = 0;
				for (let i = 0; i < out.length; i++) if (CATEGORIES.indexOf(out[i].category) <= rank) at = i + 1;
			}
			out.splice(at, 0, s);
		}
	});
	return out;
}

/** A list's status for a merged one: the one of its name, else the first of its category. */
export function statusIn<S extends Pick<TaskStatus, 'name' | 'category'>>(set: readonly S[], key: string, category: Category): S | undefined {
	return set.find((s) => statusKey(s.name) === key) ?? set.find((s) => s.category === category);
}

/** A set edited a category at a time, as the status editor shows it, put back in the list's order:
    each category's statuses in the places its statuses had (`slots`, the categories of the set as
    it was), and a category's extra ones after its last place. So the default set keeps On Hold
    after Done. */
export function inPlaces<S>(slots: readonly Category[], groups: Readonly<Record<Category, readonly S[]>>): S[] {
	const out: S[] = [];
	const used = Object.fromEntries(CATEGORIES.map((c) => [c, 0])) as Record<Category, number>;
	const last = new Map(slots.map((c, i) => [c, i]));
	const flush = (c: Category) => {
		out.push(...groups[c].slice(used[c]));
		used[c] = groups[c].length;
	};
	slots.forEach((c, i) => {
		if (used[c] < groups[c].length) out.push(groups[c][used[c]++]);
		if (last.get(c) === i) flush(c);
	});
	for (const c of CATEGORIES) flush(c);
	return out;
}
