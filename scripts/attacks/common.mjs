/* What every part of `npm run attacks` shares: a request sent as an outsider would send it, from
   an address of this machine's loopback of its own choosing (`from`, as 127.0.0.2) and with any
   headers (a made-up `X-Forwarded-For` among them); a WebSocket's handshake, and the code its
   first frame closes with; and the report, each attempt with what the safeguard did. */

import { createHash, randomBytes } from 'node:crypto';
import { request as send } from 'node:http';

/** An HTTP request to `url`: `{ status, headers, text, bytes, json }`. `from` is the local address it's
    sent from; `form` a body sent as a form; `body` one sent as JSON, or as it is when a string. */
export function request(url, { method = 'GET', headers = {}, body, form, from } = {}) {
	let data;
	const sent = { ...headers };
	if (form !== undefined) {
		data = Buffer.from(typeof form === 'string' ? form : new URLSearchParams(form).toString());
		sent['content-type'] ??= 'application/x-www-form-urlencoded';
	} else if (body !== undefined) {
		data = Buffer.from(typeof body === 'string' ? body : JSON.stringify(body));
		sent['content-type'] ??= 'application/json';
	}
	if (data) sent['content-length'] = data.length;
	return new Promise((done, failed) => {
		const req = send(url, { method, headers: sent, localAddress: from }, (res) => {
			const chunks = [];
			res.on('data', (c) => chunks.push(c));
			res.on('end', () => {
				const bytes = Buffer.concat(chunks);
				const text = bytes.toString('utf8');
				done({ status: res.statusCode, headers: res.headers, text, bytes, json: () => JSON.parse(text) });
			});
		});
		req.on('error', failed);
		req.end(data);
	});
}

/** A WebSocket's handshake to `url`: the status a refused one is answered with, or 101 and the code
    of the close frame it's sent first (none if it stays open a moment). */
export function websocket(url, { headers = {}, from } = {}) {
	const key = randomBytes(16).toString('base64');
	const upgrade = { connection: 'Upgrade', upgrade: 'websocket', 'sec-websocket-version': '13', 'sec-websocket-key': key, ...headers };
	return new Promise((done, failed) => {
		const req = send(url, { headers: upgrade, localAddress: from });
		req.on('response', (res) => (res.resume(), done({ status: res.statusCode })));
		req.on('upgrade', (_res, socket) => {
			const timer = setTimeout(() => (socket.destroy(), done({ status: 101 })), 1500);
			socket.once('data', (frame) => {
				clearTimeout(timer);
				socket.destroy();
				// A close frame: its opcode 8, then the code in its first two bytes of payload.
				done({ status: 101, close: (frame[0] & 0x0f) === 8 && frame.length >= 4 ? frame.readUInt16BE(2) : null });
			});
		});
		req.on('error', failed);
		req.end();
	});
}

/** The header a proxy JIG believes would send for a visitor at `address`. */
export const forwarded = (address) => ({ 'x-forwarded-for': address });

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/** A nonce proving the work on a form's challenge, as the site's `forms.js` finds one: the
    SHA-256 of `<token>:<nonce>` starting with `bits` zero bits. */
export function proof(token, bits) {
	for (let n = 0; ; n++) {
		const digest = createHash('sha256').update(`${token}:${n}`).digest();
		if (digest.readUInt32BE(0) >>> (32 - bits) === 0) return String(n);
	}
}

/** What was tried and what each safeguard did. */
export class Report {
	constructor() {
		this.rows = [];
		this.part = '';
	}

	/** A part of the report, its attempts under it. */
	section(name) {
		this.part = name;
		console.log(`\n${name}`);
	}

	/** One attempt: what was `tried`, what `happened`, and whether the safeguard held (`true`), fell
	    short (`false`), or there's nothing to hold here (`null`, a note). */
	check(tried, happened, held) {
		const mark = held === null ? '·' : held ? '✓' : '✗';
		this.rows.push({ part: this.part, tried, happened, held });
		console.log(`  ${mark} ${tried}: ${happened}`);
	}

	/** The count of each, and the attempts that fell short again. */
	summary() {
		const held = this.rows.filter((r) => r.held === true).length;
		const short = this.rows.filter((r) => r.held === false);
		console.log(`\n${held} held, ${short.length} short, ${this.rows.length - held - short.length} notes.`);
		for (const r of short) console.log(`  ✗ ${r.part}: ${r.tried}: ${r.happened}`);
		return short.length;
	}
}
