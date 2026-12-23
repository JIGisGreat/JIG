/* Fonts as CSS (docs/library/fonts.md#where-theyre-used): an `@font-face` rule for each of a
   font's files, its family the font's name, so a theme's font family that names it draws with
   it. A name or a file CSS couldn't take quoted is left out, as the engine never keeps one. */

/** What a font needs to be written. */
export interface FontFaces {
	id: string;
	name: string;
	files: { file: string; weight: string; style: string }[];
}

const NAME = /^[^"'`\\{}()<>;:@/*!\n\r]+$/u;
const WEIGHT = /^\d{1,4}(?: \d{1,4})?$/;
const FORMATS: Record<string, string> = { ttf: 'truetype', otf: 'opentype', woff: 'woff', woff2: 'woff2' };

/** Every font's rules, its files served at `url(id, file)`. */
export function fontFaceCss(fonts: FontFaces[], url: (id: string, file: string) => string): string {
	const rules: string[] = [];
	for (const f of fonts) {
		if (!NAME.test(f.name)) continue;
		for (const x of f.files) {
			const format = FORMATS[x.file.split('.').pop()?.toLowerCase() ?? ''];
			if (!format || !WEIGHT.test(x.weight)) continue;
			const style = x.style === 'italic' ? 'italic' : 'normal';
			const at = url(f.id, x.file);
			if (/["\\\n\r]/.test(at)) continue;
			const src = `url("${at}") format("${format}")`;
			rules.push(`@font-face { font-family: "${f.name}"; src: ${src}; font-weight: ${x.weight}; font-style: ${style}; font-display: swap; }`);
		}
	}
	return rules.join('\n');
}
