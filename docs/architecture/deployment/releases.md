# Releases and licence

> Status: Implemented (`scripts/release/`).

JIG ships as a Docker image and as a Python package, the same build either way. This page covers how each is built and published, how their tags and versions move, how they're installed, the docs site, the licence texts that come with every copy, and where JIG says its source code is.

## The image

The image is published on Docker Hub, `jigisgreat/jig`, public, for amd64 and arm64. `npm run release:image -- <tag>` (`scripts/release/image.mjs`) builds it on the developer's machine; there's no CI yet.

- **What it builds:** only a test tag on its version's branch, or a release on `main`. A test tag is `v0.2-test.N` on `v0.2`, or a patch release's `v0.4.1-test.N` on `v0.4a`, its line's branch with a letter.
- **How:** from a clean checkout of the tag, with `JIG_BUILD` set to it. It pushes the image under that tag, which never moves.
- **Publishing:** once the build has been tried, `--publish` points the moving tags at it, with nothing rebuilt.

| Tag | Is |
|---|---|
| `dev` | The newest build, test or release, for those following test builds. Publishing an earlier test build moves it back, but not a patch's (`v0.4.1-test.N`) or its release (`v0.4.1`) once a newer version's build or release is out (`v0.5-test.1`) |
| `latest` | The newest release. It only moves forward: a fix to an older line (`v0.1.1` after `v0.2.0`) doesn't move it, nor `dev` |
| `v0.1` | The newest release of its line |
| `v0.1.0`, `v0.2-test.3` | One build, which never moves |

v0.1's test builds used `v0.1-test` instead of `dev`; it stays on the last of them. The editor's stage of the `Dockerfile` runs on the build machine's platform, since its output is the same for both, so only the engine's stage is emulated.

**Building for arm64 on an amd64 machine** needs QEMU (`docker run --privileged --rm tonistiigi/binfmt --install arm64`, once per boot) and a builder that can build for two platforms (`docker buildx create --use --name jig`, once). Pushing needs `docker login -u jigisgreat`. `--dry-run` checks the tag and prints the build.

**A test build:**

1. Tag the commit on `v0.2` with the next number (`git tag -a v0.2-test.2`).
2. Run `npm run release:image -- v0.2-test.2`.
3. Push the tag.
4. Try the build.
5. Publish it (`-- v0.2-test.2 --publish`).

The steps are in [scripts/release/README.md](../../../scripts/release/README.md).

**The install guide**, `install/README.md`, shows the `compose.yaml` and `.env` to install it with whole (copies of `install/`, kept the same by `npm run check`).

