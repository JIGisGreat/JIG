# JIG — Development Guide

JIG is a local workbench for its user and their agents: workflows built in a node editor and run by hand, by automations, from dashboards, or by agents as tools, where everything the UI can do is a node an agent can use. It is in the same space as ComfyUI, Langflow and n8n, and its graph model is inspired by **Blender's node system**.

- **Editor:** SvelteKit 3, Svelte 5 runes, Svelte Flow (`@xyflow/svelte`), and the LIEBARRY design system (`src/lib/components/`).
- **Engine:** Python. It owns node definitions, types, graph compilation and execution.

**The design lives in [`docs/`](docs/README.md).** Read [`docs/PHILOSOPHY.md`](docs/PHILOSOPHY.md) first, then the documents for the part you're working on ([`docs/README.md`](docs/README.md) is the map). They are the source of truth for behaviour, and planned features have their design there too. If you change behaviour, update the documents in the same change; when you build a planned feature, rewrite its document to describe what was built and change its status.

**The work plan is `plan/PLAN.md`**, a table of the phases, each a file in `plan/phases/`, and its How we work is how tasks become branches and commits: one task per session and per commit, a branch per version with branches off it for milestones and batches, a review at every merge, short commit subjects with feedback IDs, and the note's `STATUS:` set to `Done`. `plan/` is the plan's own private repository, pulled into the working copy as a folder Git ignores, as `JIG-UserFeedback/` is: a public clone hasn't it, so nothing tracked links into it (the `links` check), and these guides name it in plain text only.

**Each part of the code has its own guide**, a `CLAUDE.md` in its folder, read when you work there. This file holds only what applies everywhere.

## Non-negotiable graph rules

