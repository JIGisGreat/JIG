/* A small DOCX made by hand for the browser suite: each block a heading (`{ h: level, text }`), a
   table (`{ rows }`), a paragraph centred by hand (`{ centred }`) or a paragraph, its words in
   bold between `**`, as the least Word writes that python-docx reads. */

import { storedZip } from './zip-file.ts';

type Block = string | { h: number; text: string } | { rows: string[][] } | { centred: string };

const W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main';
const R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
const PKG = 'http://schemas.openxmlformats.org/package/2006/relationships';

const escape = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

/** A paragraph's runs, the parts between `**` bold. */
const runs = (text: string) =>
	text
		.split('**')
		.map((part, i) => (part ? `<w:r>${i % 2 ? '<w:rPr><w:b/></w:rPr>' : ''}<w:t xml:space="preserve">${escape(part)}</w:t></w:r>` : ''))
		.join('');

function block(b: Block): string {
	if (typeof b === 'string') return `<w:p>${runs(b)}</w:p>`;
	if ('centred' in b) return `<w:p><w:pPr><w:jc w:val="center"/></w:pPr>${runs(b.centred)}</w:p>`;
	if ('h' in b) return `<w:p><w:pPr><w:outlineLvl w:val="${b.h - 1}"/></w:pPr>${runs(b.text)}</w:p>`;
	const row = (cells: string[]) => `<w:tr>${cells.map((c) => `<w:tc><w:p>${runs(c)}</w:p></w:tc>`).join('')}</w:tr>`;
	return `<w:tbl>${b.rows.map(row).join('')}</w:tbl><w:p/>`;
}

export function makeDocx(blocks: Block[]): Buffer {
	return storedZip([
		[
			'[Content_Types].xml',
			'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">' +
				'<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
				'<Default Extension="xml" ContentType="application/xml"/>' +
				'<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>' +
				'</Types>'
		],
		['_rels/.rels', `<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="${PKG}"><Relationship Id="rId1" Type="${R}/officeDocument" Target="word/document.xml"/></Relationships>`],
		['word/document.xml', `<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="${W}" xmlns:r="${R}"><w:body>${blocks.map(block).join('')}</w:body></w:document>`]
	]);
}
