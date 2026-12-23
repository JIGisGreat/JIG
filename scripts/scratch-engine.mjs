/* `npm run scratch-engine [-- --port 8731] [-- --dir .scratch] [-- --setup]`: an engine for
   testing by hand, never the developer's. It makes a scratch folder in the system's temp folder
   (or in `--dir`, such as the repository's ignored `.scratch/`, on a disk rather than in memory,
   where a sandboxed shell can remove one left by an engine that was killed), starts the engine
   with everything in it, its home too (scratch-env.mjs), says where, and removes the folder when
   it stops (Ctrl+C). Point an editor at it with
   `JIG_ENGINE_URL=http://127.0.0.1:8731 npx vite dev --port 5199 --strictPort`. It sets up a
   throwaway account and prints how to sign in and a token for scripts, unless `--setup` leaves
   setup to do by hand (docs/architecture/sign-in/account.md#setup). */

import { spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, join, resolve } from 'node:path';
import { scratchEnv, signUp } from './scratch-env.mjs';

const args = process.argv.slice(2);
const at = args.indexOf('--port');
const port = at < 0 ? '8731' : args[at + 1];
if (port === '8730') throw new Error('8730 is the developer’s engine: pick another port.');

const dirAt = args.indexOf('--dir');
const parent = dirAt < 0 ? tmpdir() : resolve(args[dirAt + 1]);
mkdirSync(parent, { recursive: true });
const home = mkdtempSync(join(parent, 'jig-scratch-'));
console.log(`Scratch engine on 127.0.0.1:${port}, everything in ${home}`);
const engine = spawn('uv', ['run', '--project', 'engine', 'jig', '--port', port], {
	stdio: 'inherit',
	env: { ...process.env, ...scratchEnv(home) }
});

if (!args.includes('--setup')) {
	signUp(`http://127.0.0.1:${port}`, home).then(
		(a) =>
			console.log(
				`Signed up as ${a.username}, password ${a.password}; add the authenticator key ${a.key} to an app for its codes.\n` +
					`API token for scripts: ${a.token}`
			),
		(e) => console.error(`Couldn't set up the scratch engine's account: ${e.message}`)
	);
}

let removed = false;
function remove() {
	// Only the folder made above.
	if (!removed && basename(home).startsWith('jig-scratch-')) rmSync(home, { recursive: true, force: true });
	removed = true;
}
for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => engine.kill(signal));
engine.on('exit', (code) => {
	remove();
	process.exit(code ?? 0);
});
