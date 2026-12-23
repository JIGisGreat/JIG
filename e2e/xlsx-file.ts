/* A small XLSX made by hand for the browser suite: each sheet a list of rows, a cell a number, text,
   or a formula with its value (`['=B2*2', 6]`), or one of those in a style (`{ v, s }`, its index
   in a `styles.xml` given with `parts`), stored in a zip without compression. */

import { storedZip } from './zip-file.ts';

type Value = string | number | null | [string, number];
type Cell = Value | { v: Value; s: number };

const letters = (c: number): string => {
	let out = '';
	for (let n = c + 1; n > 0; n = Math.floor((n - 1) / 26)) out = String.fromCharCode(65 + ((n - 1) % 26)) + out;
	return out;
};

const escape = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

function cell(ref: string, given: Cell): string {
	const styled = given !== null && typeof given === 'object' && !Array.isArray(given);
	const v = styled ? given.v : given;
	const at = styled ? `r="${ref}" s="${given.s}"` : `r="${ref}"`;
	if (v === null) return styled ? `<c ${at}/>` : '';
	if (Array.isArray(v)) return `<c ${at}><f>${escape(v[0].slice(1))}</f><v>${v[1]}</v></c>`;
	if (typeof v === 'number') return `<c ${at}><v>${v}</v></c>`;
	return `<c ${at} t="inlineStr"><is><t>${escape(v)}</t></is></c>`;
}

export interface XlsxExtras {
	/** Parts added as they are: `['xl/styles.xml', '<styleSheet …>']`. */
	parts?: [string, string][];
	/** Rows' heights in points, by row from 0, of the first sheet. */
	heights?: Record<number, number>;
}

const NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"';
const R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
const PKG = 'http://schemas.openxmlformats.org/package/2006/relationships';
const SHEET_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml';

/** The parts of an XLSX of `sheets`, by name in order. */
function parts(sheets: Record<string, Cell[][]>, extras: XlsxExtras): [string, string][] {
	const names = Object.keys(sheets);
	const out: [string, string][] = [
		[
			'[Content_Types].xml',
			'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">' +
				'<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
				'<Default Extension="xml" ContentType="application/xml"/>' +
				'<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' +
				names.map((_, i) => `<Override PartName="/xl/worksheets/sheet${i + 1}.xml" ContentType="${SHEET_TYPE}"/>`).join('') +
				'</Types>'
		],
		['_rels/.rels', `<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="${PKG}"><Relationship Id="rId1" Type="${R}/officeDocument" Target="xl/workbook.xml"/></Relationships>`],
		[
			'xl/workbook.xml',
			`<?xml version="1.0" encoding="UTF-8"?><workbook ${NS} xmlns:r="${R}"><sheets>` +
				names.map((n, i) => `<sheet name="${escape(n)}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`).join('') +
				'</sheets></workbook>'
		],
		[
			'xl/_rels/workbook.xml.rels',
			`<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="${PKG}">` +
				names.map((_, i) => `<Relationship Id="rId${i + 1}" Type="${R}/worksheet" Target="worksheets/sheet${i + 1}.xml"/>`).join('') +
				'</Relationships>'
		]
	];
	names.forEach((n, i) => {
		const tall = (r: number) => (i === 0 && extras.heights?.[r] !== undefined ? ` ht="${extras.heights[r]}" customHeight="1"` : '');
		const rows = sheets[n].map((row, r) => `<row r="${r + 1}"${tall(r)}>${row.map((v, c) => cell(`${letters(c)}${r + 1}`, v)).join('')}</row>`).join('');
		const cols = '<cols><col min="2" max="2" width="24" customWidth="1"/></cols>';
		out.push([`xl/worksheets/sheet${i + 1}.xml`, `<?xml version="1.0" encoding="UTF-8"?><worksheet ${NS}>${cols}<sheetData>${rows}</sheetData></worksheet>`]);
	});
	return [...out, ...(extras.parts ?? [])];
}

/** An XLSX of `sheets`, its parts stored in a zip without compression. */
export const makeXlsx = (sheets: Record<string, Cell[][]>, extras: XlsxExtras = {}): Buffer => storedZip(parts(sheets, extras));
