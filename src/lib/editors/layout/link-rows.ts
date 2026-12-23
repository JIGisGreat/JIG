/* A Link List's items as ./LinksField.svelte edits them: each a Label and a Link, an item's other
   fields kept, edited as a List's items are (#lib/graph/list-items.ts). Without runes or the
   page, so it's tested beside it (link-rows.test.ts). */

export interface LinkRow {
	label: string;
	link: string;
	[field: string]: unknown;
}

const LABELS = ['label', 'title', 'name'];
const LINKS = ['link', 'url', 'href'];

/** The value's items as rows: an object's Label (or Title, Name) and Link (or URL, Href) by
    those names, its other fields as they are; text a Label and a Link both. */
export function linkRows(value: unknown): LinkRow[] {
	if (!Array.isArray(value)) return [];
	return value.map((item) => {
		if (item === null || typeof item !== 'object' || Array.isArray(item)) {
			const text = item === null || item === undefined ? '' : String(item);
			return { label: text, link: text };
		}
		const rec = item as Record<string, unknown>;
		const find = (names: string[]) => {
			const k = Object.keys(rec).find((x) => names.includes(x.toLowerCase()));
			return k === undefined || rec[k] === null || rec[k] === undefined ? '' : String(rec[k]);
		};
		const rest = Object.fromEntries(Object.entries(rec).filter(([k]) => ![...LABELS, ...LINKS].includes(k.toLowerCase())));
		return { ...rest, label: find(LABELS), link: find(LINKS) };
	});
}
