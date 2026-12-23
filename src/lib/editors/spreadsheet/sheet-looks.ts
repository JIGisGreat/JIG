/* How a cell's style is drawn (docs/editors/spreadsheet.md#styles): the engine's look, its font,
   colours and alignment, as the CSS a grid cell takes, made once for each look. A cell's colour
   from its number format (`[Red]`) is drawn over its look's. Run by `npm run test:editor`
   (cells.test.ts). */

export interface Look {
	bold?: boolean;
	italic?: boolean;
	underline?: boolean;
	strike?: boolean;
	/** Against the workbook's own font's size. */
	size?: number;
	font?: string;
	colour?: string;
	fill?: string;
	align?: 'start' | 'end' | 'center' | 'justify';
	/** Bottom when none, as a spreadsheet has it. */
	valign?: 'start' | 'center';
	wrap?: boolean;
}

const made = new WeakMap<Look, string>();
/** A colour as the engine gives one; anything else isn't drawn, so a file can't add CSS. */
const HEX = /^#[0-9a-f]{6}$/i;

/** A look's CSS, for a cell's `style`; empty for a plain cell. */
export function lookStyle(look: Look | undefined): string {
	if (!look) return '';
	const kept = made.get(look);
	if (kept !== undefined) return kept;
	const css: string[] = [];
	if (look.bold) css.push('font-weight: bold');
	if (look.italic) css.push('font-style: italic');
	const lines = [look.underline && 'underline', look.strike && 'line-through'].filter(Boolean);
	if (lines.length) css.push(`text-decoration-line: ${lines.join(' ')}`);
	if (look.size) css.push(`font-size: ${look.size}em`);
	if (look.font) css.push(`font-family: ${JSON.stringify(look.font)}, var(--font-family-body)`);
	if (look.colour && HEX.test(look.colour)) css.push(`color: ${look.colour}`);
	if (look.fill && HEX.test(look.fill)) css.push(`background: ${look.fill}`);
	if (look.valign) css.push(`justify-content: ${look.valign === 'start' ? 'flex-start' : 'center'}`);
	if (look.wrap) css.push('white-space: pre-wrap', 'overflow-wrap: anywhere');
	const style = css.join('; ');
	made.set(look, style);
	return style;
}
