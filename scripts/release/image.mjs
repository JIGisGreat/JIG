/* `npm run release:image -- <tag> [--publish] [--dry-run]`: the image for amd64 and arm64
   (docs/architecture/deployment/releases.md#the-image), on Docker Hub, in two steps so a build is
   tried before anyone gets it.
   - Without `--publish`, it builds the tag from a clean checkout of it, so the image is exactly
     what the tag names whatever the working tree holds, and pushes it under the tag alone.
   - With `--publish`, it points the moving tags at that build, nothing rebuilt. A test build
     (`v0.2-test.N`) moves `dev`, which those following test builds name; given an earlier build, that's
     going back to it. A patch's (`v0.4.1-test.N`) moves it only while no newer version's build
     or release is out. A release (`v0.2.0`) moves its line's tag (`v0.2`) when it's the line's
     newest, and `latest` and `dev` when it's the newest of all, so they only move forward and
     anyone on `dev` is never behind `latest`.
   A test tag is built only on its version's branch (`v0.2-test.N` on `v0.2`, a patch's
   `v0.4.1-test.N` on `v0.4a`), a release only on `main` (`tags.mjs`). `--dry-run` checks the tag and prints the command. JIG_IMAGE names another image. */

import { spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, join } from 'node:path';
import { checked, fail, git } from './tags.mjs';

const IMAGE = process.env.JIG_IMAGE || 'jigisgreat/jig';
const PLATFORMS = 'linux/amd64,linux/arm64';

const args = process.argv.slice(2);
const dry = args.includes('--dry-run');
const publish = args.includes('--publish');
const tag = args.find((arg) => !arg.startsWith('--'));
const what = checked(tag, 'npm run release:image -- v0.2-test.1 [--publish]');
const commit = what.commit;

/** Runs docker, or with --dry-run prints the command and stops. */
function run(command) {
	console.log(`docker ${command.join(' ')}`);
	if (dry) process.exit(0);
	return spawnSync('docker', command, { stdio: 'inherit' }).status ?? 1;
}

if (publish) {
	if (!what.moving.length)
		fail(`${tag} is older than a build or release already out: its moving tags only move forward.`);
	const names = what.moving.join(', ');
	console.log(`${IMAGE}: ${names} → the build of ${tag}`);
	const command = ['buildx', 'imagetools', 'create'];
	for (const moving of what.moving) command.push('--tag', `${IMAGE}:${moving}`);
	if (run([...command, `${IMAGE}:${tag}`])) fail('Not published: see above.');
	console.log(`Published: ${names} ${what.moving.length > 1 ? 'are' : 'is'} ${tag}.`);
	process.exit(0);
}

console.log(`${tag} (${commit.slice(0, 7)}, on ${what.branch}) → ${IMAGE}:${tag}`);
const build = ['buildx', 'build', '--platform', PLATFORMS, '--build-arg', `JIG_BUILD=${tag}`];
build.push('--tag', `${IMAGE}:${tag}`, '--push');
if (dry) run([...build, `<checkout of ${tag}>`]);

// Ctrl+C reaches docker too; waiting for it to stop lets the checkout be removed.
process.on('SIGINT', () => {});
git('worktree', 'prune');
const dir = mkdtempSync(join(tmpdir(), 'jig-image-'));
let added = false;
let code = 1;
try {
	git('worktree', 'add', '--detach', dir, what.commit);
	added = true;
	code = run([...build, dir]);
} finally {
	if (added) git('worktree', 'remove', '--force', dir);
	// Only the folder made above.
	if (basename(dir).startsWith('jig-image-')) rmSync(dir, { recursive: true, force: true });
}
if (code) fail('The build failed or was stopped: see above.');
console.log(`Pushed ${IMAGE}:${tag}. Try it, then: npm run release:image -- ${tag} --publish`);
