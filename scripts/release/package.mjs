/* `npm run release:package -- <tag> [--publish] [--dry-run]`: JIG as a Python package, the `jig`
   wheel with the built editor inside (docs/architecture/deployment/releases.md#the-package), for
   installing without Docker on macOS, Windows and Linux. In two steps, as the image is, so a build
   is tried before anyone gets it.
   - Without `--publish`, it builds the tag from a clean checkout of it: the editor (`npm ci`,
     `npm run build`) put in the package with the build's name, and the wheel made with uv, in
     `dist-package/`.
   - With `--publish`, it attaches that wheel to the tag's release on GitHub, made if it isn't
     there (a test build's as a pre-release), nothing rebuilt, and has the docs site's workflow
     list it in the package index there (`index.mjs`), where uv finds it.
   A test build's version is its development version's numbered (`v0.2-test.3` is `0.2.0.dev3`,
   `v0.4.1-test.2` is `0.4.1.dev2`),
   which uv installs only when asked for one (`jig>=0.2.0.dev0`); a release's is
   the version it sets (`v0.2.0` is `0.2.0`), which everyone's `uv tool upgrade` takes. The tag's
   rules are the image's (`tags.mjs`). `--dry-run` checks the tag and prints the version.
   Publishing runs GitHub's `gh`, signed in to an account that can write to the repository;
   JIG_REPOSITORY names another repository than JIGisGreat/JIG. */

import { spawnSync } from 'node:child_process';
import { cpSync, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, join, resolve } from 'node:path';
import { RELEASE, TEST, checked, fail, git } from './tags.mjs';

const ROOT = resolve(import.meta.dirname, '../..');
const OUT = join(ROOT, 'dist-package');
const REPOSITORY = process.env.JIG_REPOSITORY || 'JIGisGreat/JIG';
/** The workflow that writes the docs site and the package index (.github/workflows/pages.yml). */
const PAGES = 'pages.yml';
const VERSION_LINE = /^version = "([^"]+)"$/m;

const args = process.argv.slice(2);
const dry = args.includes('--dry-run');
const publish = args.includes('--publish');
const tag = args.find((arg) => !arg.startsWith('--'));
const what = checked(tag, 'npm run release:package -- v0.2-test.1 [--publish]');

/** The wheel's version, from the one the tag's `pyproject.toml` sets. */
function version() {
	const set = VERSION_LINE.exec(git('show', `${what.commit}:engine/pyproject.toml`))?.[1];
	if (!set) fail(`${tag}'s engine/pyproject.toml has no version.`);
	const test = TEST.exec(tag);
	if (test) {
		const patch = test[2] ?? '\\d+';
		const dev = new RegExp(`^${test[1].replace('.', '\\.')}\\.${patch}\\.dev0$`).exec(set);
		if (!dev) {
			const want = `${test[1]}.${test[2] ?? 0}.dev0`;
			fail(`${tag} sets ${set}, not its development version (${want}).`);
		}
		return set.replace(/\.dev0$/, `.dev${test[3]}`);
	}
	const release = RELEASE.exec(tag).slice(1).join('.');
	if (set !== release) fail(`${tag} sets ${set}: a release sets its own version (${release}).`);
	return release;
}

const number = version();
const wheel = join(OUT, `jig-${number}-py3-none-any.whl`);

/** Runs a program, stopping the script if it fails. */
function run(program, rest, cwd = ROOT) {
	console.log(`${program} ${rest.join(' ')}`);
	const done = spawnSync(program, rest, { cwd, stdio: 'inherit' });
	// Not there at all, or not started, says nothing above.
	if (done.error) throw new Error(`${program} couldn't be started (${done.error.code ?? done.error.message}): is it installed?`);
	if (done.status !== 0) throw new Error(`${program} failed: see above.`);
}

if (publish) {
	console.log(`${basename(wheel)} → ${REPOSITORY}'s release ${tag}`);
	if (!existsSync(wheel))
		fail(`There's no ${basename(wheel)}: build it first (npm run release:package -- ${tag}).`);
	if (dry) process.exit(0);
	const repo = ['--repo', REPOSITORY];
	try {
		// The release, made with the wheel if it isn't there; the tag must be pushed already.
		const there = spawnSync('gh', ['release', 'view', tag, ...repo], { stdio: 'ignore' }).status === 0;
		if (there) run('gh', ['release', 'upload', tag, wheel, '--clobber', ...repo]);
		else {
			const pre = TEST.test(tag) ? ['--prerelease'] : [];
			const notes = ['--notes', `JIG ${number}. What it brings is in What's New, inside JIG.`];
			run('gh', ['release', 'create', tag, wheel, '--verify-tag', '--title', `JIG ${number}`, ...notes, ...pre, ...repo]);
		}
		// The package index lists what the releases hold, written again by the docs' workflow.
		run('gh', ['workflow', 'run', PAGES, '--ref', 'main', ...repo]);
	} catch (e) {
		fail(`Not published: ${e.message}`);
	}
	console.log(`Published jig ${number}: once the docs site's workflow has run, \`uv tool upgrade jig\` gets it.`);
	process.exit(0);
}

console.log(`${tag} (${what.commit.slice(0, 7)}, on ${what.branch}) → ${basename(wheel)}`);
if (dry) process.exit(0);

// Ctrl+C reaches npm and uv too; waiting for them to stop lets the checkout be removed.
process.on('SIGINT', () => {});
git('worktree', 'prune');
const dir = mkdtempSync(join(tmpdir(), 'jig-package-'));
let added = false;
let failed = null;
try {
	git('worktree', 'add', '--detach', dir, what.commit);
	added = true;
	run('npm', ['ci'], dir);
	run('npm', ['run', 'build'], dir);
	const engine = join(dir, 'engine');
	cpSync(join(dir, 'build'), join(engine, 'jig/editor'), { recursive: true });
	// JIG's own docs, which it shows and its agents search (docs/editors/docs.md#the-docs).
	cpSync(join(dir, 'docs'), join(engine, 'jig/manual/docs'), { recursive: true });
	for (const guide of ['README.md', 'native.md'])
		cpSync(join(dir, 'install', guide), join(engine, 'jig/manual/install', guide));
	writeFileSync(join(engine, 'jig/BUILD'), `${tag}\n`);
	// JIG's licence and NOTICE, in the wheel's dist-info (`license-files`), as AGPLv3 §4 asks.
	for (const name of ['LICENSE', 'NOTICE']) cpSync(join(dir, name), join(engine, name));
	const pyproject = join(engine, 'pyproject.toml');
	const text = readFileSync(pyproject, 'utf8');
	writeFileSync(pyproject, text.replace(VERSION_LINE, `version = "${number}"`));
	run('uv', ['build', '--wheel', '--no-sources', '--out-dir', OUT], engine);
} catch (e) {
	failed = e.message;
} finally {
	if (added) git('worktree', 'remove', '--force', dir);
	// Only the folder made above.
	if (basename(dir).startsWith('jig-package-')) rmSync(dir, { recursive: true, force: true });
}
if (failed) fail(`The build failed or was stopped: ${failed}`);
console.log(`Built ${wheel}. Try it, then: npm run release:package -- ${tag} --publish`);
