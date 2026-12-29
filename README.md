<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/readme/jig-icon-white.png">
    <img src=".github/readme/jig-icon-black.png" alt="JIG" title="JIG Logo" width="256">
  </picture>
  <br><br>
  <a href="LICENSE"><img src="https://img.shields.io/badge/Licence-AGPLv3-blue.svg" alt="Licence: AGPLv3"></a>
  <a href="https://github.com/JIGisGreat/JIG/releases/latest"><img src="https://img.shields.io/github/v/release/JIGisGreat/JIG" alt="Latest Release"></a>
</p>

## A local workbench for you and your agents.

Build workflows in a node editor, then run them by hand, on a schedule, from a dashboard, or hand them to an agent as tools. Everything JIG can do, a workflow can do, and everything a workflow can do, an agent can use.

Its graph model is inspired by Blender's node system: every input a socket, evaluation pulled from one Group Output, groups as definitions with instances. Self-hosted and local first. The editor is SvelteKit + Svelte Flow; node logic runs in a Python engine.

A jig is a tool built once to make a repeated job quick and exact, as a workflow is. It also stands for *JIG is Great*.

### Quick Links

- [Website](https://jigisgreat.ca/)
- [Documentation](https://docs.jigisgreat.ca)
- [Docker Hub Image](https://hub.docker.com/r/jigisgreat/jig)
- [GitHub](https://github.com/JIGisGreat/JIG/releases)

To install and use it, see:

- [Installing JIG](install/README.md)
- [What JIG is](docs/what-jig-is.md)
- [Getting started](docs/getting-started/README.md)

See [docs/](docs/README.md) for the design documents (the principles are in [PHILOSOPHY.md](docs/PHILOSOPHY.md)), and [CLAUDE.md](CLAUDE.md) for the development guide.

### Screenshots

<!-- Screenshots are in .github/readme/, kept out of the image by .dockerignore. -->
|The Node Editor | Layout Editor |
| --- | --- |
| <img src=".github/readme/jig_features_the-node-editor.webp" alt="JIG's node editor showing a workflow in three frames: Pull latest changes with Git Pull, Process Feedback with a Chat node and Format String, and Commit and Push with Git Diff, Git Commit and Git Push, Save Text between them" width="900">| <img src=".github/readme/jig_features_layouts.webp" alt="JIG's Layout Editor with a site's Features page open: its components listed as a tree on the left, the page drawn in its template in the middle, and the selected Grid's properties on the right" width="900"> |

## Requirements

- Node.js 22+ and npm
- Python 3.12+ and [uv](https://docs.astral.sh/uv/)

## Development

```sh
npm install
npm run dev:engine   # terminal 1: engine on http://127.0.0.1:8730
npm run dev          # terminal 2: editor on http://localhost:5173 (proxies /api)
```

Or `npm run dev:all` to start both in one terminal (Ctrl+C stops both).

The first `uv run` creates the engine's virtual environment in `engine/.venv`.

## Running it from the source

This runs the code in this repository. To install a release instead, follow [Installing JIG](install/README.md).

### Docker (recommended)

```sh
docker compose up -d   # builds the image, then serves JIG on http://localhost:8730
```

To have JIG show which build it is (About JIG, the status bar), name it as the image is built: `JIG_BUILD=$(git describe --tags --always --dirty) docker compose up -d --build`.

[`compose.yaml`](compose.yaml) runs the container as your user and mounts two folders next to it:

- `./jig-data` → `/jig`: everything JIG keeps (`config/`, `data/workflows/`, `cache/`). Back this folder up, or copy it to move to another machine.
- `./files` → `/files`: the default folder for relative paths in file nodes.

Workflows can only reach folders you mount, so add any others you want to work with under `volumes:`.

### Natively

```sh
npm start            # builds the editor, then serves it and the API on http://127.0.0.1:8730
```

### Where files are kept

`uv run --project engine jig paths` prints the locations. On Linux they are:

| | Holds | Default |
|---|---|---|
| config | settings | `~/.config/jig` |
| data | workflows | `~/.local/share/jig` |
| cache | temporary files (safe to delete while JIG is stopped) | `~/.cache/jig` |
| files | default folder for relative paths in file nodes | `~/JIG` |

Set `JIG_HOME` to keep all of them in one folder, or `JIG_CONFIG_DIR`, `JIG_DATA_DIR`, `JIG_CACHE_DIR` and `JIG_FILES_DIR` to move them one at a time. See [Files and storage](docs/architecture/deployment/running.md#files-and-storage).

### Models

JIG runs models itself: install llama.cpp from Preferences › System › Runtimes, then add a model from Preferences › AI › Add Model. Nothing else is needed.

Other providers sit beside JIG's own, added in Preferences › AI › Model Providers: an [Ollama](https://ollama.com) server, OpenAI-compatible servers, Anthropic and Google. On a first start, `OLLAMA_HOST` set (in the same format Ollama uses: `host`, `host:port` or a URL) adds an Ollama connection, and a service's key variable (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`) one of its kind. With Docker, uncomment `OLLAMA_HOST` in `compose.yaml` for Ollama on the host machine.

### Network access

The engine listens on `127.0.0.1` only. To reach it from other machines, pass `--host` or set `JIG_HOST` (for example `uv run --project engine jig --host 0.0.0.0`), with the names you'll use in `JIG_ALLOWED_HOSTS`. Everyone signs in, with a password and an authenticator's code, but only do this on a network you trust, and prefer a reverse proxy with HTTPS ([From another machine](install/README.md#from-another-machine)). The Docker container listens on all addresses inside the container, and `compose.yaml` publishes the port on `127.0.0.1` only.

## Checks

```sh
npm run check        # Svelte/TypeScript
npm run test:engine  # pytest
npm run lint:engine  # ruff and Pyright
npm run test:e2e     # browser suite (first time: npx playwright install chromium)
```

## Acknowledgements

JIG's node editor and window are inspired by [Blender](https://www.blender.org)'s, and look and work much like them on purpose. Where Blender has no such editor, JIG follows another program its users know: [Open WebUI](https://openwebui.com) for chat, agents, skills and prompts, [Todoist](https://todoist.com) and [Linear](https://linear.app) for tasks, [Home Assistant](https://www.home-assistant.io) for automations and dashboards, [Appsmith](https://www.appsmith.com) for widgets and [VS Code](https://code.visualstudio.com) for the terminal. [ComfyUI](https://www.comfy.org), [Langflow](https://www.langflow.org) and [n8n](https://n8n.io) showed what node workflows can do. JIG takes ideas from these, not code ([PHILOSOPHY.md](docs/PHILOSOPHY.md#acknowledgements)).

It is built on, and runs, open-source software, each under its own licence, listed below with each one's licence and link: the editor's packages and what it bundles, the engine's packages and those they use, the libraries and fonts inside them, its database (SurrealDB's server, source-available under the Business Source License 1.1, which JIG runs beside itself rather than in it), the runtimes it installs (llama.cpp, the PyTorch runtime with NVIDIA's CUDA libraries, under NVIDIA's own licence, Chrome Headless Shell), the programs its nodes run, the Docker image's programs, libraries and fonts, and what it ships. About JIG (JIG › About JIG) shows the same list, kept in one file, [`src/lib/app/acknowledgements.ts`](src/lib/app/acknowledgements.ts). Its checks are [Playwright](https://playwright.dev), [pytest](https://pytest.org), [Ruff](https://docs.astral.sh/ruff/), [Pyright](https://github.com/microsoft/pyright) and [Prettier](https://prettier.io), which JIG doesn't ship.

JIG itself is released under the GNU AGPLv3 or later ([LICENSE](LICENSE)), with every feature in it and nothing held back behind a paid edition. [NOTICE](NOTICE) holds its copyright, ECharts' Apache notice, where the third-party licences are, and that product names are trademarks of their owners; every package and image of JIG carries both files ([deployment/releases.md](docs/architecture/deployment/releases.md#licence)).

<!-- credits: made from src/lib/app/acknowledgements.ts by `npm run credits` -->

### The editor

| Project | Licence |
|---|---|
| [Svelte](https://svelte.dev) | MIT |
| [SvelteKit](https://svelte.dev/docs/kit) | MIT |
| [Svelte Flow (xyflow)](https://svelteflow.dev) | MIT |
| [D3 (in Svelte Flow)](https://d3js.org) | ISC, BSD-3-Clause |
| [CodeMirror](https://codemirror.net) | MIT |
| [Lezer](https://lezer.codemirror.net) | MIT |
| [xterm.js](https://xtermjs.org) | MIT |
| [marked](https://marked.js.org) | MIT |
| [Apache ECharts](https://echarts.apache.org) | Apache-2.0 |
| [ZRender (in ECharts)](https://github.com/ecomfe/zrender) | BSD-3-Clause |
| [ECharts Wordcloud](https://github.com/ecomfe/echarts-wordcloud) | ISC |
| [PDF.js](https://mozilla.github.io/pdf.js/) | Apache-2.0 |
| [Foxit’s standard fonts (in PDF.js)](https://pdfium.googlesource.com/pdfium/) | BSD-3-Clause |
| [Adobe’s CMaps (in PDF.js)](https://github.com/adobe-type-tools/cmap-resources) | BSD-3-Clause |
| [OpenJPEG (in PDF.js)](https://www.openjpeg.org) | BSD-2-Clause |
| [PDFium’s JBIG2 decoder (in PDF.js)](https://pdfium.googlesource.com/pdfium/) | BSD-3-Clause |
| [qcms (in PDF.js)](https://github.com/FirefoxGraphics/qcms) | MIT |
| [CGATS001 colour profile (in PDF.js)](https://github.com/mozilla/pdf.js) | CC0-1.0 |
| [three.js](https://threejs.org) | MIT |
| [Threlte](https://threlte.xyz) | MIT |
| [Iconify](https://iconify.design) | MIT |
| [uqr](https://github.com/unjs/uqr) | MIT |

<details>
<summary>And the packages they use (11)</summary>

| Project | Licence |
|---|---|
| [camera-controls](https://github.com/yomotsu/camera-controls) | MIT |
| [clsx](https://github.com/lukeed/clsx) | MIT |
| [crelt](https://github.com/marijnh/crelt) | MIT |
| [devalue](https://github.com/sveltejs/devalue) | MIT |
| [esm-env](https://github.com/benmccann/esm-env) | MIT |
| [find-cluster-break](https://github.com/marijnh/find-cluster-break) | MIT |
| [style-mod](https://github.com/marijnh/style-mod) | MIT |
| [svelte-put shortcut](https://github.com/vnphanquang/svelte-put) | MIT |
| [tslib](https://github.com/microsoft/tslib) | 0BSD |
| [Vite’s and Rolldown’s runtime helpers](https://vite.dev) | MIT |
| [w3c-keyname](https://github.com/marijnh/w3c-keyname) | MIT |

</details>

### The engine

| Project | Licence |
|---|---|
| [Python](https://www.python.org) | PSF-2.0 |
| [uv](https://docs.astral.sh/uv/) | MIT OR Apache-2.0 |
| [FastAPI](https://fastapi.tiangolo.com) | MIT |
| [Starlette](https://starlette.dev) | BSD-3-Clause |
| [Pydantic](https://docs.pydantic.dev) | MIT |
| [Uvicorn](https://uvicorn.dev) | BSD-3-Clause |
| [uvloop](https://github.com/MagicStack/uvloop) | MIT OR Apache-2.0 |
| [httptools](https://github.com/MagicStack/httptools) | MIT |
| [websockets](https://github.com/python-websockets/websockets) | BSD-3-Clause |
| [AnyIO](https://anyio.readthedocs.io) | MIT |
| [watchfiles](https://github.com/samuelcolvin/watchfiles) | MIT |
| [HTTPX](https://github.com/pydantic/httpx2) | BSD-3-Clause |
| [certifi](https://github.com/certifi/python-certifi) | MPL-2.0 |
| [MCP Python SDK](https://modelcontextprotocol.io) | MIT |
| [jsonschema](https://github.com/python-jsonschema/jsonschema) | MIT |
| [cryptography](https://cryptography.io) | Apache-2.0 OR BSD-3-Clause |
| [bcrypt](https://github.com/pyca/bcrypt) | Apache-2.0 |
| [platformdirs](https://github.com/tox-dev/platformdirs) | MIT |
| [PyYAML](https://pyyaml.org) | MIT |
| [aioimaplib](https://github.com/iroco-co/aioimaplib) | GPL-3.0-only |
| [aiosmtplib](https://github.com/cole/aiosmtplib) | MIT |
| [icalendar](https://icalendar.readthedocs.io) | BSD-2-Clause |
| [recurring-ical-events](https://github.com/niccokunzmann/python-recurring-ical-events) | LGPL-3.0-or-later |
| [dateutil](https://dateutil.readthedocs.io) | Apache-2.0 AND BSD-3-Clause |
| [x-wr-timezone](https://github.com/niccokunzmann/x-wr-timezone) | LGPL-3.0-or-later |
| [vobject](https://github.com/py-vobject/vobject) | Apache-2.0 |
| [trafilatura](https://trafilatura.readthedocs.io) | Apache-2.0 |
| [tld](https://github.com/barseghyanartur/tld) | MPL-1.1 OR GPL-2.0-only OR LGPL-2.1-or-later |
| [lxml](https://lxml.de) | BSD-3-Clause |
| [markdown-it-py](https://github.com/executablebooks/markdown-it-py) | MIT |
| [mdit-py-plugins](https://github.com/executablebooks/mdit-py-plugins) | MIT |
| [python-docx](https://github.com/python-openxml/python-docx) | MIT |
| [odfpy](https://github.com/eea/odfpy) | Apache-2.0, GPL or LGPL |
| [EbookLib](https://github.com/aerkalov/ebooklib) | AGPL-3.0-or-later |
| [pypdf](https://github.com/py-pdf/pypdf) | BSD-3-Clause |
| [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) | BSD-3-Clause, Apache-2.0 |
| [Typst (typst-py)](https://typst.app) | Apache-2.0 |
| [openpyxl](https://openpyxl.readthedocs.io) | MIT |
| [python-calamine](https://github.com/dimastbk/python-calamine) | MIT |
| [formualizer](https://github.com/PSU3D0/formualizer) | MIT |
| [Pillow](https://python-pillow.org) | MIT-CMU |
| [OpenEXR](https://openexr.com) | BSD-3-Clause |
| [zxing-cpp](https://github.com/zxing-cpp/zxing-cpp) | Apache-2.0 |
| [NumPy](https://numpy.org) | BSD-3-Clause |
| [SciPy](https://scipy.org) | BSD-3-Clause |
| [OpenUSD (usd-core)](https://openusd.org) | TOST-1.0 |
| [Manifold](https://github.com/elalish/manifold) | Apache-2.0 |
| [embreex](https://github.com/trimesh/embreex) | BSD-2-Clause |
| [OpenTimelineIO](https://opentimeline.io) | Apache-2.0 |
| [OTIO CMX 3600 adapter](https://github.com/OpenTimelineIO/otio-cmx3600-adapter) | Apache-2.0 |
| [mido](https://github.com/mido/mido) | MIT |

<details>
<summary>And the packages they use (45)</summary>

| Project | Licence |
|---|---|
| [aiohappyeyeballs](https://github.com/aio-libs/aiohappyeyeballs) | PSF-2.0 |
| [aiohttp](https://github.com/aio-libs/aiohttp) | Apache-2.0 AND MIT |
| [aiosignal](https://github.com/aio-libs/aiosignal) | Apache-2.0 |
| [annotated-doc](https://github.com/fastapi/annotated-doc) | MIT |
| [annotated-types](https://github.com/annotated-types/annotated-types) | MIT |
| [attrs](https://www.attrs.org) | MIT |
| [Babel](https://babel.pocoo.org) | BSD-3-Clause |
| [cffi](https://cffi.readthedocs.io) | MIT-0 |
| [charset-normalizer](https://github.com/jawah/charset_normalizer) | MIT |
| [Click](https://click.palletsprojects.com) | BSD-3-Clause |
| [courlan](https://github.com/adbar/courlan) | Apache-2.0 |
| [dateparser](https://github.com/scrapinghub/dateparser) | BSD-3-Clause |
| [defusedxml](https://github.com/tiran/defusedxml) | PSF-2.0 |
| [et-xmlfile](https://foss.heptapod.net/openpyxl/et_xmlfile) | MIT |
| [frozenlist](https://github.com/aio-libs/frozenlist) | Apache-2.0 |
| [h11](https://github.com/python-hyper/h11) | MIT |
| [htmldate](https://github.com/adbar/htmldate) | Apache-2.0 |
| [idna](https://github.com/kjd/idna) | BSD-3-Clause |
| [jsonschema-specifications](https://github.com/python-jsonschema/jsonschema-specifications) | MIT |
| [jusText](https://github.com/miso-belica/jusText) | BSD-2-Clause |
| [lxml-html-clean](https://github.com/fedora-python/lxml_html_clean) | BSD-3-Clause |
| [mdurl](https://github.com/executablebooks/mdurl) | MIT |
| [multidict](https://github.com/aio-libs/multidict) | Apache-2.0 |
| [opentelemetry-api](https://github.com/open-telemetry/opentelemetry-python) | Apache-2.0 |
| [packaging](https://github.com/pypa/packaging) | Apache-2.0 OR BSD-2-Clause |
| [propcache](https://github.com/aio-libs/propcache) | Apache-2.0 |
| [pycparser](https://github.com/eliben/pycparser) | BSD-3-Clause |
| [PyJWT](https://github.com/jpadilla/pyjwt) | MIT |
| [python-dotenv](https://github.com/theskumar/python-dotenv) | BSD-3-Clause |
| [python-multipart](https://github.com/Kludex/python-multipart) | Apache-2.0 |
| [pytz](https://github.com/stub42/pytz) | MIT |
| [pywin32](https://github.com/mhammond/pywin32) | PSF-2.0 |
| [referencing](https://github.com/python-jsonschema/referencing) | MIT |
| [regex](https://github.com/mrabarnett/mrab-regex) | Apache-2.0 AND CNRI-Python |
| [Requests](https://requests.readthedocs.io) | Apache-2.0 |
| [rpds-py](https://github.com/crate-py/rpds) | MIT |
| [six](https://github.com/benjaminp/six) | MIT |
| [sse-starlette](https://github.com/sysid/sse-starlette) | BSD-3-Clause |
| [truststore](https://github.com/sethmlarson/truststore) | MIT |
| [typing-extensions](https://github.com/python/typing_extensions) | PSF-2.0 |
| [typing-inspection](https://github.com/pydantic/typing-inspection) | MIT |
| [tzdata](https://github.com/python/tzdata) | Apache-2.0 |
| [tzlocal](https://github.com/regebro/tzlocal) | MIT |
| [urllib3](https://github.com/urllib3/urllib3) | MIT |
| [yarl](https://github.com/aio-libs/yarl) | Apache-2.0 |

</details>

### Inside the engine’s packages

| Project | Licence |
|---|---|
| [OpenBLAS (in NumPy and SciPy)](https://www.openblas.net) | BSD-3-Clause |
| [libgfortran and libquadmath (in NumPy and SciPy)](https://gcc.gnu.org) | GPL-3.0-or-later WITH GCC-exception-3.1, LGPL-2.1-or-later |
| [FreeType (in Pillow and PDFium)](https://freetype.org) | FTL OR GPL-2.0-or-later |
| [HarfBuzz (in Pillow and PDFium)](https://harfbuzz.github.io) | MIT |
| [PDFium (in pypdfium2)](https://pdfium.googlesource.com/pdfium/) | BSD-3-Clause |
| [ICU (in PDFium)](https://icu.unicode.org) | Unicode-3.0 |
| [libxml2 and libxslt (in lxml)](https://gitlab.gnome.org/GNOME/libxml2) | MIT |
| [libiconv (in lxml)](https://www.gnu.org/software/libiconv/) | LGPL-2.1-or-later |
| [OpenSSL (in cryptography)](https://www.openssl.org) | Apache-2.0 |
| [llhttp (in aiohttp)](https://github.com/nodejs/llhttp) | MIT |
| [Embree (in embreex)](https://www.embree.org) | Apache-2.0 |
| [oneTBB (in embreex and OpenUSD)](https://github.com/uxlfoundation/oneTBB) | Apache-2.0 |
| [Libertinus (in Typst)](https://github.com/alerque/libertinus) | OFL-1.1 |
| [New Computer Modern (in Typst)](https://ctan.org/pkg/newcomputermodern) | LPPL-1.3c (GUST Font Licence) |
| [DejaVu Sans Mono (in Typst)](https://dejavu-fonts.github.io) | Bitstream-Vera |

<details>
<summary>And the other libraries in them (25)</summary>

| Project | Licence |
|---|---|
| [AOM](https://aomedia.googlesource.com/aom/) | BSD-2-Clause |
| [Brotli](https://github.com/google/brotli) | MIT |
| [bzip2](https://sourceware.org/bzip2/) | bzip2-1.0.6 |
| [dav1d](https://code.videolan.org/videolan/dav1d) | BSD-2-Clause |
| [libavif](https://github.com/AOMediaCodec/libavif) | BSD-2-Clause |
| [libjpeg-turbo](https://libjpeg-turbo.org) | IJG AND BSD-3-Clause AND Zlib |
| [Little CMS](https://www.littlecms.com) | MIT |
| [liblzma (XZ Utils)](https://tukaani.org/xz/) | 0BSD |
| [libpng](https://www.libpng.org/pub/png/libpng.html) | libpng-2.0 |
| [LibTIFF](https://libtiff.gitlab.io/libtiff/) | libtiff |
| [libwebp](https://chromium.googlesource.com/webm/libwebp) | BSD-3-Clause |
| [libyuv](https://chromium.googlesource.com/libyuv/libyuv/) | BSD-3-Clause |
| [OpenJPEG](https://www.openjpeg.org) | BSD-2-Clause |
| [Raqm](https://github.com/HOST-Oman/libraqm) | MIT |
| [zlib](https://zlib.net) | Zlib |
| [Zstandard](https://facebook.github.io/zstd/) | BSD-3-Clause OR GPL-2.0-only |
| [libxcb](https://xcb.freedesktop.org) | MIT |
| [Abseil (in PDFium)](https://abseil.io) | Apache-2.0 |
| [Boost (in OpenUSD)](https://www.boost.org) | BSL-1.0 |
| [Draco (in OpenUSD)](https://google.github.io/draco/) | Apache-2.0 |
| [LZ4 (in OpenUSD)](https://lz4.org) | BSD-2-Clause |
| [pugixml (in OpenUSD)](https://pugixml.org) | MIT |
| [RapidJSON (in OpenUSD)](https://rapidjson.org) | MIT |
| [Roboto (in OpenUSD)](https://github.com/googlefonts/roboto) | Apache-2.0 |
| [stb (in OpenUSD)](https://github.com/nothings/stb) | MIT OR Unlicense |

</details>

### Its database

| Project | Licence |
|---|---|
| [SurrealDB](https://surrealdb.com) | BUSL-1.1 |
| [SurrealDB Python client](https://github.com/surrealdb/surrealdb.py) | Apache-2.0 |

### Runtimes it installs

| Project | Licence |
|---|---|
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | MIT |
| [PyTorch](https://pytorch.org) | BSD-3-Clause |
| [torchvision](https://github.com/pytorch/vision) | BSD-3-Clause |
| [Triton](https://triton-lang.org) | MIT |
| [Diffusers](https://github.com/huggingface/diffusers) | Apache-2.0 |
| [Transformers](https://github.com/huggingface/transformers) | Apache-2.0 |
| [safetensors](https://github.com/huggingface/safetensors) | Apache-2.0 |
| [Tokenizers](https://github.com/huggingface/tokenizers) | Apache-2.0 |
| [Hugging Face Hub](https://github.com/huggingface/huggingface_hub) | Apache-2.0 |
| [Spandrel](https://github.com/chaiNNer-org/spandrel) | MIT |
| [ACE-Step 1.5](https://github.com/ACE-Music/ACE-Step-1.5) | MIT |
| [TripoSG](https://github.com/VAST-AI-Research/TripoSG) | MIT |
| [BiRefNet](https://github.com/ZhengPeng7/BiRefNet) | MIT |
| [facexlib](https://github.com/xinntao/facexlib) | MIT |
| [Pytorch_Retinaface](https://github.com/biubug6/Pytorch_Retinaface) | MIT |
| [informative-drawings](https://github.com/carolineec/informative-drawings) | MIT |
| [ControlNet’s HED](https://github.com/lllyasviel/ControlNet) | Apache-2.0 |
| [DWPose](https://github.com/IDEA-Research/DWPose) | Apache-2.0 |
| [k-diffusion](https://github.com/crowsonkb/k-diffusion) | MIT |
| [OpenCV](https://opencv.org) | Apache-2.0 |
| [FFmpeg’s libraries (in OpenCV)](https://ffmpeg.org/legal.html) | LGPL-2.1-or-later |
| [einops](https://github.com/arogozhnikov/einops) | MIT |
| [NVIDIA CUDA libraries](https://docs.nvidia.com/cuda/eula/) | NVIDIA proprietary |
| [Chrome Headless Shell (Chromium)](https://www.chromium.org) | BSD-3-Clause |

<details>
<summary>And the packages the PyTorch runtime uses (26)</summary>

| Project | Licence |
|---|---|
| [colorama](https://github.com/tartley/colorama) | BSD-3-Clause |
| [CUDA Python](https://github.com/NVIDIA/cuda-python) | Apache-2.0 |
| [filelock](https://github.com/tox-dev/filelock) | MIT |
| [fsspec](https://github.com/fsspec/filesystem_spec) | BSD-3-Clause |
| [hf-xet](https://github.com/huggingface/xet-core) | Apache-2.0 |
| [importlib-metadata](https://github.com/python/importlib_metadata) | Apache-2.0 |
| [Jinja](https://jinja.palletsprojects.com) | BSD-3-Clause |
| [lazy-importer](https://pypi.org/project/lazy-importer/) | Apache-2.0 |
| [MarkupSafe](https://markupsafe.palletsprojects.com) | BSD-3-Clause |
| [mistral-common](https://github.com/mistralai/mistral-common) | Apache-2.0 |
| [mpmath](https://mpmath.org) | BSD-3-Clause |
| [NetworkX](https://networkx.org) | BSD-3-Clause |
| [NVTX](https://github.com/NVIDIA/NVTX) | Apache-2.0 |
| [Protocol Buffers](https://protobuf.dev) | BSD-3-Clause |
| [pycountry](https://github.com/pycountry/pycountry) | LGPL-2.1-only |
| [pydantic-extra-types](https://github.com/pydantic/pydantic-extra-types) | MIT |
| [Pygments](https://pygments.org) | BSD-2-Clause |
| [Rich](https://github.com/Textualize/rich) | MIT |
| [SentencePiece](https://github.com/google/sentencepiece) | Apache-2.0 |
| [setuptools](https://github.com/pypa/setuptools) | MIT |
| [shellingham](https://github.com/sarugaku/shellingham) | ISC |
| [SymPy](https://www.sympy.org) | BSD-3-Clause |
| [tiktoken](https://github.com/openai/tiktoken) | MIT |
| [tqdm](https://tqdm.github.io) | MPL-2.0 AND MIT |
| [Typer](https://typer.tiangolo.com) | MIT |
| [zipp](https://github.com/jaraco/zipp) | MIT |

</details>

### Programs its nodes run

| Project | Licence |
|---|---|
| [Git](https://git-scm.com) | GPL-2.0-only |
| [OpenSSH](https://www.openssh.com) | BSD-2-Clause, BSD-3-Clause, ISC |
| [FFmpeg](https://ffmpeg.org) | LGPL-2.1-or-later, GPL as built |

### The Docker image

| Project | Licence |
|---|---|
| [Debian](https://www.debian.org) | Each package’s own |
| [Node.js](https://nodejs.org) | MIT |
| [npm](https://github.com/npm/cli) | Artistic-2.0 |
| [Corepack](https://github.com/nodejs/corepack) | MIT |
| [Mesa](https://mesa3d.org) | MIT |
| [GCC’s OpenMP library (libgomp)](https://gcc.gnu.org/onlinedocs/libgomp/) | GPL-3.0-or-later WITH GCC-exception-3.1 |
| [nss_wrapper](https://cwrap.org/nss_wrapper.html) | BSD-3-Clause |
| [Mozilla’s CA certificates](https://wiki.mozilla.org/CA) | MPL-2.0 |
| [Time zone database](https://www.iana.org/time-zones) | Public domain |
| [Liberation fonts](https://github.com/liberationfonts/liberation-fonts) | GPL-2.0-only |
| [Noto Color Emoji](https://github.com/googlefonts/noto-emoji) | OFL-1.1 |

<details>
<summary>And the libraries Chrome Headless Shell needs (13)</summary>

| Project | Licence |
|---|---|
| [ALSA](https://www.alsa-project.org) | LGPL-2.1-or-later |
| [ATK](https://gitlab.gnome.org/GNOME/atk) | LGPL-2.1-or-later |
| [AT-SPI](https://gitlab.gnome.org/GNOME/at-spi2-core) | LGPL-2.1-or-later |
| [cairo](https://www.cairographics.org) | LGPL-2.1-only OR MPL-1.1 |
| [CUPS](https://openprinting.github.io/cups/) | Apache-2.0 |
| [D-Bus](https://www.freedesktop.org/wiki/Software/dbus/) | AFL-2.1 OR GPL-2.0-or-later |
| [libdrm](https://gitlab.freedesktop.org/mesa/drm) | MIT |
| [GLib](https://gitlab.gnome.org/GNOME/glib) | LGPL-2.1-or-later |
| [NSPR](https://firefox-source-docs.mozilla.org/nspr/) | MPL-2.0 |
| [NSS](https://firefox-source-docs.mozilla.org/security/nss/) | MPL-2.0 |
| [Pango](https://gitlab.gnome.org/GNOME/pango) | LGPL-2.1-or-later |
| [X.Org’s libraries (libX11, libXext and others)](https://www.x.org) | MIT |
| [libxkbcommon](https://xkbcommon.org) | MIT |

</details>

### What it ships

| Project | Licence |
|---|---|
| [uisfx sounds](https://uisfx.com) | CC0-1.0 |
| [Lucide icons](https://lucide.dev) | ISC |
| [Feather icons (in Lucide)](https://feathericons.com) | MIT |
| [Stash icons](https://github.com/stash-ui/icons) | MIT |
| [Courier Prime](https://github.com/quoteunquoteapps/CourierPrime) | OFL-1.1 |
| [MaterialX libraries](https://materialx.org) | Apache-2.0 |
| [Natural Earth](https://www.naturalearthdata.com) | Public domain |
| [Unicode CLDR’s Windows time zones](https://cldr.unicode.org) | Unicode-3.0 |
| [nomic-embed-text](https://huggingface.co/nomic-ai/nomic-embed-text-v1.5-GGUF) | Apache-2.0 |
| [CLIP and Whisper tokenizers](https://github.com/openai) | MIT |
| [Qwen3, UMT5 and Phonon tokenizers](https://huggingface.co) | Apache-2.0 |

Product names are trademarks of their owners; JIG isn’t affiliated with or endorsed by them.

<!-- /credits -->
