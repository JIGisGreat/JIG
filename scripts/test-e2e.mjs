/* `npm run test:e2e` (e2e/CLAUDE.md): the browser suite, given this script's arguments
   (`npm run test:e2e -- e2e/undo.spec.ts --headed`), then its run on the shipped defaults
   (`playwright.shipped.config.ts`) with none. Both run however the first ends, and the script
   fails if either does. */

import { spawnSync } from 'node:child_process';

function playwright(args) {
	const run = spawnSync('npx', ['playwright', 'test', ...args], { stdio: 'inherit', shell: process.platform === 'win32' });
	return run.status ?? 1;
}

const suite = playwright(process.argv.slice(2));
const shipped = playwright(['-c', 'playwright.shipped.config.ts']);
process.exit(suite || shipped);
