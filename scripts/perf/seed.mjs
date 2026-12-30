/* Fills the scratch engine with a lot of data: what each measurement opens. */

import { deflateSync, crc32 } from 'node:zlib';
import { authorization, engineCall as call } from '../scratch-env.mjs';
import { activitySeed as activity } from './activity.mjs';
import { agentsSeed as agents } from './agents.mjs';
import { findSeed as find } from './finding.mjs';
import { contactsSeed as contacts } from './contacts.mjs';
import { prefsSeed as prefs } from './preferences.mjs';
import { sitesSeed as sites } from './sites.mjs';
import { stateSeed as state } from './state.mjs';
import { viewerSeed as viewer } from './viewer.mjs';
import { videoSeed as video } from './video.mjs';

/** Big Graph: Text Basics copied 80 times, 481 nodes; Framed Graph, the same with a labelled
    frame around each copy (80 frames, 561 nodes); and Zoned Graph, each copy in a For Each zone
    (80 zones, 641 nodes). */
async function graph(engine) {
	const src = await call(engine, 'GET', '/api/workflows/default-text-basics');
	const g = src.groups.root;
	const tmpl = g.nodes.filter((n) => n.type !== 'core.group_output');
	const out = g.nodes.find((n) => n.type === 'core.group_output');
	const nodes = [];
	const links = [];
	for (let i = 0; i < 80; i++) {
		const dx = (i % 10) * 1200;
		const dy = Math.floor(i / 10) * 700;
		for (const n of tmpl) nodes.push({ ...n, id: `${n.id}${i}`, position: [n.position[0] + dx, n.position[1] + dy] });
		for (const l of g.links) {
			if (l.to[0] === out.id) continue;
			links.push({ ...l, id: `${l.id}_${i}`, from: [l.from[0] + i, l.from[1]], to: [l.to[0] + i, l.to[1]] });
		}
	}
	nodes.push(out);
	links.push({ id: 'lout', from: ['case0', 'string'], to: [out.id, 'text'] });
	const doc = { ...src, id: 'big-graph', name: 'Big Graph', groups: { root: { ...g, name: 'Big Graph', nodes, links } } };
	await call(engine, 'PUT', '/api/workflows/big-graph', doc);
	const framed = nodes.map((n) => (n.id === out.id ? n : { ...n, parent: `frame${n.id.match(/\d+$/)[0]}` }));
	for (let i = 0; i < 80; i++) {
		framed.push({ id: `frame${i}`, type: 'core.frame', position: [(i % 10) * 1200 - 40, Math.floor(i / 10) * 700 - 60], values: {}, properties: {}, ui: { label: `Copy ${i}` } });
	}
	const root = { ...g, name: 'Framed Graph', nodes: framed, links };
	await call(engine, 'PUT', '/api/workflows/framed-graph', { ...src, id: 'framed-graph', name: 'Framed Graph', groups: { root } });
	// Each copy in a For Each zone, its strings from Element and its result gathered.
	const zoned = [...nodes];
	const zoneLinks = [...links];
	for (let i = 0; i < 80; i++) {
		const dx = (i % 10) * 1200;
		const dy = Math.floor(i / 10) * 700;
		const results = [{ id: 'r', name: 'Result', type: 'any' }];
		zoned.push(
			{ id: `fi${i}`, type: 'logic.for_each_input', position: [dx - 950, dy + 200], values: {}, properties: {}, ui: {}, pair: `fo${i}` },
			{ id: `fo${i}`, type: 'logic.for_each_output', position: [dx + 300, dy - 20], values: {}, properties: {}, ui: {}, items: { results } }
		);
		for (const s of ['a', 'b', 'c']) zoneLinks.push({ id: `le${s}${i}`, from: [`fi${i}`, 'element'], to: [`${s}${i}`, 'string'] });
		zoneLinks.push({ id: `lr${i}`, from: [`case${i}`, 'string'], to: [`fo${i}`, 'r'] });
	}
	const zonedRoot = { ...g, name: 'Zoned Graph', nodes: zoned, links: zoneLinks };
	await call(engine, 'PUT', '/api/workflows/zoned-graph', { ...src, id: 'zoned-graph', name: 'Zoned Graph', groups: { root: zonedRoot } });
	return `Big Graph: ${nodes.length} nodes, ${links.length} links; Framed Graph: ${framed.length} nodes; Zoned Graph: 80 zones, ${zoned.length} nodes`;
}

