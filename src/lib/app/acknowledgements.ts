/* What JIG ships and runs, each with its licence: About JIG's Acknowledgements
   (docs/editors/window/commands.md#top-bar-menus), and the README's, made from this file by `npm
   run credits` (scripts/credits.mjs), which `npm run check` keeps in step; JIG's website takes the
   same list. Each licence is as the package says it in its metadata (node_modules' package.json,
   the engine's or a runtime's dist-info, a program's own licence file), in SPDX's words where it
   gives them; the Docker image's Debian packages, as Debian packages them. `packages` names the npm
   or PyPI packages an entry covers. A group's `entries` are what JIG chose; its `uses`, what those
   bring in, a compact list. `acknowledgements.test.ts` checks every runtime package of package.json
   and of the engine's lock is one of them, and the editor's build that every package bundled is.
   Programs JIG only talks to (Ollama, SearXNG, Docker) aren't here: it neither ships nor runs them.
   Plain strings, so the test and the script read it without the page: About translates the titles.
   */

export type Acknowledgement = {
	/** The product's own name, never translated. */
	name: string;
	licence: string;
	url: string;
	packages?: string[];
};

export type AcknowledgementGroup = {
	id: 'editor' | 'engine' | 'libraries' | 'database' | 'runtimes' | 'programs' | 'image' | 'assets';
	entries: Acknowledgement[];
	/** What the entries bring in, credited in a compact list. */
	uses?: Acknowledgement[];
};

/** Each group's title and its `uses` list's, in English: About has them translated, and the test
    checks they're the same. */
export const GROUP_TITLES: Record<AcknowledgementGroup['id'], { title: string; uses?: string }> = {
	editor: { title: 'The editor', uses: 'And the packages they use' },
	engine: { title: 'The engine', uses: 'And the packages they use' },
	libraries: { title: 'Inside the engine’s packages', uses: 'And the other libraries in them' },
	database: { title: 'Its database' },
	runtimes: { title: 'Runtimes it installs', uses: 'And the packages the PyTorch runtime uses' },
	programs: { title: 'Programs its nodes run' },
	image: { title: 'The Docker image', uses: 'And the libraries Chrome Headless Shell needs' },
	assets: { title: 'What it ships' }
};

const codemirror = ['autocomplete', 'commands', 'lang-css', 'lang-html', 'lang-javascript', 'lang-json', 'lang-markdown', 'lang-python', 'lang-yaml', 'language', 'legacy-modes', 'lint', 'search', 'state', 'view'].map((p) => `@codemirror/${p}`);
const lezer = ['common', 'css', 'highlight', 'html', 'javascript', 'json', 'lr', 'markdown', 'python', 'yaml'].map((p) => `@lezer/${p}`);
const d3 = ['d3-color', 'd3-dispatch', 'd3-drag', 'd3-ease', 'd3-interpolate', 'd3-selection', 'd3-timer', 'd3-transition', 'd3-zoom'];

/** A PyPI package whose name is its product's. */
const py = (name: string, licence: string, url: string): Acknowledgement => ({ name, licence, url, packages: [name.toLowerCase()] });

