/* `npm run perf -- deletes`: a calendar of 50,000 events and an address book of 50,000 contacts,
   each the most an import takes, deleted, the deletion undone and redone and undone again as the
   editor asks them, with `/api/health` asked every 100 ms meanwhile: each one's time and the
   longest the engine took to answer anything else. The two are deleted afterwards. Engine only. */

import { engineCall as call } from '../scratch-env.mjs';
import { bigIcs, whileAsking } from './calendar.mjs';

const N = 50_000;

/** `n` contacts as one vCard file, each with notes. */
function bigVcf(n) {
	const cards = [];
	for (let i = 0; i < n; i++) {
		cards.push(['BEGIN:VCARD', 'VERSION:4.0', `UID:d${i}@perf`, `FN:Person ${i}`, `N:${i};Person;;;`, `EMAIL:d${i}@example.com`, `NOTE:${'Some notes. '.repeat(10)}`, 'END:VCARD'].join('\r\n'));
	}
	return cards.join('\r\n');
}

async function steps(engine, label, base, fields, text, count) {
	const made = await call(engine, 'POST', base, fields);
	const url = `${base}/${made.id}`;
	try {
		await call(engine, 'POST', `${url}/import`, { text });
		const say = (what, r) => console.log(`  ${`${label}: ${what}`.padEnd(44)} ${r.ms.toFixed(0).padStart(6)} ms   longest health ${r.longest.toFixed(0)} ms (${r.asked} asked)`);
		say('delete', await whileAsking(engine, () => call(engine, 'DELETE', url)));
		const again = () => call(engine, 'POST', base, { ...fields, id: made.id });
		let r = await whileAsking(engine, again);
		say(`undo (${count(r.got)} back)`, r);
		say('redo', await whileAsking(engine, () => call(engine, 'DELETE', url)));
		r = await whileAsking(engine, again);
		say(`undo again (${count(r.got)} back)`, r);
	} finally {
		await call(engine, 'DELETE', `${url}?discard=true`).catch(() => {});
	}
}

export async function deletes({ engine }) {
	await steps(engine, `calendar of ${N.toLocaleString('en-CA')}`, '/api/calendars', { name: 'Perf Deleted' }, bigIcs(N, 'del'), (g) => g.events);
	await steps(engine, `address book of ${N.toLocaleString('en-CA')}`, '/api/address-books', { name: 'Perf Deleted' }, bigVcf(N), (g) => g.contacts);
}
