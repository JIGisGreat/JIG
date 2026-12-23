/* What a release tag is, shared by the image's and the package's scripts (`image.mjs`,
   `package.mjs`; docs/architecture/deployment/releases.md#the-image). A test build (`v0.2-test.N`)
   is built only on its version's branch, a patch release's (`v0.4.1-test.N`) on a branch of its
   line (`v0.4a`), a release (`v0.2.0`) only on `main`, and each only with its entry in What's New.
   */

import { execFileSync } from 'node:child_process';
import { dated, place } from '../../src/lib/app/whats-new/order.ts';

export function git(...rest) {
	return execFileSync('git', rest, { encoding: 'utf8' }).trim();
}

export function fail(message) {
	console.error(message);
	process.exit(1);
}

export const RELEASE = /^v(\d+)\.(\d+)\.(\d+)$/;
/** A test build: its line, its patch for a patch release's (`v0.4.1-test.1`), and its number. */
export const TEST = /^v(\d+\.\d+)(?:\.([1-9]\d*))?-test\.(\d+)$/;

/** Two tags' places (`place`, What's New's order), compared one by one but for a test build's
    number, so publishing an earlier build of the same version is still going back to it: above
    0 when `a` is the newer. */
function compare(a, b) {
	const [x, y] = [a, b].map((name) => place(name).slice(0, 4));
	return x.reduce((d, n, i) => d || n - y[i], 0);
}

/** Whether no tag in `list` is newer than `name`. */
const newest = (name, list) => list.every((t) => compare(name, t) >= 0);

function tags(pattern) {
	return git('tag', '--list', 'v*')
		.split('\n')
		.filter((t) => pattern.test(t));
}

/** Whether `name` moves `dev`, the newest build: not once a newer version's build or release is
    out (`v0.5-test.N` for `v0.4.1-test.N` or `v0.4.1`), so `dev` never moves back (H90). */
const newestBuild = (name) => newest(name, [...tags(RELEASE), ...tags(TEST)]);

/** A release's moving tags: its line's when no release in it is newer, `latest` when none is,
    and `dev` when no build is either. */
function released(name) {
	const releases = tags(RELEASE);
	const line = name.replace(/\.\d+$/, '');
	const moving = [];
	if (newest(name, releases.filter((t) => t.startsWith(`${line}.`)))) moving.push(line);
	if (newest(name, releases)) moving.push('latest');
	if (newestBuild(name)) moving.push('dev');
	return moving;
}

/** A patch's test build's moving tag: `dev`, if it's the newest build. */
const patched = (name) => (newestBuild(name) ? ['dev'] : []);

/** What a tag is: the branches it may be on (`branch` names them) and the image's tags
    `--publish` moves, or null for neither. A patch's test builds are on its version's branch,
    named for its line with a letter (`v0.4a`), as it's off `main` after the line's release. */
function kind(name) {
	const test = TEST.exec(name);
	const line = test && `v${test[1]}`;
	if (test && !test[2]) return { branch: line, on: (b) => b === line, moving: ['dev'] };
	if (test) {
		const ok = new RegExp(`^${line.replace('.', '\\.')}[a-z]?$`);
		return { branch: `${line} or ${line}a…`, on: (b) => ok.test(b), moving: patched(name) };
	}
	if (RELEASE.test(name)) return { branch: 'main', on: (b) => b === 'main', moving: released(name) };
	return null;
}

/** The tag checked, with its commit, its branch and the image's moving tags, or the script
    stopped saying why. `usage` is how to run the script. */
export function checked(tag, usage) {
	if (!tag) fail(`Name the tag: ${usage}`);
	const what = kind(tag);
	if (!what) fail(`${tag} isn't a test tag (v0.2-test.1, v0.4.1-test.1) or a release (v0.2.0).`);
	if (!git('tag', '--list', tag))
		fail(`There's no tag ${tag}: tag the commit first (git tag -a ${tag}).`);
	// The tag by its full name, as a branch of the same name would be taken otherwise (B77).
	const commit = git('rev-list', '-n', '1', `refs/tags/${tag}`);
	// Full names, since a short one is `heads/v0.2` beside a tag `v0.2` (B74).
	const on = git('branch', '--format=%(refname:lstrip=2)', '--contains', commit).split('\n');
	const branch = on.find(what.on);
	if (!branch) fail(`${tag} isn't on ${what.branch}: only that branch's are built.`);
	if (!noted(tag, commit))
		fail(`${tag} has no dated entry in What's New: add it to ${NOTES}, commit, and move the tag (git tag -f -a ${tag}).`);
	return { branch, moving: what.moving, commit };
}

/** What's New's entries (docs/editors/window/commands.md#whats-new), which a build must have its
 * own in. */
const NOTES = 'src/lib/app/whats-new/notes.ts';

/** Whether the tagged commit's What's New has the tag's entry, with its date. A commit from
    before What's New has nothing to look for, so its builds can still be published again; one
    whose history had the file and lost it has moved it, and NOTES needs to follow. */
function noted(tag, commit) {
	let text;
	try {
		text = execFileSync('git', ['show', `${commit}:${NOTES}`], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] });
	} catch {
		if (!git('log', '-1', '--format=%h', commit, '--', NOTES)) return true;
		fail(`${tag}'s commit has no ${NOTES}, though earlier ones did: point NOTES in tags.mjs at where it went.`);
	}
	return dated(text, tag);
}
