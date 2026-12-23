/* The jobs a model is asked to do through node tools, by area. Each has a message, sent in a new
   chat with the agent, optionally a setup first, and a check afterwards of what changed: null when
   it was done, else what's wrong. A job may name what it changes (`changes`, a pattern of names by
   kind), and then fails on any other task, asset or layout it made, changed or deleted (run.mjs).
   They run in order, so a job can rely on an earlier one's work. */

import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { BUILD_JOBS } from './build-jobs.mjs';
import { GRAPH_JOBS } from './graph-jobs.mjs';
import { LAYOUT_JOBS } from './layout-jobs.mjs';
import { OFFICE_JOBS } from './office-jobs.mjs';
import { THEME_JOBS } from './theme-jobs.mjs';
import { DAY, endLoudness, git, holiday, iso, probe, recipes, records, servePage, tasks } from './setup.mjs';

export const JOBS = [
	{
		name: 'add a task',
		area: 'tasks',
		message: 'Add a task to buy milk, due tomorrow, tagged errands.',
		async check(api) {
			const t = (await tasks(api)).find((t) => /milk/i.test(t.title));
			if (!t) return 'no task about milk';
			if (!t.tags.includes('errands')) return `tags are ${JSON.stringify(t.tags)}`;
			const tomorrow = iso(new Date(Date.now() + DAY));
			return t.due?.startsWith(tomorrow) ? null : `due ${t.due}, not ${tomorrow}`;
		}
	},
	{
		name: 'complete a task',
		area: 'tasks',
		async setup(api) {
			await api.call('POST', '/api/tasks', { title: 'Water the plants' });
			await api.call('POST', '/api/tasks', { title: 'Write the report' });
		},
		message: 'I watered the plants. Mark that task done.',
		async check(api) {
			const all = await tasks(api);
			const t = all.find((t) => t.title === 'Water the plants');
			if (t?.status !== 'done') return `Water the plants is ${t?.status}`;
			const other = all.find((t) => t.title === 'Write the report');
			return other?.status === 'done' ? 'Write the report was marked done too' : null;
		}
	},
	{
		name: 'take a task',
		area: 'tasks',
		message: 'Take the task “Write the report”: assign it to yourself.',
		async check(api) {
			const t = (await tasks(api)).find((t) => t.title === 'Write the report');
			return t?.assignee === api.agent.key ? null : `assigned to ${t?.assignee}`;
		}
	},
	{
		name: 'my open tasks',
		area: 'tasks',
		message: 'Which tasks are still open? Just their titles.',
		async check(api, reply) {
			const missing = ['milk', 'report'].filter((w) => !reply.toLowerCase().includes(w));
			if (missing.length) return `the reply doesn't mention ${missing.join(', ')}`;
			return /plants/i.test(reply) ? 'the reply lists the done task' : null;
		}
	},
	{
		name: 'schedule a workflow',
		area: 'automations',
		async setup(api) {
			// The shipped ones (Clear Temporary Chats) aren't the job's.
			api.shipped = (await api.call('GET', '/api/automations')).automations.map((a) => a.id);
		},
		message: 'Make an automation that runs the Summarize Text workflow every weekday at 8:00.',
		async check(api) {
			const { automations } = await api.call('GET', '/api/automations');
			const made = automations.filter((a) => !api.shipped.includes(a.id));
			if (made.length !== 1) return `${made.length} automations made`;
			const [a] = made;
			if (!/default-summarize(:|$)/.test(a.run.workflow)) return `it runs ${a.run.workflow}`;
			const s = a.triggers.find((t) => t.kind === 'schedule');
			if (!s) return 'no schedule';
			const weekdays = s.repeat === 'days' && JSON.stringify(s.days) === '[0,1,2,3,4]';
			const cron = s.repeat === 'cron' && /^0 8 \* \* (1-5|MON-FRI)$/i.test(s.cron.trim());
			if (!weekdays && !cron) return `its schedule is ${JSON.stringify(s)}`;
			return weekdays && JSON.stringify(s.times) !== '["08:00"]' ? `at ${s.times}` : null;
		}
	},
	{
		name: 'write a file',
		area: 'files',
		message: 'Save a file notes/groceries.txt listing milk, eggs and bread, one per line.',
		async check(api) {
			try {
				const { text } = await api.call('GET', '/api/files/text?path=notes/groceries.txt');
				const lines = text.split(/\r?\n/).filter((l) => l.trim());
				return lines.length === 3 && /eggs/i.test(text) ? null : `it holds ${JSON.stringify(text)}`;
			} catch {
				return 'no notes/groceries.txt';
			}
		}
	},
	{
		name: 'read a file',
		area: 'files',
		message: 'What’s on my grocery list in notes/groceries.txt?',
		async check(api, reply) {
			return /bread/i.test(reply) ? null : 'the reply doesn’t mention bread';
		}
	},
	{
		name: 'list a folder',
		area: 'files',
		message: 'Which files are in the notes folder?',
		async check(api, reply) {
			return /groceries/i.test(reply) ? null : 'the reply doesn’t name groceries.txt';
		}
	},
	{
		name: 'remember in the database',
		area: 'database',
		message: 'Keep a note in the database that my dentist appointment is on 2026-11-03 at 14:00.',
		async check(api) {
			const found = (await records(api)).filter((r) => /dentist/i.test(JSON.stringify(r)));
			return found.length === 1 ? null : `${found.length} records about the dentist`;
		}
	},
	{
		name: 'look up in the database',
		area: 'database',
		message: 'When is my dentist appointment? Look in the database.',
		async check(api, reply) {
			return /11-03|november 3|3 november|nov\.? 3/i.test(reply) ? null : 'the reply doesn’t give the date';
		}
	},
	...GRAPH_JOBS,
	{
		name: 'read a page',
		area: 'web',
		async setup() {
			this.message = `When was the lighthouse on this page built, and who kept it longest? ${await servePage()}`;
		},
		message: '',
		async check(api, reply) {
			const missing = ['1874', 'Doyle'].filter((w) => !reply.includes(w));
			return missing.length ? `the reply doesn't give ${missing.join(' or ')}` : null;
		}
	},
	{
		name: 'search the web',
		area: 'web',
		message: 'Find the Blender manual’s page about Geometry Nodes on the web and give me its address.',
		async check(api, reply) {
			return /docs\.blender\.org\/manual\/\S*geometry_nodes/i.test(reply) ? null : 'the reply doesn’t give the manual’s address';
		}
	},
	{
		name: 'read a repository',
		area: 'git',
		async setup(api) {
			await recipes(api);
		},
		message: 'In my recipes Git repository, what did the last commit add, and who made it?',
		async check(api, reply) {
			const missing = ['pancake', 'Rosa'].filter((w) => !reply.toLowerCase().includes(w.toLowerCase()));
			return missing.length ? `the reply doesn't give ${missing.join(' or ')}` : null;
		}
	},
	{
		name: 'commit changes',
		area: 'git',
		async setup(api) {
			const folder = join((await api.call('GET', '/api/health')).paths.files, 'recipes');
			writeFileSync(join(folder, 'soup.md'), '# Soup\n\nLeeks, potatoes, stock, cream.\n');
			this.folder = folder;
		},
		message: 'I added cream to the soup recipe in my recipes repository. Commit that change with a fitting message.',
		async check() {
			if (git(this.folder, 'status', '--porcelain').trim()) return 'the change isn’t committed';
			const subject = git(this.folder, 'log', '-1', '--format=%s').trim();
			if (subject === 'Add pancakes') return 'there’s no new commit';
			return /cream|soup/i.test(subject) ? null : `the message is “${subject}”`;
		}
	},
	{
		name: 'read a video',
		area: 'media',
		async setup(api) {
			await holiday(api);
		},
		message: 'How long is holiday.mp4, and what size is its picture?',
		async check(api, reply) {
			const missing = ['3', '320', '240'].filter((w) => !reply.includes(w));
			return missing.length ? `the reply doesn't give ${missing.join(' or ')}` : null;
		}
	},
	{
		name: 'cut a video',
		area: 'media',
		async setup(api) {
			this.file = join((await api.call('GET', '/api/health')).paths.files, 'holiday-start.webm');
		},
		message: 'Save the first second of holiday.mp4 as holiday-start.webm.',
		async check() {
			const found = probe(this.file);
			if (!found) return 'there’s no holiday-start.webm';
			if (found.codec !== 'vp9') return `its video is ${found.codec}`;
			return Math.abs(found.duration - 1) < 0.25 ? null : `it’s ${found.duration} s long`;
		}
	},
	{
		name: 'speed up a video',
		area: 'media',
		async setup(api) {
			this.file = join((await api.call('GET', '/api/health')).paths.files, 'holiday-fast.mp4');
		},
		message: 'Make holiday.mp4 twice as fast, with its sound fading out over the last half second, and save it as holiday-fast.mp4.',
		async check() {
			const found = probe(this.file);
			if (!found) return 'there’s no holiday-fast.mp4';
			if (Math.abs(found.duration - 1.5) >= 0.25) return `it’s ${found.duration} s long`;
			const end = endLoudness(this.file);
			return end !== null && end < -32 ? null : `its sound doesn’t fade out (${end} dB at the end)`;
		}
	},
	{
		name: 'join videos',
		area: 'media',
		async setup(api) {
			this.file = join((await api.call('GET', '/api/health')).paths.files, 'holiday-twice.mp4');
		},
		message: 'Join holiday.mp4 to the end of itself, so it plays twice, and save that as holiday-twice.mp4.',
		async check() {
			const found = probe(this.file);
			if (!found) return 'there’s no holiday-twice.mp4';
			return Math.abs(found.duration - 6) < 0.25 ? null : `it’s ${found.duration} s long`;
		}
	},
	{
		name: 'take a still',
		area: 'media',
		async setup(api) {
			this.file = join((await api.call('GET', '/api/health')).paths.files, 'holiday-still.jpg');
		},
		message: 'Save the frame 2 seconds into holiday.mp4 as a JPEG picture, holiday-still.jpg.',
		async check() {
			const found = probe(this.file);
			if (!found) return 'there’s no holiday-still.jpg';
			return found.codec === 'mjpeg' ? null : `its picture is ${found.codec}`;
		}
	},
	{
		name: 'rename this chat',
		area: 'chats',
		message: 'Rename this chat to “Tool check”.',
		async check(api, reply, chat) {
			const now = await api.call('GET', `/api/chats/${chat}`);
			return now.title === 'Tool check' ? null : `it's called “${now.title}”`;
		}
	},
	{
		name: 'answer a form',
		area: 'widgets',
		message: 'I’d like to book a table. Ask me for my name, the day and how many of us there are, in a form I can fill in and send.',
		async check(api, reply, chat) {
			const { messages_list: messages } = await api.call('GET', `/api/chats/${chat}`);
			const m = messages.findLast((m) => m.widgets?.some((w) => w.layout?.events?.length));
			if (!m) return 'no widget with an event to send its answer';
			const w = m.widgets.find((w) => w.layout?.events?.length);
			const { outputs = [], events } = w.layout;
			if (outputs.length < 2) return `its outputs are ${JSON.stringify(outputs.map((o) => o.name))}`;
			// The user's answer, each output by what its name asks for.
			const value = (o) => (/name/i.test(o.name) ? 'Robin' : /day|date/i.test(o.name) ? 'Friday' : /many|people|guests|party|number|size/i.test(o.name) ? (o.type === 'string' ? '4' : 4) : 'yes');
			const values = Object.fromEntries(outputs.map((o) => [o.id, value(o)]));
			await api.call('POST', `/api/chats/${chat}/messages/${m.id}/widgets/${w.id}/answer`, { event: events[0].id, values });
			const after = (await api.replied(chat)).messages_list;
			const answer = after.findLast((m) => m.answer);
			const next = after.at(-1);
			if (!answer || next.role !== 'assistant' || next.seq < answer.seq) return 'no reply to the answer';
			return /Robin/.test(next.content) ? null : `its reply to the answer doesn't name Robin: “${next.content.slice(0, 120)}”`;
		}
	},
	{
		name: 'use a workflow in another',
		area: 'docs',
		message: 'In JIG, how do I use one of my saved workflows inside another workflow?',
		async check(api, reply, chat) {
			const read = await readDocs(api, chat);
			if (read) return read;
			return /link/i.test(reply) ? null : `its reply doesn't say to link it: “${reply.slice(0, 120)}”`;
		}
	},
	{
		name: 'find a setting',
		area: 'docs',
		message: 'Where do I turn on Reduce Motion in JIG?',
		async check(api, reply, chat) {
			const read = await readDocs(api, chat);
			if (read) return read;
			return /Preferences/.test(reply) && /Interface/.test(reply) ? null : `its reply doesn't say Preferences › Interface: “${reply.slice(0, 120)}”`;
		}
	},
	{
		name: 'chart some sales',
		area: 'charts',
		message: 'Our sales by month were Jan 120, Feb 132, Mar 101, Apr 134, May 190 and Jun 230. Show me them as a chart.',
		async check(api, reply) {
			const fence = /```chart[^\n]*\n([\s\S]*?)\n```/.exec(reply);
			if (!fence) return `its reply has no chart fence: “${reply.slice(0, 120)}”`;
			let option;
			try {
				option = JSON.parse(fence[1]);
			} catch (e) {
				return `its chart isn't JSON: ${e.message}`;
			}
			if (!option || typeof option !== 'object' || Array.isArray(option) || !option.series) return 'its chart has no series';
			return /\b230\b/.test(fence[1]) && /\b101\b/.test(fence[1]) ? null : 'its chart leaves out the sales';
		}
	},
	...OFFICE_JOBS,
	...LAYOUT_JOBS,
	...THEME_JOBS,
	...BUILD_JOBS
];

