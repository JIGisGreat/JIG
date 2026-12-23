/* Cells as the Spreadsheet editor reads and names them (docs/editors/spreadsheet.md): a cell's name
   (B12) and its place, what typing into one sets, and text pasted from elsewhere as rows of cells.
   Plain functions, without the page, tested beside them (`cells.test.ts`). */

export type CellValue = string | number | boolean | null;

/** A sheet's place, its last row and column, as a spreadsheet has them. */
export const MOST_ROWS = 1_048_576;
export const MOST_COLUMNS = 16_384;

// ── Cells' names ─────────────────────────────────────────────────────────────

/** A column's letters, by its place from 0: 0 is A, 26 AA. */
export function columnName(c: number): string {
	let out = '';
	for (let n = c + 1; n > 0; n = Math.floor((n - 1) / 26)) out = String.fromCharCode(65 + ((n - 1) % 26)) + out;
	return out;
}

export const cellName = (r: number, c: number): string => `${columnName(c)}${r + 1}`;

/** A cell's place from its name (b12, $B$12), or null for what isn't one on a sheet. */
export function parseCell(text: string): [number, number] | null {
	const m = /^\$?([a-z]{1,3})\$?(\d{1,7})$/i.exec(text.trim());
	if (!m) return null;
	let c = 0;
	for (const ch of m[1].toUpperCase()) c = c * 26 + ch.charCodeAt(0) - 64;
	const r = Number(m[2]);
	if (r < 1 || r > MOST_ROWS || c > MOST_COLUMNS) return null;
	return [r - 1, c - 1];
}

// ── A typed value ────────────────────────────────────────────────────────────

const NUMBER = /^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$/;

/** What typing `text` into a cell sets, as Calc reads it: nothing for empty, a formula for = and
    more, TRUE or FALSE, a number (1.5, -2, 1e3), else text, an ISO date (2026-11-15) made a date
    by the engine. A ' first keeps the rest text, as Calc's does. */
export function typed(text: string): { value: CellValue; formula: boolean } {
	if (text === '') return { value: null, formula: false };
	if (text.startsWith("'")) return { value: text.slice(1), formula: false };
	if (text.startsWith('=') && text.length > 1) return { value: text, formula: true };
	if (/^(true|false)$/i.test(text)) return { value: text.toLowerCase() === 'true', formula: false };
	if (NUMBER.test(text.trim())) return { value: Number(text), formula: false };
	return { value: text, formula: false };
}

/** Text copied out of a cell that another spreadsheet won't run: ' before text that starts as a
    formula would (=, +, -, @, a tab or a carriage return), a number (-5) left as it is. The
    engine's `spreadsheets.formula_safe`, which CSV is written through, is its twin. */
export function formulaSafe(text: string): string {
	return /^[=+\-@\t\r]/.test(text) && !NUMBER.test(text) ? `'${text}` : text;
}

// ── Pasted text ──────────────────────────────────────────────────────────────

/** Text from elsewhere as rows of cells: tabs between them, a line a row, a quoted cell's
    quotes taken off. */
export function parseText(text: string): string[][] {
	const body = text.replace(/\r\n?/g, '\n').replace(/\n$/, '');
	if (body === '') return [];
	const rows: string[][] = [[]];
	let cell = '';
	let quoted = false;
	for (let i = 0; i < body.length; i++) {
		const ch = body[i];
		if (quoted) {
			if (ch !== '"') cell += ch;
			else if (body[i + 1] === '"') {
				cell += '"';
				i++;
			} else quoted = false;
		} else if (ch === '"' && cell === '') quoted = true;
		else if (ch === '\t' || ch === '\n') {
			rows[rows.length - 1].push(cell);
			cell = '';
			if (ch === '\n') rows.push([]);
		} else cell += ch;
	}
	rows[rows.length - 1].push(cell);
	return rows;
}
