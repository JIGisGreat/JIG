/* Charts still being drawn on the page, so a page that's printed (Render Layout's print page,
   docs/editors/layout-editor/running-and-rendering.md#rendering) waits for them: each
   `Chart.svelte` is counted from when it's made until it's first drawn, fails or goes. */

const drawing = new Set<Promise<void>>();

/** A chart being drawn; the function says it's done, once, however often it's called. */
export function drawingChart(): () => void {
	let done = () => {};
	const p = new Promise<void>((resolve) => (done = resolve));
	drawing.add(p);
	return () => {
		drawing.delete(p);
		done();
	};
}

/** When every chart on the page is drawn, or `wait` milliseconds have passed. */
export async function chartsDrawn(wait = 5000): Promise<void> {
	const until = performance.now() + wait;
	while (drawing.size && performance.now() < until) {
		const left = until - performance.now();
		await Promise.race([Promise.all([...drawing]), new Promise((done) => setTimeout(done, left))]);
	}
}
