import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig, type Plugin } from 'vite';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { ACKNOWLEDGED_PACKAGES } from './src/lib/app/acknowledgements.ts';

// Port the Python engine listens on in development (`npm run dev:engine`).
const ENGINE_URL = process.env.JIG_ENGINE_URL ?? 'http://127.0.0.1:8730';

// What pdf.js fetches as it reads some PDFs (src/lib/editors/files/pdf.ts): character maps,
// the standard fonts, the image decoders and colour profiles, served at /pdfjs/ as they are in
// the package, in development and in the build.
const PDFJS = 'node_modules/pdfjs-dist';
const PDFJS_FOLDERS = ['cmaps', 'standard_fonts', 'wasm', 'iccs'];
// Left out (docs/architecture/deployment/releases.md#licence): Liberation Sans, GPL v2 fonts pdf.js
// tries only after the computer's own, and QuickJS, which runs a PDF's scripts, never turned on in
// JIG.
const PDFJS_LEFT_OUT = /^(LiberationSans-|LICENSE_LIBERATION$|quickjs-eval\.)/;

function pdfjsFiles(): Plugin {
	return {
		name: 'jig-pdfjs-files',
		configureServer(server) {
			server.middlewares.use('/pdfjs/', (req, res, next) => {
				// Decoded before it's checked, so an escaped `/` or `..` (`%2F..`) can't leave the folder.
				let path: string;
				try {
					path = decodeURIComponent((req.url ?? '').split('?')[0]);
				} catch {
					return next();
				}
				const [folder, name, ...rest] = path.split('/').filter(Boolean);
				if (rest.length || !PDFJS_FOLDERS.includes(folder) || !/^[\w-][\w.-]*$/.test(name ?? '')) return next();
				// Left out of the build, so not served here either: a 404, not the app's page.
				if (PDFJS_LEFT_OUT.test(name)) { res.statusCode = 404; return res.end(); }
				try {
					const data = readFileSync(join(PDFJS, folder, name));
					if (name.endsWith('.wasm')) res.setHeader('content-type', 'application/wasm');
					res.end(data);
				} catch {
					next();
				}
			});
		},
		generateBundle() {
			if (this.environment.name !== 'client') return;
			for (const folder of PDFJS_FOLDERS)
				for (const name of readdirSync(join(PDFJS, folder)))
					if (!PDFJS_LEFT_OUT.test(name)) this.emitFile({ type: 'asset', fileName: `pdfjs/${folder}/${name}`, source: readFileSync(join(PDFJS, folder, name)) });
		}
	};
}

// JIG's NOTICE and LICENSE beside the built editor, wherever it goes (the package's
// `jig/editor/`, the image's `/app/build/`): its copyright and licence, and where the third-party
// licences are; About JIG links both (docs/architecture/deployment/releases.md#licence).
function noticeFile(): Plugin {
	return {
		name: 'jig-notice',
		// In development the same links work: the files from the repository, and a line for licences.txt.
		configureServer(server) {
			server.middlewares.use((req, res, next) => {
				const path = (req.url ?? '').split('?')[0];
				res.setHeader('content-type', 'text/plain; charset=utf-8');
				if (path === '/LICENSE' || path === '/NOTICE') return res.end(readFileSync(path.slice(1)));
				if (path === '/licences.txt') return res.end("The third-party licences are made when the editor is built (npm run build).\n");
				res.removeHeader('content-type');
				next();
			});
		},
		generateBundle() {
			if (this.environment.name !== 'client') return;
			for (const name of ['NOTICE', 'LICENSE']) this.emitFile({ type: 'asset', fileName: name, source: readFileSync(name) });
		}
	};
}

