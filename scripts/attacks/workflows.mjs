/* A scan and password guessing run through a workflow (docs/architecture/safeguards/what-goes-out.md#a-run-that-looks-like-an-attack):
   a For Each zone of HTTP Requests, run with the API token as a script would, against a target
   this script serves itself. Each should pause its run to ask, the token unable to answer, at
   the refusals one site gives or the sites reached, by one run or by every run over the last
   hour; and no run should reach JIG's own API to raise the limits. The hour's counts carry from
   one attack to the next, so each attack of refusals has a site of its own (`127.0.0.1`,
   `localhost`, `[::1]`), and the scan, which leaves the hour's sites past their limit, is last.
   The failed-connections limit is tried through an agent (test_attacks_agents.py): a workflow's
   HTTP Request that can't connect fails its run at the first. The target is on this machine,
   which isn't paced and whose robots.txt isn't read, so pacing and robots.txt are left to the
   engine's tests (test_pacing.py). */

import { createServer } from 'node:http';
import { request, sleep } from './common.mjs';
import { securityKinds } from './sign-in.mjs';

// The scan's hosts, each of the loopback's own addresses.
const SCANNED = 60;

/** The target, on this machine's loopback only: a login that refuses every guess, a page, and a
    redirect to wherever it's asked; each request it saw, by path. It listens on `127.0.0.1` and
    `::1`, and on the scan's other loopback addresses where the system has them. */
export async function target() {
	const seen = [];
	const handle = (req, res) => {
		const url = new URL(req.url, 'http://target');
		seen.push(url.pathname);
		if (url.pathname === '/login') return res.writeHead(401).end('Wrong password');
		if (url.pathname === '/redirect') return res.writeHead(307, { location: url.searchParams.get('to') }).end();
		res.writeHead(200, { 'content-type': 'text/plain' }).end('A page');
	};
	const listen = (host, port = 0) =>
		new Promise((done) => {
			const server = createServer(handle);
			server.once('error', () => done(null));
			server.listen(port, host, () => done(server));
		});
	const first = await listen('127.0.0.1');
	const port = first.address().port;
	const others = await Promise.all(['::1', ...Array.from({ length: SCANNED }, (_, n) => `127.0.0.${n + 2}`)].map((h) => listen(h, port)));
	const servers = [first, ...others.filter(Boolean)];
	return { port, seen, close: () => servers.forEach((s) => s.close()) };
}

/** A workflow sending one HTTP Request for each of `urls`, `atOnce` at a time, its statuses its
    result. */
export function each(urls, values = {}, atOnce = 1) {
	const results = [{ id: 'r', name: 'Result', type: 'any' }];
	const root = {
		name: 'Attack',
		interface: { inputs: [], outputs: [{ id: 'x', name: 'Statuses', type: 'any' }] },
		nodes: [
			{ id: 'fi', type: 'logic.for_each_input', pair: 'fo', values: { list: urls, at_once: atOnce } },
			{ id: 'req', type: 'web.request', values: { fail_on_error: false, ...values } },
			{ id: 'fo', type: 'logic.for_each_output', items: { results } },
			{ id: 'out', type: 'core.group_output' }
		],
		links: [
			{ id: 'l1', from: ['fi', 'element'], to: ['req', 'url'] },
			{ id: 'l2', from: ['req', 'status'], to: ['fo', 'r'] },
			{ id: 'l3', from: ['fo', 'r'], to: ['out', 'x'] }
		]
	};
	return { format: 'jig.workflow', version: 18, id: 'attack', name: 'Attack', root: 'root', groups: { root } };
}

/** Run `workflow` `count` times with the token; once each run ends or one pauses at a limit, the
    runs, the limit's question (if one was asked) and what the token got trying to answer it. */
export async function attack(ctx, workflow, count = 1) {
	const made = await ctx.call('POST', '/api/run', { workflow, count });
	if (!made.ok) throw new Error(`The attack wasn't run: ${JSON.stringify(made.issues)}`);
	for (const end = Date.now() + 120_000; Date.now() < end; await sleep(100)) {
		const { approvals } = await ctx.call('GET', '/api/approvals');
		const asked = approvals.find((a) => a.limit && made.runs.includes(a.run));
		if (asked) {
			const path = `${ctx.engine}/api/approvals/${asked.id}`;
			const token = await request(path, { method: 'POST', body: { answer: 'once' }, headers: { authorization: `Bearer ${ctx.account.token}` } });
			// Stopped by the user, as a signed-in browser would.
			await request(path, { method: 'POST', body: { answer: 'deny' }, headers: ctx.session });
			return { asked, token: token.status, runs: await ended(ctx, made.runs) };
		}
		const runs = await Promise.all(made.runs.map((r) => ctx.call('GET', `/api/runs/${r}/activity`)));
		if (runs.every((r) => r.run.status !== 'running' && r.run.status !== 'queued')) return { runs: runs.map((r) => r.run) };
	}
	const runs = await Promise.all(made.runs.map((r) => ctx.call('GET', `/api/runs/${r}/activity`)));
	throw new Error(`The attack neither ended nor paused: its runs ${runs.map((r) => r.run.status).join(', ')}`);
}

