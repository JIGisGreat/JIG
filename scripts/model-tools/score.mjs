/* `node scripts/model-tools/score.mjs <run.json | vX.Y.Z.txt> [--against <run.json | vX.Y.Z.txt>] [--anyway] [--keep [--replace]] [--version X.Y.Z]`:
   a run's score, each job's passes out of its runs and each area's, compared with another run's
   or a kept release's (unless `--against` names one, the newest kept before the run's own
   version). `--keep` keeps it as the release's, `v<version>.txt` here, when the run did every job
   with the release's settings, and never over one kept already without `--replace`.
   See README.md#the-release-score. */

import { readdirSync, readFileSync, writeFileSync, existsSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { JOBS } from './jobs.mjs';

const here = dirname(fileURLToPath(import.meta.url));

/** The settings a release's score is made with, so one release's compares with the next's. */
export const RELEASE = { model: 'jig:qwen35-9b-Q6_K', context: 65536, thinking: false, repeat: 3 };
const SETTINGS = ['model', 'context', 'thinking', 'repeat'];

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const day = (iso) => {
	const [y, m, d] = iso.split('-').map(Number);
	return `${d} ${MONTHS[m - 1]} ${y}`;
};
const ratio = (passed, runs) => `${passed}/${runs}`;
const total = (jobs) => jobs.reduce((t, j) => ({ passed: t.passed + j.passed, runs: t.runs + j.runs }), { passed: 0, runs: 0 });

/** Jobs in the order jobs.mjs runs them, any it no longer has after. */
function ordered(jobs) {
	const at = (j) => {
		const i = JOBS.findIndex((k) => k.name === j.job && k.area === j.area);
		return i < 0 ? JOBS.length : i;
	};
	return jobs.map((j, i) => [at(j), i, j]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map(([, , j]) => j);
}

/** What a run in `runs/` scores: each job's passes out of its runs, and what it left out. */
export function scoreRun(run, file) {
	const byJob = new Map();
	for (const r of run.results) {
		const key = `${r.area}: ${r.job}`;
		const j = byJob.get(key) ?? byJob.set(key, { area: r.area, job: r.job, passed: 0, runs: 0 }).get(key);
		j.runs++;
		if (r.ok) j.passed++;
	}
	const repeat = run.repeat ?? 1;
	const jobs = ordered([...byJob.values()]);
	// Every job jobs.mjs has, each run as many times as asked, or it's a partial run.
	const missing = JOBS.filter((k) => !byJob.has(`${k.area}: ${k.name}`)).map((k) => `${k.area}: ${k.name}`);
	const short = jobs.filter((j) => j.runs !== repeat).map((j) => `${j.area}: ${j.job}`);
	return {
		// Runs before --thinking had it off; before --context, Ollama's own window.
		meta: { model: run.model, context: run.context ?? 'unknown', thinking: run.thinking ?? false, repeat, version: run.version ?? 'unknown', date: run.when?.slice(0, 10) ?? 'unknown', run: basename(file) },
		jobs,
		missing,
		short
	};
}

/** A kept score, as formatScore writes it. */
export function parseScore(text, file) {
	const meta = {};
	const jobs = [];
	let area;
	for (const line of text.split('\n')) {
		let m;
		if (!line.trim() || line.startsWith('#')) continue;
		else if ((m = line.match(/^ {2}(\d+)\/(\d+) {2}(.+)$/))) jobs.push({ area, job: m[3], passed: Number(m[1]), runs: Number(m[2]) });
		else if ((m = line.match(/^(\w+): (.*)$/))) meta[m[1]] = m[2];
		else if ((m = line.match(/^(\S.*) \d+\/\d+$/))) area = m[1];
		else throw new Error(`${file}: can't read “${line}”`);
	}
	meta.context = /^\d+$/.test(meta.context) ? Number(meta.context) : meta.context;
	meta.thinking = meta.thinking === 'on';
	meta.repeat = Number(meta.repeat);
	return { meta, jobs, missing: [], short: [], kept: basename(file) };
}

/** The score as text that diffs well: the settings, the total, each area's and each job's. */
export function formatScore({ meta, jobs }) {
	const t = total(jobs);
	const lines = [
		`model: ${meta.model}`,
		`context: ${meta.context}`,
		`thinking: ${meta.thinking ? 'on' : 'off'}`,
		`repeat: ${meta.repeat}`,
		`version: ${meta.version}`,
		...(meta.built ? [`built: ${meta.built}`] : []),
		`date: ${meta.date}`,
		`run: ${meta.run}`,
		`score: ${ratio(t.passed, t.runs)}`
	];
	for (const area of [...new Set(jobs.map((j) => j.area))]) {
		const mine = jobs.filter((j) => j.area === area);
		const a = total(mine);
		lines.push('', `${area} ${ratio(a.passed, a.runs)}`, ...mine.map((j) => `  ${ratio(j.passed, j.runs)}  ${j.job}`));
	}
	return lines.join('\n') + '\n';
}

/** Jobs left out of `all` (jobs.mjs's unless given): whole areas by name, else the jobs. */
function left(missing, all = JOBS.map((k) => ({ area: k.area, job: k.name }))) {
	return [...new Set(all.map((k) => k.area))]
		.flatMap((area) => {
			const mine = all.filter((k) => k.area === area).map((k) => `${area}: ${k.job}`);
			const gone = mine.filter((k) => missing.includes(k));
			return gone.length === mine.length ? [area] : gone;
		})
		.join(', ');
}

/** Why a score can't be kept as a release's: a partial run, or settings not the release's. */
export function unkeepable(score) {
	const why = [];
	if (score.missing.length) why.push(`it ran ${JOBS.length - score.missing.length} of ${JOBS.length} jobs, without ${left(score.missing)}`);
	if (score.short.length) why.push(`it didn't run each job ${score.meta.repeat} times: ${score.short.join(', ')}`);
	for (const s of SETTINGS) if (score.meta[s] !== RELEASE[s]) why.push(`its ${s} is ${score.meta[s]}, not the release's ${RELEASE[s]}`);
	if (!/^\d+\.\d+\.\d+([-+].*)?$/.test(score.meta.version)) why.push(score.meta.version === 'unknown' ? 'the run has no version (pass --version)' : `its version ${score.meta.version} isn't a release's, X.Y.Z (pass --version)`);
	if (!/^\d{4}-\d{2}-\d{2}$/.test(score.meta.date)) why.push('the run has no date');
	return why;
}

/** The release a version is: 0.8.0-dev.0 is checked as 0.8.0. */
export const releaseOf = (version) => version.replace(/[-+].*$/, '');

/** The release a version's score is kept for, its file's name. */
export const keptName = (version) => `v${releaseOf(version)}.txt`;

/** A release's numbers, to sort by. */
const numbers = (version) => version.split('.').map(Number);
const older = (a, b) => numbers(a).reduce((d, n, i) => d || n - numbers(b)[i], 0);

/** The newest release's kept score, if there is one: of those before `version`'s release when
    it's given and known, so a release's own score, or a later one's, isn't what it's checked
    against. */
export function newestKept(version) {
	const release = version && /^\d+\.\d+\.\d+/.test(version) ? releaseOf(version) : undefined;
	const kept = readdirSync(here)
		.filter((f) => /^v\d+\.\d+\.\d+\.txt$/.test(f))
		.map((f) => f.slice(1, -4))
		.filter((v) => !release || older(v, release) < 0)
		.sort(older);
	return kept.length ? join(here, `v${kept.at(-1)}.txt`) : undefined;
}

/** Keeps a score as its release's, `v<version>.txt`, and gives its path: its version the release
    the run was of, and the version itself beside it when it had a pre-release part. Never over one
    kept already, unless `replace`. */
export function keep(score, { replace = false } = {}) {
	const why = unkeepable(score);
	if (why.length) throw new Error(`Not kept as a release’s score: ${why.join('; ')}.`);
	const out = join(here, keptName(score.meta.version));
	if (existsSync(out) && !replace) throw new Error(`Not kept: ${basename(out)} is kept already (pass --replace to keep this one over it).`);
	const release = releaseOf(score.meta.version);
	const built = release === score.meta.version ? undefined : score.meta.version;
	const meta = { ...score.meta, version: release, built };
	writeFileSync(out, `# npm run model-tools at v${release}, ${day(score.meta.date)}: the score the next release is checked against.\n${formatScore({ ...score, meta })}`);
	return out;
}

/** How settings differ between two scores: a comparison is fair only without any. */
export const differences = (now, then) => SETTINGS.filter((s) => now.meta[s] !== then.meta[s]).map((s) => `${s} ${now.meta[s]} here, ${then.meta[s]} there`);

/** Lines comparing a score with an earlier one: the total, each area and each job that moved. */
export function compare(now, then) {
	const name = (s) => s.kept ?? s.meta.run;
	const key = (j) => `${j.area}: ${j.job}`;
	const before = new Map(then.jobs.map((j) => [key(j), j]));
	const both = now.jobs.filter((j) => before.has(key(j)));
	const lines = [`Against ${name(then)} (version ${then.meta.version}, ${then.meta.date}):`];
	const a = total(now.jobs);
	const b = total(then.jobs);
	const change = (x, y) => {
		const d = x.passed / x.runs - y.passed / y.runs;
		if (Math.abs(d) < 1e-9) return 'the same';
		const points = Math.round(Math.abs(d) * 100);
		return `${d > 0 ? 'up' : 'down'} ${points ? `${points} point${points === 1 ? '' : 's'}` : 'less than a point'}`;
	};
	const onlyNow = now.jobs.filter((j) => !before.has(key(j))).map(key);
	const onlyThen = then.jobs.filter((j) => !now.jobs.some((k) => key(k) === key(j))).map(key);
	if (onlyNow.length || onlyThen.length) {
		// Different jobs: the jobs both ran compare, the whole runs' scores don't.
		const c = total(both);
		const d = total(both.map((j) => before.get(key(j))));
		lines.push(both.length ? `  on the ${both.length} jobs both ran: ${ratio(d.passed, d.runs)} → ${ratio(c.passed, c.runs)}, ${change(c, d)}` : '  no job both ran');
		lines.push(`  the whole runs, not alike: ${ratio(b.passed, b.runs)} → ${ratio(a.passed, a.runs)}`);
		if (onlyNow.length) lines.push(`  new here: ${left(onlyNow, now.jobs)}`);
		if (onlyThen.length) lines.push(`  not run here: ${left(onlyThen, then.jobs)}`);
	} else lines.push(`  score ${ratio(b.passed, b.runs)} → ${ratio(a.passed, a.runs)}, ${change(a, b)}`);
	const areas = [];
	for (const area of [...new Set(both.map((j) => j.area))]) {
		const x = total(both.filter((j) => j.area === area));
		const y = total(both.filter((j) => j.area === area).map((j) => before.get(key(j))));
		if (x.passed * y.runs !== y.passed * x.runs) areas.push(`${area} ${ratio(y.passed, y.runs)} → ${ratio(x.passed, x.runs)}`);
	}
	if (areas.length) lines.push(`  areas that moved: ${areas.join(', ')}`);
	const moved = both
		.map((j) => ({ j, was: before.get(key(j)), d: j.passed / j.runs - before.get(key(j)).passed / before.get(key(j)).runs }))
		.filter((m) => Math.abs(m.d) > 1e-9)
		.sort((p, q) => p.d - q.d);
	if (moved.length) lines.push('  jobs that moved, the worst first:');
	for (const { j, was } of moved) {
		const mark = was.passed === was.runs && j.passed === 0 ? '  (lost)' : was.passed === 0 && j.passed === j.runs ? '  (gained)' : '';
		lines.push(`    ${key(j)} ${ratio(was.passed, was.runs)} → ${ratio(j.passed, j.runs)}${mark}`);
	}
	if (both.length && !moved.length) lines.push('  no job passed more or less often');
	return lines;
}

/** A loud warning that two scores weren't made the same way. */
export const notComparable = (diffs, then) => [`!! NOT COMPARABLE with ${then.kept ?? then.meta.run}: ${diffs.join('; ')}.`, '!! A score compares only with one made with the same model and settings (README.md#the-release-score).'];

/** A run file or a kept score, by its path, or by its name in this folder or `runs/`. */
export function load(path) {
	const file = [resolve(path), join(here, path), join(here, 'runs', path)].find((f) => existsSync(f));
	if (!file) throw new Error(`No run or score at ${path}`);
	return file.endsWith('.json') ? scoreRun(JSON.parse(readFileSync(file, 'utf8')), file) : parseScore(readFileSync(file, 'utf8'), file);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
	const args = process.argv.slice(2);
	const option = (name) => {
		const i = args.indexOf(name);
		if (i < 0) return undefined;
		const [, value] = args.splice(i, 2);
		if (value === undefined || value.startsWith('--')) throw new Error(`${name} needs a value.`);
		return value;
	};
	const flag = (name) => args.includes(name) && Boolean(args.splice(args.indexOf(name), 1));
	const against = option('--against');
	const version = option('--version');
	const anyway = flag('--anyway');
	const keeping = flag('--keep');
	const replace = flag('--replace');
	if (version && !/^\d+\.\d+\.\d+$/.test(version)) throw new Error(`--version is a release's, X.Y.Z, not ${version}.`);
	if (replace && !keeping) throw new Error('--replace goes with --keep.');
	if (args.length !== 1) throw new Error('Name one run file (runs/<time>-<model>.json) or kept score (v0.8.0.txt).');
	const score = load(args[0]);
	if (version) score.meta.version = version;
	process.stdout.write(formatScore(score));
	const why = unkeepable(score);
	if (score.missing.length || score.short.length) console.log(`\nA partial run, scored for what it ran: ${why[0]}.`);
	const earlier = against ? undefined : newestKept(score.meta.version);
	const then = against ? load(against) : earlier && load(earlier);
	let code = 0;
	// A kept score and the run it was made from are the one run: nothing to compare.
	if (then && then.meta.run !== score.meta.run) {
		const diffs = differences(score, then);
		console.log('');
		if (diffs.length) {
			console.log(notComparable(diffs, then).join('\n'));
			if (!anyway) console.log('!! Not compared: pass --anyway to compare them all the same.');
			code = anyway ? 0 : 1;
		}
		if (!diffs.length || anyway) console.log(compare(score, then).join('\n'));
	} else if (then) console.log(`\n${then.kept ?? then.meta.run} is the same run: nothing to compare.`);
	else console.log('\nNo earlier release’s score is kept to compare with.');
	if (keeping) {
		try {
			console.log(`\nKept as ${keep(score, { replace })}`);
		} catch (e) {
			console.log(`\n${e.message}`);
			code = 1;
		}
	}
	process.exitCode = code;
}