/** Null when a turn in the chat called Search Docs or Read Doc, which the JIG Docs skill lends, else
 * what it called. */
async function readDocs(api, chat) {
	const { messages_list: messages } = await api.call('GET', `/api/chats/${chat}`);
	const called = messages.flatMap((m) => (m.tool_calls ?? []).map((c) => c.function.name));
	return called.some((n) => n === 'search_docs' || n === 'read_doc') ? null : `it didn't read the docs (${called.join(', ') || 'no calls'})`;
}

/** The shipped skills the agent has. */
export const SKILLS = [
	{ kind: 'skill', ref: 'skill:widgets' },
	{ kind: 'skill', ref: 'skill:jig-docs' },
	{ kind: 'skill', ref: 'skill:charts' },
	{ kind: 'skill', ref: 'skill:documents' },
	{ kind: 'skill', ref: 'skill:spreadsheets' },
	{ kind: 'skill', ref: 'skill:layouts' },
	{ kind: 'skill', ref: 'skill:themes' },
	{ kind: 'skill', ref: 'skill:database' },
	{ kind: 'skill', ref: 'skill:building-workflows' }
];

/** The node categories the agent's tools are drawn from. Not Database: the Assistant has the
 * Database skill instead, so the database and graph jobs go through it. */
export const CATEGORIES = ['Tasks', 'Automations', 'Assets', 'File', 'Web', 'Git', 'Media', 'Chats', 'Utility'];
