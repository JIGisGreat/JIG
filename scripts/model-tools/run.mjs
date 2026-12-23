/* `npm run model-tools -- [--release] [--model <name>] [--ollama <url>] [--context 65536] [--thinking] [--repeat N] [--port 8733] [job…]`: asks a real
   model to do common jobs through node tools (jobs.mjs), on a scratch engine of its own, and
   records every call it makes. Without `--ollama`, the model is JIG's own, your default chat
   model unless named, lent from your JIG (lend.mjs). `--release` runs it as a release's score is
   made (score.mjs), and the score is printed at the end. With `--repeat`, each pass starts from
   a fresh install (fresh.mjs). See README.md. */

import { existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from '@playwright/test';
import { engineCall, outsideScratch, portInUse, scratchEnv, scratchProcesses, signUp } from '../scratch-env.mjs';
import { makeAgent, startOver } from './fresh.mjs';
import { CATEGORIES, JOBS } from './jobs.mjs';
import { lendable, lendRuntime, ownJig } from './lend.mjs';
import { compare, differences, formatScore, load, newestKept, notComparable, RELEASE, scoreRun, unkeepable } from './score.mjs';
import { stray, things } from './setup.mjs';

const args = process.argv.slice(2);
const flag = (name) => args.includes(name) && Boolean(args.splice(args.indexOf(name), 1));
// A release's score: its model and settings fixed, so the next release's compares (README.md#the-release-score).
const release = flag('--release');
if (release && ['--model', '--ollama', '--context', '--thinking', '--repeat'].some((o) => args.includes(o))) throw new Error('--release sets the model, context, thinking and repeat itself: leave them out.');
if (release) args.push('--model', RELEASE.model, '--context', String(RELEASE.context), '--repeat', String(RELEASE.repeat));
const option = (name) => {
	const i = args.indexOf(name);
	if (i < 0) return undefined;
	const [, value] = args.splice(i, 2);
	if (value === undefined || value.startsWith('--')) throw new Error(`${name} needs a value.`);
	return value;
};
const named = option('--model');
const ollama = release ? undefined : (option('--ollama') ?? process.env.OLLAMA_HOST);
// Without an Ollama server, JIG's own runtime and the model, from your JIG.
const own = ollama && !named?.startsWith('jig:') ? null : ownJig();
const model = own ? `jig:${(named ?? own.chat ?? '').replace(/^jig:/, '')}` : named;
const port = option('--port') ?? '8733';
const turnTimeout = Number(option('--timeout') ?? 300) * 1000;
// The tools take about 24,000 tokens, and a skill and a few results fill 32,768 (README.md);
// Ollama's own default window, a few thousand, drops the prompt's start without a word.
const context = Number(option('--context') ?? 65536);
const repeat = Math.max(1, Number(option('--repeat') ?? 1));
// The agent's Thinking, so a run records why it called what it did (or nothing).
const thinking = flag('--thinking');
if (!model || model === 'jig:') throw new Error('Name a model that can use tools (--model qwen35-9b-Q6_K), or set one of JIG’s own as the default chat model in Preferences › AI › Default Models; or name an Ollama server (--ollama http://host:11434 --model qwen3:8b).');
if (port === '8730') throw new Error('8730 is the developer’s engine: pick another port.');
if (release && args.length) throw new Error(`--release runs every job: leave out ${args.join(', ')}.`);
const jobs = args.length ? JOBS.filter((j) => args.includes(j.name) || args.includes(j.area)) : JOBS;
if (!jobs.length) throw new Error(`No job or area named ${args.join(', ')}: ${JOBS.map((j) => j.name).join(', ')}`);

const engine = `http://127.0.0.1:${port}`;
if (await portInUse(port)) throw new Error(`Port ${port} is in use: stop what's on it first, or pass --port.`);

const call = (method, path, body) => engineCall(engine, method, path, body);

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/** The chat once its turn's reply is saved (just after its run ends). */
async function replied(chat) {
	for (const end = Date.now() + turnTimeout; Date.now() < end; await sleep(500)) {
		const c = await call('GET', `/api/chats/${chat}`);
		const last = c.messages_list.at(-1);
		if (last?.role === 'assistant' && last.status && c.messages_list.some((m) => m.role === 'user')) return c;
	}
	await call('POST', `/api/chats/${chat}/stop`).catch(() => {});
	return call('GET', `/api/chats/${chat}`);
}

/** A turn's tool calls, each with what it gave back, and its reply. */
function turn(messages) {
	const calls = [];
	for (const m of messages) {
		for (const c of m.tool_calls ?? []) calls.push({ tool: c.function.name, arguments: c.function.arguments });
		if (m.role === 'tool') {
			const open = calls.find((c) => c.result === undefined && c.tool === m.tool_name) ?? calls.find((c) => c.result === undefined);
			if (open) open.result = m.content;
		}
	}
	const reply = messages.filter((m) => m.role === 'assistant').at(-1);
	return { calls, reply: reply?.content ?? '', thinking: reply?.thinking ?? '', status: reply?.status, error: reply?.error };
}

/** Render Layout's Chromium: JIG_CHROMIUM's, or Playwright's own Chrome Headless Shell where it's
    installed, as the browser suite's engine has it, so nothing is downloaded. */
function headlessShell() {
	if (process.env.JIG_CHROMIUM) return process.env.JIG_CHROMIUM;
	const shell = chromium.executablePath().replace(/chromium-(\d+)\/chrome-linux64\/chrome$/, 'chromium_headless_shell-$1/chrome-headless-shell-linux64/chrome-headless-shell');
	return existsSync(shell) ? shell : undefined;
}
const shell = headlessShell();

// Checked before the engine starts, lent once it has (lend.mjs).
if (own) lendable(own, model.slice('jig:'.length));
const home = mkdtempSync(join(tmpdir(), 'jig-model-tools-'));
// A home of its own, as every scratch engine has; only the Ollama server is real, or JIG's
// runtime and the model's files, linked from yours.
const { start, stop } = scratchProcesses(home);
const child = start('uv', ['run', '--project', 'engine', 'jig', '--port', port], {
	...scratchEnv(home),
	...(own ? {} : { OLLAMA_HOST: ollama }),
	...(shell ? { JIG_CHROMIUM: shell } : {})
});

const started = new Date();
const out = join(dirname(fileURLToPath(import.meta.url)), 'runs', `${started.toISOString().replace(/[:.]/g, '-').slice(0, 19)}-${model.replace(/[^\w.-]+/g, '_')}.json`);
const { version } = JSON.parse(readFileSync(new URL('../../package.json', import.meta.url), 'utf8'));
const settings = { model, context, thinking };
const results = [];
let size;
// Why the run stopped before its last job, if it did.
let ended;

/** The run as it stands, written after each job and as the run stops, so one that ends early
    keeps what it did. */
function record() {
	const passed = results.filter((r) => r.ok).length;
	const run = { model, version, when: started.toISOString(), context, thinking, repeat, categories: CATEGORIES, size, passed, results, ...(ended ? { ended } : {}) };
	mkdirSync(dirname(out), { recursive: true });
	writeFileSync(out, JSON.stringify(run, null, '\t') + '\n');
	return run;
}

/** A job: its setup, its chat's turn and its check. Whatever goes wrong on the way, an engine call
    refused in its setup too, is the job's failure, and the run goes on. */
async function runJob(api, job) {
	let stage = 'setup';
	let t = { calls: [], reply: '', thinking: '' };
	let wrong;
	let began;
	try {
		await job.setup?.(api);
		stage = 'turn';
		const chat = (await call('POST', '/api/chats', { agent: api.agent.key })).id;
		// A job that names what it changes fails on anything else it made or changed (H71).
		const before = job.changes && (await things(api));
		began = Date.now();
		await call('POST', `/api/chats/${chat}/send`, { text: job.message });
		const { messages_list: messages } = await replied(chat);
		t = turn(messages.slice(messages.findLastIndex((m) => m.role === 'user') + 1));
		stage = 'check';
		wrong = t.status === 'done' ? await job.check(api, t.reply, chat).catch((e) => `the check failed: ${e.message}`) : `the turn ${t.status ?? 'timed out'}${t.error ? `: ${t.error.message ?? t.error}` : ''}`;
		const extra = before && !wrong ? stray(before, await things(api), job.changes) : [];
		if (extra.length) wrong = `it also ${extra.join(', ')}`;
	} catch (e) {
		wrong = `the ${stage} failed: ${e.message}`;
	}
	const seconds = began ? (Date.now() - began) / 1000 : 0;
	return { job: job.name, area: job.area, message: job.message, ok: !wrong, wrong, seconds, ...t };
}

try {
	// Its account, and a token every call sends (docs/architecture/sign-in/sessions.md#api-tokens).
	const account = await signUp(engine, home).catch((e) => {
		throw new Error(`The engine didn't start: ${e.message}\n${child.log}`);
	});
	const scratch = async () => {
		const outside = outsideScratch(await call('GET', '/api/health'), home);
		if (outside.length) throw new Error(`The engine isn't the scratch one: ${outside.join(', ')}`);
	};
	await scratch();
	if (own) lendRuntime(own, home, model.slice('jig:'.length));
	// What jobs keep on it (the graph jobs' notes, the shipped automations) is a pass's own, so each
	// pass has a new one.
	let api = { call, agent: await makeAgent(call, settings), replied };
	size = await call('GET', `/api/agents/${api.agent.id}/size`);
	const times = repeat > 1 ? `, ${repeat} times, each from a fresh install` : '';
	console.log(`${model}: ${jobs.length} jobs${times}, tools from ${CATEGORIES.join(', ')} (about ${size.tokens} tokens a call), a context of ${context}${thinking ? ', thinking' : ''}\n`);
	if (context && size.tokens > context / 2) console.log(`The tools take over half the context: pass a larger --context.\n`);

	for (let pass = 1; pass <= repeat; pass++) {
		if (pass > 1) {
			// Each pass from a fresh install, so it doesn't find the last one's tasks and files; within
			// a pass, jobs build on each other in order.
			await scratch();
			await startOver(engine, account);
			if (own) lendRuntime(own, home, model.slice('jig:'.length));
			api = { call, agent: await makeAgent(call, settings), replied };
			console.log(`\nPass ${pass} of ${repeat}, from a fresh install:`);
		}
		for (const job of jobs) {
			const result = await runJob(api, job);
			results.push(result);
			record();
			console.log(`${result.ok ? '✓' : '✗'} ${job.name} (${result.seconds.toFixed(0)} s, ${result.calls.length} calls)${result.wrong ? `: ${result.wrong}` : ''}`);
			for (const c of result.calls) console.log(`    ${c.tool}(${JSON.stringify(c.arguments)})`);
			if (!result.reply.trim() && result.status === 'done') console.log('    (an empty reply)');
		}
	}
} catch (e) {
	ended = e.message;
	throw e;
} finally {
	await stop();
	record();
	console.log(`\n${results.filter((r) => r.ok).length} of ${results.length} done${ended ? `, and the run stopped early: ${ended.split('\n')[0]}` : ''}.`);
	console.log(`Calls recorded in ${out}`);
}

// Its score; a release's, compared with the last release's kept score, and how to keep it (score.mjs).
const score = scoreRun(record(), out);
process.stdout.write(`\n${formatScore(score)}`);
if (release) {
	const earlier = newestKept(score.meta.version);
	const kept = earlier && load(earlier);
	const diffs = kept ? differences(score, kept) : [];
	if (!kept) console.log('\nNo earlier release’s score is kept to compare with.');
	else console.log(`\n${(diffs.length ? notComparable(diffs, kept) : compare(score, kept)).join('\n')}`);
	const why = unkeepable(score);
	console.log(why.length ? `\nNot a release’s score: ${why.join('; ')}.` : `\nKeep it as the release’s: node scripts/model-tools/score.mjs ${out} --keep`);
}
