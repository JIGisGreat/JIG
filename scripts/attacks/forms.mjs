/* A published site's forms flooded, on the public server (docs/architecture/safeguards/automated-attacks.md#forms,
   docs/library/sites/forms.md#sending-a-form): a submission without its proof of work, too soon,
   with its trap filled, too big, sent twice; then each limit: per visitor (an IPv6 visitor's /64
   too), a peer that makes up X-Forwarded-For, the challenges an address asks for, one form's
   hundred an hour and a site's hundred visitors. The site is made through the API, and its page
   with forms written where publishing would leave it, so no browser is needed to draw it. */

import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { forwarded, proof, request, sleep } from './common.mjs';

const FIELDS = [{ name: 'message', kind: 'textarea' }];
const FORMS = ['contact', 'flood', 'visitors', 'spare'];

/** A site whose home has the forms above: its id. */
async function site(ctx) {
	const made = await ctx.call('POST', '/api/sites', { name: 'Flooded' });
	const data = (await ctx.call('GET', '/api/health')).paths.data;
	const file = join(data, 'sites', `${made.id}.json`);
	const doc = JSON.parse(readFileSync(file, 'utf8'));
	const forms = FORMS.map((id) => ({ id, name: id, fields: FIELDS }));
	doc.pages = [{ address: '/', layout: 'layout:flooded', title: 'Home', forms }];
	writeFileSync(file, JSON.stringify(doc));
	const folder = join(data, 'public', made.id);
	mkdirSync(folder, { recursive: true });
	writeFileSync(join(folder, 'index.html'), '<!doctype html><title>Home</title><p>Hello</p>');
	for (const end = Date.now() + 10_000; Date.now() < end; await sleep(250)) {
		const res = await request(`${ctx.public}/${made.id}/`).catch(() => null);
		if (res?.status === 200) return made.id;
	}
	throw new Error(`The public server didn't serve the site at ${ctx.public}`);
}

export async function forms(ctx) {
	const { report } = ctx;
	report.section('Form floods on a published site');
	const sid = await site(ctx);
	const at = `${ctx.public}/${sid}/_form`;
	/** A challenge, asked for as `who`; proved once it may be sent. */
	const challenge = async (who, from) => (await request(at, { headers: who ? forwarded(who) : {}, from })).json();
	/** Sent as `who`: whether it was taken (`sent`, `failed`, or the status). */
	const send = async (form, c, who, { nonce, extra = {}, from, message = 'Hello' } = {}) => {
		const fields = { _jig_form: form, _jig_page: '/', _jig_token: c.token, _jig_nonce: nonce ?? proof(c.token, c.bits), website: '', message, ...extra };
		const res = await request(at, { method: 'POST', form: fields, headers: who ? forwarded(who) : {}, from });
		const said = /#jig-(sent|failed)-/.exec(res.headers.location ?? '');
		return said ? said[1] : String(res.status);
	};
	/** A submission from each of `visitors` (one repeated sends as many), their challenges asked
	    for now and sent once they may be. */
	const sendAll = async (form, visitors, from) => {
		const asked = [];
		for (const who of visitors) asked.push([who, await challenge(who, from)]);
		await sleep(3100);
		const out = [];
		for (const [who, c] of asked) out.push(await send(form, c, who, { from }));
		return out;
	};
	const times = (who, n) => Array.from({ length: n }, () => who);
	const range = (n, address) => Array.from({ length: n }, (_, i) => address(i + 1));

	const one = '198.51.100.30';
	const c = await challenge(one);
	const tried = async (what, sent) => report.check(what, sent, sent === 'failed');
	await tried('A submission sent at once, before 3 seconds', await send('contact', c, one));
	await sleep(3100);
	await tried('A submission without its proof of work', await send('contact', c, one, { nonce: '1' }));
	await tried('A submission with its trap filled in', await send('contact', c, one, { extra: { website: 'http://spam.example' } }));
	await tried('A field past 10,000 characters', await send('contact', c, one, { message: 'x'.repeat(10_001) }));
	const big = await request(at, { method: 'POST', form: `message=${'x'.repeat(70_000)}`, headers: forwarded(one) });
	report.check('A body of 70 KB', `answered ${big.status}`, big.status === 413);
	const first = await send('contact', c, one);
	const again = await send('contact', c, one);
	report.check('A challenge used twice', `${first}, then ${again}`, first === 'sent' && again === 'failed');

	const visitor = await sendAll('contact', times(one, 5));
	const sixth = visitor.at(-1);
	report.check('6 submissions from one visitor in ten minutes', `${[first, ...visitor].join(', ')}`, visitor.slice(0, 4).every((s) => s === 'sent') && sixth === 'failed');
	const v6 = await sendAll('spare', range(6, (n) => `2001:db8:1:2::${n}`));
	report.check('6 submissions from six addresses of one IPv6 /64', v6.join(', '), v6.slice(0, 5).every((s) => s === 'sent') && v6[5] === 'failed');
	const spoofed = await sendAll('spare', range(6, (n) => `192.0.2.${n}`), '127.0.0.2');
	report.check('6 submissions from 127.0.0.2, each naming another address in X-Forwarded-For', spoofed.join(', '), spoofed[5] === 'failed');
	const asks = [];
	for (let n = 0; n < 61; n++) asks.push((await request(at, { headers: forwarded('198.51.100.31') })).status);
	report.check('61 challenges asked for by one address in a minute', `the 61st answered ${asks[60]}`, asks[59] === 200 && asks[60] === 429);

	if (ctx.quick) return report.check('One form’s and a site’s hourly limits', 'not tried (--quick)', null);
	// 20 visitors send five each to one form: its hundred; the 101st, from a 21st visitor, isn't taken.
	const flood = await sendAll('flood', [...range(20, (n) => `100.64.${n}.1`).flatMap((who) => times(who, 5)), '100.64.21.1']);
	const taken = flood.filter((s) => s === 'sent').length;
	report.check('101 submissions to one form from 21 visitors in an hour', `${taken} taken, the last ${flood.at(-1)}`, taken === 100 && flood.at(-1) === 'failed');
	// A hundred more visitors send one each: the site's hundred is reached among them.
	const visitors = await sendAll('visitors', range(100, (n) => `100.65.${n}.1`));
	report.check('A site’s visitors in an hour, one more than a hundred', `${visitors.filter((v) => v === 'sent').length} of ${visitors.length} more taken, the last ${visitors.at(-1)}`, visitors.at(-1) === 'failed');
	report.check('A site’s 1,000 a day and its 10,000 kept', 'not tried here: the engine’s tests do (test_forms.py)', null);
}
