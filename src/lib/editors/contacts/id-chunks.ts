/* Ids for `/api/contacts-by-id`, split so no request's address is too long for a server: an
   imported UID can be 255 characters, and more once encoded. */

const MOST_QUERY = 6000;

/** `ids` in order, in runs whose `ids=…&…` query is no longer than `most`; an id longer than
    that goes alone. */
export function idChunks(ids: string[], most = MOST_QUERY): string[][] {
	const out: string[][] = [];
	let size = 0;
	for (const id of ids) {
		const length = new URLSearchParams([['ids', id]]).toString().length + 1;
		if (!out.length || size + length > most) {
			out.push([]);
			size = 0;
		}
		out[out.length - 1].push(id);
		size += length;
	}
	return out;
}
