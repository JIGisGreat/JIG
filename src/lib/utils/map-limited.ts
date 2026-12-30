/** `fn` of each of `items`, at most `most` running at once; their answers in the items' order.
    For requests made one each, which a browser refuses by the thousand. */
export async function mapLimited<T, R>(items: T[], most: number, fn: (item: T) => Promise<R>): Promise<R[]> {
	const out: R[] = new Array(items.length);
	let next = 0;
	const worker = async () => {
		while (next < items.length) {
			const i = next++;
			out[i] = await fn(items[i]);
		}
	};
	await Promise.all(Array.from({ length: Math.min(most, items.length) }, worker));
	return out;
}