export const ACKNOWLEDGEMENTS: AcknowledgementGroup[] = [
	{
		id: 'editor',
		entries: [
			{ name: 'Svelte', licence: 'MIT', url: 'https://svelte.dev', packages: ['svelte'] },
			{ name: 'SvelteKit', licence: 'MIT', url: 'https://svelte.dev/docs/kit', packages: ['@sveltejs/kit'] },
			{ name: 'Svelte Flow (xyflow)', licence: 'MIT', url: 'https://svelteflow.dev', packages: ['@xyflow/svelte', '@xyflow/system'] },
			{ name: 'D3 (in Svelte Flow)', licence: 'ISC, BSD-3-Clause', url: 'https://d3js.org', packages: d3 },
			{ name: 'CodeMirror', licence: 'MIT', url: 'https://codemirror.net', packages: ['codemirror', ...codemirror] },
			{ name: 'Lezer', licence: 'MIT', url: 'https://lezer.codemirror.net', packages: lezer },
			{ name: 'xterm.js', licence: 'MIT', url: 'https://xtermjs.org', packages: ['@xterm/xterm', '@xterm/addon-fit'] },
			{ name: 'marked', licence: 'MIT', url: 'https://marked.js.org', packages: ['marked'] },
			{ name: 'Apache ECharts', licence: 'Apache-2.0', url: 'https://echarts.apache.org', packages: ['echarts'] },
			{ name: 'ZRender (in ECharts)', licence: 'BSD-3-Clause', url: 'https://github.com/ecomfe/zrender', packages: ['zrender'] },
			{ name: 'ECharts Wordcloud', licence: 'ISC', url: 'https://github.com/ecomfe/echarts-wordcloud', packages: ['echarts-wordcloud'] },
			{ name: 'PDF.js', licence: 'Apache-2.0', url: 'https://mozilla.github.io/pdf.js/', packages: ['pdfjs-dist'] },
			{ name: 'Foxit’s standard fonts (in PDF.js)', licence: 'BSD-3-Clause', url: 'https://pdfium.googlesource.com/pdfium/' },
			{ name: 'Adobe’s CMaps (in PDF.js)', licence: 'BSD-3-Clause', url: 'https://github.com/adobe-type-tools/cmap-resources' },
			{ name: 'OpenJPEG (in PDF.js)', licence: 'BSD-2-Clause', url: 'https://www.openjpeg.org' },
			{ name: 'PDFium’s JBIG2 decoder (in PDF.js)', licence: 'BSD-3-Clause', url: 'https://pdfium.googlesource.com/pdfium/' },
			{ name: 'qcms (in PDF.js)', licence: 'MIT', url: 'https://github.com/FirefoxGraphics/qcms' },
			{ name: 'CGATS001 colour profile (in PDF.js)', licence: 'CC0-1.0', url: 'https://github.com/mozilla/pdf.js' },
			{ name: 'three.js', licence: 'MIT', url: 'https://threejs.org', packages: ['three'] },
			{ name: 'Threlte', licence: 'MIT', url: 'https://threlte.xyz', packages: ['@threlte/core', '@threlte/extras'] },
			{ name: 'Iconify', licence: 'MIT', url: 'https://iconify.design', packages: ['@iconify/svelte', '@iconify/types'] },
			{ name: 'uqr', licence: 'MIT', url: 'https://github.com/unjs/uqr', packages: ['uqr'] }
		],
		uses: [
			{ name: 'camera-controls', licence: 'MIT', url: 'https://github.com/yomotsu/camera-controls', packages: ['camera-controls'] },
			{ name: 'clsx', licence: 'MIT', url: 'https://github.com/lukeed/clsx', packages: ['clsx'] },
			{ name: 'crelt', licence: 'MIT', url: 'https://github.com/marijnh/crelt', packages: ['crelt'] },
			{ name: 'devalue', licence: 'MIT', url: 'https://github.com/sveltejs/devalue', packages: ['devalue'] },
			{ name: 'esm-env', licence: 'MIT', url: 'https://github.com/benmccann/esm-env', packages: ['esm-env'] },
			{ name: 'find-cluster-break', licence: 'MIT', url: 'https://github.com/marijnh/find-cluster-break', packages: ['@marijn/find-cluster-break'] },
			{ name: 'style-mod', licence: 'MIT', url: 'https://github.com/marijnh/style-mod', packages: ['style-mod'] },
			{ name: 'svelte-put shortcut', licence: 'MIT', url: 'https://github.com/vnphanquang/svelte-put', packages: ['@svelte-put/shortcut'] },
			{ name: 'tslib', licence: '0BSD', url: 'https://github.com/microsoft/tslib', packages: ['tslib'] },
			{ name: 'Vite’s and Rolldown’s runtime helpers', licence: 'MIT', url: 'https://vite.dev', packages: ['vite', 'rolldown'] },
			{ name: 'w3c-keyname', licence: 'MIT', url: 'https://github.com/marijnh/w3c-keyname', packages: ['w3c-keyname'] }
		]
	},
	{
		id: 'engine',
		entries: [
			{ name: 'Python', licence: 'PSF-2.0', url: 'https://www.python.org' },
			{ name: 'uv', licence: 'MIT OR Apache-2.0', url: 'https://docs.astral.sh/uv/' },
			{ name: 'FastAPI', licence: 'MIT', url: 'https://fastapi.tiangolo.com', packages: ['fastapi'] },
			{ name: 'Starlette', licence: 'BSD-3-Clause', url: 'https://starlette.dev', packages: ['starlette'] },
			{ name: 'Pydantic', licence: 'MIT', url: 'https://docs.pydantic.dev', packages: ['pydantic', 'pydantic-core'] },
			{ name: 'Uvicorn', licence: 'BSD-3-Clause', url: 'https://uvicorn.dev', packages: ['uvicorn'] },
			{ name: 'uvloop', licence: 'MIT OR Apache-2.0', url: 'https://github.com/MagicStack/uvloop', packages: ['uvloop'] },
			{ name: 'httptools', licence: 'MIT', url: 'https://github.com/MagicStack/httptools', packages: ['httptools'] },
			{ name: 'websockets', licence: 'BSD-3-Clause', url: 'https://github.com/python-websockets/websockets', packages: ['websockets'] },
			{ name: 'AnyIO', licence: 'MIT', url: 'https://anyio.readthedocs.io', packages: ['anyio'] },
			{ name: 'watchfiles', licence: 'MIT', url: 'https://github.com/samuelcolvin/watchfiles', packages: ['watchfiles'] },
			{ name: 'HTTPX', licence: 'BSD-3-Clause', url: 'https://github.com/pydantic/httpx2', packages: ['httpx2', 'httpcore2', 'httpx2-jsfetch'] },
			{ name: 'certifi', licence: 'MPL-2.0', url: 'https://github.com/certifi/python-certifi', packages: ['certifi'] },
			{ name: 'MCP Python SDK', licence: 'MIT', url: 'https://modelcontextprotocol.io', packages: ['mcp', 'mcp-types'] },
			{ name: 'jsonschema', licence: 'MIT', url: 'https://github.com/python-jsonschema/jsonschema', packages: ['jsonschema'] },
			{ name: 'cryptography', licence: 'Apache-2.0 OR BSD-3-Clause', url: 'https://cryptography.io', packages: ['cryptography'] },
			{ name: 'bcrypt', licence: 'Apache-2.0', url: 'https://github.com/pyca/bcrypt', packages: ['bcrypt'] },
			{ name: 'platformdirs', licence: 'MIT', url: 'https://github.com/tox-dev/platformdirs', packages: ['platformdirs'] },
			{ name: 'PyYAML', licence: 'MIT', url: 'https://pyyaml.org', packages: ['pyyaml'] },
			{ name: 'aioimaplib', licence: 'GPL-3.0-only', url: 'https://github.com/iroco-co/aioimaplib', packages: ['aioimaplib'] },
			{ name: 'aiosmtplib', licence: 'MIT', url: 'https://github.com/cole/aiosmtplib', packages: ['aiosmtplib'] },
			{ name: 'icalendar', licence: 'BSD-2-Clause', url: 'https://icalendar.readthedocs.io', packages: ['icalendar'] },
			{ name: 'recurring-ical-events', licence: 'LGPL-3.0-or-later', url: 'https://github.com/niccokunzmann/python-recurring-ical-events', packages: ['recurring-ical-events'] },
			{ name: 'dateutil', licence: 'Apache-2.0 AND BSD-3-Clause', url: 'https://dateutil.readthedocs.io', packages: ['python-dateutil'] },
			{ name: 'x-wr-timezone', licence: 'LGPL-3.0-or-later', url: 'https://github.com/niccokunzmann/x-wr-timezone', packages: ['x-wr-timezone'] },
			{ name: 'vobject', licence: 'Apache-2.0', url: 'https://github.com/py-vobject/vobject', packages: ['vobject'] },
			{ name: 'trafilatura', licence: 'Apache-2.0', url: 'https://trafilatura.readthedocs.io', packages: ['trafilatura'] },
			{ name: 'tld', licence: 'MPL-1.1 OR GPL-2.0-only OR LGPL-2.1-or-later', url: 'https://github.com/barseghyanartur/tld', packages: ['tld'] },
			{ name: 'lxml', licence: 'BSD-3-Clause', url: 'https://lxml.de', packages: ['lxml'] },
			{ name: 'markdown-it-py', licence: 'MIT', url: 'https://github.com/executablebooks/markdown-it-py', packages: ['markdown-it-py'] },
			{ name: 'mdit-py-plugins', licence: 'MIT', url: 'https://github.com/executablebooks/mdit-py-plugins', packages: ['mdit-py-plugins'] },
			{ name: 'python-docx', licence: 'MIT', url: 'https://github.com/python-openxml/python-docx', packages: ['python-docx'] },
			{ name: 'odfpy', licence: 'Apache-2.0, GPL or LGPL', url: 'https://github.com/eea/odfpy', packages: ['odfpy'] },
			{ name: 'EbookLib', licence: 'AGPL-3.0-or-later', url: 'https://github.com/aerkalov/ebooklib', packages: ['ebooklib'] },
			{ name: 'pypdf', licence: 'BSD-3-Clause', url: 'https://github.com/py-pdf/pypdf', packages: ['pypdf'] },
			{ name: 'pypdfium2', licence: 'BSD-3-Clause, Apache-2.0', url: 'https://github.com/pypdfium2-team/pypdfium2', packages: ['pypdfium2'] },
			{ name: 'Typst (typst-py)', licence: 'Apache-2.0', url: 'https://typst.app', packages: ['typst'] },
			{ name: 'openpyxl', licence: 'MIT', url: 'https://openpyxl.readthedocs.io', packages: ['openpyxl'] },
			{ name: 'python-calamine', licence: 'MIT', url: 'https://github.com/dimastbk/python-calamine', packages: ['python-calamine'] },
			{ name: 'formualizer', licence: 'MIT', url: 'https://github.com/PSU3D0/formualizer', packages: ['formualizer'] },
			{ name: 'Pillow', licence: 'MIT-CMU', url: 'https://python-pillow.org', packages: ['pillow'] },
			{ name: 'OpenEXR', licence: 'BSD-3-Clause', url: 'https://openexr.com', packages: ['openexr'] },
			{ name: 'zxing-cpp', licence: 'Apache-2.0', url: 'https://github.com/zxing-cpp/zxing-cpp', packages: ['zxing-cpp'] },
			{ name: 'NumPy', licence: 'BSD-3-Clause', url: 'https://numpy.org', packages: ['numpy'] },
			{ name: 'SciPy', licence: 'BSD-3-Clause', url: 'https://scipy.org', packages: ['scipy'] },
			{ name: 'OpenUSD (usd-core)', licence: 'TOST-1.0', url: 'https://openusd.org', packages: ['usd-core'] },
			{ name: 'Manifold', licence: 'Apache-2.0', url: 'https://github.com/elalish/manifold', packages: ['manifold3d'] },
			{ name: 'embreex', licence: 'BSD-2-Clause', url: 'https://github.com/trimesh/embreex', packages: ['embreex'] },
			{ name: 'OpenTimelineIO', licence: 'Apache-2.0', url: 'https://opentimeline.io', packages: ['opentimelineio'] },
			{ name: 'OTIO CMX 3600 adapter', licence: 'Apache-2.0', url: 'https://github.com/OpenTimelineIO/otio-cmx3600-adapter', packages: ['otio-cmx3600-adapter'] },
			{ name: 'mido', licence: 'MIT', url: 'https://github.com/mido/mido', packages: ['mido'] }
		],
		uses: [
			py('aiohappyeyeballs', 'PSF-2.0', 'https://github.com/aio-libs/aiohappyeyeballs'),
			py('aiohttp', 'Apache-2.0 AND MIT', 'https://github.com/aio-libs/aiohttp'),
			py('aiosignal', 'Apache-2.0', 'https://github.com/aio-libs/aiosignal'),
			py('annotated-doc', 'MIT', 'https://github.com/fastapi/annotated-doc'),
			py('annotated-types', 'MIT', 'https://github.com/annotated-types/annotated-types'),
			py('attrs', 'MIT', 'https://www.attrs.org'),
			py('Babel', 'BSD-3-Clause', 'https://babel.pocoo.org'),
			py('cffi', 'MIT-0', 'https://cffi.readthedocs.io'),
			py('charset-normalizer', 'MIT', 'https://github.com/jawah/charset_normalizer'),
			py('Click', 'BSD-3-Clause', 'https://click.palletsprojects.com'),
			py('courlan', 'Apache-2.0', 'https://github.com/adbar/courlan'),
			py('dateparser', 'BSD-3-Clause', 'https://github.com/scrapinghub/dateparser'),
			py('defusedxml', 'PSF-2.0', 'https://github.com/tiran/defusedxml'),
			py('et-xmlfile', 'MIT', 'https://foss.heptapod.net/openpyxl/et_xmlfile'),
			py('frozenlist', 'Apache-2.0', 'https://github.com/aio-libs/frozenlist'),
			py('h11', 'MIT', 'https://github.com/python-hyper/h11'),
			py('htmldate', 'Apache-2.0', 'https://github.com/adbar/htmldate'),
			py('idna', 'BSD-3-Clause', 'https://github.com/kjd/idna'),
			py('jsonschema-specifications', 'MIT', 'https://github.com/python-jsonschema/jsonschema-specifications'),
			py('jusText', 'BSD-2-Clause', 'https://github.com/miso-belica/jusText'),
			py('lxml-html-clean', 'BSD-3-Clause', 'https://github.com/fedora-python/lxml_html_clean'),
			py('mdurl', 'MIT', 'https://github.com/executablebooks/mdurl'),
			py('multidict', 'Apache-2.0', 'https://github.com/aio-libs/multidict'),
			py('opentelemetry-api', 'Apache-2.0', 'https://github.com/open-telemetry/opentelemetry-python'),
			py('packaging', 'Apache-2.0 OR BSD-2-Clause', 'https://github.com/pypa/packaging'),
			py('propcache', 'Apache-2.0', 'https://github.com/aio-libs/propcache'),
			py('pycparser', 'BSD-3-Clause', 'https://github.com/eliben/pycparser'),
			py('PyJWT', 'MIT', 'https://github.com/jpadilla/pyjwt'),
			py('python-dotenv', 'BSD-3-Clause', 'https://github.com/theskumar/python-dotenv'),
			py('python-multipart', 'Apache-2.0', 'https://github.com/Kludex/python-multipart'),
			py('pytz', 'MIT', 'https://github.com/stub42/pytz'),
			py('pywin32', 'PSF-2.0', 'https://github.com/mhammond/pywin32'),
			py('referencing', 'MIT', 'https://github.com/python-jsonschema/referencing'),
			py('regex', 'Apache-2.0 AND CNRI-Python', 'https://github.com/mrabarnett/mrab-regex'),
			py('Requests', 'Apache-2.0', 'https://requests.readthedocs.io'),
			py('rpds-py', 'MIT', 'https://github.com/crate-py/rpds'),
			py('six', 'MIT', 'https://github.com/benjaminp/six'),
			py('sse-starlette', 'BSD-3-Clause', 'https://github.com/sysid/sse-starlette'),
			py('truststore', 'MIT', 'https://github.com/sethmlarson/truststore'),
			py('typing-extensions', 'PSF-2.0', 'https://github.com/python/typing_extensions'),
			py('typing-inspection', 'MIT', 'https://github.com/pydantic/typing-inspection'),
			py('tzdata', 'Apache-2.0', 'https://github.com/python/tzdata'),
			py('tzlocal', 'MIT', 'https://github.com/regebro/tzlocal'),
			py('urllib3', 'MIT', 'https://github.com/urllib3/urllib3'),
			py('yarl', 'Apache-2.0', 'https://github.com/aio-libs/yarl')
		]
	},
	{
		// The libraries the engine's wheels carry built in, from each wheel's own licence files.
		id: 'libraries',
		entries: [
			{ name: 'OpenBLAS (in NumPy and SciPy)', licence: 'BSD-3-Clause', url: 'https://www.openblas.net' },
			{ name: 'libgfortran and libquadmath (in NumPy and SciPy)', licence: 'GPL-3.0-or-later WITH GCC-exception-3.1, LGPL-2.1-or-later', url: 'https://gcc.gnu.org' },
			{ name: 'FreeType (in Pillow and PDFium)', licence: 'FTL OR GPL-2.0-or-later', url: 'https://freetype.org' },
			{ name: 'HarfBuzz (in Pillow and PDFium)', licence: 'MIT', url: 'https://harfbuzz.github.io' },
			{ name: 'PDFium (in pypdfium2)', licence: 'BSD-3-Clause', url: 'https://pdfium.googlesource.com/pdfium/' },
			{ name: 'ICU (in PDFium)', licence: 'Unicode-3.0', url: 'https://icu.unicode.org' },
			{ name: 'libxml2 and libxslt (in lxml)', licence: 'MIT', url: 'https://gitlab.gnome.org/GNOME/libxml2' },
			{ name: 'libiconv (in lxml)', licence: 'LGPL-2.1-or-later', url: 'https://www.gnu.org/software/libiconv/' },
			{ name: 'OpenSSL (in cryptography)', licence: 'Apache-2.0', url: 'https://www.openssl.org' },
			{ name: 'llhttp (in aiohttp)', licence: 'MIT', url: 'https://github.com/nodejs/llhttp' },
			{ name: 'Embree (in embreex)', licence: 'Apache-2.0', url: 'https://www.embree.org' },
			{ name: 'oneTBB (in embreex and OpenUSD)', licence: 'Apache-2.0', url: 'https://github.com/uxlfoundation/oneTBB' },
			{ name: 'Libertinus (in Typst)', licence: 'OFL-1.1', url: 'https://github.com/alerque/libertinus' },
			{ name: 'New Computer Modern (in Typst)', licence: 'LPPL-1.3c (GUST Font Licence)', url: 'https://ctan.org/pkg/newcomputermodern' },
			{ name: 'DejaVu Sans Mono (in Typst)', licence: 'Bitstream-Vera', url: 'https://dejavu-fonts.github.io' }
		],
		uses: [
			{ name: 'AOM', licence: 'BSD-2-Clause', url: 'https://aomedia.googlesource.com/aom/' },
			{ name: 'Brotli', licence: 'MIT', url: 'https://github.com/google/brotli' },
			{ name: 'bzip2', licence: 'bzip2-1.0.6', url: 'https://sourceware.org/bzip2/' },
			{ name: 'dav1d', licence: 'BSD-2-Clause', url: 'https://code.videolan.org/videolan/dav1d' },
			{ name: 'libavif', licence: 'BSD-2-Clause', url: 'https://github.com/AOMediaCodec/libavif' },
			{ name: 'libjpeg-turbo', licence: 'IJG AND BSD-3-Clause AND Zlib', url: 'https://libjpeg-turbo.org' },
			{ name: 'Little CMS', licence: 'MIT', url: 'https://www.littlecms.com' },
			{ name: 'liblzma (XZ Utils)', licence: '0BSD', url: 'https://tukaani.org/xz/' },
			{ name: 'libpng', licence: 'libpng-2.0', url: 'https://www.libpng.org/pub/png/libpng.html' },
			{ name: 'LibTIFF', licence: 'libtiff', url: 'https://libtiff.gitlab.io/libtiff/' },
			{ name: 'libwebp', licence: 'BSD-3-Clause', url: 'https://chromium.googlesource.com/webm/libwebp' },
			{ name: 'libyuv', licence: 'BSD-3-Clause', url: 'https://chromium.googlesource.com/libyuv/libyuv/' },
			{ name: 'OpenJPEG', licence: 'BSD-2-Clause', url: 'https://www.openjpeg.org' },
			{ name: 'Raqm', licence: 'MIT', url: 'https://github.com/HOST-Oman/libraqm' },
			{ name: 'zlib', licence: 'Zlib', url: 'https://zlib.net' },
			{ name: 'Zstandard', licence: 'BSD-3-Clause OR GPL-2.0-only', url: 'https://facebook.github.io/zstd/' },
			{ name: 'libxcb', licence: 'MIT', url: 'https://xcb.freedesktop.org' },
			{ name: 'Abseil (in PDFium)', licence: 'Apache-2.0', url: 'https://abseil.io' },
			{ name: 'Boost (in OpenUSD)', licence: 'BSL-1.0', url: 'https://www.boost.org' },
			{ name: 'Draco (in OpenUSD)', licence: 'Apache-2.0', url: 'https://google.github.io/draco/' },
			{ name: 'LZ4 (in OpenUSD)', licence: 'BSD-2-Clause', url: 'https://lz4.org' },
			{ name: 'pugixml (in OpenUSD)', licence: 'MIT', url: 'https://pugixml.org' },
			{ name: 'RapidJSON (in OpenUSD)', licence: 'MIT', url: 'https://rapidjson.org' },
			{ name: 'Roboto (in OpenUSD)', licence: 'Apache-2.0', url: 'https://github.com/googlefonts/roboto' },
			{ name: 'stb (in OpenUSD)', licence: 'MIT OR Unlicense', url: 'https://github.com/nothings/stb' }
		]
	},
	{
		id: 'database',
		entries: [
			{ name: 'SurrealDB', licence: 'BUSL-1.1', url: 'https://surrealdb.com' },
			{ name: 'SurrealDB Python client', licence: 'Apache-2.0', url: 'https://github.com/surrealdb/surrealdb.py', packages: ['surrealdb'] }
		]
	},
	{
		id: 'runtimes',
		entries: [
			{ name: 'llama.cpp', licence: 'MIT', url: 'https://github.com/ggml-org/llama.cpp' },
			{ name: 'PyTorch', licence: 'BSD-3-Clause', url: 'https://pytorch.org' },
			{ name: 'torchvision', licence: 'BSD-3-Clause', url: 'https://github.com/pytorch/vision' },
			{ name: 'Triton', licence: 'MIT', url: 'https://triton-lang.org' },
			{ name: 'Diffusers', licence: 'Apache-2.0', url: 'https://github.com/huggingface/diffusers' },
			{ name: 'Transformers', licence: 'Apache-2.0', url: 'https://github.com/huggingface/transformers' },
			{ name: 'safetensors', licence: 'Apache-2.0', url: 'https://github.com/huggingface/safetensors' },
			{ name: 'Tokenizers', licence: 'Apache-2.0', url: 'https://github.com/huggingface/tokenizers' },
			{ name: 'Hugging Face Hub', licence: 'Apache-2.0', url: 'https://github.com/huggingface/huggingface_hub' },
			{ name: 'Spandrel', licence: 'MIT', url: 'https://github.com/chaiNNer-org/spandrel' },
			// The networks and steps the PyTorch runtime's worker is written after, each module
			// with its original's notice and the licence beside it (`serving/*.LICENSE`).
			{ name: 'ACE-Step 1.5', licence: 'MIT', url: 'https://github.com/ACE-Music/ACE-Step-1.5' },
			{ name: 'TripoSG', licence: 'MIT', url: 'https://github.com/VAST-AI-Research/TripoSG' },
			{ name: 'BiRefNet', licence: 'MIT', url: 'https://github.com/ZhengPeng7/BiRefNet' },
			{ name: 'facexlib', licence: 'MIT', url: 'https://github.com/xinntao/facexlib' },
			{ name: 'Pytorch_Retinaface', licence: 'MIT', url: 'https://github.com/biubug6/Pytorch_Retinaface' },
			{ name: 'informative-drawings', licence: 'MIT', url: 'https://github.com/carolineec/informative-drawings' },
			{ name: 'ControlNet’s HED', licence: 'Apache-2.0', url: 'https://github.com/lllyasviel/ControlNet' },
			{ name: 'DWPose', licence: 'Apache-2.0', url: 'https://github.com/IDEA-Research/DWPose' },
			{ name: 'k-diffusion', licence: 'MIT', url: 'https://github.com/crowsonkb/k-diffusion' },
			{ name: 'OpenCV', licence: 'Apache-2.0', url: 'https://opencv.org' },
			{ name: 'FFmpeg’s libraries (in OpenCV)', licence: 'LGPL-2.1-or-later', url: 'https://ffmpeg.org/legal.html' },
			{ name: 'einops', licence: 'MIT', url: 'https://github.com/arogozhnikov/einops' },
			{ name: 'NVIDIA CUDA libraries', licence: 'NVIDIA proprietary', url: 'https://docs.nvidia.com/cuda/eula/' },
			{ name: 'Chrome Headless Shell (Chromium)', licence: 'BSD-3-Clause', url: 'https://www.chromium.org' }
		],
		// Installed by the engine, not shipped, so credited in good faith; those the engine has
		// too are under it.
		uses: [
			{ name: 'colorama', licence: 'BSD-3-Clause', url: 'https://github.com/tartley/colorama' },
			{ name: 'CUDA Python', licence: 'Apache-2.0', url: 'https://github.com/NVIDIA/cuda-python' },
			{ name: 'filelock', licence: 'MIT', url: 'https://github.com/tox-dev/filelock' },
			{ name: 'fsspec', licence: 'BSD-3-Clause', url: 'https://github.com/fsspec/filesystem_spec' },
			{ name: 'hf-xet', licence: 'Apache-2.0', url: 'https://github.com/huggingface/xet-core' },
			{ name: 'importlib-metadata', licence: 'Apache-2.0', url: 'https://github.com/python/importlib_metadata' },
			{ name: 'Jinja', licence: 'BSD-3-Clause', url: 'https://jinja.palletsprojects.com' },
			{ name: 'lazy-importer', licence: 'Apache-2.0', url: 'https://pypi.org/project/lazy-importer/' },
			{ name: 'MarkupSafe', licence: 'BSD-3-Clause', url: 'https://markupsafe.palletsprojects.com' },
			{ name: 'mistral-common', licence: 'Apache-2.0', url: 'https://github.com/mistralai/mistral-common' },
			{ name: 'mpmath', licence: 'BSD-3-Clause', url: 'https://mpmath.org' },
			{ name: 'NetworkX', licence: 'BSD-3-Clause', url: 'https://networkx.org' },
			{ name: 'NVTX', licence: 'Apache-2.0', url: 'https://github.com/NVIDIA/NVTX' },
			{ name: 'Protocol Buffers', licence: 'BSD-3-Clause', url: 'https://protobuf.dev' },
			{ name: 'pycountry', licence: 'LGPL-2.1-only', url: 'https://github.com/pycountry/pycountry' },
			{ name: 'pydantic-extra-types', licence: 'MIT', url: 'https://github.com/pydantic/pydantic-extra-types' },
			{ name: 'Pygments', licence: 'BSD-2-Clause', url: 'https://pygments.org' },
			{ name: 'Rich', licence: 'MIT', url: 'https://github.com/Textualize/rich' },
			{ name: 'SentencePiece', licence: 'Apache-2.0', url: 'https://github.com/google/sentencepiece' },
			{ name: 'setuptools', licence: 'MIT', url: 'https://github.com/pypa/setuptools' },
			{ name: 'shellingham', licence: 'ISC', url: 'https://github.com/sarugaku/shellingham' },
			{ name: 'SymPy', licence: 'BSD-3-Clause', url: 'https://www.sympy.org' },
			{ name: 'tiktoken', licence: 'MIT', url: 'https://github.com/openai/tiktoken' },
			{ name: 'tqdm', licence: 'MPL-2.0 AND MIT', url: 'https://tqdm.github.io' },
			{ name: 'Typer', licence: 'MIT', url: 'https://typer.tiangolo.com' },
			{ name: 'zipp', licence: 'MIT', url: 'https://github.com/jaraco/zipp' }
		]
	},
	{
		id: 'programs',
		entries: [
			{ name: 'Git', licence: 'GPL-2.0-only', url: 'https://git-scm.com' },
			{ name: 'OpenSSH', licence: 'BSD-2-Clause, BSD-3-Clause, ISC', url: 'https://www.openssh.com' },
			{ name: 'FFmpeg', licence: 'LGPL-2.1-or-later, GPL as built', url: 'https://ffmpeg.org' }
		]
	},
	{
		// The Dockerfile's base images and its apt-get install, as Debian 13 packages them.
		id: 'image',
		entries: [
			{ name: 'Debian', licence: 'Each package’s own', url: 'https://www.debian.org' },
			{ name: 'Node.js', licence: 'MIT', url: 'https://nodejs.org' },
			{ name: 'npm', licence: 'Artistic-2.0', url: 'https://github.com/npm/cli' },
			{ name: 'Corepack', licence: 'MIT', url: 'https://github.com/nodejs/corepack' },
			{ name: 'Mesa', licence: 'MIT', url: 'https://mesa3d.org' },
			{ name: 'GCC’s OpenMP library (libgomp)', licence: 'GPL-3.0-or-later WITH GCC-exception-3.1', url: 'https://gcc.gnu.org/onlinedocs/libgomp/' },
			{ name: 'nss_wrapper', licence: 'BSD-3-Clause', url: 'https://cwrap.org/nss_wrapper.html' },
			{ name: 'Mozilla’s CA certificates', licence: 'MPL-2.0', url: 'https://wiki.mozilla.org/CA' },
			{ name: 'Time zone database', licence: 'Public domain', url: 'https://www.iana.org/time-zones' },
			{ name: 'Liberation fonts', licence: 'GPL-2.0-only', url: 'https://github.com/liberationfonts/liberation-fonts' },
			{ name: 'Noto Color Emoji', licence: 'OFL-1.1', url: 'https://github.com/googlefonts/noto-emoji' }
		],
		uses: [
			{ name: 'ALSA', licence: 'LGPL-2.1-or-later', url: 'https://www.alsa-project.org' },
			{ name: 'ATK', licence: 'LGPL-2.1-or-later', url: 'https://gitlab.gnome.org/GNOME/atk' },
			{ name: 'AT-SPI', licence: 'LGPL-2.1-or-later', url: 'https://gitlab.gnome.org/GNOME/at-spi2-core' },
			{ name: 'cairo', licence: 'LGPL-2.1-only OR MPL-1.1', url: 'https://www.cairographics.org' },
			{ name: 'CUPS', licence: 'Apache-2.0', url: 'https://openprinting.github.io/cups/' },
			{ name: 'D-Bus', licence: 'AFL-2.1 OR GPL-2.0-or-later', url: 'https://www.freedesktop.org/wiki/Software/dbus/' },
			{ name: 'libdrm', licence: 'MIT', url: 'https://gitlab.freedesktop.org/mesa/drm' },
			{ name: 'GLib', licence: 'LGPL-2.1-or-later', url: 'https://gitlab.gnome.org/GNOME/glib' },
			{ name: 'NSPR', licence: 'MPL-2.0', url: 'https://firefox-source-docs.mozilla.org/nspr/' },
			{ name: 'NSS', licence: 'MPL-2.0', url: 'https://firefox-source-docs.mozilla.org/security/nss/' },
			{ name: 'Pango', licence: 'LGPL-2.1-or-later', url: 'https://gitlab.gnome.org/GNOME/pango' },
			{ name: 'X.Org’s libraries (libX11, libXext and others)', licence: 'MIT', url: 'https://www.x.org' },
			{ name: 'libxkbcommon', licence: 'MIT', url: 'https://xkbcommon.org' }
		]
	},
	{
		id: 'assets',
		entries: [
			{ name: 'uisfx sounds', licence: 'CC0-1.0', url: 'https://uisfx.com' },
			{ name: 'Lucide icons', licence: 'ISC', url: 'https://lucide.dev', packages: ['@iconify-json/lucide'] },
			{ name: 'Feather icons (in Lucide)', licence: 'MIT', url: 'https://feathericons.com' },
			{ name: 'Stash icons', licence: 'MIT', url: 'https://github.com/stash-ui/icons', packages: ['@iconify-json/stash'] },
			{ name: 'Courier Prime', licence: 'OFL-1.1', url: 'https://github.com/quoteunquoteapps/CourierPrime' },
			{ name: 'MaterialX libraries', licence: 'Apache-2.0', url: 'https://materialx.org' },
			{ name: 'Natural Earth', licence: 'Public domain', url: 'https://www.naturalearthdata.com' },
			{ name: 'Unicode CLDR’s Windows time zones', licence: 'Unicode-3.0', url: 'https://cldr.unicode.org' },
			{ name: 'nomic-embed-text', licence: 'Apache-2.0', url: 'https://huggingface.co/nomic-ai/nomic-embed-text-v1.5-GGUF' },
			{ name: 'CLIP and Whisper tokenizers', licence: 'MIT', url: 'https://github.com/openai' },
			{ name: 'Qwen3, UMT5 and Phonon tokenizers', licence: 'Apache-2.0', url: 'https://huggingface.co' }
		]
	}
];

/** Every package the list names, for the tests and the editor's build. */
export const ACKNOWLEDGED_PACKAGES = new Set(ACKNOWLEDGEMENTS.flatMap((g) => [...g.entries, ...(g.uses ?? [])].flatMap((e) => e.packages ?? [])));

/** How many entries there are, the compact lists' too. */
export const ACKNOWLEDGEMENT_COUNT = ACKNOWLEDGEMENTS.reduce((n, g) => n + g.entries.length + (g.uses?.length ?? 0), 0);
