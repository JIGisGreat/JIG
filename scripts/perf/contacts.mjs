/* `npm run perf -- contacts`: 50,000 contacts, the most an address book takes (H186), listed by
   the engine a page at a time (H194): a first page, one deep in the list, a search, a group, the
   address books' counts, Birthdays in the agenda, the Contacts editor's order and a page of its
   contacts by id; then the Contacts editor opened on them, scrolled to the end, searched and
   showing a group. Seeded last with Find Anything's, so they don't slow the rest. */

import { authorization, engineCall as call } from '../scratch-env.mjs';
import { act, median } from './timing.mjs';
import { switchArea } from './app.mjs';

const N = 50000;
const FIRST = ['Ana', 'Élise', 'bob', 'Zoë', 'Kofi', 'Émile', 'eve', 'Liam', 'Noah', 'Olivia', 'Mia', 'Chen', 'Priya', 'Ömer', 'jean'];
const LAST = ['Lima', 'Gagnon', 'Smith', 'Roy', 'Mensah', 'Ng', 'Tremblay', 'Côté', 'Singh', 'Wong'];
const ORGS = ['Acme', 'Globex', 'Initech', '', 'Umbrella', 'Hooli'];
const GROUPS = ['Family', 'Friends', 'Work', 'Club'];

/** `N` contacts in the address book Big, imported as one file: one in seven in a group, one in
    five with a birthday, each with notes. */
export async function contactsSeed(engine) {
	const book = await call(engine, 'POST', '/api/address-books', { name: 'Big' });
	const cards = [];
	for (let i = 0; i < N; i++) {
		const [first, last, org] = [FIRST[(i * 7) % FIRST.length], LAST[(i * 3) % LAST.length], ORGS[i % ORGS.length]];
		const lines = ['BEGIN:VCARD', 'VERSION:4.0', `UID:c${i}@perf`, `FN:${first} ${last} ${i}`, `N:${last};${first};;;`, `EMAIL:p${i}@example.com`, `TEL:+1 416 555 ${String(i).padStart(5, '0')}`];
		if (org) lines.push(`ORG:${org}`);
		if (i % 7 === 0) lines.push(`CATEGORIES:${GROUPS[i % 4]}`);
		if (i % 5 === 0) lines.push(`BDAY:19${50 + (i % 50)}-${String(1 + (i % 12)).padStart(2, '0')}-${String(1 + (i % 28)).padStart(2, '0')}`);
		lines.push(`NOTE:${'Some notes. '.repeat(10)}`, 'END:VCARD');
		cards.push(lines.join('\r\n'));
	}
	await call(engine, 'POST', `/api/address-books/${book.id}/import`, { text: cards.join('\r\n') });
	return `${N.toLocaleString('en-CA')} contacts`;
}

export async function contacts({ page, engine }) {
	const time = async (path) => {
		const t = performance.now();
		const res = await fetch(engine + path, { headers: authorization(engine) });
		if (!res.ok) throw new Error(`GET ${path}: ${res.status}`);
		return [performance.now() - t, await res.json()];
	};
	const timed = async (label, path) => {
		await time(path);
		await median(label, 5, async () => (await time(path))[0]);
	};
	const n = N.toLocaleString('en-CA');
	await timed(`a first page of 50 (of ${n})`, '/api/contacts?limit=50');
	await timed('a page of 100 halfway down', `/api/contacts?limit=100&offset=${N / 2}`);
	await timed('a search, its closest 50', '/api/contacts?search=gagnon&limit=50');
	await timed('a group, its first 50', '/api/contacts?group=Family&limit=50');
	await timed('the address books and their counts', '/api/address-books');
	await timed('the agenda for a month (Birthdays)', '/api/agenda?start=2027-03-01&end=2027-03-31');
	await timed('the editor\'s order, every contact', '/api/contact-order');
	await timed('the editor\'s order, a search', '/api/contact-order?search=gagnon');
	await timed('the editor\'s order, a group', '/api/contact-order?group=Family');
	const [, { order }] = await time('/api/contact-order');
	const ids = new URLSearchParams(order.slice(N / 2, N / 2 + 100).map(([id]) => ['ids', id]));
	await timed('100 of its contacts by id', `/api/contacts-by-id?${ids}`);

	// Each until every contact shown is listed (the order's come) and the rows in view are drawn
	// with their contacts (an email address in the first).
	const ordered = () => page.waitForResponse((r) => r.url().includes('/api/contact-order'), { timeout: 60_000 });
	const drawn = () => page.waitForFunction(() => document.querySelector('.cr-row .cr-cell')?.textContent?.includes('@'));
	const listed = async (fn) => {
		const order = ordered();
		await fn();
		await order;
		await drawn();
	};
	let first = 0;
	const t = performance.now();
	await act(page, `switch area to Contacts (${n})`, () =>
		listed(async () => {
			await switchArea(page, 'Node Editor', 'Contacts');
			await drawn();
			first = performance.now() - t;
		})
	);
	console.log(`  ${'  its first rows drawn'.padEnd(44)} after ${first.toFixed(0).padStart(5)} ms`);
	await act(page, 'scroll the list to its end', async () => {
		await page.evaluate(() => {
			const list = document.querySelector('.cr');
			if (list) list.scrollTop = list.scrollHeight;
		});
		await page.waitForTimeout(300);
		await page.evaluate(() => {
			const list = document.querySelector('.cr');
			if (list) list.scrollTop = list.scrollHeight;
		});
		await page.waitForFunction(() => [...document.querySelectorAll('.cr-row .cr-cell')].some((c) => c.textContent?.includes('@')));
	});
	const search = page.getByRole('searchbox', { name: 'Search contacts' });
	await act(page, 'search for a name', () => listed(() => search.fill('gagnon')));
	await act(page, 'clear the search', () => listed(() => search.fill('')));
	await act(page, 'show a group', () => listed(() => page.locator('.ab-row', { hasText: 'Family' }).first().click()));
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Contacts', 'Node Editor'));
}
