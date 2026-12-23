/* The conformance checks a script can make (CHECKLIST.md#checked-by-script), run by `npm run check`
   after svelte-check. Each markup check walks a component's parsed markup and names what breaks a
   settled pattern, the spelling check reads the code and the docs, the links check follows
   their links (links.mjs), translation's checks its template and catalogues (i18n.mjs), the Widgets skill's
   components are checked against the Layout Editor's (widget-skill.mjs), a published page's effects
   script against the modules it's built from (site-effects.mjs), the README's credits against
   About JIG's (credits.mjs), what a theme sets
   against the design system's CSS (themes.mjs), and assignments whose
   value Svelte may give back stale are found as it compiles (stale-assignments.mjs); any
   finding fails the run. Add a check here rather than a line in the
   checklist when a rule can be checked mechanically. Length is a warning only (lengths.mjs). */

import { readFileSync, globSync } from 'node:fs';
import { parse } from 'svelte/compiler';
import { branchLengths } from './lengths.mjs';
import { brokenLinks } from './links.mjs';
import { translationProblems } from './i18n.mjs';
import { widgetSkillProblems } from './widget-skill.mjs';
import { siteEffectsProblems } from './site-effects.mjs';
import { creditsProblems } from './credits.mjs';
import { staleAssignments } from './stale-assignments.mjs';
import { themeProblems } from './themes.mjs';
import { deleteStepProblems } from './undo-steps.mjs';

/** @typedef {{ type: string, name?: string, start: number, attributes?: { type: string, name: string }[] }} Node */

const CHECKS = [
	{
		id: 'browser-title',
		why: 'A browser tooltip: use `data-tooltip`, or `tooltip` on Button, MenuButton, Checkbox and DataBlockSelector (the theme\'s, shown by TooltipLayer; 8aef).',
		/** @param {Node} n */
		test: (n) =>
			(n.type === 'RegularElement' || n.type === 'SvelteElement') &&
			n.name !== 'iframe' && // an iframe's title is its accessible name
			(n.attributes ?? []).some((a) => a.type === 'Attribute' && a.name === 'title'),
	},
];

/** Every element and component in a fragment, walked with a stack. */
function* nodes(root) {
	const stack = [root];
	while (stack.length) {
		const n = stack.pop();
		if (!n || typeof n !== 'object') continue;
		if (Array.isArray(n)) { stack.push(...n); continue; }
		if (n.type) yield n;
		for (const [k, v] of Object.entries(n)) if (k !== 'parent' && v && typeof v === 'object') stack.push(v);
	}
}

const found = [];
for (const file of globSync('src/**/*.svelte').sort()) {
	const src = readFileSync(file, 'utf8');
	const ast = parse(src, { modern: true });
	for (const n of nodes(ast.fragment)) {
		for (const c of CHECKS) {
			if (c.test(n)) found.push(`${file}:${src.slice(0, n.start).split('\n').length}  ${c.id}: ${c.why}`);
		}
	}
}

/* Canadian English in our own names and text (CLAUDE.md#canadian-english): the editor's, the
   engine's and the docs' words, split at camelCase, snake_case and kebab-case, against American and
   British spellings. What isn't ours keeps its spelling, so CSS is masked first (declarations,
   keywords, the CSSOM's names) and the other APIs' names below; a class named after a CSS value
   (`fa-center`) follows the value. The plan and the feedback notes are records, read as written;
   the development notes are checked when the private plan is pulled in as `plan/`. */

const SPELLED = [
	'src/**/*.{ts,js,svelte,css,md}', 'e2e/**/*.{ts,md}', 'scripts/**/*.mjs', 'scripts/CHECKLIST.md', 'plan/DEVELOPMENT_NOTES.md',
	'scripts/perf/*.md', 'engine/*.md', 'engine/jig/**/*.{py,json,md}', 'engine/tests/**/*.py', 'docs/**/*.md', '*.md',
];
/** They name the words: the rule, this check, and what renames what was saved before; and a
    catalogue's glossary, written in its language (docs/architecture/i18n/keys.md#french-canada). */
