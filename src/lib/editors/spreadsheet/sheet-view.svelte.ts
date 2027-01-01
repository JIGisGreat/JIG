/* One Spreadsheet editor's state (docs/editors/spreadsheet.md): the sheet shown, read from the
   engine a tile at a time as the grid comes to it, and the selected cell moved by keys.
   SpreadsheetEditor.svelte makes one per area; the grid (`SheetGrid.svelte`) asks for the tiles in
   view. A file changed, here or elsewhere, is read again, its old tiles shown until the new ones
   come, so the grid doesn't blink. */

import { untrack } from 'svelte';
import type { DataChange } from '#lib/app/engine.svelte.ts';
import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
import { fileInfo, within } from '../files/files.svelte.ts';
import { MOST_COLUMNS, MOST_ROWS } from './cells.ts';
import type { Look } from './sheet-looks.ts';
import { readWindow, remember, sheetSpace, type CellValue, type SheetMeta, type SheetSpace, type SheetWindow } from './sheets.svelte.ts';

// A tile: the window each request reads.
const TILE_ROWS = 100;
const TILE_COLUMNS = 26;

interface Tile {
	top: number;
	left: number;
	cells: CellValue[][];
	formulas: Map<number, string>;
	looks: Map<number, Look>;
	/** What a cell's number format shows, and its colour. */
	shown: Map<number, { text: string; colour?: string }>;
}

const at = (r: number, c: number) => r * MOST_COLUMNS + c;

/** What a heading's click selects: whole rows, whole columns, or every cell. */
export type Lines = 'row' | 'column' | 'all' | null;

/** Cells selected, from 0, ends included. */
export interface Selection {
	top: number;
	left: number;
	bottom: number;
	right: number;
	lines: Lines;
}

export class SheetView {
	readonly #area: AreaLeaf;
	readonly #space: SheetSpace;

	get area(): AreaLeaf {
		return this.#area;
	}

	get space(): SheetSpace {
		return this.#space;
	}

