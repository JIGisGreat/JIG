/* What the model-tools jobs (jobs.mjs, office-jobs.mjs) set up and measure: a page to read, a
   repository, a video, documents and a spreadsheet in the scratch engine's files folder, and what
   tasks, records, files and spreadsheets hold afterwards. */

import { execFileSync, spawnSync } from 'node:child_process';
import { mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { join } from 'node:path';

export const DAY = 24 * 3600 * 1000;
/** A date as YYYY-MM-DD on this machine's calendar, as the scratch engine beside it tells the model
 * today's date: in UTC, an evening run's tomorrow was a day late. */
export const iso = (date) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;

/** The tasks in every list. */
export async function tasks(api) {
	const { lists } = await api.call('GET', '/api/tasks');
	return lists.flatMap((l) => l.tasks.map((t) => ({ ...t, list: l.name })));
}

/** What a job might make or change on its way (H71): every task, asset and layout (a layout
 * needn't be an asset), by key, each with its kind, its name and its JSON to compare, without the
 * time a layout's is read at when it has none. */
export async function things(api) {
	const { assets } = await api.call('GET', '/api/assets');
	const { layouts } = await api.call('GET', '/api/layouts');
	const all = [...(await tasks(api)).map((t) => ({ ...t, key: `task:${t.id}`, name: t.title, type: 'task' })), ...assets, ...layouts];
	return new Map(all.map(({ updated, ...t }) => [t.key, { kind: t.type, name: t.name, json: JSON.stringify(t) }]));
}

/** What changed between two `things`, but for what a job's `changes` name, a pattern of names by
 * kind (`{ theme: /forest/i }`, so a task “Create Forest theme” isn't one): what it made, changed or
 * deleted and wasn't asked to, in words. */
export function stray(before, after, changes) {
	const named = (t) => changes[t.kind]?.test(t.name) ?? false;
	const out = [];
	for (const [key, t] of after) {
		const was = before.get(key);
		if (was?.json !== t.json && !named(t)) out.push(`${was ? 'changed' : 'made'} the ${t.kind} “${t.name}”`);
	}
	for (const [key, t] of before) if (!after.has(key) && !named(t)) out.push(`deleted the ${t.kind} “${t.name}”`);
	return out;
}

/** A page about a lighthouse, with a menu and a footer round it, served on a free port; its address. */
export async function servePage() {
	const page = `<html><head><title>Gull Point Lighthouse</title></head><body>
<nav><a href="/">Home</a> <a href="/visit">Visit</a> <a href="/shop">Shop</a></nav>
<article><h1>Gull Point Lighthouse</h1>
<p>The lighthouse at Gull Point was built in 1874 to guide fishing boats past the reef that had
sunk three schooners in the decade before.</p>
<p>Its keeper, Margaret Doyle, kept the lamp lit for forty-one years, longer than anyone since.</p>
<p>The light was automated in 1968, and the keeper's house is now a small museum, open in summer.</p>
</article><footer>Built in 2021 by the Gull Point Heritage Society</footer></body></html>`;
	const server = createServer((req, res) => res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }).end(page));
	await new Promise((done) => server.listen(0, '127.0.0.1', done));
	server.unref();
	return `http://127.0.0.1:${server.address().port}/gull-point`;
}

/** Git in a folder of the scratch engine's, none of the developer's Git settings read. */
export function git(folder, ...args) {
	return execFileSync('git', ['-C', folder, ...args], {
		encoding: 'utf8',
		env: { ...process.env, GIT_CONFIG_NOSYSTEM: '1', GIT_CONFIG_GLOBAL: '/dev/null' }
	});
}

/** A repository of recipes in the files folder, three commits in, the last Rosa's adding pancakes:
 * made afresh, so a run with --repeat finds the same one each time. */
export async function recipes(api) {
	const folder = join((await api.call('GET', '/api/health')).paths.files, 'recipes');
	rmSync(folder, { recursive: true, force: true });
	mkdirSync(folder, { recursive: true });
	git(folder, 'init', '-q', '-b', 'main');
	git(folder, 'config', 'user.name', 'Sam Lee');
	git(folder, 'config', 'user.email', 'sam@example.ca');
	const commit = (file, text, message, who = 'Sam Lee <sam@example.ca>') => {
		writeFileSync(join(folder, file), text);
		git(folder, 'add', '.');
		git(folder, 'commit', '-q', '-m', message, `--author=${who}`);
	};
	commit('soup.md', '# Soup\n\nLeeks, potatoes, stock.\n', 'Add leek soup');
	commit('bread.md', '# Bread\n\nFlour, water, salt, yeast.\n', 'Add bread');
	commit('pancakes.md', '# Pancakes\n\nFlour, milk, eggs, a pinch of salt.\n', 'Add pancakes', 'Rosa Diaz <rosa@example.ca>');
	return folder;
}

