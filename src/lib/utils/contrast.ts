/* How well one colour reads on another, by WCAG's relative luminance and contrast ratio. Colours
   are hex (`#rgb`, `#rrggbb`, or with alpha, which is ignored); `cssHex` turns any CSS colour into
   one. */

/** WCAG's relative luminance, 0 (black) to 1 (white). */
export function luminance(hex: string): number {
	const h = hex.replace('#', '');
	const full = h.length === 3 || h.length === 4 ? [...h.slice(0, 3)].map((c) => c + c).join('') : h.slice(0, 6);
	const [r, g, b] = [0, 2, 4].map((i) => {
		const c = parseInt(full.slice(i, i + 2), 16) / 255;
		return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
	});
	return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** The contrast ratio between two colours, 1 (the same) to 21 (black on white). */
export function contrast(a: string, b: string): number {
	const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
	return (hi + 0.05) / (lo + 0.05);
}

/** A colour with alpha (`#rrggbbaa`) as it looks over an opaque one, as `#rrggbb`. */
export function over(top: string, under: string): string {
	const t = top.replace('#', '');
	const u = under.replace('#', '');
	const a = t.length === 8 ? parseInt(t.slice(6, 8), 16) / 255 : 1;
	const channel = (i: number) => Math.round(parseInt(t.slice(i, i + 2), 16) * a + parseInt(u.slice(i, i + 2), 16) * (1 - a));
	return '#' + [0, 2, 4].map((i) => channel(i).toString(16).padStart(2, '0')).join('');
}