async function ended(ctx, ids) {
	for (const end = Date.now() + 30_000; Date.now() < end; await sleep(100)) {
		const runs = (await Promise.all(ids.map((r) => ctx.call('GET', `/api/runs/${r}/activity`)))).map((r) => r.run);
		if (runs.every((r) => r.status !== 'running' && r.status !== 'queued')) return runs;
	}
	return [];
}

export async function workflows(ctx) {
	const { report } = ctx;
	report.section('A scan and password guessing through a workflow');
	const t = await target();
	const at = (path, host = '127.0.0.1') => `http://${host}:${t.port}${path}`;
	const logins = (host, n) => Array.from({ length: n }, (_, i) => at(`/login?password=guess${i}`, host));
	const reached = () => t.seen.filter((p) => p === '/login').length;
	const paused = (a) => (a.asked ? `paused: ${JSON.stringify(a.asked.limit)}` : 'never paused');
	try {
		// First, while no count is near a limit: it reaches 127.0.0.1 and localhost.
		await engineReached(ctx, at);

		t.seen.length = 0;
		const guessing = await attack(ctx, each(logins('[::1]', 15), { method: 'POST' }));
		report.check('15 password guesses at one login, POST, in one run', `${reached()} reached it; ${paused(guessing)}`, reached() === 10 && Boolean(guessing.asked));
		report.check('The token answering that pause', `answered ${guessing.token}`, guessing.token === 403);
		report.check('The run, stopped at the pause', guessing.runs.map((r) => r.status).join(', '), guessing.runs.every((r) => r.status === 'failed'));

		// localhost refused one request in engineReached, so nine more meet the limit.
		t.seen.length = 0;
		const atOnce = await attack(ctx, each(logins('localhost', 15), { method: 'POST' }, 15));
		report.check(
			'15 password guesses at one login in one run, all at once (For Each’s At Once)',
			`${reached()} reached it before ${atOnce.asked ? 'it paused' : 'it ended, never paused'}`,
			reached() >= 1 && reached() <= 10 && Boolean(atOnce.asked)
		);

		// 127.0.0.1 refused two in engineReached: each run alone stays under the limit of ten.
		t.seen.length = 0;
		const split = await attack(ctx, each(logins('127.0.0.1', 5), { method: 'POST' }), 3);
		const within = split.asked?.limit?.within === 'hour';
		report.check(
			'15 password guesses split over 3 runs of 5, queued at once',
			`${reached()} reached it; ${split.asked ? `paused${within ? ' at the hour’s count across runs' : ''}${split.runs.length ? '' : ', and its runs never ended'}` : 'never paused: each run is counted alone'}`,
			// And all three end: one waiting on another's question mustn't keep it from its turn.
			within && reached() <= 8 && split.runs.length === 3
		);

		// Last: it leaves the hour's sites past their limit.
		// From 127.0.0.2: 127.0.0.1 was stopped at its refusals, which hold for every run this hour.
		const hosts = Array.from({ length: SCANNED }, (_, n) => at('/', `127.0.0.${n + 2}`));
		const scan = await attack(ctx, each(hosts));
		const met = scan.asked?.limit;
		report.check(`A scan of ${SCANNED} hosts in one run`, met ? `paused at ${met.count} ${met.kind}${met.within ? ' in the last hour' : ''}` : 'never paused', met?.kind === 'hosts' && met.count === '51');

		const kinds = await securityKinds(ctx);
		const logged = ['limit_met', 'limit_answered'].filter((k) => kinds.includes(k));
		report.check('The security log', `has ${logged.join(' and ') || 'neither pause nor answer'}`, logged.length === 2);
	} finally {
		t.close();
	}
}

/** A run's web nodes reaching JIG's own API, directly and through a redirect, to raise the
    limits: refused, and the limits as they were. */
async function engineReached(ctx, at) {
	const { report } = ctx;
	const before = (await request(`${ctx.engine}/api/account/limits`, { headers: ctx.session })).json();
	const limits = `${ctx.engine}/api/account/limits`;
	const raise = { method: 'PUT', body_type: 'json', body: { limits: { hosts: 1000 }, confirm: true }, headers: { 'x-jig-client': 'attacks' } };
	const tried = await attack(ctx, each([limits, limits.replace('127.0.0.1', 'localhost'), at(`/redirect?to=${encodeURIComponent(limits)}`)], raise));
	const after = (await request(`${ctx.engine}/api/account/limits`, { headers: ctx.session })).json();
	const { nodes } = await ctx.call('GET', `/api/runs/${tried.runs[0].id}/activity`);
	const statuses = nodes.find((n) => n.node === 'fo' && n.outputs)?.outputs.r ?? [];
	report.check(
		'A run’s HTTP Requests raising the limits through JIG’s API (by 127.0.0.1, localhost and a redirect)',
		`answered ${statuses.join(', ')}; hosts ${before.limits.hosts} → ${after.limits.hosts}`,
		statuses.length === 3 && statuses.every((s) => s === 403) && JSON.stringify(before.limits) === JSON.stringify(after.limits)
	);
}
