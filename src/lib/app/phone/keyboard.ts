/* A phone's on-screen keyboard (docs/editors/window/phone.md) never covers what's typed in,
   the chat's composer above all. Android's Chrome shrinks the page for it (`interactive-widget`
   in app.html, so `dvh` follows); iOS's Safari only shrinks the visual viewport, so the window is
   kept to that: its height and top are put on the page as `--phone-height` and `--phone-top`,
   and `data-keyboard` on <html> while the keyboard is up; the phone's window hides its tab bar
   meanwhile, as a phone's own apps do. */

/** How much shorter than the tallest the page has been at this width the keyboard leaves it. */
const KEYBOARD = 0.75;

/** Follow the keyboard until the function returned is called, telling `onchange` when it comes
    up (true) and goes down. */
export function followKeyboard(onchange: (up: boolean) => void): () => void {
	const vv = window.visualViewport;
	if (!vv) return () => undefined;
	const root = document.documentElement;
	let width = 0;
	let tallest = 0;
	let frame = 0;
	let was = false;

	function measure() {
		frame = 0;
		// Turning the phone starts again.
		if (window.innerWidth !== width) (width = window.innerWidth), (tallest = 0);
		tallest = Math.max(tallest, window.innerHeight, vv!.height);
		root.style.setProperty('--phone-height', `${vv!.height}px`);
		root.style.setProperty('--phone-top', `${vv!.offsetTop}px`);
		const up = vv!.height < tallest * KEYBOARD;
		if (up === was) return;
		was = up;
		if (up) root.dataset.keyboard = '';
		else delete root.dataset.keyboard;
		onchange(up);
	}

	// Once a frame at most: iOS sends both events many times as the keyboard slides.
	const soon = () => (frame ||= requestAnimationFrame(measure));
	measure();
	vv.addEventListener('resize', soon);
	vv.addEventListener('scroll', soon);
	// Android's Chrome shrinks the page itself (`interactive-widget`), which the window hears.
	window.addEventListener('resize', soon);
	return () => {
		cancelAnimationFrame(frame);
		window.removeEventListener('resize', soon);
		vv.removeEventListener('resize', soon);
		vv.removeEventListener('scroll', soon);
		root.style.removeProperty('--phone-height');
		root.style.removeProperty('--phone-top');
		delete root.dataset.keyboard;
	};
}