/** Dense Graph (QA-154): 1,000 nodes and 2,000 links. 600 Strings in a grid of 30 rows, each
    linked into one Join Strings (a multi-input of 600 links), and 399 Replace Strings among them,
    each taking its string, find and replace from three of them. */
async function dense(engine) {
	const src = await call(engine, 'GET', '/api/workflows/default-text-basics');
	const at = (i, dx = 0) => [Math.floor(i / 30) * 520 + dx, (i % 30) * 160];
	const nodes = [];
	const links = [];
	for (let i = 0; i < 600; i++) {
		nodes.push({ id: `s${i}`, type: 'input.string', position: at(i), values: { string: `String ${i}` }, properties: {}, ui: {} });
		links.push({ id: `j${i}`, from: [`s${i}`, 'string'], to: ['join', 'strings'], order: i });
	}
	for (let i = 0; i < 399; i++) {
		nodes.push({ id: `r${i}`, type: 'text.replace', position: at(i, 240), values: {}, properties: {}, ui: {} });
		for (const [k, socket] of ['string', 'find', 'replace'].entries()) links.push({ id: `r${i}${socket}`, from: [`s${(i + k * 200) % 600}`, 'string'], to: [`r${i}`, socket] });
	}
	nodes.push({ id: 'join', type: 'text.join', position: [11000, 2000], values: { delimiter: ', ' }, properties: {}, ui: {} });
	const out = src.groups.root.nodes.find((n) => n.type === 'core.group_output');
	nodes.push({ ...out, position: [11400, 2000] });
	links.push({ id: 'lout', from: ['join', 'string'], to: [out.id, 'text'] });
	const root = { ...src.groups.root, name: 'Dense Graph', nodes, links };
	await call(engine, 'PUT', '/api/workflows/dense-graph', { ...src, id: 'dense-graph', name: 'Dense Graph', groups: { root } });
	return `Dense Graph: ${nodes.length} nodes, ${links.length} links, 600 into one Join Strings`;
}

/** Long chat: 500 messages of Markdown. */
async function chat(engine) {
	const made = await call(engine, 'POST', '/api/chats', { agent: 'assistant', title: 'Long chat' });
	const id = made.id ?? made.chat?.id;
	const para =
		'Here is a **Markdown** reply with `code`, a list:\n\n- one\n- two\n- three\n\n' +
		'```python\nfor i in range(10):\n    print(i)\n```\n\nAnd a closing paragraph of ordinary text. ';
	for (let i = 0; i < 250; i++) {
		await call(engine, 'POST', `/api/chats/${id}/messages`, { role: 'user', content: `Question ${i}: how does this work?` });
		await call(engine, 'POST', `/api/chats/${id}/messages`, { role: 'assistant', content: `Answer ${i}.\n\n` + para + para });
	}
	return 'Long chat: 500 messages';
}

async function tasks(engine) {
	for (let i = 0; i < 500; i++) await call(engine, 'POST', '/api/tasks', { title: `Task number ${i}`, notes: 'Some notes '.repeat(5) });
	return '500 tasks';
}

/** The database's `big` table: 5,000 rows. */
async function table(engine) {
	await call(engine, 'POST', '/api/database/tables', { name: 'big' });
	const query =
		"FOR $i IN $xs { CREATE big CONTENT { n: $i, name: 'row ' + <string>$i, note: 'a note about the row', score: $i * 3 % 97, done: $i % 2 = 0 }; };";
	for (let start = 0; start < 5000; start += 500) {
		const xs = Array.from({ length: 500 }, (_, k) => start + k);
		await call(engine, 'POST', '/api/database/execute', { query, variables: { xs } });
	}
	return 'table big: 5,000 rows';
}

/** 300 prompts and 300 skills. */
async function library(engine) {
	for (let i = 0; i < 300; i++) {
		await call(engine, 'POST', '/api/prompts', { name: `Prompt ${i}`, template: `Say {thing} ${i} times.` });
		await call(engine, 'POST', '/api/skills', { name: `Skill ${i}`, description: `Skill number ${i}`, instructions: 'Do the thing. '.repeat(20) });
	}
	return '300 prompts, 300 skills';
}

