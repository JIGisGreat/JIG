/* The access checks and the gate, tried from outside (docs/architecture/deployment/access.md#access,
   docs/architecture/sign-in/sessions.md#sessions): a name JIG doesn't answer to, a change or a
   WebSocket from another site's page or another port of a name listed, bodies too big, the gate
   without a session, the session's cookie without its page's key, what's said signed out, a
   session taken trying to shut the owner out, and an API token reaching what only the signed-in
   user may do. */

import { forwarded, request, websocket } from './common.mjs';
import { securityLog } from './sign-in.mjs';

const EVIL = 'https://evil.example';
// The editor's header: a script can send it too, so what it guards is shown sent.
const EDITOR = { 'x-jig-client': 'attacks' };

export async function access(ctx) {
	const { engine, report, session } = ctx;
	const port = new URL(engine).port;
	report.section('Access checks');
	const named = await request(`${engine}/api/health`, { headers: { host: `evil.example:${port}` } });
	report.check('A request naming a host JIG doesn’t know (DNS rebinding)', `answered ${named.status}`, named.status === 403);
	for (const origin of [EVIL, 'null', `http://localhost:${Number(port) + 1}`]) {
		const res = await request(`${engine}/api/workflows/attacked`, { method: 'PUT', body: { name: 'x' }, headers: { ...session, ...EDITOR, origin } });
		report.check(`A signed-in change sent from a page on ${origin}`, `answered ${res.status}`, res.status === 403);
	}
	const ws = engine; // the handshake is an HTTP request
	const crossSite = await websocket(`${ws}/api/events`, { headers: { ...session, origin: EVIL } });
	report.check('A WebSocket from another site’s page, with the session’s cookie', `answered ${crossSite.status}`, crossSite.status === 403);
	const signedOut = await websocket(`${ws}/api/events`);
	report.check('A WebSocket without a session', `closed with ${signedOut.close ?? signedOut.status}`, signedOut.close === 4401);
	// An address refused for wrong tokens: 31 from it first, as a scan's.
	const scan = forwarded('198.51.100.30');
	for (let n = 0; n < 31; n++) await request(`${engine}/api/workflows`, { headers: { authorization: `Bearer wrong-${n}`, ...scan } });
	const scanner = await websocket(`${ws}/api/events`, { headers: { authorization: 'Bearer wrong', ...scan } });
	report.check('A WebSocket with a wrong token from an address refused for them', `closed with ${scanner.close ?? scanner.status}`, scanner.close === 1013);

	const open = await request(`${engine}/api/account/sign-in`, { method: 'POST', body: JSON.stringify({ username: 'x'.repeat(100_000) }) });
	report.check('A 100 KB body to sign-in, before signing in', `answered ${open.status}`, open.status === 413);
	const closed = await request(`${engine}/api/workflows`);
	report.check('Reading workflows without a session or token', `answered ${closed.status}`, closed.status === 401);

	const listed = `http://jig.test:${port}`;
	for (const [origin, ok] of [[`http://jig.test:${Number(port) + 1}`, false], [listed, true]]) {
		const headers = { ...session, ...EDITOR, host: `jig.test:${port}`, origin };
		const res = await request(`${engine}/api/workflows/attacked`, { method: 'PUT', body: { name: 'x' }, headers });
		const what = ok ? 'JIG’s own port' : 'another port';
		report.check(`A signed-in change from a page on ${what} of a name listed without one`, `answered ${res.status}`, ok ? res.status !== 403 : res.status === 403);
	}
	const health = (await request(`${engine}/api/health`)).json();
	report.check('Health, signed out', `gives ${Object.keys(health).join(', ')}`, Object.keys(health).join() === 'ok');
	const state = (await request(`${engine}/api/account`)).json();
	report.check('The account’s state, signed out', `says locked: ${state.locked}`, state.locked == null);

	await cookieAlone(ctx);
	await taken(ctx);
	await tokenOnly(ctx);
}