- The compose file opens JIG on `127.0.0.1` unless the `.env` sets `ADDRESS` and `JIG_ALLOWED_HOSTS`.
- The guide shows a reverse proxy for reaching it from other machines (`JIG_TRUSTED_PROXIES`), setting up the account with the code from `docker compose logs jig`, and a key file as a Docker secret.
- It names `latest`, so `docker compose up -d --pull always` updates to each release; it says `dev` follows test builds too.
- Before the public release, test builds were on the developer's own registry, for testers with a token, and shipped a feedback workflow; it's gone, and an unchanged copy is removed at start-up ([library/sharing/defaults.md](../../library/sharing/defaults.md#withdrawn-defaults)).

## The docs site

The docs are published as a static site at `docs.jigisgreat.ca`, with the install guide as its front page, by GitHub Pages from the repository's `main`.

- **What's in it:** `scripts/release/docs.mjs` makes each page of `docs/` and the setup guides an HTML page, its links between them kept and its headings given GitHub's anchors. Links to what isn't published, such as the code and the `CLAUDE.md` guides, go to the file on GitHub. `npm run release:docs` writes it to `docs-site/`, to look at.
- **Publishing:** `.github/workflows/pages.yml` writes it and the [package index](#the-package) on each push to `main`, and when publishing a package runs it.

## The package

The package is the same build as a Python package, the `jig` wheel, for installing without Docker: on a Mac, where it's the only way JIG's runtimes reach the GPU, and on Windows and Linux.

It's attached to the tag's release on GitHub, `JIGisGreat/JIG`, by `npm run release:package -- <tag>` (`scripts/release/package.mjs`). The docs site holds a package index, `https://docs.jigisgreat.ca/simple/`, a simple repository as PEP 503 has it, listing every release's wheel with its SHA-256 (`scripts/release/index.mjs`, from GitHub's list of the releases), so uv installs and upgrades by name. It follows the image's rules for tags (`tags.mjs`). From a clean checkout of the tag it:

1. builds the editor (`npm ci`, `npm run build`);
2. puts it in the package as `jig/editor/`, with JIG's docs in `jig/manual/` ([editors/docs.md](../../editors/docs.md#the-docs)) and the build's name in `jig/BUILD` (all ignored by Git, and named in `pyproject.toml` as hatchling's artifacts);
3. makes the wheel in `dist-package/`.

Once it's been tried, `--publish` attaches it to the release (GitHub's `gh`; a test build's release is a pre-release), then runs the docs site's workflow so the index lists it. It's pure Python, the same for every system. What's built per system (the database's server, the runtimes) the engine downloads and checks, as in the image.

**Where the engine finds the editor and docs.** The engine serves the editor from `JIG_STATIC_DIR`, else the repository's `build/`, else the package's `editor/`. It reads its docs from the repository's `docs/`, else the package's `manual/`. The image puts its docs beside the engine, where a repository's are.

**Versions.** A package has no moving tags: uv installs the newest version it's allowed.

- A test build's version is its development version's, numbered: `v0.2-test.3` is `0.2.0.dev3`, and `v0.4.1-test.2` is `0.4.1.dev2`. These are pre-releases, which uv installs only for a requirement that names one, such as `jig>=0.8.0.dev0`. That follows test builds and releases, as `dev` does.
- A release's version is the one it sets: `v0.2.0` is `0.2.0`, and the script refuses a tag whose `pyproject.toml` says otherwise. A plain `jig` follows releases, as `latest` does.
- `uv tool upgrade jig` keeps the requirement and the index it was installed with.
- Going back a build is installing it by its version (`jig==0.2.0.dev2`), or deleting the newer wheel from its release and writing the index again.

**Installing it** is in [install/native.md](../../../install/native.md): uv, `uv tool install` from the index, and Git and FFmpeg from the system's package manager (Homebrew, winget). The engine then keeps its files in the system's own folders ([Files and storage](running.md#files-and-storage)).

## Licence

JIG is under the GNU AGPLv3 or later. Its §4 asks that the licence's text come with every copy. So each way JIG ships carries the repository's `LICENSE`, and its `NOTICE` beside it. `NOTICE` holds JIG's copyright and licence, ECharts' Apache NOTICE (Apache 2.0 §4(d)), where the third-party licences are, FreeType's credit, SurrealDB's licence in the image, where the image's GPL and LGPL source is, and that product names are their owners' trademarks.

- **The package:** the build copies both files into `engine/` (ignored by Git), and `pyproject.toml`'s `license-files` puts them in the wheel's `jig-<version>.dist-info/licenses/`. A wheel built by hand without them has neither, so a package is built only by `npm run release:package`.
- **The image:** `/app/LICENSE` and `/app/NOTICE`.
- **Beside the editor:** the editor's build writes the `NOTICE` and `LICENSE` into `build/` (`vite.config.ts`). So they're in the package's `jig/editor/` and the image's `/app/build/`, and served at `/NOTICE` and `/LICENSE`, which About JIG links ([Source code](#source-code)).
- **The editor's third-party licences:** the build writes `licences.txt` beside `NOTICE` (served at `/licences.txt`).
  - It lists every package whose code or CSS went into the client build, read from the bundle's own modules. So what's only installed, or was tree-shaken away, isn't there. Each comes with its licence text as the package ships it, and its `license` field.
  - Then come the licences of pdf.js's files in `pdfjs/`: its character maps, standard fonts, decoders and colour profile.
  - A package that ships no text (Lucide's and Stash's icon sets, and echarts-wordcloud) has one in the repository's `licences/`, from where it was found. A bundled package with neither stops the build, so a new dependency can't ship without its licence.
- **Left out of pdf.js's files:**
  - Liberation Sans, whose GPL v2 asks for its source to come with it. pdf.js uses it only to draw a PDF's unembedded Helvetica on a computer with none of the fonts it tries first (Helvetica, Arial, Liberation Sans, Arimo, DejaVu Sans and others).
  - QuickJS, which runs a PDF's scripts, and is never turned on in JIG.
- **Vendored data in the engine:** CLDR's Windows time zone mapping, `jig/calendar/windows_zones.json`, has Unicode's licence (version 3) beside it, `windows_zones.LICENSE`, so it's in the package too. The tokenizers and MaterialX's libraries have theirs beside them likewise.
- **FreeType**, inside Pillow's and pypdfium2's wheels, is FTL or GPL v2 or later, at the user's choice. JIG takes the FTL, whose credit line is in `NOTICE`.
- **The image's other programs:**
  - Node.js and uv come from images of their own, which keep their licences. So the image copies Node's (the top of the node image's `/usr/local`, covering OpenSSL, ICU, V8 and the rest it's built with) to `/app/licences/node.txt`, and uv's MIT text, kept in the repository's `licences/uv.txt`, to `/app/licences/uv.txt`.
  - Debian's packages keep theirs in `/usr/share/doc/<package>/copyright`, which Debian's slim images keep.
  - `NOTICE` says where the source of the GPL and LGPL programs and libraries in the image is: Debian's archive (sources.debian.org, snapshot.debian.org) for its packages, at the versions `/var/lib/dpkg/status` lists, and PyPI for the Python packages, at `uv.lock`'s versions.
- **SurrealDB in the image:** its server is in `/opt/surrealdb`, with its licence beside it, so the image isn't free software throughout. It's under the Business Source License 1.1. Its Additional Use Grant excludes using it as a *Database Service*: one that lets third parties, other than the user's employees and contractors, create, manage or control schemas or tables. `NOTICE` quotes it. Keeping to it is the user's to do when they host JIG for others ([database/server.md](../database/server.md#surrealdb)).

## Source code

AGPLv3 §13 asks anyone who modifies JIG and lets others use it over a network to offer those users the source of their version. JIG makes that one setting: **the package's Source address**, `Source` under `[project.urls]` in `engine/pyproject.toml`.

- The engine reads it from its own package's metadata (`version.SOURCE`, `engine/jig/version.py`). It gives it, with its version and build, in `GET /api/health` (signed in), `/api/system` (`source`) and the About JIG node.
- It's JIG's own repository. A modified JIG names where its own source is there, and every place that offers it follows: About JIG's **Source Code** row ([window/commands.md](../../editors/window/commands.md#top-bar-menus)), and a site's [Source Code Link](../../library/sites/publishing-basics.md#source-code-link).
- It's set where the code is changed and built, rather than as a preference, since it belongs to the build: whoever changes the code is who must say where it is.

About JIG links the licence and notices beside it, `/LICENSE`, `/NOTICE` and `/licences.txt` ([Licence](#licence)). While developing, the editor comes from Vite, which serves no build. Vite serves `/LICENSE` and `/NOTICE` from the repository itself, and answers `/licences.txt` with a line saying it's made when the editor is built (`vite.config.ts`).
