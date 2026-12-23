/* Text with ANSI escape sequences, as programs write to a terminal, read for showing outside one
   (docs/editors/info.md#a-containers-output): its plain text, for searching, filtering and
   copying, and the runs of it SGR styles (colours, bold, dim, italic, underline). Every other
   sequence, a cursor move, a title, a link, is dropped, as are control characters but tab.
   The sixteen colours are the Terminal's (docs/editors/terminal.md), so both read on light and
   dark themes and follow a palette change. */

/** The sixteen ANSI colours as CSS, from the theme's tokens: black to white, then bright. */
export const ANSI_COLOURS: readonly string[] = (() => {
	const black = 'color-mix(in srgb, var(--colour-text-primary) 30%, var(--colour-bg-base))';
	const hues = ['var(--colour-feedback-error)', 'var(--colour-feedback-success)', 'var(--colour-feedback-warning)', 'var(--colour-feedback-info)', 'var(--colour-accent)', 'var(--colour-primary)'];
	return [black, ...hues, 'var(--colour-text-secondary)', 'var(--colour-text-tertiary)', ...hues, 'var(--colour-text-primary)'];
})();

/** A run of text in one style; `colour` is CSS. */
export interface AnsiSpan {
	text: string;
	colour?: string;
	bold?: true;
	dim?: true;
	italic?: true;
	underline?: true;
}

/** A line read: its plain text, and its runs when any is styled (null when none is). */
export interface AnsiText {
	text: string;
	spans: AnsiSpan[] | null;
}

// A sequence, or a control character: CSI (the SGR's final `m`), OSC ended by BEL or ST (or the
// line), DCS, SOS, PM and APC ended by ST, any other ESC sequence, C1's CSI, and the rest.
const SEQUENCE = /\x1b\[([0-?]*)[ -/]*([@-~])|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?|\x1b[PX^_][^\x1b]*(?:\x1b\\)?|\x1b[ -/]*[0-~]|\x9b[0-?]*[ -/]*[@-~]|[\x00-\x08\x0a-\x1f\x7f]/g;
// Whether there's anything to read: an escape or a control character but tab.
const ANY = /[\x00-\x08\x0a-\x1f\x7f\x9b]/;

type Style = Omit<AnsiSpan, 'text'>;

/** One of the 256 colours: the sixteen, a 6×6×6 cube, then 24 greys. */
function colour256(n: number): string | undefined {
	if (!(n >= 0 && n <= 255)) return undefined;
	if (n < 16) return ANSI_COLOURS[n];
	if (n >= 232) {
		const g = 8 + (n - 232) * 10;
		return `rgb(${g}, ${g}, ${g})`;
	}
	const c = n - 16;
	const level = (v: number) => (v ? 55 + v * 40 : 0);
	return `rgb(${level(Math.floor(c / 36))}, ${level(Math.floor(c / 6) % 6)}, ${level(c % 6)})`;
}

/** A style after an SGR's parameters: `38;5;n`, `38;2;r;g;b` and their `:` forms too.
    Backgrounds are read past and not shown, so the text keeps the theme's. */
function sgr(params: string, was: Style): Style {
	const s: Style = { ...was };
	const codes = params === '' ? [[0]] : params.split(';').map((p) => p.split(':').map((n) => (n === '' ? 0 : Number(n))));
	for (let i = 0; i < codes.length; i++) {
		const [code, ...sub] = codes[i];
		if (code === 38 || code === 48) {
			// Either `38:5:n` in one parameter, or `38;5;n` across those after it.
			const args = sub.length ? sub : codes.slice(i + 1).map((c) => c[0]);
			const used = args[0] === 5 ? 2 : args[0] === 2 ? (sub.length === 5 ? 5 : 4) : 1;
			if (!sub.length) i += used;
			if (code === 48) continue;
			if (args[0] === 5) s.colour = colour256(args[1]);
			else if (args[0] === 2) {
				const [r, g, b] = sub.length === 5 ? args.slice(2) : args.slice(1, 4);
				if ([r, g, b].every((v) => v >= 0 && v <= 255)) s.colour = `rgb(${r}, ${g}, ${b})`;
			}
		} else if (code === 0) {
			for (const k of Object.keys(s) as (keyof Style)[]) delete s[k];
		} else if (code === 1) s.bold = true;
		else if (code === 2) s.dim = true;
		else if (code === 3) s.italic = true;
		else if (code === 4) s.underline = true;
		else if (code === 22) {
			delete s.bold;
			delete s.dim;
		}
		else if (code === 23) delete s.italic;
		else if (code === 24) delete s.underline;
		else if (code >= 30 && code <= 37) s.colour = ANSI_COLOURS[code - 30];
		else if (code >= 90 && code <= 97) s.colour = ANSI_COLOURS[code - 90 + 8];
		else if (code === 39) delete s.colour;
	}
	if (s.colour === undefined) delete s.colour;
	return s;
}

/** A line's plain text and styled runs; one with no escapes is given back as it is. */
export function readAnsi(line: string): AnsiText {
	if (!ANY.test(line)) return { text: line, spans: null };
	const spans: AnsiSpan[] = [];
	let style: Style = {};
	let text = '';
	let at = 0;
	const add = (part: string) => {
		if (!part) return;
		text += part;
		const last = spans.at(-1);
		if (last && same(last, style)) last.text += part;
		else spans.push({ text: part, ...style });
	};
	for (const m of line.matchAll(SEQUENCE)) {
		add(line.slice(at, m.index));
		at = m.index + m[0].length;
		if (m[2] === 'm') style = sgr(m[1], style);
	}
	add(line.slice(at));
	return { text, spans: spans.some((s) => Object.keys(s).length > 1) ? spans : null };
}

const same = (a: Style, b: Style) => a.colour === b.colour && a.bold === b.bold && a.dim === b.dim && a.italic === b.italic && a.underline === b.underline;
