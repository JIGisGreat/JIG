/* Set up the scratch engine's account, which signs the suite's browser in (its session saved as
   Playwright's storage state, in the scratch home), then refuse to run unless the editor on 5199
   (5198 for the shipped defaults' run) reaches that engine, with a home of its own: every test
   deletes everything, so pointed at the developer's engine it would delete their work. Each test
   checks again before it does (fixtures.ts). */

import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { outsideScratch, signUp } from '../scripts/scratch-env.mjs';

export default async function setup(): Promise<void> {
	const home = process.env.JIG_E2E_HOME;
	// The shipped defaults' run has an engine and an editor of its own (playwright.shipped.config.ts).
	const engine = process.env.JIG_E2E_ENGINE ?? 'http://127.0.0.1:8731';
	const editor = process.env.JIG_E2E_EDITOR ?? 'http://localhost:5199';
	if (!home) throw new Error('No JIG_E2E_HOME');
	// The setup code is read from the scratch home's log, so only the scratch engine can be set up.
	const { cookie, sessionKey, username, password, recovery_codes, seed } = await signUp(engine, home);
	// For the tests of signing in (sign-in.spec.ts), which start without the session, the
	// authenticator's seed, whose code confirms Delete Everything before each test, and the
	// session's page key, which the tests' own requests send (fixtures.ts).
	writeFileSync(join(home, 'account.json'), JSON.stringify({ username, password, recovery_codes, seed: seed.toString('hex'), session_key: sessionKey }));
	// The session is its cookie and its page's key together: the key where the editor keeps it.
	const localStorage = [{ name: 'jig.session', value: sessionKey }];
	const state = { cookies: [{ ...cookie, domain: 'localhost', path: '/', expires: -1, httpOnly: true, secure: false, sameSite: 'Strict' }], origins: [{ origin: editor, localStorage }] };
	writeFileSync(join(home, 'browser.json'), JSON.stringify(state));
	const headers = { cookie: `${cookie.name}=${cookie.value}`, 'x-jig-session': sessionKey };
	const health = await (await fetch(`${editor}/api/health`, { headers })).json();
	const outside = outsideScratch(health, home);
	if (outside.length) throw new Error(`The editor on ${editor} isn't using the scratch engine in ${home}: ${outside.join(', ')}`);
}