// The third-party licences beside the built editor, `licences.txt`
// (docs/architecture/deployment/releases.md#licence): the licence text of every package whose code
// or CSS went into the client build, read from the bundle's own modules so a package that's only
// installed, or tree-shaken away, isn't listed, then the licences of pdf.js's files in `pdfjs/`. A
// package that ships no licence text has one in `licences/`, from where it was found; a bundled
// package with neither fails the build, as one About JIG doesn't credit does
// (src/lib/app/acknowledgements.ts).
const LICENCE_FILE = /^(licen[cs]e|copying|notice)([._-]|$)/i;
const OWN_TEXTS: Record<string, { file: string; from: string }> = {
	'@iconify-json/lucide': { file: 'licences/lucide.txt', from: 'https://github.com/lucide-icons/lucide/blob/main/LICENSE' },
	'@iconify-json/stash': { file: 'licences/stash.txt', from: 'https://github.com/stash-ui/icons/blob/master/LICENSE' },
	'echarts-wordcloud': { file: 'licences/echarts-wordcloud.txt', from: 'its package.json and wordcloud2.js' }
};
// What each of pdf.js's licence files covers; one not named here is still included, by its name.
const PDFJS_LICENCES: Record<string, string> = {
	'cmaps/LICENSE': "Adobe's character maps (cmaps/)",
	'iccs/LICENSE': 'The colour profile (iccs/)',
	'standard_fonts/LICENSE_FOXIT': "Foxit's standard fonts, from PDFium (standard_fonts/Foxit*.pfb)",
	'wasm/LICENSE_JBIG2': "PDFium's JBIG2 decoder (wasm/jbig2*)",
	'wasm/LICENSE_PDFJS_JBIG2': "pdf.js's build of the JBIG2 decoder (wasm/jbig2*)",
	'wasm/LICENSE_OPENJPEG': 'OpenJPEG, the JPEG 2000 decoder (wasm/openjpeg*)',
	'wasm/LICENSE_PDFJS_OPENJPEG': "pdf.js's build of OpenJPEG (wasm/openjpeg*)",
	'wasm/LICENSE_QCMS': 'qcms, the colour management library (wasm/qcms_bg.wasm)',
	'wasm/LICENSE_PDFJS_QCMS': "pdf.js's build of qcms (wasm/qcms_bg.wasm)"
};
const RULE = '='.repeat(100);

/** The package folder a bundled module came from, or null for JIG's own. A bundler's helper is a
    virtual module named after its package (`\0rolldown/runtime.js`, `\0vite/preload-helper.js`). */
function packageDir(id: string): string | null {
	const path = id.split('?')[0];
	if (path.startsWith('\0')) {
		const dir = join('node_modules', path.slice(1).split('/')[0]);
		return existsSync(join(dir, 'package.json')) ? dir : null;
	}
	const at = path.lastIndexOf('/node_modules/');
	if (at < 0) return null;
	const [first, second] = path.slice(at + 14).split('/');
	return path.slice(0, at + 14) + (first.startsWith('@') ? `${first}/${second}` : first);
}

function licenceFiles(dir: string): string[] {
	return readdirSync(dir, { withFileTypes: true }).filter((e) => e.isFile() && LICENCE_FILE.test(e.name)).map((e) => e.name).sort();
}