0. **When in doubt, copy Blender.** Blender's node editor is the reference. For any behaviour, interaction or shortcut the docs don't cover, do what Blender does. If you depart from Blender on purpose, record it in the *Departures from Blender* table of the document that covers it. Where Blender has no such editor (chat, tasks, dashboards, automations, agents), its document names the product it follows instead, and departures from that go in a table of their own (docs/editors/window/editor-types.md).
1. **Every node input is a socket.** It shows an inline widget when unconnected and the linked value when connected. Never add widget-only parameters. The only exception is Blender-style `Property` fields, which can't be connected and are used only for settings that change a node's socket layout (docs/graph/nodes/writing-nodes.md#structural-properties).
2. **Evaluation is pulled from the single Group Output.** Flatten groups, walk upstream from the Group Output, and run only that required set. The one exception is a viewer run (Ctrl+Shift+click, or Run to Here on any node), an explicit development action that evaluates up to one node instead (docs/graph/execution/running.md#run-to-here), which a node editor area's Live repeats as the workflow changes, never starting a slow or side-effect node (docs/graph/execution/caching-and-live-runs.md#live-runs). Each group has exactly one Group Output. Group Input is optional. A behaviour is the one exception: its Agent Output gives the reply and an optional Group Output the rest, and both are pulled (docs/ai/agents/behaviours.md).
3. **Previews are observers.** They show values that were computed anyway and never cause evaluation.
4. **No implicit side effects.** Results are shown and returned, then discarded. Saving or exporting happens only through side-effect nodes (such as Save Text). These must have an output so they can be linked toward the Group Output, because a node that isn't linked there never runs.
5. **Groups are definitions plus instances, and a group definition is a workflow.** Editing a definition updates every instance. "Make Unique" copies the definition. Nesting depth is unlimited, so never add a depth cap and never rely on deep recursion; use explicit stacks. Only cycles are rejected.
6. **The root graph is a group.** Its Group Input sockets are workflow parameters and its Group Output sockets are results. Groups of saved workflows (the root too) are linked into other workflows through link keys, `lib:<workflow>:<group>` (docs/graph/groups.md#linked-workflows), so keep group references opaque and never assume a group id is local.
7. **The Python engine is the source of truth for node types.** The editor draws nodes generically from `/api/nodes` descriptors. Do not hard-code node types in Svelte. The one exception is the Dashboard's wiring logic, a twin of Compare, Boolean Math and Switch held to the engine by shared cases (docs/editors/dashboard/wiring.md#logic-in-the-wiring).
8. **Sockets are addressed by stable ids, never display names.**
9. **Self-hosted, single-user, signed in** (docs/architecture/sign-in/README.md, `engine/jig/account/`). The engine listens on `127.0.0.1` by default, answers only to names it knows and takes changes only from its own pages (`access.py`, docs/architecture/deployment/access.md#access), and then asks for a session; the account's operations have no nodes. In production it serves the built editor and `/api` from one process.
10. **Everything the UI can do to the user's data, a node can do, with the same code** (docs/architecture/operations/README.md). The logic lives once in an engine module; the API endpoint and the node are thin adapters over it. Don't put data logic in the editor: an editor holds view state and calls the engine. A feature isn't finished until its operations have nodes. The exceptions are unlocking a locked workflow, trusting a package's signer, signing a package, marking an MCP server Trusted, raising the limits on what goes out and answering the first-start notice, which only the user can do (docs/architecture/operations/how-it-works.md#the-exceptions); never add a node or callable operation for them.
11. **Extend, don't duplicate** (docs/PHILOSOPHY.md#modularity). Before adding a concept, reuse one: assets for anything reusable, workflows for logic, definitions and instances for things placed with their own settings, triggers for starting runs, socket types for typed values, design-system components for controls, the window's editor plan for new editors.

## Canadian English

Everything JIG says and everything we name is in Canadian English: labels, menus, tooltips, messages, node descriptors, the docs, and ids and code too. Canadian spelling is British in *-our* and *-re*, and American in *-ize* and *-yze*, as the Canadian Oxford Dictionary and The Canadian Style have it:

- colour, behaviour, favourite, centre, catalogue, grey; licence for the noun (license is the verb); cancelled, labelled, modelling.
- summarize, organize, recognize, maximize, analyze, never summarise or organise.
- dialog, in the computing sense, and program, for software, as Canadian usage has them.

**What isn't ours keeps its spelling:** CSS (`color`, `text-align: center`), the DOM, Python, Svelte, Svelte Flow and CodeMirror APIs, other services' fields (Ollama's, the `license` of Agent Skills' SKILL.md), and names (the Business Source License). So a line like `style:color={colour}` is expected, as is a value passed to CSS (`align: 'center'`) and a class named after one (`fa-center`). `npm run check` finds the rest (`spelling`, scripts/CHECKLIST.md#checked-by-script).

## Performance

Check every change at scale as part of testing it, rather than waiting for something to feel slow.

- **A quick look at scale, every time.** Try the feature with a lot of data, such as hundreds of items, a big graph or a long chat, against a scratch engine. `npm run perf` fills one and times common actions; `--profile` and `--trace` show where one action's time goes (`scripts/perf/README.md`).
- **If it doesn't feel instant, profile it.** Fix what's cheap, and add the rest to the plan.
- **Take extra care with anything drawn many times**, per node, per link, per row or per icon, because its cost is multiplied. Instance `<script>` code runs for every copy, and Svelte Flow replaces the node list once per node as it measures them ([`src/lib/graph/CLAUDE.md`](src/lib/graph/CLAUDE.md#svelte-flow)).

## Length

Keep each thing short enough to read whole, and split it when it grows rather than later.

- **A code file past about 400 lines** (a node pack's module past 300, `engine/jig/nodes/CLAUDE.md`) has grown a second job: split it by job. A data table is the exception, kept whole so it reads in one place (the parity table, the Add menu, the editor types): `scripts/lengths.mjs` names each one and why.
- **In the docs, the guides and the plan:** a paragraph or list item past 150 words, a table entry past 100, or a section past 800 (tables aside) is split or cut. A docs page past 3,000 words (tables aside) becomes a folder of pages, one topic each ([`docs/CLAUDE.md`](docs/CLAUDE.md#a-page-or-a-folder)). A finished task's row says what was done in a sentence or two; the detail is in its commit (phases 1 to 5's rows came before this and are kept as written).
- **A commit subject stays about 72 characters**, the detail in the body. A few over is fine; the check warns past 90, and a subject isn't rewritten for less.

`npm run check` warns about what the branch made longer than these, without failing (a renamed file is followed, and a line moved from elsewhere isn't new); `node scripts/lengths.mjs` lists everything past them, the list to work through.

## Dependencies

A new package is asked about first. Anything the code imports by name is declared where it's installed (`package.json` for the editor and scripts, `engine/pyproject.toml` for the engine), even when another package already brings it in, so an update to that one can't take it away. Declare it at the version already locked, and update the lock offline (`npm install --package-lock-only --offline`, `uv lock --offline`). The PyTorch runtime's own imports are its lock's (`scripts/pytorch-lock.py`), not the engine's.

## Repository layout

| Path | Contents | Guide |
|---|---|---|
| `src/` | The editor: SvelteKit, Svelte 5, CSS. Pages in `src/routes/` | [`src/CLAUDE.md`](src/CLAUDE.md) |
| `src/lib/app/` | The window: workspaces and areas, headers, toolbars and sidebars, menus, undo, the engine's event socket | [`src/lib/app/CLAUDE.md`](src/lib/app/CLAUDE.md) |
| `src/lib/graph/` | The node editor | [`src/lib/graph/CLAUDE.md`](src/lib/graph/CLAUDE.md) |
| `src/lib/editors/` | Every other editor type, a folder each | [`src/lib/editors/CLAUDE.md`](src/lib/editors/CLAUDE.md) |
| `src/lib/components/` | LIEBARRY design-system components; tokens and utilities in `src/lib/styles/` | [`src/lib/components/CLAUDE.md`](src/lib/components/CLAUDE.md) |
| `e2e/` | The browser suite: Playwright smoke tests of the whole app | [`e2e/CLAUDE.md`](e2e/CLAUDE.md) |
| `engine/` | The Python engine (`engine/jig/`), its node packs (`engine/jig/nodes/`) and tests (`engine/tests/`) | [`engine/CLAUDE.md`](engine/CLAUDE.md), [`engine/jig/nodes/CLAUDE.md`](engine/jig/nodes/CLAUDE.md) |
| `docs/` | Design documents: `PHILOSOPHY.md`, `ROADMAP.md`, `DECISIONS.md`, and `graph/`, `architecture/`, `library/`, `ai/`, `automation/`, `editors/` (map in `docs/README.md`), a long page a folder of pages. Code refers to them by path and heading: `docs/graph/groups.md#linked-workflows` | [`docs/CLAUDE.md`](docs/CLAUDE.md) |
| `scripts/` | What the check, testing and releases run: the conformance checks (`checks.mjs`), the review checklist (`CHECKLIST.md`), scratch engines, `perf/`, `model-tools/`, `release/` and the generators behind `npm run` | |
| `plan/` (ignored, a repository of its own) | The plan (`PLAN.md`, a file per phase in `phases/`), notes in `plan/feedback/` (one file per note, with an ID and `STATUS:`, ideas too), and the vision in `plan/vision/` | |
| `Dockerfile`, `compose.yaml` | Container image and the recommended way to run it | |

## Commands

| Command | What it does |
|---|---|
| `npm run dev:engine` | Engine on `127.0.0.1:8730` with reload, using the developer's real config/data/cache folders (`uv run --project engine jig paths` lists them) |
| `npm run dev` | Editor dev server; proxies `/api` to the engine (`JIG_ENGINE_URL` overrides) |
| `npm run dev:all` | Both of the above in one terminal, their output labelled `[engine]` and `[editor]`; Ctrl+C (or either one exiting) stops both |
| | With `--reload` the engine serves no build: pages opened on 8730 are redirected to the dev server (`JIG_DEV_EDITOR`, default `http://localhost:5173`). Without it (`npm start`, Docker, the scratch engines below) it serves the last `npm run build` output. |
| `npm run check` | svelte-check (must report 0 errors and 0 warnings), the editor's unit tests, then the conformance checks a script can make (`scripts/checks.mjs`, must find none) |
| `npm run test:editor` | The editor's unit tests: Node's test runner over `src/**/*.test.ts`, for logic without runes or the page (`t()`'s lookups, calendars) |
| `npm run i18n:template` | Remakes translation's template, `src/lib/i18n/template.json`, from the editor's wrapped text and the engine's nodes (docs/architecture/i18n/keys.md#the-template) |
| `npm run widget-skill` | Remakes the Widgets skill's components, in `engine/jig/defaults/skills/widgets/SKILL.md`, and the Layouts skill's, from the Layout Editor's component descriptors (docs/ai/skills/features.md#the-widgets-skill) |
| `npm run site-effects` | Remakes a published page's background effects script, `engine/jig/sites/effects.js`, from the canvas effects' modules in `src/lib/components/effects/` (docs/library/sites/publishing.md#background-effects); `npm run check` says when it's out of date |
| `npm run credits` | Remakes the README's credits from About JIG's acknowledgements, `src/lib/app/acknowledgements.ts`; `-- --print` prints the list alone, for the website. `npm run check` says when it's out of date |
| `npm run test:engine` | pytest |
| `npm run lint:engine` | ruff check, format check and Pyright (must report 0 errors) |
| `npm run test:e2e` | The browser suite (Playwright, `e2e/`): starts its own scratch engine on 8731 and Vite on 5199, runs, and stops them; then `e2e/shipped/` on the defaults JIG ships, with an engine on 8732 and Vite on 5198 (`playwright.shipped.config.ts`). Arguments go to the first run (`-- e2e/undo.spec.ts`), and it fails if either does. None of the ports may be in use |
| `npm run perf` | Times the app with a lot of data, on its own scratch engine and Vite as the browser suite does (`scripts/perf/`) |
| `npm run model-tools` | Asks a real model to do common jobs through node tools, on its own scratch engine on 8733, and records its calls (`scripts/model-tools/`): your default chat model, if it's one of JIG's own, lent from your JIG; `-- --model <name>`, and `--ollama <url>` for an Ollama server's |
| `npm run attacks` | Tries each safeguard as an attacker would, over HTTP, on its own scratch engine on 8734 and its public server on 8744, and reports what held and what fell short (`scripts/attacks/`, docs/architecture/safeguards/checking.md); `-- sign-in access` for some parts, `--quick` without the slow ones |
| `npm run scratch-engine` | An engine for testing by hand on 8731 (`-- --port N`), everything in a scratch folder, its home too, removed when it stops; `-- --dir .scratch` puts it in the repository's ignored `.scratch/`, on disk, where a sandboxed shell can remove one a killed engine left. It sets up a throwaway account and prints its sign-in and an API token; `-- --setup` leaves setup to do by hand |
| `npm run release:image -- <tag>`, `npm run release:package -- <tag>`, `npm run release:docs` | A test build or release: the image for amd64 and arm64 pushed to Docker Hub, the `jig` wheel attached to the release on GitHub for installing without Docker, and the docs site to look at (GitHub Pages publishes it from `main`). The developer runs them; setup and steps in `scripts/release/README.md` |
| `npm start` | Build the editor and serve it plus `/api` from the engine on one port |
| `docker compose up -d` | Build and run the container (state in `./jig-data`, files in `./files`) |

**Automated or browser testing:** the developer usually has `npm run dev:engine` running on 8730 with their real data. Never test against it. `npm run test:e2e` keeps to its own engine; for anything else, start `npm run scratch-engine` (a scratch folder with everything in it, its `HOME` too, removed when it stops; `-- --port` for another port than 8731) and point the editor at it: `JIG_ENGINE_URL=http://127.0.0.1:8731 npx vite dev --port 5199 --strictPort`. Then check that `curl -H "Authorization: Bearer <token>" localhost:5199/api/health`, with the token it printed, reports the scratch paths and home before trusting results (signed out, health gives no paths). Never start an engine by hand with a `JIG_HOME` typed in: an empty or mistyped one runs on real folders.

**Nothing may reach the developer's home folder.** Claude Code's shell runs in a sandbox that writes only to the repository and temp folders, the engine refuses to delete, empty, move or replace the home folder or any folder above it while developing (`files.protected`, on with `JIG_PROTECT_HOME`, which `--reload`, scratch engines and the engine's tests set; a user's own JIG deletes what they confirm), and scratch engines have homes of their own (`scripts/scratch-env.mjs`). Don't work around any of them: a command the sandbox stops is the developer's to allow.

**Ollama:** the developer's Ollama server may not be at the default `localhost:11434`; ask where it is. For browser tests with real models, start the scratch engine with `OLLAMA_HOST` set to it (or set it in the scratch engine's Preferences → AI). Engine tests still use a mock transport.
