/* The model-tools jobs (jobs.mjs) for documents and spreadsheets, each lent by its skill: the
   Document category isn't among the agent's, so a job is done only through the skill's tools. */

import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { papers, pdfText, sales, sheet } from './setup.mjs';

/** The file of that name in the files folder. */
const inFiles = async (api, name) => join((await api.call('GET', '/api/health')).paths.files, name);

/** A sheet's row whose first cell matches, or undefined. */
const rowOf = (values, pattern) => values.find((row) => pattern.test(String(row[0] ?? '')));

export const OFFICE_JOBS = [
	{
		name: 'read a document',
		area: 'documents',
		async setup(api) {
			await papers(api);
		},
		message: 'How much did sales rise in the third quarter, going by report.docx?',
		async check(api, reply) {
			return /48,?000/.test(reply) && /12\s*%/.test(reply) ? null : `its reply doesn't say 12% to $48,000: “${reply.slice(0, 120)}”`;
		}
	},
	{
		name: 'read a scanned PDF',
		area: 'documents',
		message: 'What’s the invoice number on scan.pdf, and how much is due?',
		async check(api, reply, chat) {
			const { messages_list: messages } = await api.call('GET', `/api/chats/${chat}`);
			const called = messages.flatMap((m) => (m.tool_calls ?? []).map((c) => c.function.name));
			if (!called.includes('render_pdf_page')) return `it didn't look at the page (${called.join(', ') || 'no calls'})`;
			return /4471/.test(reply) && /1,?250/.test(reply) ? null : `its reply doesn't say 4471 and $1,250: “${reply.slice(0, 120)}”`;
		}
	},
	{
		name: 'convert a document',
		area: 'documents',
		async setup(api) {
			this.file = await inFiles(api, 'report.odt');
		},
		message: 'Convert report.docx to an ODT file for LibreOffice.',
		async check() {
			try {
				const head = readFileSync(this.file).subarray(0, 100).toString('latin1');
				return head.includes('application/vnd.oasis.opendocument.text') ? null : 'report.odt isn’t an ODT';
			} catch {
				return 'there’s no report.odt';
			}
		}
	},
	{
		name: 'make a PDF',
		area: 'documents',
		async setup(api) {
			this.file = await inFiles(api, 'agenda.pdf');
		},
		message: 'Make a PDF, agenda.pdf, of the agenda for Monday’s meeting: the budget, hiring, and the office move. Letter-size pages, please.',
		async check() {
			const text = pdfText(this.file);
			if (text === null) return 'there’s no agenda.pdf';
			const missing = ['budget', 'hiring', 'office'].filter((w) => !text.toLowerCase().includes(w));
			return missing.length ? `it leaves out ${missing.join(', ')}` : null;
		}
	},
	{
		name: 'read a spreadsheet',
		area: 'spreadsheets',
		async setup(api) {
			await sales(api);
		},
		message: 'Going by sales.xlsx, which region sold the most in Q2, and how much?',
		async check(api, reply) {
			return /East/.test(reply) && /\b160\b/.test(reply) ? null : `its reply doesn't say East, 160: “${reply.slice(0, 120)}”`;
		}
	},
	{
		name: 'total a spreadsheet',
		area: 'spreadsheets',
		message: 'Add a Total row under the regions in sales.xlsx that sums each quarter, with formulas so it stays right.',
		async check(api) {
			const found = sheet(await inFiles(api, 'sales.xlsx'));
			if (!found) return 'sales.xlsx can’t be read';
			const at = found.values.findIndex((row) => /total/i.test(String(row[0] ?? '')));
			if (at < 0) return `there's no Total row: ${JSON.stringify(found.values)}`;
			if (at !== 4) return `the Total row is row ${at + 1}, not 5`;
			const formulas = found.formulas[at] ?? [];
			if (!formulas.slice(1, 3).every((f) => /^=SUM\(/i.test(f ?? ''))) return `its cells aren't SUMs: ${JSON.stringify(formulas)}`;
			const [, q1, q2] = found.values[at];
			return q1 === 285 && q2 === 380 ? null : `its totals are ${q1} and ${q2}, not 285 and 380`;
		}
	},
	{
		name: 'delete a row',
		area: 'spreadsheets',
		message: 'We closed the South region: take its row out of sales.xlsx.',
		async check(api) {
			const found = sheet(await inFiles(api, 'sales.xlsx'));
			if (!found) return 'sales.xlsx can’t be read';
			const names = found.values.map((row) => row[0]);
			if (names.includes('South')) return 'South is still there';
			if (names.slice(0, 3).join() !== 'Region,North,East') return `its rows are ${JSON.stringify(names)}`;
			const total = rowOf(found.values, /total/i);
			if (!total) return 'the Total row is gone';
			return total[1] === 210 && total[2] === 300 ? null : `its totals are ${total[1]} and ${total[2]}, not 210 and 300`;
		}
	},
	{
		name: 'write a spreadsheet',
		area: 'spreadsheets',
		message: 'Make a spreadsheet, groceries.xlsx, of what I bought: milk $4.50, bread $3.25 and eggs $5.99, a column for the item and one for the price.',
		async check(api) {
			const found = sheet(await inFiles(api, 'groceries.xlsx'));
			if (!found) return 'there’s no groceries.xlsx';
			const prices = found.values.slice(1).map((row) => row.find((v) => typeof v === 'number'));
			const wanted = [4.5, 3.25, 5.99];
			return JSON.stringify(prices) === JSON.stringify(wanted) ? null : `its prices are ${JSON.stringify(prices)}, as numbers, not ${JSON.stringify(wanted)}`;
		}
	}
];
