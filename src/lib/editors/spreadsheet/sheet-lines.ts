/* Where a sheet's rows and columns are (docs/editors/spreadsheet.md#layout), at Resolution Scale.
   Rows: each the sheet's own height but those its file has otherwise, given as runs of `[first,
   last, px]`, a hidden row 0 px; a row's place and the row at a place are found by a binary
   search over the runs, so a million rows cost what their runs do. Columns: each one's left
   edge, up to those drawn. Run by `npm run test:editor` (cells.test.ts). */

import { MOST_COLUMNS } from './cells.ts';

export class RowLines {
	/** The rows' own height, scaled. */
	readonly height: number;
	readonly #first: Int32Array;
	readonly #last: Int32Array;
	readonly #px: Float64Array;
	/** Each run's top, and the height its rows and those before it add to the rows' own. */
	readonly #top: Float64Array;
	readonly #added: Float64Array;

	constructor(height: number, runs: [number, number, number][], scale = 1) {
		this.height = Math.round(height * scale);
		const sorted = runs.filter(([a, b]) => b >= a && a >= 0).sort((x, y) => x[0] - y[0]);
		const n = sorted.length;
		this.#first = new Int32Array(n);
		this.#last = new Int32Array(n);
		this.#px = new Float64Array(n);
		this.#top = new Float64Array(n);
		this.#added = new Float64Array(n);
		let added = 0;
		for (let i = 0; i < n; i++) {
			const [a, b, px] = sorted[i];
			this.#first[i] = a;
			this.#last[i] = b;
			this.#px[i] = Math.round(px * scale);
			this.#top[i] = a * this.height + added;
			added += (b - a + 1) * (this.#px[i] - this.height);
			this.#added[i] = added;
		}
	}

	/** The last run starting at or before row `r`, or by its top at or before `y`; -1 for none. */
	#run(key: number, by: Int32Array | Float64Array): number {
		let lo = 0;
		let hi = by.length - 1;
		let found = -1;
		while (lo <= hi) {
			const mid = (lo + hi) >> 1;
			if (by[mid] <= key) {
				found = mid;
				lo = mid + 1;
			} else hi = mid - 1;
		}
		return found;
	}

	/** Row `r`'s top. */
	y(r: number): number {
		const i = this.#run(r, this.#first);
		if (i < 0) return r * this.height;
		if (r <= this.#last[i]) return this.#top[i] + (r - this.#first[i]) * this.#px[i];
		return r * this.height + this.#added[i];
	}

	/** Row `r`'s height. */
	h(r: number): number {
		const i = this.#run(r, this.#first);
		return i >= 0 && r <= this.#last[i] ? this.#px[i] : this.height;
	}

	/** The row at `y`: the one whose top is at or above it and whose bottom is below. */
	at(y: number): number {
		if (y <= 0) return 0;
		const i = this.#run(y, this.#top);
		if (i < 0) return Math.floor(y / this.height);
		const px = this.#px[i];
		const end = this.#top[i] + (this.#last[i] - this.#first[i] + 1) * px;
		if (y < end && px > 0) return this.#first[i] + Math.floor((y - this.#top[i]) / px);
		return this.#last[i] + 1 + Math.floor((y - end) / this.height);
	}
}

export interface ColumnLines {
	/** Each column's left edge, the last entry the right edge of the last column drawn. */
	lefts: Float64Array;
	n: number;
}

/** The columns' edges, each `width` px but those in `widths`, at least `least` of them and as
    many more as fill `view` px. */
export function columnLines(width: number, widths: [number, number, number][], scale: number, least: number, view: number): ColumnLines {
	const lefts = new Float64Array(MOST_COLUMNS + 1);
	const each = new Float64Array(MOST_COLUMNS).fill(Math.round(width * scale));
	for (const [first, last, px] of widths) each.fill(Math.round(px * scale), Math.max(first, 0), Math.min(last + 1, MOST_COLUMNS));
	let n = 0;
	while (n < MOST_COLUMNS && (n < least || lefts[n] < view)) {
		lefts[n + 1] = lefts[n] + each[n];
		n++;
	}
	return { lefts, n };
}

/** The first column whose right edge is past `x`. */
export function columnAt({ lefts, n }: ColumnLines, x: number): number {
	let lo = 0;
	let hi = n;
	while (lo < hi) {
		const mid = (lo + hi) >> 1;
		if (lefts[mid + 1] <= x) lo = mid + 1;
		else hi = mid;
	}
	return Math.min(lo, Math.max(n - 1, 0));
}
