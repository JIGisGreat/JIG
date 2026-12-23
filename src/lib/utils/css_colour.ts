/* A CSS colour as hex, for controls that edit hex (ColourPicker) but start from a token. */

/** `#rgb`, `#rrggbb` or `#rrggbbaa`: a colour of the user's own, not one a list names. */
export const isHex = (v: string) => /^#([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$/i.test(v.trim());

let canvas: CanvasRenderingContext2D | null = null;

/** `css` (any CSS colour, `var(--token)` included) as `#rrggbbaa`, resolved where `within` is so
    tokens take its values; black when it isn't a colour. */
export function cssHex(css: string, within: Element = document.body): string {
	const probe = document.createElement('span');
	probe.style.color = css;
	probe.style.display = 'none';
	within.appendChild(probe);
	const resolved = getComputedStyle(probe).color;
	probe.remove();
	// The computed colour can be in any space (oklch, color()): paint it to read it back as bytes.
	canvas ??= document.createElement('canvas').getContext('2d', { willReadFrequently: true });
	if (!canvas) return '#000000ff';
	canvas.clearRect(0, 0, 1, 1);
	canvas.fillStyle = resolved;
	canvas.fillRect(0, 0, 1, 1);
	return '#' + [...canvas.getImageData(0, 0, 1, 1).data].map((b) => b.toString(16).padStart(2, '0')).join('');
}

/** Each of `css` as `#rrggbbaa`, resolved where `within` is, as `cssHex` but reading them all after
    one look at the page's styles, for many at once (the Theme Editor's colours). */
export function cssHexes(css: string[], within: Element): string[] {
	const probes = css.map((c) => {
		const probe = document.createElement('span');
		probe.style.color = c;
		probe.style.display = 'none';
		return probe;
	});
	within.append(...probes);
	const resolved = probes.map((p) => getComputedStyle(p).color);
	for (const p of probes) p.remove();
	canvas ??= document.createElement('canvas').getContext('2d', { willReadFrequently: true });
	const ctx = canvas;
	if (!ctx) return css.map(() => '#000000ff');
	return resolved.map((r) => {
		ctx.clearRect(0, 0, 1, 1);
		ctx.fillStyle = r;
		ctx.fillRect(0, 0, 1, 1);
		return '#' + [...ctx.getImageData(0, 0, 1, 1).data].map((b) => b.toString(16).padStart(2, '0')).join('');
	});
}