const SPELLED_AS_THEY_ARE = ['CLAUDE.md', 'scripts/checks.mjs', 'src/lib/i18n/catalogues/*.glossary.md'];

const AMERICAN = new RegExp(
	'^(' +
		[
			'colors?', 'colored', 'coloring', 'colorful',
			'catalogs?', 'cataloged', 'centers?', 'centered', 'centering',
			'behaviors?', 'behavioral', 'favors?', 'favored', 'favorites?', 'grays?', 'grayed', 'grayish',
			'honors?', 'neighbors?', 'flavors?', 'humor', 'rumors?', 'odors?', 'armor', 'vapor', 'labor',
			'labeled', 'labeling', 'canceled', 'canceling', 'modeled', 'modeling', 'traveled', 'traveling',
			'leveled', 'leveling', 'signaled', 'signaling', 'fueled', 'totaled', 'tunneled',
			// The noun; the verb is license too, but rare enough here to say another way.
			'theaters?', 'fibers?', 'liters?', 'calibers?', 'maneuvers?', 'defense', 'offense', 'licenses?',
			'[a-z]{3,}(is|ys)(e|ed|es|ing|ation|ations|er|ers)',
		].join('|') +
		')$'
);
/** Stems of words that are -ise in Canadian English too, in every form (promise, promised,
    promising), and those ending in -wise (otherwise, clockwise). */
