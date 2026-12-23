/* Whether a click landed in any of the elements given, by the path it took as it was sent
   rather than where its target is now: a control the click took off the page (Clear All,
   gone with what it cleared) is no longer in its panel by then, and the panel closed (H63). */

export function clickedIn(e: Event, ...els: (Element | null | undefined)[]): boolean {
	const path = e.composedPath();
	return els.some((el) => !!el && path.includes(el));
}