function licencesFile(): Plugin {
	return {
		name: 'jig-licences',
		generateBundle(_options, bundle) {
			if (this.environment.name !== 'client') return;
			const dirs = new Set<string>();
			for (const file of Object.values(bundle))
				if (file.type === 'chunk') for (const id of file.moduleIds) { const dir = packageDir(id); if (dir) dirs.add(dir); }

			// Keyed by name and version, so a package installed twice at one version (tslib, under
			// ECharts and ZRender) is listed once.
			const found = new Map<string, { name: string; version: string; licence: string; home?: string; texts: string[] }>();
			for (const dir of dirs) {
				const pkg = JSON.parse(readFileSync(join(dir, 'package.json'), 'utf8'));
				if (found.has(`${pkg.name}@${pkg.version}`)) continue;
				const repo: string | undefined = typeof pkg.repository === 'string' ? pkg.repository : pkg.repository?.url;
				const home = pkg.homepage ?? repo?.replace(/^git\+/, '').replace(/\.git$/, '').replace(/^(?:github:)?([\w.-]+\/[\w.-]+)$/, 'https://github.com/$1');
				const texts = licenceFiles(dir).map((name) => readFileSync(join(dir, name), 'utf8').trim());
				const own = OWN_TEXTS[pkg.name];
				if (!texts.length && own)
					texts.push(`(The package ships no licence text; this one is from ${own.from}.)\n\n${readFileSync(own.file, 'utf8').trim()}`);
				found.set(`${pkg.name}@${pkg.version}`, { name: pkg.name, version: pkg.version, licence: pkg.license ?? '(none given)', home, texts });
			}
			const bare = (name: string) => name.replace(/^@/, '');
			const packages = [...found.values()].sort((a, b) => bare(a.name).localeCompare(bare(b.name)) || a.version.localeCompare(b.version));
			const missing = packages.filter((p) => !p.texts.length).map((p) => p.name);
			if (missing.length) this.error(`No licence text for ${missing.join(', ')}: add one to licences/ and OWN_TEXTS in vite.config.ts.`);
			// And About JIG credits each (src/lib/app/acknowledgements.ts).
			const uncredited = [...new Set(packages.map((p) => p.name))].filter((name) => !ACKNOWLEDGED_PACKAGES.has(name));
			if (uncredited.length) this.error(`Not acknowledged: ${uncredited.join(', ')}; add each to src/lib/app/acknowledgements.ts.`);

			const pdfjs = PDFJS_FOLDERS.flatMap((folder) => licenceFiles(join(PDFJS, folder)).filter((name) => !PDFJS_LEFT_OUT.test(name)).map((name) => `${folder}/${name}`))
				.map((path) => ({ about: PDFJS_LICENCES[path] ?? path, text: readFileSync(join(PDFJS, path), 'utf8').trim() }));
			const rule = '-'.repeat(100);

			const out = [
				"Third-party licences of JIG's editor",
				'',
				'The built editor, in this folder, includes code from the packages below, and pdf.js\'s files in pdfjs/. Each',
				"package's licence text follows, as the package has it, then those of pdf.js's files. This file is made as the",
				"editor builds, from the modules that went into it. JIG's own licence is in LICENSE and its notice in NOTICE, both beside this file.",
				'',
				`The packages (${packages.length}):`,
				'',
				...packages.map((p) => `  ${p.name} ${p.version} (${p.licence})`),
				'',
				...packages.flatMap((p) => [
					RULE, `${p.name} ${p.version}`, `Licence: ${p.licence}`, ...(p.home ? [p.home] : []), RULE, '',
					p.texts.join(`\n\n${rule}\n\n`), ''
				]),
				RULE, "pdf.js's files (pdfjs/)", RULE, '',
				...pdfjs.flatMap((f) => [f.about, '', f.text, '', rule, ''])
			];
			this.emitFile({ type: 'asset', fileName: 'licences.txt', source: out.join('\n') });
		}
	};
}

export default defineConfig({
	plugins: [
		pdfjsFiles(),
		noticeFile(),
		licencesFile(),
		sveltekit({
			compilerOptions: {
				// Force runes mode for the project, except for libraries. Can be removed in svelte 6.
				runes: ({ filename }) =>
					filename.split(/[/\\]/).includes('node_modules') ? undefined : true
			},

			// The editor is a static SPA. In production the Python engine serves `build/`
			// next to `/api` from one process (DESIGN §7.1).
			adapter: adapter({ fallback: 'index.html' })
		})
	],
	server: {
		// The browser suite's own modules, which a test loads into the page
		// (`e2e/material-points.ts`): served only to its own server, and SvelteKit's list left
		// as it is for every other.
		...(process.env.JIG_E2E_HOME ? { fs: { allow: ['e2e'] } } : {}),
		// A scratch engine's folder in the repository (`--dir .scratch`) is thousands of files
		// coming and going, which watching them slows every request the proxy passes on.
		watch: { ignored: ['**/.scratch/**'] },
		proxy: {
			'/api': { target: ENGINE_URL, ws: true },
			// JIG's MCP server (docs/ai/mcp/jig-as-a-server.md), for a client given this address.
			'/mcp': { target: ENGINE_URL }
		}
	},
	// ECharts is loaded with the first chart (`src/lib/components/echarts.ts`), and three.js with
	// the first 3D Viewer that draws (`src/lib/editors/view3d/`): bundled for development as Vite
	// starts, or finding them then reloads the page.
	optimizeDeps: {
		include: [
			'echarts/core', 'echarts/charts', 'echarts/components', 'echarts/features', 'echarts/renderers', 'echarts-wordcloud',
			'three', 'three/webgpu', 'three/tsl', 'three/addons/loaders/GLTFLoader.js', 'three/addons/loaders/MaterialXLoader.js', 'three/addons/environments/RoomEnvironment.js', '@threlte/core/webgpu', '@threlte/extras/webgpu'
		]
	},
	ssr: {
		noExternal: ['@iconify/svelte', '@iconify-json/lucide', '@iconify-json/stash']
	}
});