const ISE = new Set(
	('promis surpris exercis precis concis premis expertis enterpris compromis advis ' +
	'revis devis compris franchis paradis cruis bruis prais disguis despis advertis supervis televis improvis ' +
	'chastis merchandis demis excis incis treatis denois').split(' ')
);
/** Whole words: analyses, the plural of analysis, and the other forms that -ise stems don't cover. */
const ISE_WORDS = new Set(['analyses']);
const ise_ok = (w) => {
	const m = /^(.*)(?:e|ed|es|ing|ation|ations|er|ers)$/.exec(w);
	return ISE_WORDS.has(w) || (!!m && (ISE.has(m[1]) || m[1].endsWith('wis')));
};
/** What isn't ours, masked before the words are read. */
const FOREIGN = [
	/(?:--)?[a-z-]*-color(?:-[a-z]+)*\b/g, // border-color, color-mix, --xy-…-color
	/\bcolor-(?:mix|scheme)\b/g,
	/\b(?:currentColor|backgroundColor|borderColor|borderLeftColor|borderTopColor|caretColor|outlineColor|accentColor|colorMode|colorScheme|addColorStop)\b/g,
	/\bcolor(?=\s*:\s*['"`]?var\(--)/g, // a CSS-in-JS key given a design token (CodeMirror's themes, cssText)
	/\bcolor(?=\()/g, // CSS's color()
	/\b(?:style|getComputedStyle\([^)]*\))\.color\b/g, // the CSSOM's
	/\bcolor(?==\{)/g, // Iconify's prop
	/\btype="color"/g,
	/\bcolor-interpolation-filters\b|\bfeColorMatrix\b/g, // SVG's filters
	/\bscreenWindowCenter\b/g, // OpenEXR's header attribute
	/\b(?:Color Management|False Color|OpenColorIO|Color Balance|math_color\.cc)\b/g, // Blender's panel, a view, its colour library, a node and a source file, named
	/\b(?:clearColor|COLOR_BUFFER_BIT|COLOR_ATTACHMENT0|EXT_color_buffer_(?:half_)?float)\b/g, // WebGL's
	/\bcolor(?=\s+var\(--duration)/g, // a transition
	/(['"])(?:(?:top|bottom)-)?center\1/g, // CSS's keyword as a value: align, position
	/\b(?:fa|is|text|justify|wn-align|toaster-top|toaster-bottom)-center\b/g, // classes named after the value
	/\blucide:[a-z-]*center[a-z-]*/g, // Lucide's icon names
	/\bbehavior(?=\s*:\s*'(?:smooth|instant|auto)')/g, // scrollTo's
	/\b(?:Business Source|Krea 2 Community|MIT|Apache|Tencent Hunyuan Community) License\b/g, // licences named
	/\bthe[\s#]+License\b|\(the "License"\)|apache\.org\/licenses\/LICENSE-2\.0/g, // Apache-2.0's notice, quoted atop the worker's modules written after others' (runtimes/pytorch/serving/)
	/\bNoto Color Emoji\b/g, // a font named (app/acknowledgements.ts, the README's credits)
	/`license`/g, // Agent Skills' field in SKILL.md, named in the docs
	/^license(?=:)/gm, // and in a shipped SKILL.md's front matter
	/(?<=(?:instead of |\bCorrected ))(["'])color\1/g, // a shipped prompt teaching Canadian spelling
	/\bSKILL_LICENCE = "license"/g, // and in the engine, once (agents/skills.py)
	/\bHUB_LICENCE = "license"/g, // Hugging Face's model card's field (runtimes/origins.py)
	/`license_name`|\bflux-1-dev-non-commercial-license\b/g, // and its field for "other", and a licence's id there (runtimes/licences.py)
	/\ballowDifferentLicense\b/g, // Civitai's API's permission (runtimes/licences.py)
	/\bmodeling_\w+/g, // transformers' modules (runtimes/pytorch/serving/networks.py, krea2.py; converter-architectures.json)
	/\bLICENSE\b|\blicense-files\b|\.dist-info\/licenses\b/g, // a licence file's name (JIG's, SurrealDB's, llama.cpp's), and the wheel's field and folder for it (PEP 639)
	/\bdetailing the color, shape\b/g, // Krea 2's system prompt, the pipeline's words (runtimes/pytorch/serving/krea2.py)
	/"nude colou?r(?:ed)?"/g, // prompts as people write them, American too (prompt_check/terms.py)
	/\bxterm-256color\b/g, // the terminal's TERM
	/"color=black:/g, // FFmpeg's color source, a GPU encoder's test and black in a join (media/)
	/\b(?:atadenoise|owdenoise|vaguedenoiser)\b/g, // FFmpeg's filters, by their names (media/user_filters.py)
	/\bcolor_(?:primaries|trc|range)\b/g, // FFmpeg's options, by their names (media/extra_arguments.py, docs/nodes/media/saving.md)
	/["']color=c=|:color=black@0\b/g, // and with its options, and pad's (media/sequence_graph.py, the browser suite's clips)
	/\bSolidColor\b|\bmarker\.color\b|\bcolor=m\.colour\b/g, // OpenTimelineIO's generator and Marker's field (sequences/)
	/\bhexColor\b/g, // Microsoft Graph's calendar's colour (accounts/graph_calendars.py)
	/\bNorth_Dakota\/Center\b/g, // an IANA zone (calendar/windows_zones.json)
	/\/Type \/Catalog\b/g, // PDF's own object (tests/test_pdfs.py)
	/\bfont\.color\b/g, // python-docx's run's colour (documents/to_docx.py)
	/\bpatternType="gray125"/g, // SpreadsheetML's fill (xlsx_writing.py)
	/"(?:colors?|fgColor|bgColor|indexedColors|rgbColor|gray125)"|"center(?:Continuous)?"(?=:)/g, // and its elements and alignments read (xlsx_styles.py)
	/<(?:color|fgColor|bgColor)\b/g, // SpreadsheetML's elements, written (e2e/spreadsheet.spec.ts)
	/\btoHaveCSS\('color'/g, // Playwright's check of CSS's property
	/\{_FO\}color\b|\bfo:color\b/g, // ODF's fo:color (ods_layout.py, its tests)
	/\b(?:Font|PatternFill)\([^)]*\b(?:color|fgColor)=/g, // openpyxl's fonts' and fills' colours (tests/test_sheet_styles.py)
	/\bcolor(?=: \$\{)/g, // a CSS declaration made in a template (spreadsheet/sheet-looks.ts)
	/\balign\(center\b|\bnumber-align: center\b/g, // Typst's alignment (documents/to_typst.py)
	/"(?:sil open font license|apache license|apache\.org\/licenses\/license-2\.0)"/g, // fonts' licences as their files name them (fonts/reading.py)
	/\bCOLOR_(?=\d|")|\bbaseColor(?:Factor|Texture)\b/g, // glTF's attributes and material fields (geometry/)
	/\bdisplayColor\b|\bColor3fArray\b/g, // USD's primvar and its type (geometry/usd_*.py)
	/\bcolor[34]\b/g, // MaterialX's types (materials/, types.py)
];
/** CSS declarations (`property: value;`), masked whole in CSS: not selectors, which are ours. */
const DECLARATION = /[\w-]+\s*:[^;{}]*(?=[;}])/g;

const blank = (s) => s.replace(/[^\n]/g, ' ');

/** ECharts' option keys (`color`, `borderColor`, `center`, a path's `.color`), in the modules
    that write options, the editor's and the Chart node's (docs/graph/charts.md): only there, so a
    key of our own is still spelled ours. */
const ECHARTS_FILES = /(^|\/)((chart-[a-z-]+(\.test)?|charts\.spec)\.ts|(chart_[a-z]+|charts|test_charts)\.py)$/;
const ECHARTS = [/\b[a-z][a-zA-Z]*(?:Color|Center)\b/g, /\bcolor(?=\s*:)/g, /(['"])color\1/g, /\.color\b/g, /\bcenter(?=\s*:)/g];

/** three.js's words (`Color`, `color`, `vertexColors`, `setClearColor`, `outputColorSpace`, `colorNode`) and
    Threlte's grid's and canvas's, in the 3D Viewer's modules that draw with them
    (docs/editors/3d-viewer.md): only there, as ECharts'. */
const THREE_FILES = /(^|\/)src\/lib\/editors\/view3d\/(scene-model|view-pass|thumbnail-draw|openpbr(?:\.test)?)\.ts$|(^|\/)src\/lib\/editors\/view3d\/View3D(Scene|Canvas)\.svelte$/;
const THREE = [/\b[a-zA-Z]*(?:color|Color)Node\b/g, /\b[a-zA-Z]*Colou?r(?:s|Space)?\b(?<!\bcolour)/g, /\bcolorSpace\b/g, /\bcolor(?=\s*:)/g, /\.color\b/g];

/** OpenPBR's inputs, by MaterialX's names for them (`subsurface_color`), in the module that draws
    what three leaves out of them and its test (src/lib/editors/view3d/openpbr.ts). */
const OPENPBR_FILES = /(^|\/)src\/lib\/editors\/view3d\/openpbr(?:\.test)?\.ts$/;
const OPENPBR = [/\b[a-z]+(?:_[a-z]+)*_color\b/g];

/** MaterialX's own names, written as strings in the modules that read its definitions and make
    its nodes, and in those that write fields as them (docs/nodes/materials.md): its nodes', ports'
    and types' (`"base_color"`, `"ND_convert_float_color3"`), only there and only as a word in quotes or
    backticks, so text of our own in them is still checked; Material Preview's types too. */
const MATERIALX_FILES = /(^|\/)engine\/jig\/(?:(?:materials|fields)\/[a-z_]+|migrate_materials)\.(?:py|json)$|(^|\/)engine\/tests\/test_(?:material(?:s|_value|_geometry)|fields_(?:materials|textures)|own_files|migrate_materials)\.py$|(^|\/)scripts\/materialx-libraries\.py$|(^|\/)src\/lib\/editors\/view3d\/materialx-preview\.ts$|(^|\/)e2e\/(?:textures\.spec|material-points)\.ts$/;
const MATERIALX = [/(["'`])[A-Za-z0-9_#.]+\1/g];

/** USD's shading words (`diffuseColor`, `Color3f`, `SetColorSpace`, `sourceColorSpace`) and
    MaterialX's names in quotes, as above, in the modules that write and read materials as
    UsdShade (docs/nodes/geometry/files.md#usd) and their test. */
const USDSHADE_FILES = /(^|\/)engine\/jig\/geometry\/usd_(?:preview|shade|shade_read)\.py$|(^|\/)engine\/tests\/test_geometry_usd\.py$/;
const USDSHADE = [/\b[a-zA-Z]*Color(?:3f|4f|Space)?\b/g, ...MATERIALX];

/** The source with CSS's and other APIs' words masked, lines kept. */
function ours(file, src) {
	const css = (s) => s.replace(DECLARATION, blank);
	if (file.endsWith('.css')) src = css(src);
	else if (file.endsWith('.svelte'))
		src = src
			.replace(/(<style[^>]*>)([\s\S]*?)(<\/style>)/g, (_, a, body, b) => a + css(body) + b)
			.replace(/\bstyle="[^"]*"/g, blank)
			.replace(/\bstyle:[\w-]+/g, blank);
	for (const f of FOREIGN) src = src.replace(f, blank);
	if (ECHARTS_FILES.test(file)) for (const f of ECHARTS) src = src.replace(f, blank);
	if (THREE_FILES.test(file)) for (const f of THREE) src = src.replace(f, blank);
	if (MATERIALX_FILES.test(file)) for (const f of MATERIALX) src = src.replace(f, blank);
	if (OPENPBR_FILES.test(file)) for (const f of OPENPBR) src = src.replace(f, blank);
	if (USDSHADE_FILES.test(file)) for (const f of USDSHADE) src = src.replace(f, blank);
	return src;
}

for (const file of globSync(SPELLED, { exclude: SPELLED_AS_THEY_ARE }).sort()) {
	ours(file, readFileSync(file, 'utf8'))
		.split('\n')
		.forEach((line, i) => {
			const words = line.replace(/([a-z])([A-Z])/g, '$1 $2').split(/[^A-Za-z]+/);
			for (const w of new Set(words.map((w) => w.toLowerCase()))) {
				if (AMERICAN.test(w) && !ise_ok(w))
					found.push(`${file}:${i + 1}  spelling: "${w}" isn't Canadian spelling (CLAUDE.md#canadian-english).`);
			}
		});
}

/* Logical properties (docs/architecture/i18n/language.md#right-to-left): a side is the line's start
   or end, so the layout mirrors under a language written right to left. A declaration that means
   the screen's left or right (a centring `left: 50%`, a handle whose drag is measured left to
   right) says so with a `physical` comment on its line. */

const PHYSICAL = /(?:^|[\s;{])((?:margin|padding|border)-(?:left|right)[\w-]*|border-(?:top|bottom)-(?:left|right)-radius|left|right)\s*:|(?:text-align|float)\s*:\s*(left|right)\b/;
/** A shorthand whose left and right differ (`padding: 0 1rem 0 2rem`, `border-radius: 4px 0 0 4px`). */
function lopsided(line) {
	for (const [, prop, value] of line.matchAll(/(?:^|[\s;{])(margin|padding|inset|border-radius)\s*:\s*([^;}]+)/g)) {
		const v = [''];
		let depth = 0;
		for (const ch of value.replace(/!important/, '').trim()) {
			depth += ch === '(' ? 1 : ch === ')' ? -1 : 0;
			if (/\s/.test(ch) && !depth) v[v.at(-1) ? v.length : v.length - 1] = '';
			else v[v.length - 1] += ch;
		}
		if (v.includes('/')) continue;
		const [a, b = a, c = a, d = b] = v;
		if (prop === 'border-radius' ? a !== b || c !== d : v.length === 4 && b !== d) return `${prop}: ${value.trim()}`;
	}
	return null;
}

for (const file of globSync('src/**/*.{svelte,css}').sort()) {
	const src = readFileSync(file, 'utf8');
	const styles = file.endsWith('.css') ? [[0, src]] : [...src.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/g)].map((m) => [m.index + m[0].indexOf(m[1]), m[1]]);
	for (const [at, css] of styles) {
		css.split('\n').forEach((line, i) => {
			const bare = line.replace(/\/\*.*?\*\//g, '');
			const m = bare.match(PHYSICAL)?.[0].trim() ?? lopsided(bare);
			if (!m || /\/\*[^*]*\bphysical\b/.test(line)) return;
			const n = src.slice(0, at).split('\n').length + i;
			found.push(`${file}:${n}  logical-properties: \`${m}\` is the screen's sides: use the logical properties (inline-start, inline-end, \`padding-inline\`, \`border-start-end-radius\`), or mark the line \`/* physical: why */\` (docs/architecture/i18n/language.md#right-to-left).`);
		});
	}
}

/** The install guide shows its compose file and .env whole, so they're copied from it: the two
    must match (install/README.md). */
const lf = (file) => readFileSync(file, 'utf8').replace(/\r\n/g, '\n'); // a Windows checkout's
const guide = lf('install/README.md');
for (const [file, lang] of [['install/compose.yaml', 'yaml'], ['install/.env.example', 'bash']]) {
	if (!guide.includes('```' + lang + '\n' + lf(file) + '```'))
		found.push(`install/README.md  install-guide: its ${lang} block for ${file} doesn't match the file.`);
}

/** The docs' map lists each folder's overview row before its pages' rows, in the same group and
    straight after it, as `docs/CLAUDE.md#the-map` says: the Docs editor's contents nest a page
    under whatever row comes before it, and `doc_set.overview` names which that is. */
function mapOrderProblems() {
	const rows = [];
	let group = '';
	for (const line of lf('docs/README.md').split('\n')) {
		const cells = line.match(/^\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*$/);
		if (!cells) continue;
		const bold = cells[1].match(/^\*\*(.+)\*\*$/);
		const link = cells[1].match(/^\[[^\]]*\]\(([^)#]+)[^)]*\)$/);
		if (bold && !cells[2]) group = bold[1];
		else if (link) rows.push({ path: `docs/${link[1]}`, group });
	}
	const at = new Map(rows.map((r, i) => [r.path, i]));
	/** The overview a page comes under: its folder's README (the folder above's, for an overview). */
	const overview = (path) => {
		let folder = path.slice(0, path.lastIndexOf('/'));
		if (path.endsWith('/README.md')) folder = folder.slice(0, folder.lastIndexOf('/'));
		return folder.startsWith('docs/') ? `${folder}/README.md` : '';
	};
	const problems = [];
	rows.forEach((row, i) => {
		const above = overview(row.path);
		if (!at.has(above)) return;
		const top = at.get(above);
		if (top > i || rows[top].group !== row.group) {
			problems.push(`docs/README.md  map-order: ${row.path} is listed before its overview ${above}, or in another group; list the overview's row first, then its pages.`);
			return;
		}
		const family = new Set([above]);
		for (let j = top + 1; j < i; j++) {
			if (!family.has(overview(rows[j].path))) {
				problems.push(`docs/README.md  map-order: ${rows[j].path} comes between ${above} and its page ${row.path}; a folder's pages follow its overview straight away.`);
				return;
			}
			family.add(rows[j].path);
		}
	});
	return problems;
}

found.push(...staleAssignments());
found.push(...mapOrderProblems());
found.push(...brokenLinks());
found.push(...translationProblems());
found.push(...themeProblems());
found.push(...deleteStepProblems());
found.push(...siteEffectsProblems());
found.push(...creditsProblems());
found.push(...(await widgetSkillProblems()));

const long = branchLengths();
if (long.length) {
	console.warn(long.join('\n'));
	console.warn(`\n${long.length} made longer than the limits on this branch, a warning (CLAUDE.md#length)\n`);
}

if (found.length) {
	console.error(found.sort().join('\n'));
	console.error(`\n${found.length} conformance problem${found.length === 1 ? '' : 's'} (scripts/checks.mjs)`);
	process.exit(1);
}
console.log('Conformance checks: none found');