	constructor(area: AreaLeaf) {
		this.#area = area;
		this.#space = sheetSpace(area);
		if (this.#space.path) remember(this.#space.path);
	}

	/** The sheet's size, widths and workbook, from the last window read. */
	meta = $state.raw<SheetMeta | null>(null);
	error = $state<string | null>(null);
	/** Counts the tiles come, which the grid's cells read to be drawn again. */
	drawn = $state(0);
	/** Changes under way that take a while (a big sheet's sort, filter or import), shown in the
	    footer until they're made. */
	working = $state(0);
	/** An AutoFilter panel is open, whose keys aren't the grid's. */
	filtering = $state(false);
	/** The Data dialog open: Sort…, or Insert Sheet from CSV… with the file picked. */
	dialog = $state<{ kind: 'sort' } | { kind: 'csv'; path: string } | null>(null);
	/** Rows the grid shows at once, for Page Up and Page Down. */
	page = 20;

	#tiles = new Map<string, Tile | 'asked'>();
	#old = new Map<string, Tile | 'asked'>();
	#generation = 0;

	/** Read the sheet again from the start: another file or sheet (`keep` false), or the same one
	    changed (`keep`, showing what was read until the new tiles come). */
	reload(keep = false): void {
		this.#generation++;
		this.#old = keep ? this.#tiles : new Map();
		this.#tiles = new Map();
		if (!keep) {
			this.meta = null;
			this.anchor = null;
			this.lines = null;
			this.editing = null;
		}
		this.error = null;
		this.drawn++;
		const [r, c] = untrack(() => this.#space.cell);
		this.need(r, r + 1, c, c + 1);
		this.need(0, 1, 0, 1);
	}

	/** Ask for the tiles over rows `r0` to `r1` and columns `c0` to `c1` (ends not included). */
	need(r0: number, r1: number, c0: number, c1: number): void {
		if (!this.#space.path) return;
		for (let tr = Math.floor(r0 / TILE_ROWS); tr * TILE_ROWS < Math.max(r1, r0 + 1); tr++) {
			for (let tc = Math.floor(c0 / TILE_COLUMNS); tc * TILE_COLUMNS < Math.max(c1, c0 + 1); tc++) this.#ask(tr, tc);
		}
	}

	#ask(tr: number, tc: number): void {
		const key = `${tr}:${tc}`;
		if (this.#tiles.has(key)) return;
		this.#tiles.set(key, 'asked');
		const generation = this.#generation;
		const { path, sheet } = this.#space;
		if (!path) return;
		readWindow(path, sheet, tr * TILE_ROWS, tc * TILE_COLUMNS, TILE_ROWS, TILE_COLUMNS).then(
			(w) => {
				if (generation !== this.#generation) return;
				const formulas = new Map<number, string>();
				for (const [r, c, text] of w.formulas) formulas.set(at(r, c), text);
				const looks = new Map<number, Look>();
				for (const [r, c, style] of w.looks ?? []) if (w.styles[style]) looks.set(at(r, c), w.styles[style]);
				const shown = new Map<number, { text: string; colour?: string }>();
				for (const [r, c, text, colour] of w.shown ?? []) shown.set(at(r, c), { text, colour });
				this.#tiles.set(key, { top: w.top, left: w.left, cells: w.cells, formulas, looks, shown });
				this.#took(w);
				this.drawn++;
			},
			(e: unknown) => {
				if (generation !== this.#generation) return;
				// The file can't be read (gone, or no longer a spreadsheet): say so in place of
				// what was read before.
				this.#tiles.delete(key);
				this.#old = new Map();
				this.meta = null;
				this.error = e instanceof Error ? e.message : String(e);
			}
		);
	}

	/** A window's word on the sheet, kept when it differs from what's kept. */
	#took(w: SheetWindow): void {
		const m = this.meta;
		const same =
			m && m.sheet === w.sheet && m.rows === w.rows && m.columns === w.columns && m.width === w.width && m.height === w.height && JSON.stringify(m.widths) === JSON.stringify(w.widths)
			&& JSON.stringify(m.heights) === JSON.stringify(w.heights)
			&& JSON.stringify(m.sheets) === JSON.stringify(w.sheets) && JSON.stringify(m.metadata) === JSON.stringify(w.metadata)
			&& JSON.stringify(m.filter) === JSON.stringify(w.filter);
		if (same) return;
		const { sheet, index, sheets, rows, columns, widths, width, heights, height, format, metadata, filter } = w;
		this.meta = { sheet, index, sheets, rows, columns, widths, width, heights, height, format, metadata, filter };
	}

	#tile(r: number, c: number): Tile | null {
		const key = `${Math.floor(r / TILE_ROWS)}:${Math.floor(c / TILE_COLUMNS)}`;
		const tile = this.#tiles.get(key);
		if (tile && tile !== 'asked') return tile;
		const old = this.#old.get(key);
		return old && old !== 'asked' ? old : null;
	}

	value(r: number, c: number): CellValue {
		const tile = this.#tile(r, c);
		return tile?.cells[r - tile.top]?.[c - tile.left] ?? null;
	}

	formula(r: number, c: number): string | undefined {
		return this.#tile(r, c)?.formulas.get(at(r, c));
	}

	/** A cell's style (docs/editors/spreadsheet.md#styles), undefined for a plain one. */
	look(r: number, c: number): Look | undefined {
		return this.#tile(r, c)?.looks.get(at(r, c));
	}

	/** What a cell's number format shows, when it shows other than its value. */
	formatted(r: number, c: number): { text: string; colour?: string } | undefined {
		return this.#tile(r, c)?.shown.get(at(r, c));
	}

	/** A change the engine announced, as the Text Editor follows one: the file shown changed,
	    ours too (a change made through a node is read back as any other), or a folder it's in,
	    which may have taken it away (deleted, moved, or where a command ran). */
	changed(c: DataChange): void {
		const path = this.#space.path;
		if (!path) return;
		if (c.what === '*' || (c.what === 'files' && c.paths?.includes(path))) return this.reload(true);
		if (c.what !== 'files' || !c.paths?.some((p) => within(path, p))) return;
		fileInfo(path).then(
			(info) => !info.exists && this.#space.path === path && this.reload(true),
			() => {} // the engine is away: don't know
		);
	}

	/** Put a value into the tile shown until the file is read again: a cell just set. */
	put(r: number, c: number, v: CellValue): void {
		const tile = this.#tile(r, c);
		const row = tile?.cells[r - tile.top];
		if (!tile || !row) return;
		row[c - tile.left] = v;
		tile.formulas.delete(at(r, c));
		tile.shown.delete(at(r, c));
		this.drawn++;
	}

	// ── The selection ────────────────────────────────────────────────────────

	/** The selection's other corner, the cell selected being one; null for that cell alone. */
	anchor = $state<[number, number] | null>(null);
	/** Whole rows or columns selected (a heading clicked), or every cell (Ctrl+A). */
	lines = $state<Lines>(null);
	/** The cell being edited, and what's typed; `replacing` when typing started it, so an arrow
	    ends it, else (F2, a double-click) the arrows move in the text. */
	editing = $state<{ r: number; c: number; text: string; replacing: boolean } | null>(null);

	/** The cells selected, ends included. */
	get selection(): Selection {
		const [r, c] = this.#space.cell;
		const [ar, ac] = this.anchor ?? [r, c];
		const all = this.lines === 'all';
		const rows = all || this.lines === 'column';
		const columns = all || this.lines === 'row';
		return {
			top: rows ? 0 : Math.min(r, ar),
			bottom: rows ? MOST_ROWS - 1 : Math.max(r, ar),
			left: columns ? 0 : Math.min(c, ac),
			right: columns ? MOST_COLUMNS - 1 : Math.max(c, ac),
			lines: this.lines
		};
	}

	/** The selection kept to the cells in use, for copying and clearing; null when it has none. */
	get used(): Selection | null {
		const s = this.selection;
		const bottom = Math.min(s.bottom, (this.meta?.rows ?? 0) - 1);
		const right = Math.min(s.right, (this.meta?.columns ?? 0) - 1);
		return bottom < s.top || right < s.left ? null : { ...s, bottom, right };
	}

	/** Select a cell, kept on the sheet; with `extend`, from the selection's corner to it. */
	go(r: number, c: number, extend = false): void {
		if (extend) this.anchor ??= [...this.#space.cell];
		else {
			this.anchor = null;
			this.lines = null;
		}
		this.#space.cell = [Math.min(Math.max(r, 0), MOST_ROWS - 1), Math.min(Math.max(c, 0), MOST_COLUMNS - 1)];
	}

	move(dr: number, dc: number, extend = false): void {
		const [r, c] = this.#space.cell;
		this.go(r + dr, c + dc, extend);
	}

	/** Select whole rows or columns: the heading of row or column `n`, or from the selection's
	    to it. */
	heading(of: 'row' | 'column', n: number, extend = false): void {
		const [r, c] = this.#space.cell;
		const [ar, ac] = this.anchor ?? [r, c];
		const kept = extend && this.lines === of;
		this.lines = of;
		if (of === 'row') {
			this.anchor = [kept ? ar : n, c];
			this.#space.cell = [n, c];
		} else {
			this.anchor = [r, kept ? ac : n];
			this.#space.cell = [r, n];
		}
	}

	selectAll(): void {
		this.anchor = null;
		this.lines = 'all';
	}

	/** Ctrl+arrow: to the edge of the sheet's cells in use that way. */
	edge(dr: number, dc: number, extend = false): void {
		const [r, c] = this.#space.cell;
		const rows = Math.max((this.meta?.rows ?? 1) - 1, 0);
		const columns = Math.max((this.meta?.columns ?? 1) - 1, 0);
		this.go(dr < 0 ? 0 : dr > 0 ? Math.max(rows, r) : r, dc < 0 ? 0 : dc > 0 ? Math.max(columns, c) : c, extend);
	}

	/** Ctrl+End: the last cell in use. */
	end(extend = false): void {
		this.go((this.meta?.rows ?? 1) - 1, (this.meta?.columns ?? 1) - 1, extend);
	}
}
