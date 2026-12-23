/* `npm run attacks -- [--port 8734] [--quick] [part…]`: each safeguard tried as an attacker would,
   over HTTP, on a scratch engine of its own with its public server, and a report of what each did.
   Parts: sign-in, access, forms, planted, workflows, packages, changes. It sets up the engine's
   account as an owner would (`signUp`), then tries as an outsider, as a script with the API
   token, and as a workflow's nodes. What each part tries, and what's left to the engine's tests, is in
   docs/architecture/safeguards/checking.md. */

import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { engineCall, outsideScratch, portInUse, scratchEnv, scratchProcesses, signUp } from '../scratch-env.mjs';
import { access } from './access.mjs';
import { Report } from './common.mjs';
import { forms } from './forms.mjs';
import { packages } from './packages.mjs';
import { planted } from './planted.mjs';
import { accountChanges, signIn } from './sign-in.mjs';
import { workflows } from './workflows.mjs';

// In this order: sign-in's flood first, as it counts every address's wrong tries; the wrong
// passwords for a change last, as they leave this machine's own address waiting.
const PARTS = { 'sign-in': signIn, access, forms, planted, workflows, packages, changes: accountChanges };

const args = process.argv.slice(2);
const option = (name) => {
	const i = args.indexOf(name);
	return i < 0 ? undefined : args.splice(i, 2)[1];
};
const port = option('--port') ?? '8734';
const quick = args.includes('--quick') && Boolean(args.splice(args.indexOf('--quick'), 1));
const publicPort = String(Number(port) + 10);
if ([port, publicPort].includes('8730')) throw new Error('8730 is the developer’s engine: pick another port, its public port ten above.');
const chosen = args.length ? args : Object.keys(PARTS);
for (const n of chosen) if (!PARTS[n]) throw new Error(`No part “${n}”: ${Object.keys(PARTS).join(', ')}`);
for (const p of [port, publicPort]) if (await portInUse(p)) throw new Error(`Port ${p} is in use: stop what's on it first, or pass --port.`);

const engine = `http://127.0.0.1:${port}`;
const home = mkdtempSync(join(tmpdir(), 'jig-attacks-'));
// A home of its own, as every scratch engine has, and the public server beside it. Its proxies
// are this machine's own (JIG_TRUSTED_PROXIES unset), so this script stands for one in front.
const { start, stop } = scratchProcesses(home);
const child = start('uv', ['run', '--project', 'engine', 'jig', '--port', port], {
	...scratchEnv(home),
	JIG_PUBLIC_PORT: publicPort,
	JIG_PUBLIC_HOST: '127.0.0.1',
	JIG_TRUSTED_PROXIES: '',
	// A name listed without a port, as for a phone: only JIG's own port of it is JIG's page.
	JIG_ALLOWED_HOSTS: 'jig.test'
});

const report = new Report();
let short = 0;
try {
	const account = await signUp(engine, home).catch((e) => {
		throw new Error(`The engine didn't start: ${e.message}\n${child.log}`);
	});
	const call = (method, path, body) => engineCall(engine, method, path, body);
	const outside = outsideScratch(await call('GET', '/api/health'), home);
	if (outside.length) throw new Error(`The engine isn't the scratch one: ${outside.join(', ')}`);
	// A browser's session: its cookie and its page's key together.
	const session = { cookie: `${account.cookie.name}=${account.cookie.value}`, 'x-jig-session': account.sessionKey };
	const ctx = { engine, public: `http://127.0.0.1:${publicPort}`, account, session, call, report, quick };
	console.log(`Attacking the scratch engine on ${engine}, its public server on ${ctx.public}`);
	for (const name of Object.keys(PARTS).filter((n) => chosen.includes(n))) {
		try {
			await PARTS[name](ctx);
		} catch (e) {
			report.check(`The ${name} part`, `couldn't be tried: ${e.message}`, false);
		}
	}
	short = report.summary();
} finally {
	await stop();
}
process.exit(short ? 1 : 0);
