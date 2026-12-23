/* The layout as the JSON it's saved as, made without reading every canvas's strokes again each
   time (E118). Reading a stroke's points goes through a proxy for each number, so a canvas of
   500 strokes took 50 to 77 ms a change, while strokes are only ever replaced, a whole list at a
   time (drawn, erased, undone, cleared: ../canvas/annotations.svelte.ts), never changed in place.
   So each list's JSON is kept by the list itself, and made again only for a new list, or one
   whose length changed. A list changed in place otherwise wouldn't be saved: replace it. */

const kept = new WeakMap<object, { length: number; json: string }>();

/** A canvas's strokes as JSON, kept until the list is replaced. */
function strokesJson(list: unknown[]): string {
	const at = kept.get(list);
	// Read here, so the effect that saves follows a list that grows or shrinks.
	const length = list.length;
	if (at && at.length === length) return at.json;
	const json = JSON.stringify(list);
	kept.set(list, { length, json });
	return json;
}

/** `data` as JSON, its canvases' strokes from what's kept: as `JSON.stringify` makes it. */
export function layoutJson(data: object): string {
	const lists: unknown[][] = [];
	// A mark no text can hold: a NUL and this save's own number, escaped as JSON escapes it.
	const mark = `\u0000${Math.random().toString(36).slice(2)}:`;
	const json = JSON.stringify(data, function (this: { windows?: unknown }, key: string, value: unknown) {
		// A canvas's alone: what an editor keeps under the same name is read as it is.
		if (key !== 'strokes' || !Array.isArray(value) || !Array.isArray(this.windows)) return value;
		lists.push(value);
		return mark + (lists.length - 1);
	});
	if (!lists.length) return json;
	const escaped = JSON.stringify(mark).slice(1, -1);
	return json.replace(new RegExp(`"${escaped.replace(/\\/g, '\\\\')}(\\d+)"`, 'g'), (_, i: string) => strokesJson(lists[Number(i)]));
}