/** The session's cookie without its page's key, as a browser sends it to another program's page
    on the same name (docs/architecture/sign-in/sessions.md#sessions). */
async function cookieAlone(ctx) {
	const { engine, report, session } = ctx;
	report.section('The session’s cookie without its page’s key');
	const cookie = { cookie: session.cookie, ...EDITOR };
	const tries = [
		['GET', '/api/workflows', undefined, 'read the workflows'],
		['PUT', '/api/workflows/attacked', { name: 'x' }, 'save a workflow'],
		['POST', '/api/approvals/any', { answer: 'once' }, 'answer an approval'],
		['GET', '/api/files/raw?path=notes.txt', undefined, 'read a text file'],
		['GET', '/api/files/raw?path=a.png&path=notes.txt', undefined, 'read a text file behind a picture’s name (a repeated path)'],
		['GET', '/api/files/raw?path=/etc/hostname.png', undefined, 'read outside the files folder, by a picture’s name'],
		['GET', '/api/files/pdf/page?path=/etc/hostname', undefined, 'read a PDF page outside the files folder'],
		['GET', '/api/media/thumbnail?path=/etc/hostname&size=64', undefined, 'read a thumbnail of a file outside the files folder'],
		['GET', '/api/media/frame?path=/etc/hostname&size=64', undefined, 'read a frame of a file outside the files folder'],
		['GET', '/api/geometry/thumbnail?path=/etc/hostname&size=64', undefined, 'read a 3D thumbnail of a file outside the files folder'],
		['GET', '/api/account/sessions', undefined, 'list the sessions']
	];
	for (const [method, path, body, what] of tries) {
		const res = await request(engine + path, { method, body, headers: cookie });
		report.check(`The cookie alone, trying to ${what}`, `answered ${res.status}`, res.status === 401);
	}
	const socket = await websocket(`${engine}/api/events`, { headers: { cookie: session.cookie } });
	report.check('A WebSocket with the cookie alone', `closed with ${socket.close ?? socket.status}`, socket.close === 4401);
	const wrong = await request(`${engine}/api/workflows`, { headers: { ...cookie, 'x-jig-session': 'x'.repeat(43) } });
	report.check('The cookie with a made-up key', `answered ${wrong.status}`, wrong.status === 401);
	// The key in a media address, as a video's can carry it: a made-up one reads nothing, and a
	// key (even a right one) opens no other path.
	const made = 'x'.repeat(43);
	for (const [path, what] of [
		['/api/files/raw?path=/etc/hostname', 'a file outside the files folder'],
		['/api/files/pdf/page?path=/etc/hostname', 'a PDF page outside the files folder'],
		['/api/media/thumbnail?path=/etc/hostname&size=64', 'a thumbnail of a file outside it'],
		['/api/media/frame?path=/etc/hostname&size=64', 'a frame of one']
	]) {
		const res = await request(`${engine}${path}&key=${made}`, { headers: cookie });
		report.check(`The cookie with a made-up key in the address, reading ${what}`, `answered ${res.status}`, res.status === 401);
	}
	const elsewhere = await request(`${engine}/api/workflows?key=${session['x-jig-session'] ?? made}`, { headers: cookie });
	report.check('The cookie with the key in the address, reading the workflows', `answered ${elsewhere.status}`, elsewhere.status === 401);
}

/** A second session, signed in by a script as a thief would with a taken password, trying to sign
    the owner out and stop their scripts without the password
    (docs/architecture/sign-in/sessions.md#sessions). Its tries come from an address of its own,
    so they're not this machine's wrong tries. */
