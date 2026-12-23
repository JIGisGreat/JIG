/* `npm run perf`'s Find Anything: the engine's search of what's been made
   (docs/architecture/operations/window.md#find-anything), which the command palette asks as the
   user types, with thousands of each kind and tens of thousands of files. */

import { authorization, engineCall as call } from '../scratch-env.mjs';
import { median } from './timing.mjs';

/** How many of each kind are seeded. */
const N = 2000;
/** And files, which Find Anything finds by name. */
const FILES = 20000;
const WORDS = ['garden', 'invoice', 'travel', 'report', 'kitchen', 'review', 'budget', 'meeting'];
const word = (i) => `${WORDS[i % WORDS.length]} ${WORDS[(i * 7 + 3) % WORDS.length]}`;
const stamp = (t) => new Date(t).toISOString().replace(/[-:]/g, '').replace(/\.\d+/, '');

/** Each of `n` calls, a few at a time. */
async function pool(n, one) {
	let next = 0;
	const worker = async () => {
		while (next < n) await one(next++);
	};
	await Promise.all(Array.from({ length: 8 }, worker));
}

/** `N` workflows, agents, layouts, prompts, tasks, chats, events and contacts, named from a few
    words so a search finds many. */
export async function findSeed(engine) {
	await pool(N, (i) => {
		const id = `find-${i}`;
		const root = { name: 'root', interface: { inputs: [], outputs: [] }, nodes: [], links: [], asset: { description: `About ${word(i + 1)}`, tags: [WORDS[i % 5]] } };
		return call(engine, 'PUT', `/api/workflows/${id}`, { id, name: `Workflow ${word(i)} ${i}`, root: 'root', groups: { root } });
	});
	await pool(N, (i) => call(engine, 'POST', '/api/agents', { name: `Agent ${word(i)} ${i}`, description: `Helps with ${word(i + 2)}` }));
	await pool(N, (i) => call(engine, 'POST', '/api/layouts', { name: `Widget ${word(i)} ${i}` }));
	await pool(N, (i) => call(engine, 'POST', '/api/prompts', { name: `Prompt ${word(i)} ${i}`, template: 'Hi' }));
	await call(engine, 'POST', '/api/tasks', Array.from({ length: N }, (_, i) => ({ title: `Task ${word(i)} ${i}`, notes: 'Some notes about it. '.repeat(10), tags: WORDS[i % 3] })));
	await pool(N, (i) => call(engine, 'POST', '/api/chats', { agent: 'assistant', title: `Chat about ${word(i)} ${i}` }));
	const cal = await call(engine, 'POST', '/api/calendars', { name: 'Find' });
	const now = Date.now();
	const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//JIG//perf//EN'];
	for (let i = 0; i < N; i++) {
		const start = now + i * 3_600_000;
		lines.push('BEGIN:VEVENT', `UID:find${i}@perf`, `DTSTAMP:${stamp(now)}`, `DTSTART:${stamp(start)}`, `DTEND:${stamp(start + 3_600_000)}`, `SUMMARY:Event ${word(i)} ${i}`, `LOCATION:Room ${i % 40}`, 'END:VEVENT');
	}
	lines.push('END:VCALENDAR');
	await call(engine, 'POST', `/api/calendars/${cal.id}/import`, { text: lines.join('\r\n') });
	const book = await call(engine, 'POST', '/api/address-books', { name: 'Find' });
	const cards = Array.from({ length: N }, (_, i) =>
		['BEGIN:VCARD', 'VERSION:4.0', `UID:find${i}@perf`, `FN:Person ${i} ${WORDS[i % 8]}`, `N:${WORDS[i % 8]};Person ${i};;;`, `ORG:${WORDS[(i + 3) % 8]} Ltd`, `EMAIL:p${i}@example.com`, 'END:VCARD'].join('\r\n')
	);
	await call(engine, 'POST', `/api/address-books/${book.id}/import`, { text: cards.join('\r\n') });
	// FILES files in folders of 100, three deep, in the files folder.
	await pool(FILES, (i) => {
		const f = Math.floor(i / 100);
		const path = `found/${WORDS[f % 8]} ${f % 10}/${WORDS[(f >> 3) % 8]} ${f}/${word(i)} ${i}.md`;
		return call(engine, 'PUT', '/api/files/text', { path, text: 'x', overwrite: true });
	});
	return `${N.toLocaleString('en-CA')} each of workflows, agents, layouts, prompts, tasks, chats, events and contacts, and ${FILES.toLocaleString('en-CA')} files`;
}

/** Searches as the palette asks them: a word, two, a typo, initials, one letter, and nothing. */
export async function find({ engine }) {
	const time = async (q, kinds = '') => {
		const t = performance.now();
		const res = await fetch(`${engine}/api/search?${new URLSearchParams(kinds ? { q, kinds } : { q })}`, { headers: authorization(engine) });
		if (!res.ok) throw new Error(`GET /api/search: ${res.status}`);
		const body = await res.json();
		return [performance.now() - t, body.results.length];
	};
	const first = await time('garden');
	console.log(`  first search, nothing read yet: ${first[0].toFixed(0)} ms`);
	for (const q of ['garden', 'garden budget', 'gardne', 'tb', 'g', 'meeting 1234', '']) {
		const [, n] = await time(q);
		await median(`“${q}” (${n} results)`, 7, async () => (await time(q))[0]);
	}
	// Files alone: their names kept, so as quick the second time as the hundredth.
	for (const q of ['garden', 'gardne', 'report 1234']) {
		const [, n] = await time(q, 'file');
		await median(`file: “${q}” (${n} results)`, 7, async () => (await time(q, 'file'))[0]);
	}
}