/** 300 workflows, copies of Text Basics, each linking the one before it, which the Resource
    Manager lists with their users. */
async function workflows(engine) {
	const src = await call(engine, 'GET', '/api/workflows/default-text-basics');
	const g = src.groups.root;
	for (let i = 0; i < 300; i++) {
		const id = `workflow-${i}`;
		const groups = { root: { ...g, name: `Workflow ${i}` } };
		if (i) {
			const key = `lib:workflow-${i - 1}:root`;
			groups.root = { ...groups.root, nodes: [...g.nodes, { id: 'before', type: 'core.group', position: [0, -300], group: key }] };
			groups[key] = { name: `Workflow ${i - 1}`, link: { workflow: `workflow-${i - 1}`, group: 'root' }, interface: { inputs: [], outputs: [] } };
		}
		await call(engine, 'PUT', `/api/workflows/${id}`, { ...src, id, name: `Workflow ${i}`, groups });
	}
	return '300 workflows, each linking the one before';
}

/** 500 chats, 20 of them pinned and 100 in 10 folders. */
async function chats(engine) {
	const folders = [];
	for (let i = 0; i < 10; i++) folders.push((await call(engine, 'POST', '/api/chat-folders', { name: `Folder ${i}` })).id);
	for (let i = 0; i < 500; i++) {
		const made = await call(engine, 'POST', '/api/chats', { agent: 'assistant', title: `Chat number ${i}` });
		if (i < 20) await call(engine, 'PATCH', `/api/chats/${made.id}`, { pinned: true });
		else if (i < 120) await call(engine, 'PATCH', `/api/chats/${made.id}`, { folder: folders[i % 10] });
	}
	return '500 chats: 20 pinned, 100 in 10 folders';
}

/** 900 files in 30 folders, under `big/` in the files folder. */
async function files(engine) {
	for (let f = 0; f < 30; f++) {
		for (let i = 0; i < 30; i++) {
			await call(engine, 'PUT', '/api/files/text', { path: `big/folder ${f}/file ${i}.md`, text: `File ${i}\n`, overwrite: true });
		}
	}
	return '900 files in 30 folders';
}

/** A 96-pixel PNG, a diagonal from one colour to another, `n` (under 512) making each one
    different: the same picture twice would be one resource. */
function png(n) {
	const size = 96;
	const rows = Buffer.alloc((size * 3 + 1) * size);
	const a = [(n * 37) % 256, Math.floor(n / 256) * 100, (n * 53) % 256];
	const b = [255 - a[1], a[2], 255 - a[0]];
	for (let y = 0; y < size; y++) {
		for (let x = 0; x < size; x++) {
			const t = (x + y) / (2 * size - 2);
			for (let c = 0; c < 3; c++) rows[y * (size * 3 + 1) + 1 + x * 3 + c] = Math.round(a[c] + (b[c] - a[c]) * t);
		}
	}
	const chunk = (type, data) => {
		const head = Buffer.alloc(8);
		head.writeUInt32BE(data.length);
		head.write(type, 4, 'ascii');
		const crc = Buffer.alloc(4);
		crc.writeUInt32BE(crc32(Buffer.concat([head.subarray(4), data])));
		return Buffer.concat([head, data, crc]);
	};
	const ihdr = Buffer.alloc(13);
	ihdr.writeUInt32BE(size, 0);
	ihdr.writeUInt32BE(size, 4);
	ihdr.set([8, 2, 0, 0, 0], 8);
	const signature = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
	return Buffer.concat([signature, chunk('IHDR', ihdr), chunk('IDAT', deflateSync(rows)), chunk('IEND', Buffer.alloc(0))]);
}

/** 500 images kept as resources, each a picture of its own. */
async function images(engine) {
	for (let i = 0; i < 500; i++) {
		const res = await fetch(`${engine}/api/resources/images/upload?name=Image%20${i}`, {
			method: 'POST',
			headers: { 'content-type': 'image/png', ...authorization(engine) },
			body: png(i)
		});
		if (!res.ok) throw new Error(`An image's upload: ${res.status} ${await res.text()}`);
	}
	return '500 image resources';
}

/** In the order they're made: `chat` after `chats` (run.mjs). */
export const SEEDS = { graph, dense, agents, chats, chat, tasks, table, library, workflows, files, images, viewer, video, activity, state, prefs, sites, find, contacts };
