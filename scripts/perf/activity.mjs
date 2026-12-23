/* `npm run perf`'s Activity: what the Contact editor asks the engine for a contact's mail and
   events (docs/editors/contact.md#layout), with years of both. */

import { spawn } from 'node:child_process';
import { createInterface } from 'node:readline';
import { authorization, engineCall as call } from '../scratch-env.mjs';
import { median } from './timing.mjs';

/** Mail and events seeded. */
const MESSAGES = 20000;
const EVENTS = 3000;
/** Who the measurement asks about: half the mail is from her (`serve_mail.py`'s senders). */
const ANA = 'ana@example.com';
const DAY = 86_400_000;

const stamp = (t) => new Date(t).toISOString().replace(/[-:]/g, '').replace(/\.\d+/, '');
const day = (t) => new Date(t).toISOString().slice(0, 10);

/** The test IMAP server with an Inbox of `MESSAGES`, synced into the account Work, then
    stopped: what's synced stays in the engine's index. */
async function mail(engine) {
	const child = spawn('uv', ['run', '--project', 'engine', 'python', '-I', 'engine/tests/serve_mail.py', String(MESSAGES)]);
	child.stderr.on('data', (d) => process.stderr.write(d));
	try {
		const line = await new Promise((resolve, reject) => {
			createInterface({ input: child.stdout }).once('line', resolve);
			child.once('exit', (code) => reject(new Error(`the mail server stopped (${code})`)));
		});
		const { url } = JSON.parse(line);
		await call(engine, 'PUT', '/api/environment/WORK_PASSWORD', { value: 'pw', secret: true });
		await call(engine, 'POST', '/api/accounts', { kind: 'standard', email: '', name: 'Work' });
		await call(engine, 'PATCH', '/api/accounts/work', { email: 'me@example.com', uses: ['mail'], imap: url, smtp: 'smtp://127.0.0.1:1' });
		await call(engine, 'POST', '/api/mail-folders/sync', {});
	} finally {
		child.stdin.end();
	}
}

/** A calendar of `EVENTS` events over three years, one in ten with her, and a meeting with her
    every day of them. */
async function events(engine) {
	const cal = await call(engine, 'POST', '/api/calendars', { name: 'Busy' });
	const now = Date.now();
	const first = now - 2 * 365 * DAY;
	const vevent = (uid, start, extra) =>
		['BEGIN:VEVENT', `UID:${uid}`, `DTSTAMP:${stamp(now)}`, `DTSTART:${stamp(start)}`, `DTEND:${stamp(start + 3_600_000)}`, ...extra, 'END:VEVENT'];
	const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//JIG//perf//EN'];
	lines.push(...vevent('daily@perf', first, ['SUMMARY:Stand-up', 'RRULE:FREQ=DAILY', `ATTENDEE;CN=Ana Lima:mailto:${ANA}`]));
	for (let i = 0; i < EVENTS; i++) {
		const start = first + Math.floor((i / EVENTS) * 3 * 365) * DAY + 14 * 3_600_000;
		lines.push(...vevent(`e${i}@perf`, start, [`SUMMARY:Meeting ${i}`, ...(i % 10 ? [] : [`ATTENDEE:mailto:${ANA}`])]));
	}
	lines.push('END:VCALENDAR');
	await call(engine, 'POST', `/api/calendars/${cal.id}/import`, { text: lines.join('\r\n') });
}

/** Both. */
export async function activitySeed(engine) {
	await mail(engine);
	await events(engine);
	return `${MESSAGES.toLocaleString('en-CA')} messages, ${EVENTS.toLocaleString('en-CA')} events and a daily series over three years`;
}

/** Her latest mail, and her events coming and past, as the Contact editor's Activity asks. */
export async function activity({ engine }) {
	const time = async (path) => {
		const t = performance.now();
		const res = await fetch(engine + path, { headers: authorization(engine) });
		if (!res.ok) throw new Error(`GET ${path}: ${res.status}`);
		const body = await res.text();
		return [performance.now() - t, body.length];
	};
	const timed = async (label, path) => {
		const [, size] = await time(path);
		await median(`${label} (${Math.round(size / 1024)} kB)`, 7, async () => (await time(path))[0]);
	};
	const now = Date.now();
	const ask = (start, end, occurrences) => `/api/calendar-events?${new URLSearchParams({ attendee: ANA, start, end, occurrences })}`;
	await timed(`her latest mail (${MESSAGES.toLocaleString('en-CA')} messages)`, `/api/mail?${new URLSearchParams({ address: ANA, limit: '8' })}`);
	await timed('her coming events (a year)', ask(day(now), day(now + 365 * DAY), 'first'));
	await timed('her past events (two years)', ask(day(now - 730 * DAY), day(now), 'last'));
}