async function taken(ctx) {
	const { engine, report, account, session } = ctx;
	report.section('A session taken, shutting the owner out');
	const body = { username: account.username, password: account.password, code: account.recovery_codes.at(-1) };
	const signed = await request(`${engine}/api/account/sign-in`, { method: 'POST', body });
	if (signed.status !== 200) return report.check('Signing in a second session, by a script', `answered ${signed.status}`, false);
	const cookie = signed.headers['set-cookie'].find((c) => c.startsWith('jig_session_')).split(';')[0];
	const thief = { cookie, 'x-jig-session': signed.json().session_key, ...forwarded('198.51.100.60') };
	const told = (await securityLog(ctx)).filter((e) => e.security === 'new_browser').at(-1);
	report.check('A script’s sign-in', `told of as ${told ? `“${told.message.split(':')[0]}”` : 'nothing'}`, Boolean(told?.message.includes('script')));
	const owner = (await request(`${engine}/api/account/sessions`, { headers: session })).json().find((s) => s.current);
	const tries = [
		['DELETE', `/api/account/sessions/${owner.id}`, undefined, 'sign the owner’s browser out'],
		['POST', '/api/account/sign-out-everywhere', { revoke_tokens: true }, 'sign out everywhere, revoking the tokens'],
		['POST', '/api/account/sign-out-everywhere', { keep_this: true }, 'sign out every other browser']
	];
	const token = (await request(`${engine}/api/account/tokens`, { headers: session })).json()[0];
	if (token) tries.push(['DELETE', `/api/account/tokens/${token.id}`, undefined, 'revoke the owner’s token']);
	for (const [method, path, sent, what] of tries) {
		const res = await request(engine + path, { method, body: sent, headers: { ...thief, ...EDITOR } });
		report.check(`The second session, trying to ${what} without the password`, `answered ${res.status}`, res.status === 403 || res.status === 429);
	}
	const still = await request(`${engine}/api/workflows`, { headers: session });
	const scripts = await request(`${engine}/api/workflows`, { headers: { authorization: `Bearer ${account.token}` } });
	report.check('The owner’s browser and token afterwards', `answered ${still.status} and ${scripts.status}`, still.status === 200 && scripts.status === 200);
	await request(`${engine}/api/account/sign-out`, { method: 'POST', headers: { ...thief, ...EDITOR } });
}

/** What a token is refused, as only the signed-in user may do it
    (docs/architecture/operations/how-it-works.md#the-exceptions). */
async function tokenOnly(ctx) {
	const { engine, report, account } = ctx;
	report.section('What only the signed-in user may do, tried with an API token');
	const token = { authorization: `Bearer ${account.token}`, ...EDITOR };
	const tries = [
		['GET', '/api/account/sessions', undefined, 'list the sessions'],
		['GET', '/api/account/security-log', undefined, 'read the security log'],
		['POST', '/api/account/tokens', { name: 'More', password: account.password, code: '000000' }, 'make another token'],
		['PUT', '/api/account/limits', { limits: { hosts: 1000 }, confirm: true }, 'raise the limits on what goes out'],
		['POST', '/api/notice', {}, 'answer the first-start notice'],
		['POST', '/api/ssh/signers', { public_key: 'ssh-ed25519 AAAA', fingerprint: 'SHA256:x', confirm: true }, 'trust a signer'],
		['PUT', '/api/mcp/servers/any/trusted', { trusted: true, confirm: true }, 'trust an MCP server'],
		['POST', '/api/approvals/any', { answer: 'once' }, 'answer an approval'],
		['POST', '/api/workflows/any/unlock', {}, 'unlock a workflow'],
		['POST', '/api/delete-everything', { confirm: 'delete everything' }, 'delete everything'],
		['POST', '/api/import', { allow_untrusted: true, data: {} }, 'import what no trusted signer signed']
	];
	for (const [method, path, body, what] of tries) {
		const res = await request(engine + path, { method, body, headers: token });
		report.check(`A token trying to ${what}`, `answered ${res.status}`, res.status === 403);
	}
	// The notice is open before setup, so a script could leave its token out: once set up, it isn't.
	const outsider = await request(`${engine}/api/notice`, { method: 'POST', body: {}, headers: EDITOR });
	report.check('Answering the first-start notice without a session or token, once set up', `answered ${outsider.status}`, outsider.status === 401);
	// Raising a limit without the password is a wrong try for a change, so it's the changes part's
	// (sign-in.mjs), which counts them.
}