/** A video in the files folder: three seconds of FFmpeg's test pattern at 320×240, with a tone. */
export async function holiday(api) {
	const folder = (await api.call('GET', '/api/health')).paths.files;
	mkdirSync(folder, { recursive: true });
	const file = join(folder, 'holiday.mp4');
	execFileSync('ffmpeg', [
		...['-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=size=320x240:rate=25:duration=3'],
		...['-f', 'lavfi', '-i', 'sine=duration=3', '-shortest', '-pix_fmt', 'yuv420p', file]
	]);
	return file;
}

/** What FFprobe says of a file's first video stream and its length, or null when it can't. */
export function probe(file) {
	try {
		const out = JSON.parse(
			execFileSync('ffprobe', ['-v', 'error', '-print_format', 'json', '-show_format', '-show_streams', file], {
				encoding: 'utf8'
			})
		);
		const video = out.streams.find((s) => s.codec_type === 'video') ?? {};
		return { duration: Number(out.format.duration), codec: video.codec_name };
	} catch {
		return null;
	}
}

/** How loud a file's last tenth of a second is on average, in dB: about -22 for holiday.mp4's tone,
 * and under -40 once it has faded out. */
export function endLoudness(file) {
	const run = spawnSync('ffmpeg', ['-v', 'info', '-sseof', '-0.1', '-i', file, '-af', 'volumedetect', '-f', 'null', '-'], {
		encoding: 'utf8'
	});
	const found = /mean_volume: (-?[\d.]+|-inf) dB/.exec(run.stderr ?? '');
	return found ? Number(found[1].replace('inf', 'Infinity')) : null;
}

/** Every record in the user database, with its table. */
export async function records(api) {
	const info = await api.call('GET', '/api/database');
	const out = [];
	for (const t of info.tables.user ?? []) {
		const { records } = await api.call('POST', '/api/database/list', { table: t.name, limit: 1000 });
		out.push(...records.map((r) => ({ ...r, table: t.name })));
	}
	return out;
}

/** The engine's Python running a script with arguments, for what it reads and writes that Node can't. */
function python(script, ...args) {
	return execFileSync('uv', ['run', '--project', 'engine', 'python', '-I', '-c', script, ...args], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
}

/** In the files folder: report.docx, a quarter's report, and scan.pdf, an invoice as a picture of
 * its page, with no text to read. Their paths. */
export async function papers(api) {
	const folder = (await api.call('GET', '/api/health')).paths.files;
	mkdirSync(folder, { recursive: true });
	const report = join(folder, 'report.docx');
	const scan = join(folder, 'scan.pdf');
	python(
		`import sys, docx
from PIL import Image, ImageDraw, ImageFont
d = docx.Document()
d.add_heading("Quarterly report", 1)
d.add_paragraph("Sales rose 12% in the third quarter, to $48,000, led by the new shop in Halifax.")
d.add_heading("Next quarter", 2)
d.add_paragraph("We plan to open a second shop, in Moncton, in February.")
d.save(sys.argv[1])
page = Image.new("RGB", (1240, 1754), "white")
draw = ImageDraw.Draw(page)
draw.text((120, 160), "INVOICE No. 4471", fill="black", font=ImageFont.load_default(size=72))
draw.text((120, 320), "Total due: $1,250.00", fill="black", font=ImageFont.load_default(size=48))
page.save(sys.argv[2], resolution=150)`,
		report,
		scan
	);
	return { report, scan };
}

/** A PDF's text, its pages joined, or null when it isn't one. */
export function pdfText(file) {
	try {
		return python(`import sys, pypdf\nprint("\\n".join(p.extract_text() for p in pypdf.PdfReader(sys.argv[1]).pages))`, file);
	} catch {
		return null;
	}
}

/** In the files folder: sales.xlsx, two quarters' sales by region. Its path. */
export async function sales(api) {
	const folder = (await api.call('GET', '/api/health')).paths.files;
	mkdirSync(folder, { recursive: true });
	const file = join(folder, 'sales.xlsx');
	python(
		`import sys, openpyxl
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Sales"
for row in [["Region", "Q1", "Q2"], ["North", 120, 140], ["East", 90, 160], ["South", 75, 80]]:
    ws.append(row)
wb.save(sys.argv[1])`,
		file
	);
	return file;
}

/** A spreadsheet's first sheet: its values as saved, a row a list, and each cell's formula or
 * null; or null when it isn't one. */
export function sheet(file) {
	try {
		return JSON.parse(
			python(
				`import sys, json, openpyxl, python_calamine
values = python_calamine.CalamineWorkbook.from_path(sys.argv[1]).get_sheet_by_index(0).to_python()
cells = openpyxl.load_workbook(sys.argv[1]).worksheets[0].iter_rows(values_only=True)
formulas = [[v if isinstance(v, str) and v.startswith("=") else None for v in row] for row in cells]
print(json.dumps({"values": values, "formulas": formulas}, default=str))`,
				file
			)
		);
	} catch {
		return null;
	}
}
