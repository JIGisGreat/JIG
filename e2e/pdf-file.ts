/* A small PDF made by hand for the browser suite: Letter pages of Helvetica lines, one list of
   lines a page, and bookmarks if given, each going to a page (from 1) with those under it. Text
   is ASCII, its brackets and backslashes escaped. Links if given, over a page's first line: to
   another page (from 1), or to a web address. */

export interface Bookmark {
	title: string;
	page: number;
	under?: Bookmark[];
}

const escaped = (s: string) => s.replace(/[\\()]/g, '\\$&');

export interface Link {
	on: number;
	to?: number;
	url?: string;
}

export function makePdf(pages: string[][], bookmarks: Bookmark[] = [], links: Link[] = []): Buffer {
	const objects: string[] = [];
	const add = (body: string) => objects.push(body) - 1 + 1; // its number, from 1
	add('<< /Type /Catalog /Pages 2 0 R >>');
	add(''); // the pages, filled in once their numbers are known
	const font = add('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>');
	const kids: number[] = [];
	for (const lines of pages) {
		const text = lines
			.map((line, i) => `BT /F1 18 Tf 72 ${720 - i * 28} Td (${escaped(line)}) Tj ET`)
			.join('\n');
		const content = add(`<< /Length ${text.length} >>\nstream\n${text}\nendstream`);
		kids.push(add(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 ${font} 0 R >> >> /Contents ${content} 0 R >>`));
	}
	const annots = new Map<number, number[]>();
	for (const l of links) {
		const action = l.to ? `/Dest [${kids[l.to - 1]} 0 R /XYZ 0 792 null]` : `/A << /S /URI /URI (${escaped(l.url ?? '')}) >>`;
		const n = add(`<< /Type /Annot /Subtype /Link /Rect [72 712 400 740] /Border [0 0 0] ${action} >>`);
		annots.set(l.on, [...(annots.get(l.on) ?? []), n]);
	}
	for (const [on, list] of annots) {
		const k = kids[on - 1] - 1;
		objects[k] = objects[k].replace(/ >>$/, ` /Annots [${list.map((n) => `${n} 0 R`).join(' ')}] >>`);
	}
	if (bookmarks.length) {
		const root = add('');
		/** The items of one level, under `parent`, linked to each other; their numbers. */
		const level = (items: Bookmark[], parent: number): number[] => {
			const nums = items.map(() => add(''));
			items.forEach((b, i) => {
				const inner = b.under?.length ? level(b.under, nums[i]) : [];
				const links = [
					i > 0 ? `/Prev ${nums[i - 1]} 0 R` : '',
					i < nums.length - 1 ? `/Next ${nums[i + 1]} 0 R` : '',
					inner.length ? `/First ${inner[0]} 0 R /Last ${inner[inner.length - 1]} 0 R /Count ${inner.length}` : ''
				].join(' ');
				objects[nums[i] - 1] = `<< /Title (${escaped(b.title)}) /Parent ${parent} 0 R /Dest [${kids[b.page - 1]} 0 R /XYZ 0 792 null] ${links} >>`;
			});
			return nums;
		};
		const top = level(bookmarks, root);
		objects[root - 1] = `<< /Type /Outlines /First ${top[0]} 0 R /Last ${top[top.length - 1]} 0 R /Count ${top.length} >>`;
		objects[0] = `<< /Type /Catalog /Pages 2 0 R /Outlines ${root} 0 R >>`;
	}
	objects[1] = `<< /Type /Pages /Kids [${kids.map((k) => `${k} 0 R`).join(' ')}] /Count ${kids.length} >>`;
	let out = '%PDF-1.4\n';
	const offsets: number[] = [];
	objects.forEach((body, i) => {
		offsets.push(out.length);
		out += `${i + 1} 0 obj\n${body}\nendobj\n`;
	});
	const xref = out.length;
	out += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
	for (const at of offsets) out += `${String(at).padStart(10, '0')} 00000 n \n`;
	out += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
	return Buffer.from(out, 'latin1');
}
