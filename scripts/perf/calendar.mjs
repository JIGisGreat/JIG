/* `npm run perf -- calendar`: big `.ics` imports, 10,000 events and then 50,000, the most an import
   takes, each into a calendar of its own, and the 50,000 again over itself (nothing added), with
   `/api/health` asked every 100 ms meanwhile: the import's time, and the longest the engine took
   to answer anything else while it went and in the five seconds after, as what the change sets
   going settles (H197). The calendars are deleted afterwards, so they
   don't slow what's measured after. Engine only. */

import { authorization, engineCall as call } from '../scratch-env.mjs';

/** `n` events, a day apart from 2020 at 09:00 UTC, one in ten repeating weekly for a year, each
    with a description. */
export function bigIcs(n, tag) {
	const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//JIG//perf//EN'];
	const day = Date.UTC(2020, 0, 1, 9);
	const stamp = (t) => new Date(t).toISOString().replace(/[-:]/g, '').slice(0, 15) + 'Z';
	for (let i = 0; i < n; i++) {
		const start = day + Math.floor(i / 7) * 86_400_000 + (i % 7) * 3_600_000;
		lines.push('BEGIN:VEVENT', `UID:${tag}-${i}@perf`, `DTSTAMP:${stamp(day)}`, `DTSTART:${stamp(start)}`, `DTEND:${stamp(start + 1_800_000)}`);
		lines.push(`SUMMARY:Meeting ${i}`, `LOCATION:Room ${i % 40}`, `DESCRIPTION:${'Notes for the meeting. '.repeat(3)}`);
		if (i % 10 === 0) lines.push('RRULE:FREQ=WEEKLY;COUNT=52');
		lines.push('END:VEVENT');
	}
	lines.push('END:VCALENDAR');
	return lines.join('\r\n');
}

/** Run `fn` while asking `/api/health` every 100 ms: its time and the longest answer's. */
export async function whileAsking(engine, fn) {
	let longest = 0;
	let asked = 0;
	let going = true;
	const asking = (async () => {
		while (going) {
			const t = performance.now();
			await fetch(engine + '/api/health', { headers: authorization(engine) }).then((r) => r.text());
			longest = Math.max(longest, performance.now() - t);
			asked++;
			await new Promise((r) => setTimeout(r, 100));
		}
	})();
	const t = performance.now();
	const got = await fn();
	const ms = performance.now() - t;
	going = false;
	await asking;
	return { ms, longest, asked, got };
}

export async function calendarImports({ engine }) {
	const made = [];
	try {
		for (const n of [10_000, 50_000]) {
			const cal = await call(engine, 'POST', '/api/calendars', { name: `Perf ${n}` });
			made.push(cal.id);
			const text = bigIcs(n, `p${n}`);
			for (const again of [false, true]) {
				if (again && n !== 50_000) continue;
				const r = await whileAsking(engine, () => call(engine, 'POST', `/api/calendars/${cal.id}/import`, { text }));
				const label = `import ${n.toLocaleString('en-CA')} events${again ? ' again' : ''}`;
				console.log(`  ${label.padEnd(44)} ${r.ms.toFixed(0).padStart(6)} ms   longest health ${r.longest.toFixed(0)} ms (${r.asked} asked), added ${r.got.added}, changed ${r.got.changed}`);
				// What the change sets going (reminders planned again, JIG's things linked) settles.
				const after = await whileAsking(engine, () => new Promise((r) => setTimeout(r, 5000)));
				console.log(`  ${'  the five seconds after'.padEnd(44)} ${''.padStart(6)}      longest health ${after.longest.toFixed(0)} ms`);
			}
		}
	} finally {
		for (const id of made) await call(engine, 'DELETE', `/api/calendars/${id}?discard=true`).catch(() => {});
	}
}
