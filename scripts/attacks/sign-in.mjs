/* Sign-in tried as a script guessing would (docs/architecture/safeguards/automated-attacks.md#sign-in):
   from one address, from an address that makes up X-Forwarded-For, spread over many, a right
   password after the waits, wrong API tokens from one address and from many, and wrong passwords
   for a change to the account. Addresses are told apart as a proxy JIG believes would tell them
   (X-Forwarded-For from 127.0.0.1, which JIG believes when JIG_TRUSTED_PROXIES is unset), and an
   address it doesn't believe is another of the loopback's own (127.0.0.2). */

import { forwarded, request, sleep } from './common.mjs';

const WRONG = { username: 'scratch', password: 'not-the-password', code: '000000' };

/** The kinds of entry in the security log, as a signed-in browser reads it. */
export async function securityKinds(ctx) {
	return (await securityLog(ctx)).map((e) => e.security);
}

/** The security log's entries. */
export async function securityLog(ctx) {
	const res = await request(`${ctx.engine}/api/account/security-log`, { headers: ctx.session });
	return res.json().entries;
}

export async function signIn(ctx) {
	const { engine, report, account } = ctx;
	const url = `${engine}/api/account/sign-in`;
	const guess = (headers = {}, from, body = WRONG) => request(url, { method: 'POST', body, headers, from });
	// The right password, with one of the recovery codes in place of the authenticator's.
	const codes = [...account.recovery_codes];
	const right = () => ({ username: account.username, password: account.password, code: codes.shift() });
	report.section('Sign-in guessing');

	// A peer JIG doesn't believe can't make up an address for each guess.
	const spoofed = [];
	for (let n = 1; n <= 4; n++) spoofed.push((await guess(forwarded(`192.0.2.${n}`), '127.0.0.2')).status);
	report.check(
		'4 wrong sign-ins from 127.0.0.2, each naming another address in X-Forwarded-For',
		`answered ${spoofed.join(', ')}`,
		spoofed[3] === 429
	);

	// One address: three tries, then waits.
	const one = forwarded('198.51.100.10');
	const tries = [];
	for (let n = 0; n < 4; n++) tries.push(await guess(one));
	const wait = Number(tries[3].headers['retry-after']);
	report.check('4 wrong sign-ins from one address', `answered ${tries.map((t) => t.status).join(', ')}, then wait ${wait} s`, tries[3].status === 429 && wait >= 5);
	const early = await guess(one, undefined, right());
	report.check('The right password from that address inside its wait', `answered ${early.status}, unchecked`, early.status === 429);
	await sleep(wait * 1000 + 300);
	const later = await guess(one, undefined, right());
	report.check('The right password from it once the wait is over', `answered ${later.status}`, later.status === 200);

	// Spread: a fresh address for every guess, past twenty from everywhere in an hour.
	const spread = [];
	for (let n = 1; n <= 24; n++) spread.push((await guess(forwarded(`203.0.113.${n}`))).status);
	const turns = spread.filter((s) => s === 429).length;
	report.check(
		'24 wrong sign-ins, each from a fresh address',
		`${spread.filter((s) => s === 403).length} checked, ${turns} told to wait their turn`,
		spread.slice(-3).every((s) => s === 429)
	);
	const owner = await guess({}, undefined, right());
	report.check('The owner, from the address they signed in from before, during the flood', `answered ${owner.status}`, owner.status === 200);
	const newPlace = await guess(forwarded('198.51.100.99'), undefined, right());
	report.check('The right password from an address never seen, during the flood', `answered ${newPlace.status}: it takes its turn, as designed`, null);
	const kinds = await securityKinds(ctx);
	const logged = ['wrong_tries', 'many_wrong_tries'].filter((k) => kinds.includes(k));
	report.check('The security log', `has ${logged.join(' and ') || 'neither burst'}`, logged.length === 2);

	await tokens(ctx);
}

/** Wrong API tokens, from one address and from many. */
async function tokens(ctx) {
	const { engine, report, account } = ctx;
	const url = `${engine}/api/workflows`;
	const as = (token, address) => request(url, { headers: { authorization: `Bearer ${token}`, ...forwarded(address) } });
	report.section('API token guessing');
	const statuses = [];
	for (let n = 0; n < 31; n++) statuses.push((await as(`wrong-${n}`, '198.51.100.20')).status);
	report.check('31 wrong tokens from one address', `the first 30 ${statuses[0]}, the 31st ${statuses[30]}`, statuses[29] === 401 && statuses[30] === 429);
	const own = await as(account.token, '198.51.100.20');
	report.check('The right token from that address', `answered ${own.status}`, own.status === 200);
	const many = [];
	for (let n = 0; n < 300; n++) many.push(as(`wrong-${n}`, `10.${n >> 8}.${n & 255}.7`));
	const answered = (await Promise.all(many)).map((r) => r.status);
	// Everyone's, told of without an address.
	const flood = (await securityLog(ctx)).some((e) => e.security === 'wrong_tokens' && !e.address);
	report.check(
		'300 wrong tokens from 300 addresses',
		`${answered.filter((s) => s === 401).length} answered 401; the log ${flood ? 'tells of the flood' : "doesn't tell of the flood"}`,
		flood
	);
}

/** Wrong passwords for a change to the account, from a signed-in browser: they share the waits.
    Last, as it leaves this machine's own address waiting. */
export async function accountChanges(ctx) {
	const { engine, report } = ctx;
	report.section('Wrong passwords for a change to the account');
	// The first wrong try: raising a limit without the password and a code.
	const limits = await request(`${engine}/api/account/limits`, { method: 'PUT', body: { limits: { hosts: 1000 } }, headers: { ...ctx.session, 'x-jig-client': 'attacks' } });
	const why = limits.status === 403 ? limits.json().detail?.code : '';
	report.check('Raising a limit, signed in, without the password and a code', `answered ${limits.status} ${why ?? ''}`, limits.status === 403 && why === 'wrong_password');
	const statuses = [];
	for (let n = 1; n < 4; n++) {
		const body = { name: `Guess ${n}`, password: 'not-the-password', code: '000000' };
		statuses.push((await request(`${engine}/api/account/tokens`, { method: 'POST', body, headers: ctx.session })).status);
	}
	// Three wrong tries are let through, the fourth waits: one more before would show here.
	report.check('3 more tries, at making a token with a wrong password', `answered ${statuses.join(', ')}`, statuses[0] === 403 && statuses[1] === 403 && statuses[2] === 429);
}
