# JIG — Design Documents

These documents are the source of truth for how JIG works and how it is meant to work. They're meant to be worked from: each one grows with its part of JIG. A long subject is a folder, an overview and a page per topic, and the map below lists every page, each folder's pages straight after its overview.

New to JIG? Start with **[What JIG is](what-jig-is.md)**, then install it ([Installing JIG](../install/README.md)) and follow **[Getting started](getting-started/README.md)**, three walk-throughs for your first hour. **[PHILOSOPHY.md](PHILOSOPHY.md)** says what JIG is for and the principles every feature follows. Then read the documents for the part you're working on.

In October 2026 the author reviewed where JIG came from and where it's going, and answered the questions that review raised. Those answers are in each document's open questions now, marked with their number (review Q1, Q2…).

## Map

| Document | Covers | Status |
|---|---|---|
| [what-jig-is.md](what-jig-is.md) | What JIG is, in plain words: who it's for, what you can do with it, how it's different, and where to go next | Living |
| [getting-started/](getting-started/README.md) | Getting started: three walk-throughs for a first hour, the notice at first start, and what's needed before them; its pages below | Implemented |
| [getting-started/chat-with-files.md](getting-started/chat-with-files.md) | A model set up, an agent made with tools for files, and a chat in which it reads one file and writes another | Implemented |
| [getting-started/workflow-on-a-dashboard.md](getting-started/workflow-on-a-dashboard.md) | A workflow built in the Node Editor, run, saved, and put on Home as a form | Implemented |
| [getting-started/run-nightly.md](getting-started/run-nightly.md) | A workflow that zips a folder, made an asset and run by an automation every night | Implemented |
| [PHILOSOPHY.md](PHILOSOPHY.md) | What JIG is (a workbench for you and your agents) and its name, the graph principles, modularity, UI–node parity, local first | Living |
| [ROADMAP.md](ROADMAP.md) | What's done, the versions to come, and smaller items | Living |
| [DECISIONS.md](DECISIONS.md) | The decision log and the open questions that cut across documents | Living |
| **Graph** | | |
| [graph/model.md](graph/model.md) | The workflow document, sockets and types, special nodes, node display, locked workflows, versions and migration | Implemented |
| [graph/nodes/](graph/nodes/README.md) | Writing nodes in Python: what a node is, its pages below, and where nodes depart from Blender | Implemented |
| [graph/nodes/writing-nodes.md](graph/nodes/writing-nodes.md) | A node's class and sockets, `@node`'s options, legacy nodes, every input a socket, structural properties, `TypeFrom`, the run context | Implemented |
| [graph/nodes/item-lists.md](graph/nodes/item-lists.md) | Item lists: named items and following a text's placeholders, numbered items, items as a menu, output items, field lists | Implemented |
| [graph/nodes/special-sockets.md](graph/nodes/special-sockets.md) | Multi-input sockets, on-demand outputs, lazy inputs and `needs()`, inputs and outputs that take fields | Implemented |
| [graph/nodes/input-widgets.md](graph/nodes/input-widgets.md) | Suggested values, paths and their file dialog, dates, factors and pixels as sliders, curves | Implemented |
| [graph/nodes/menus-and-panels.md](graph/nodes/menus-and-panels.md) | Inputs a menu uses, options and names a menu gives, a model kind from a menu, inputs a connection uses, panels | Implemented |
| [graph/execution/](graph/execution/README.md) | Compiling and running a workflow: its pages below, the departure from Blender and the open question | Implemented |
| [graph/execution/running.md](graph/execution/running.md) | The pipeline, Group Output semantics, previews as observers, Run to Here, lazy inputs and switches | Implemented |
| [graph/execution/caching-and-live-runs.md](graph/execution/caching-and-live-runs.md) | The result cache and its modes, clearing it, Live runs and live while dragging, with their timings | Implemented |
| [graph/execution/run-queue.md](graph/execution/run-queue.md) | The run queue, batches, runs by key, a run's source, run priority, light runs and their settings | Implemented |
| [graph/groups.md](graph/groups.md) | Group definitions and instances, editing groups, linked workflows | Implemented |
| [graph/images/](graph/images/README.md) | The `image` type as references to files in the cache, its pages below, and where images depart from Blender | Implemented |
| [graph/images/image-values.md](graph/images/image-values.md) | References, EXR, how long images are kept, Preview, Media as references, images as resources | Implemented |
| [graph/images/image-nodes.md](graph/images/image-nodes.md) | Load Image, Image Info and Save Image, saving a list, Barcode and Read Barcode | Implemented |
| [graph/images/editing.md](graph/images/editing.md) | The transforms, the colour nodes and the compositing nodes | Implemented |
| [graph/charts.md](graph/charts.md) | Charts and graphs: ECharts options as values, the Chart component, its colours and cleaning, the Chart node, maps, Preview, widgets, Markdown, the gallery | Implemented |
| [graph/fields.md](graph/fields.md) | Fields: a calculation worked out for each element by the geometry node given it, described as MaterialX's nodes; the field inputs, the math nodes on fields, where a field goes, socket shapes, Selection, field outputs, sampling, fields into materials, textures on geometry | Implemented |
| [graph/zones/](graph/zones/README.md) | Zones: loops and state kept between runs, its pages below, and where zones depart from Blender | Implemented |
| [graph/zones/kinds.md](graph/zones/kinds.md) | Which zone to use; the Repeat zone (and while), the For Each zone and the State zone, and the state it keeps (counters, running totals, what's new since last time) | Implemented |
| [graph/zones/how-zones-run.md](graph/zones/how-zones-run.md) | What's in a zone, groups and nesting, how a zone is compiled and run, its cache, what a pass makes | Implemented |
| [graph/zones/inspecting-and-editing.md](graph/zones/inspecting-and-editing.md) | The Inspection Index, a zone's events and progress, zones in the node editor and their saved state | Implemented |
| **Nodes** | | |
| [nodes/packs.md](nodes/packs.md) | The built-in node packs and their modules' nodes, and packs made in JIG, shared as signed packages | Implemented |
| [nodes/math.md](nodes/math.md) | Vectors, Integer Math, Map Range and Random Value by data type, Compare, Seed | Implemented |
| [nodes/data.md](nodes/data.md) | Lists, JSON objects, CSV tables, regular expressions | Implemented |
| [nodes/dates.md](nodes/dates.md) | The date nodes, and Wait For's timed waits | Implemented |
| [nodes/web.md](nodes/web.md) | HTTP Request, Web Search, Read Page, Download File | Implemented |
| [nodes/git.md](nodes/git.md) | The Git nodes: reading and changing repositories | Implemented |
| [nodes/documents/](nodes/documents/README.md) | Documents: the Document pack's nodes for Word and LibreOffice documents, PDFs and spreadsheets, and where they depart from n8n; its pages below | Implemented |
| [nodes/documents/word-documents.md](nodes/documents/word-documents.md) | Read Document's Markdown from DOCX, ODT, RTF, HTML, EPUB and PDF, with its pictures; Write Document and Convert Document | Implemented |
| [nodes/documents/pdfs.md](nodes/documents/pdfs.md) | Make PDF from Markdown, Typst or a screenplay; reading a PDF's text, information and pages; merging, splitting, rotating, forms and encryption | Implemented |
| [nodes/documents/spreadsheets.md](nodes/documents/spreadsheets.md) | Reading XLSX, ODS and other workbooks, Write Spreadsheet and its formulas, and changing cells, sheets, rows and columns in place | Implemented |
| [nodes/media/](nodes/media/README.md) | Media: the Media pack's video and sound nodes over FFmpeg, and where they depart from Blender; its pages below | Implemented |
| [nodes/media/recipes.md](nodes/media/recipes.md) | The Media value: recipes, checking them, what a model gives, the filter graph, and playing Media with proxies | Implemented |
| [nodes/media/reading-and-editing.md](nodes/media/reading-and-editing.md) | Media Info, Load Media, Images to Video, Tone, Noise and Silence, speech and music, the editing nodes and sound effects | Implemented |
| [nodes/media/saving.md](nodes/media/saving.md) | Save Media's containers, codecs, quality, speed and GPUs, and Extract Frames | Implemented |
| [nodes/geometry/](nodes/geometry/README.md) | Geometry: Blender's mesh and instances as a value, read and saved as glTF, GLB, OBJ and USD, and made and changed by Blender's Geometry Nodes; its pages below | Implemented |
| [nodes/geometry/the-value.md](nodes/geometry/the-value.md) | The geometry value: meshes, attributes and instances, references in the cache, Preview, materials on a mesh, Geometry Info | Implemented |
| [nodes/geometry/files.md](nodes/geometry/files.md) | Load Geometry for glTF, OBJ and USD, Save Geometry, and Blender's jobs: rendering, exporting and running scripts in Blender | Implemented |
| [nodes/geometry/making-geometry.md](nodes/geometry/making-geometry.md) | Mesh primitives and Points, transforms, joining, distributing points and instancing on them | Implemented |
| [nodes/geometry/attributes-and-shading.md](nodes/geometry/attributes-and-shading.md) | Storing, removing and measuring attributes, smooth and flat shading and normals, Mesh Boolean | Implemented |
| [nodes/geometry/departures.md](nodes/geometry/departures.md) | Where geometry departs from Blender, and its open question | Implemented |
| [nodes/materials.md](nodes/materials.md) | Materials: MaterialX's definitions kept as data and made nodes, their sockets and the shader values they give, on geometry and saved with it | Implemented |
| [nodes/notes.md](nodes/notes.md) | Notes and MIDI: the Notes value, Notes from Pattern, Load and Save MIDI, a MIDI file as a sequence's strip | Implemented |
| [nodes/sequences.md](nodes/sequences.md) | Sequences: OpenTimelineIO files of strips in channels, their edits, Load Sequence, and edit decision lists | Implemented |
| [nodes/python-script.md](nodes/python-script.md) | Python Script: Python run in a process of its own | Implemented |
| **Architecture** | | |
| [architecture/overview.md](architecture/overview.md) | The editor and the engine, where logic lives, the repository | Implemented |
| [architecture/operations/](architecture/operations/README.md) | One implementation per capability, reached from the UI, from nodes and by agents; its pages below | Implemented |
| [architecture/operations/how-it-works.md](architecture/operations/how-it-works.md) | The rule, modules with thin endpoints and nodes, causes, change events keeping views current, what isn't an operation, the exceptions | Implemented |
| [architecture/operations/parity.md](architecture/operations/parity.md) | The parity table: every capability with its UI, endpoints and nodes, or why it has no node | Implemented |
| [architecture/operations/window.md](architecture/operations/window.md) | Find Anything, Show, Notify and Play Sound: the operations that reach the window | Implemented |
| [architecture/logging.md](architecture/logging.md) | Activity records for every run, node, tool call and change; Info; rotated log files | Implemented |
| [architecture/api.md](architecture/api.md) | The editor ↔ engine HTTP and WebSocket API | Implemented |
| [architecture/deployment/](architecture/deployment/README.md) | Deployment, files and storage locations, settings; its pages below | Implemented |
| [architecture/deployment/running.md](architecture/deployment/running.md) | Installing natively or in Docker, developing, the version and build, the engine's helpers, files and storage locations | Implemented |
| [architecture/deployment/access.md](architecture/deployment/access.md) | Which requests are answered, files and mail served safely, a domain name or a proxy, reaching JIG from a phone | Implemented |
| [architecture/deployment/releases.md](architecture/deployment/releases.md) | The Docker image and the Python package, their tags and versions, testers' builds and docs, the licence texts, the source code's address | Implemented |
| [architecture/deployment/settings.md](architecture/deployment/settings.md) | Settings as environment variables, Preferences › Environment, every variable JIG reads, the GPU in Docker | Implemented |
| [architecture/database/](architecture/database/README.md) | SurrealDB, a server JIG runs or the user's: what goes in it rather than files; its pages below, and its departures and open questions | Implemented |
| [architecture/database/server.md](architecture/database/server.md) | Why a database, SurrealDB, JIG's own server and a user's, moving data from SurrealDB 2, the connection and its roles | Implemented |
| [architecture/database/records.md](architecture/database/records.md) | The two databases, records and their JSON values, operations and nodes, edges, JIG's own things linked | Implemented |
| [architecture/sign-in/](architecture/sign-in/README.md) | The account, signing in with a password and an authenticator's code, sessions and API tokens, the secrets sealed; its pages below | Implemented |
| [architecture/sign-in/account.md](architecture/sign-in/account.md) | The account, setup with the log's code, recovery, Preferences › Account, turning sign-in off, the account's operations | Implemented |
| [architecture/sign-in/signing-in.md](architecture/sign-in/signing-in.md) | The sign-in page, wrong tries slowed and blocked, addresses behind a proxy, the sign-in screen's background | Implemented |
| [architecture/sign-in/sessions.md](architecture/sign-in/sessions.md) | Sessions, their cookie and the page's key, signing out, what's open without a session, API tokens | Implemented |
| [architecture/sign-in/secrets.md](architecture/sign-in/secrets.md) | The secrets sealed, locked until the password is given, the key file, and what sign-in doesn't protect against | Implemented |
| [architecture/safeguards/](architecture/safeguards/README.md) | What keeps JIG from being an easier or bigger attack tool, or being turned into one: the aim, the attitude, what was built before; its pages below | Implemented: against automated attacks, untrusted content, what goes out, generated media, the image safety check, checking them |
| [architecture/safeguards/automated-attacks.md](architecture/safeguards/automated-attacks.md) | Sign-in against scripted guessing, API tokens, the public server's forms limited, the security log, new browsers, the warning about plain HTTP | Implemented |
| [architecture/safeguards/untrusted-content.md](architecture/safeguards/untrusted-content.md) | Side effects asked about once a chat has read something from outside, and sends to new places | Implemented |
| [architecture/safeguards/what-goes-out.md](architecture/safeguards/what-goes-out.md) | Web requests paced per site and robots.txt followed, a run that looks like an attack paused, mail and paid services capped, limits only the user raises, and the ways out left outside | Implemented |
| [architecture/safeguards/generated-media.md](architecture/safeguards/generated-media.md) | What a model makes marked in its metadata and kept through saves, a model's licence where its file is chosen, consent before a picture of someone is used to keep who's in it | Implemented |
| [architecture/safeguards/image-safety-check.md](architecture/safeguards/image-safety-check.md) | The safety check on every image and video prompt, exclusions in the negative prompt, models Civitai flags refused, and the notice at first start | Implemented |
| [architecture/safeguards/checking.md](architecture/safeguards/checking.md) | Each safeguard tried as an attacker would: the attack script (`npm run attacks`), the engine's tests, what isn't tried, where the findings go | Implemented |
| [architecture/ssh-keys/](architecture/ssh-keys/README.md) | SSH keys kept by JIG, their private halves sealed as the secrets are, lent to the programs it starts; its pages below | Implemented |
| [architecture/ssh-keys/keys.md](architecture/ssh-keys/keys.md) | Keys kept and sealed, made and imported, their operations and nodes, rotation, installing on a host and Rotate After | Implemented |
| [architecture/ssh-keys/agent.md](architecture/ssh-keys/agent.md) | JIG's own `ssh-agent` lending the keys to Git, Run Command, Python Script and the Terminal; signing packages | Implemented |
| [architecture/ssh-keys/hosts.md](architecture/ssh-keys/hosts.md) | Known hosts scanned, confirmed by fingerprint and imported; host nicknames | Implemented |
| [architecture/ssh-keys/preferences.md](architecture/ssh-keys/preferences.md) | Preferences › Connections › SSH Keys: keys, known hosts, host nicknames and trusted signers | Implemented |
| [architecture/file-watching.md](architecture/file-watching.md) | Files and folders watched for changes made outside JIG, for the views that show them, projects' pointers and file triggers | Implemented (v0.2) |
| [architecture/i18n/](architecture/i18n/README.md) | Translation: English text as keys, the editor translating what the engine sends, and French (Canada); its pages below | Implemented |
| [architecture/i18n/keys.md](architecture/i18n/keys.md) | Keys, contexts, values and plurals, the four calls, catalogues and French's glossary, the template, the check | Implemented |
| [architecture/i18n/language.md](architecture/i18n/language.md) | The language and what it affects, dates and numbers, right to left, the pseudo-language and the sweep | Implemented |
| [architecture/i18n/engine.md](architecture/i18n/engine.md) | The engine's messages, reasons and suggestions as ids with values, their plurals, and what isn't translated | Implemented |
| **Library** | | |
| [library/assets.md](library/assets.md) | Assets: kinds, metadata, the library, catalogues | Implemented (workflows, agents, skills, prompts, dashboards, layouts, themes, fonts, saved workspaces) |
| [library/sharing/](library/sharing/README.md) | Sharing and default content: packages exported and imported, backups and shared packages, signing, and what JIG ships; its pages below | Implemented |
| [library/sharing/exporting.md](library/sharing/exporting.md) | What can be exported, following what a thing uses, what exports leave out (secrets too), a single prompt, backups and shared packages | Implemented |
| [library/sharing/packages.md](library/sharing/packages.md) | The `.jig` file and its manifest, the same bytes each time, its limits, and the image resources, scripts and background pictures it carries | Implemented |
| [library/sharing/importing.md](library/sharing/importing.md) | The Import dialog, clashes and what arrives, what only a backup carries, trust at import, the Imports list | Implemented |
| [library/sharing/signing.md](library/sharing/signing.md) | Fingerprints, signing packages with SSH keys, checking signatures at import, Sign With, the Trusted Signers | Implemented |
| [library/sharing/versions.md](library/sharing/versions.md) | Authors' versions and package ids, and updating what an earlier version brought | Implemented |
| [library/sharing/defaults.md](library/sharing/defaults.md) | The default content JIG ships, seeded, tracked, reverted and updated, and Delete Everything | Implemented |
| [library/sharing/nodes-and-api.md](library/sharing/nodes-and-api.md) | The Sharing nodes, the saved workspaces' nodes, and the export, import, imports, workspaces and defaults endpoints | Implemented |
| [library/fonts.md](library/fonts.md) | Font files added to JIG, a family each, for themes to draw with in the window, Present and the print page | Implemented |
| [library/themes.md](library/themes.md) | Themes: what a theme sets (the palettes, every colour on each side, the tokens, each kind of control), the format it's saved in, and themes as assets, the built-in ones read only, and their nodes | Implemented |
| [library/sites/](library/sites/README.md) | Sites: pages people outside JIG read, drawn by Chromium when published into a folder of plain files and served by a server of their own; its pages below | Implemented |
| [library/sites/building-a-site.md](library/sites/building-a-site.md) | What a site is made of, web templates and document templates, what a template is given, slots, templates in templates | Implemented |
| [library/sites/a-site.md](library/sites/a-site.md) | What a site holds, starters, a site's Pages and drafts, subpages and breadcrumbs, Pages' Order, the nodes | Implemented |
| [library/sites/publishing.md](library/sites/publishing.md) | Publishing a Page, any width, links kept by page and the Pages menu, pictures, effects, unpublishing and moving, visibility and Publish Again | Implemented |
| [library/sites/publishing-basics.md](library/sites/publishing-basics.md) | What a page's head says, the sitemap and robots.txt, the missing page, the source code link, a site's Language | Implemented |
| [library/sites/languages.md](library/sites/languages.md) | A site's other languages under their prefixes, Pages' and posts' translations, when an original goes, each language's lists, each published as its own (links, `hreflang`, feeds, sitemap) and the Language Switcher | Implemented |
| [library/sites/posts.md](library/sites/posts.md) | Posts as records, scheduling, tags and renaming one, post types and index pages, tags' templates, what spans pages, tag pages, feeds, search | Implemented |
| [library/sites/forms.md](library/sites/forms.md) | Forms sent to the public server and taken as records, their limits and trust, and what a visitor can use on a page | Implemented |
| [library/sites/public-server.md](library/sites/public-server.md) | The public server: turning it on, what it reaches and sends, which site, behind a reverse proxy and in Docker | Implemented |
| [library/sites/departures.md](library/sites/departures.md) | Where sites depart from WordPress, and their open questions | Implemented |
| [library/projects.md](library/projects.md) | Projects as a scope over what exists, runs carrying their project, a project's own variables and AI settings, collections | Implemented |
| **AI** | | |
| [ai/models/](ai/models/README.md) | Models through connections (JIG's own llama.cpp and PyTorch first, then Ollama, OpenAI-compatible, Anthropic, Google), the AI nodes, and the image runtime; its pages below | Implemented |
| [ai/models/nodes.md](ai/models/nodes.md) | Chat, Agent and the nodes that list, load and describe models; Options each connection sends or dims; model profiles | Implemented |
| [ai/models/replies-and-embeddings.md](ai/models/replies-and-embeddings.md) | Replies as JSON, the context check, embeddings and comparing them, images in messages | Implemented; Planned: more than chat |
| [ai/models/connections.md](ai/models/connections.md) | The kinds of connection and their settings, online services, the model value with its picker and defaults | Implemented |
| [ai/models/runtime.md](ai/models/runtime.md) | JIG's own runtime: llama.cpp installed from Preferences, workers, tool calls held to their schemas, the embedding model, loading by demand | Implemented |
| [ai/models/model-settings.md](ai/models/model-settings.md) | Everything llama.cpp loads a model with, kept on the model, and the estimates of what fits | Implemented |
| [ai/models/model-store.md](ai/models/model-store.md) | Adding models from a hub, Git, a link or a file, the store's nodes, where a model came from and notes | Implemented |
| [ai/models/converting.md](ai/models/converting.md) | Converting a language model, its projector or a LoRA adapter from safetensors to GGUF | Implemented |
| [ai/models/image-runtime.md](ai/models/image-runtime.md) | The image runtime on PyTorch, its worker, weights as stored, and image model files | Implemented |
| [ai/models/generating-images.md](ai/models/generating-images.md) | The image nodes, LoRAs, Z-Image, Stable Diffusion, Flux.2 and Krea 2 | Implemented; Planned: online services' image models |
| [ai/models/controlnets.md](ai/models/controlnets.md) | ControlNets, and the edges, lines, poses and depth they follow | Implemented |
| [ai/models/video.md](ai/models/video.md) | Video latents, Wan 2.1, Wan 2.2 TI2V and Wan VACE | Implemented |
| [ai/models/editing-images.md](ai/models/editing-images.md) | Upscaling, restoring faces, removing backgrounds and segmenting | Implemented |
| [ai/models/sound-and-3d.md](ai/models/sound-and-3d.md) | Transcribing, speaking, making music and generating geometry | Implemented |
| [ai/models/departures.md](ai/models/departures.md) | Where the image nodes depart from ComfyUI | Implemented |
| [ai/context.md](ai/context.md) | What a model is sent each turn: chats as a graph with branches, summaries, the message nodes, the context window, compaction, search by meaning, the two default behaviours | Implemented |
| [ai/agents/](ai/agents/README.md) | Behaviours, agents and chats; its pages below | Implemented |
| [ai/agents/behaviours.md](ai/agents/behaviours.md) | Behaviours, Agent Input and Agent Output, and the Agent node's tool loop | Implemented |
| [ai/agents/agents.md](ai/agents/agents.md) | An agent's file and settings, memory as a graph, tasks for agents, and the default content | Implemented |
| [ai/agents/chats.md](ai/agents/chats.md) | Chats kept in the database, sending and saving a turn, temporary chats, and the nodes for agents and chats | Implemented |
| [ai/tools/](ai/tools/README.md) | Tools and approvals: nodes and workflows as tools, choosing an agent's tools, and approving; its pages below | Implemented |
| [ai/tools/workflows-as-tools.md](ai/tools/workflows-as-tools.md) | A workflow asset as a tool, its schema and side effects | Implemented |
| [ai/tools/nodes-as-tools.md](ai/tools/nodes-as-tools.md) | A node as a tool, set inputs, and an agent picking nodes itself | Implemented |
| [ai/tools/choosing-tools.md](ai/tools/choosing-tools.md) | The `tools` socket type, the picker and the nodes that build sets | Implemented |
| [ai/tools/approving.md](ai/tools/approving.md) | Approval settings, asking, and *Never Ask* by any route | Implemented |
| [ai/tools/asking-before-reading.md](ai/tools/asking-before-reading.md) | Asking before reading outside the files folder, the local network or a secret | Implemented |
| [ai/mcp/](ai/mcp/README.md) | MCP: JIG as a client of the user's servers and as a server; its pages below | Implemented |
| [ai/mcp/servers.md](ai/mcp/servers.md) | The user's MCP servers, a command or an address, their keys as variables, the Preferences card, Test Server, Read Only tools, sessions and the nodes | Implemented |
| [ai/mcp/signing-in.md](ai/mcp/signing-in.md) | Signing in to a hosted server with OAuth, the callback and the sealed tokens | Implemented |
| [ai/mcp/call-mcp-tool.md](ai/mcp/call-mcp-tool.md) | Call MCP Tool, List MCP Tools and how a call is asked about | Implemented |
| [ai/mcp/agent-tools.md](ai/mcp/agent-tools.md) | A server's tools as an agent's, the tool picker and Tools from MCP Server | Implemented |
| [ai/mcp/jig-as-a-server.md](ai/mcp/jig-as-a-server.md) | JIG offering the tools picked to other MCP clients over `/mcp`, and Use Tool | Implemented |
| [ai/skills/](ai/skills/README.md) | The skill asset kind and the skills JIG ships; its pages below | Implemented |
| [ai/skills/how-skills-work.md](ai/skills/how-skills-work.md) | A skill's files, ids and names, loading one, the tools a skill lends, and the nodes for skills | Implemented |
| [ai/skills/features.md](ai/skills/features.md) | The Widgets, JIG Docs, Layouts, Themes, Sites and Building Workflows skills | Implemented |
| [ai/skills/documents-and-data.md](ai/skills/documents-and-data.md) | The Charts, Documents, Spreadsheets and Database skills | Implemented |
| [ai/building-workflows.md](ai/building-workflows.md) | Agents and workflows that make and change workflows by writing their documents: Save Workflow, what it fills in and checks, placing, looking up node types, Check Workflow, and the Building Workflows skill that teaches them | Implemented |
| [ai/prompts.md](ai/prompts.md) | The prompt asset kind, in workflows, agents and chats | Implemented |
| **Automation** | | |
| [automation/automations.md](automation/automations.md) | Automations: workflows and agents that run on a schedule, at start-up or on events | Implemented (other event triggers planned) |
| [automation/triggers.md](automation/triggers.md) | What starts a run, shared by automations, widgets and chats | Implemented (other event triggers planned) |
| [automation/tasks.md](automation/tasks.md) | Tasks and to-do lists for the user and for agents | Implemented |
| **Communication** | | |
| [communication/accounts.md](communication/accounts.md) | Accounts on other services for calendars, contacts and mail: their servers, passwords and OAuth | Implemented |
| [communication/calendar/](communication/calendar/README.md) | Calendars and events, and where they depart from Google Calendar; its pages below | Implemented (v0.2) |
| [communication/calendar/calendars.md](communication/calendar/calendars.md) | A calendar's kinds; calendars as files and events as records | Implemented (v0.2) |
| [communication/calendar/events.md](communication/calendar/events.md) | What an event has, its times and time zones, repeating events | Implemented (v0.2) |
| [communication/calendar/reminders.md](communication/calendar/reminders.md) | Reminders and the Calendar event trigger | Implemented (v0.2) |
| [communication/calendar/syncing.md](communication/calendar/syncing.md) | Subscribed calendars, CalDAV, conflicts, iCalendar files and the limits | Implemented (v0.2) |
| [communication/calendar/tasks-over-caldav.md](communication/calendar/tasks-over-caldav.md) | Task lists synced with calendars of tasks, as VTODO | Implemented (v0.2) |
| [communication/calendar/operations.md](communication/calendar/operations.md) | The calendar, event and agenda operations, endpoints and nodes | Implemented (v0.2) |
| [communication/contacts.md](communication/contacts.md) | Address books and contacts, CardDAV and vCard | Implemented |
| [communication/mail/](communication/mail/README.md) | Mail over IMAP, SMTP and JMAP: what JIG keeps of it, and where it departs from Thunderbird; its pages below | Implemented; Planned: the folders' switches, a name with the From address |
| [communication/mail/servers-and-syncing.md](communication/mail/servers-and-syncing.md) | An account's mail servers and how they're found, folders and their roles, the index of messages, listing, counting and search, the sync loop, JMAP | Implemented; Planned: the folders' switches |
| [communication/mail/changing-and-sending.md](communication/mail/changing-and-sending.md) | Flags, moves, deleting and folders, sending, replies and drafts, the new-mail trigger, agents and mail, the operations and nodes | Implemented; Planned: a name with the From address |
| **Editors** | | |
| [editors/window/](editors/window/README.md) | The window: workspaces of areas, each showing an editor, and what every editor shares; its pages below | Implemented |
| [editors/window/workspaces.md](editors/window/workspaces.md) | Workspace tabs, saved workspaces, and areas split, joined, swapped, maximized and full screen | Implemented |
| [editors/window/canvases.md](editors/window/canvases.md) | Canvas workspaces: an endless plane of windows, panned and zoomed, its header, toolbar and sidebar | Implemented |
| [editors/window/canvas-items.md](editors/window/canvas-items.md) | Widgets, notes, text, pictures, annotations and frames on a canvas, their order and aligning | Implemented |
| [editors/window/area-header.md](editors/window/area-header.md) | Every area's header: the data-block selector and its browser, search and filter, selecting many, header options, Back, the footer | Implemented |
| [editors/window/toolbar-and-sidebar.md](editors/window/toolbar-and-sidebar.md) | The toolbar and sidebar, Overlap and Sides, select to edit, Editor Settings and view options | Implemented |
| [editors/window/editor-types.md](editors/window/editor-types.md) | Every editor type and the program it follows, pinning, and opening something in another editor | Implemented |
| [editors/window/commands.md](editors/window/commands.md) | The top bar's menus, context menus, the command palette, the window's shortcuts, What's New | Implemented |
| [editors/window/forms.md](editors/window/forms.md) | Forms in panels and on pages, number fields, times, dates, icons and their colours, tooltips | Implemented |
| [editors/window/backgrounds.md](editors/window/backgrounds.md) | A picture and a stack of effects behind any editor, at three levels, and how they're drawn | Implemented |
| [editors/window/status-bar.md](editors/window/status-bar.md) | The status bar, toasts, System Notifications, desktop notifications and dictation | Implemented |
| [editors/window/tray.md](editors/window/tray.md) | The tray's clock and notifications, Do Not Disturb, and the window's sounds and volumes | Implemented |
| [editors/window/saving-and-undo.md](editors/window/saving-and-undo.md) | Where the layout is saved, documents saved by hand and records as they change, the global undo history | Implemented |
| [editors/window/phone.md](editors/window/phone.md) | The window on a phone: one editor at a time under a tab bar | Implemented |
| [editors/window/departures.md](editors/window/departures.md) | Where the window departs from Blender, phone apps and Miro, and its open questions | Implemented |
| [editors/annotations.md](editors/annotations.md) | Annotations: Blender's Annotate tool on a canvas and in the Node Editor | Implemented |
| [editors/node-editor/](editors/node-editor/README.md) | The Node Editor, the editor for workflows; its pages below | Implemented |
| [editors/node-editor/header-and-sidebar.md](editors/node-editor/header-and-sidebar.md) | The header, the workflow browser, Run and the cache, the toolbar and the sidebar's tabs, and several workflows open at once | Implemented |
| [editors/node-editor/nodes-and-links.md](editors/node-editor/nodes-and-links.md) | How a node is drawn, its state, Run to Here, output previews, links, multi-input sockets and frames as bookmarks | Implemented (hiding socket values planned) |
| [editors/node-editor/editing.md](editors/node-editor/editing.md) | Editing nodes, placing them onto links and others, the grid and minimap, the Add menu and the Quick Menu | Implemented |
| [editors/node-editor/keymap.md](editors/node-editor/keymap.md) | Every shortcut in the Node Editor | Implemented |
| [editors/node-editor/departures.md](editors/node-editor/departures.md) | Where the Node Editor departs from Blender, and why | Implemented |
| [editors/resource-manager.md](editors/resource-manager.md) | The Resource Manager: everything made in JIG, asset or not | Implemented |
| [editors/info.md](editors/info.md) | Info: the activity log, and a container's output | Implemented |
| [editors/preferences/](editors/preferences/README.md) | Preferences: JIG's settings, as an editor or on its own; its pages below | Implemented |
| [editors/preferences/categories.md](editors/preferences/categories.md) | What each category holds, Settings For a project, and what's planned | Implemented (an editable keymap and more planned) |
| [editors/preferences/layout.md](editors/preferences/layout.md) | How a page is laid out, links to a page or section, searching every page, and Preferences on a phone | Implemented |
| [editors/preferences/interface.md](editors/preferences/interface.md) | Interface: display, translation, opening editors, Home, status bar, tray, notifications, pictures from the web, sounds, editors and pies | Implemented |
| [editors/preferences/themes.md](editors/preferences/themes.md) | Themes: the theme, light or dark, backgrounds, the Node Editor's colours and the maximized area's outline | Implemented |
| [editors/preferences/save-and-load.md](editors/preferences/save-and-load.md) | Save & Load: Auto Save, asset defaults and asset libraries | Implemented |
| [editors/preferences/models.md](editors/preferences/models.md) | AI › Models and Add Model, and the Machine panel: storage, CPU, memory and GPUs | Implemented |
| [editors/theme-editor.md](editors/theme-editor.md) | Theme Editor: one theme's colours and tokens, set in its sidebar, drawn in a gallery of the design system's components | Implemented |
| [editors/sites/](editors/sites/README.md) | Sites: a site's pages and posts, their addresses, visibility and templates, and writing posts; its pages below | Implemented |
| [editors/sites/the-editor.md](editors/sites/the-editor.md) | Starting a site and the Sites workspace, the header, toolbar and sidebar, the five views, renaming in place, the keys, and the nodes | Implemented |
| [editors/sites/list-and-sidebar.md](editors/sites/list-and-sidebar.md) | The Pages and Posts lists, dates, statuses and marks, publishing and unpublishing, the tree of subpages, Pages' Order, and the Page tab | Implemented |
| [editors/sites/writing-and-undo.md](editors/sites/writing-and-undo.md) | Writing a post's title and body in place of the list, New Post, and what undo puts back | Implemented |
| [editors/sites/settings.md](editors/sites/settings.md) | The site's fields in tabs of cards, its icon and share image, the menu, post types and tag templates | Implemented |
| [editors/chat/](editors/chat/README.md) | Chat: one conversation with an agent, with the Chats list as its toolbar, and where it departs from Blender and Open WebUI; its pages below | Implemented |
| [editors/chat/chats-list.md](editors/chat/chats-list.md) | The Chats list: pinned chats and agents, folders, Recent, selecting and filing, showing a chat, and Chat on a phone | Implemented |
| [editors/chat/chat-editor.md](editors/chat/chat-editor.md) | The Chat editor: its background, header, messages, branches and summaries, a turn's steps in the sidebar, activity, and the chat nodes | Implemented |
| [editors/chat/composer.md](editors/chat/composer.md) | The composer: sending, approvals, prompts with `/`, pictures and files, dictation and reading replies aloud | Implemented |
| [editors/chat/widgets.md](editors/chat/widgets.md) | Widgets in a chat: showing one in a reply, what it may run, answering through it, and keeping one | Implemented |
| [editors/agents.md](editors/agents.md) | Agents: the list, an agent's settings, and its model's memory | Implemented |
| [editors/skills.md](editors/skills.md) | Skills: the list and a skill's SKILL.md | Implemented |
| [editors/prompts.md](editors/prompts.md) | Prompts: the list, a prompt's template and variables, and trying it | Implemented |
| [editors/database.md](editors/database.md) | Database: tables, records and queries | Implemented |
| [editors/tasks.md](editors/tasks.md) | Tasks | Implemented |
| [editors/task.md](editors/task.md) | Task: one task's notes, subtasks, chats, runs and history | Implemented |
| [editors/automations.md](editors/automations.md) | Automations: editing automations and their runs | Implemented |
| [editors/calendar.md](editors/calendar.md) | Calendar: events, tasks' due dates and automations' runs in one place | Implemented (v0.2) |
| [editors/event.md](editors/event.md) | Event: one event's description, attendees, occurrences, runs and history | Implemented (v0.2) |
| [editors/contacts.md](editors/contacts.md) | Contacts: address books, groups and contacts | Implemented |
| [editors/contact.md](editors/contact.md) | Contact: one person at a glance, their notes, mail and events | Implemented (v0.2) |
| [editors/mail.md](editors/mail.md) | Mail: folders, messages and writing them | Implemented (v0.2) |
| [editors/dashboard/](editors/dashboard/README.md) | Dashboard: a grid of workflow forms, widgets and editors over a background, Home, wall displays and dashboard apps; its pages below | Implemented |
| [editors/dashboard/dashboards.md](editors/dashboard/dashboards.md) | What a dashboard holds, the editor's header, grid, Edit mode, toolbar and sidebar, runs by hand, the background, and its nodes | Implemented |
| [editors/dashboard/placements.md](editors/dashboard/placements.md) | Workflow forms, widgets and fitting them, area widgets holding any editor, and nested dashboards | Implemented |
| [editors/dashboard/home.md](editors/dashboard/home.md) | Home, the first workspace tab, choosing what it shows, and the default Home | Implemented |
| [editors/dashboard/wall-display.md](editors/dashboard/wall-display.md) | A dashboard on a page of its own for a shared screen: who's at it, taking back what's done, and the editors usable there | Implemented |
| [editors/dashboard/apps.md](editors/dashboard/apps.md) | Dashboard apps: how wiring works, what each placement offers, editor descriptors, the author's state, a dashboard's parameters and sharing an app | Implemented |
| [editors/dashboard/wiring.md](editors/dashboard/wiring.md) | Wires between placements, editing them in the Widget tab and the Wiring view, and the logic nodes | Implemented |
| [editors/layout-editor/](editors/layout-editor/README.md) | Layouts and the Layout Editor: widgets, Layouts of pages, Document Templates, a site's Pages and Web Templates, built from components and workflows; its pages below | Implemented; Planned: more components and a gallery |
| [editors/layout-editor/layout-document.md](editors/layout-editor/layout-document.md) | The layout document: what a widget is for, types and size, what a layout holds, data sources from a workflow or a node, component descriptors and format versions | Implemented |
| [editors/layout-editor/the-editor.md](editors/layout-editor/the-editor.md) | The Layout Editor's header, tree, canvas, sidebar and keys, saving, the Widget area, making a layout, and the nodes | Implemented |
| [editors/layout-editor/components/](editors/layout-editor/components/README.md) | Components, a page per group; its pages below | Implemented; Planned: more components and a gallery |
| [editors/layout-editor/components/display.md](editors/layout-editor/components/display.md) | The status, data, lists and media displays, placeholders and shapes | Implemented |
| [editors/layout-editor/components/text.md](editors/layout-editor/components/text.md) | Text, Heading and Markdown, and their type settings | Implemented |
| [editors/layout-editor/components/links.md](editors/layout-editor/components/links.md) | A Link's two kinds, Link Lists, Breadcrumbs, Buttons and images with a Link | Implemented |
| [editors/layout-editor/components/pictures.md](editors/layout-editor/components/pictures.md) | Picking a picture, a background's Dim and Blur, an Image's settings | Implemented |
| [editors/layout-editor/components/containers.md](editors/layout-editor/components/containers.md) | Accordion, Form, Carousel, Masonry Grid, video, audio, maps and Calendar Month | Implemented |
| [editors/layout-editor/components/controls.md](editors/layout-editor/components/controls.md) | The other controls, the Theme Switch and Language Switcher, checking what's typed, file fields | Implemented |
| [editors/layout-editor/layout.md](editors/layout-editor/layout.md) | Every component's Layout section, the theme's value, justify and align, a grid on a phone, Visible, background effects | Implemented |
| [editors/layout-editor/interface-and-bindings.md](editors/layout-editor/interface-and-bindings.md) | A widget's parameters, outputs and events, List parameters and renaming their fields, bindings, widgets in widgets and Repeat | Implemented |
| [editors/layout-editor/running-and-rendering.md](editors/layout-editor/running-and-rendering.md) | Scopes and runs, passwords kept out of the record, Render Layout through headless Chromium, the print page, filling and mail merge | Implemented |
| [editors/layout-editor/pages.md](editors/layout-editor/pages.md) | Fixed-size pages, a Layout's pages and Document Templates, placing on a page, the page strip, a layout's theme, presenting | Implemented |
| [editors/layout-editor/web-pages.md](editors/layout-editor/web-pages.md) | Web templates and slots, a Page in its template, previewing at a width, and what a published page can't use | Implemented |
| [editors/file-browser/](editors/file-browser/README.md) | File Browser, and the file nodes; its pages below | Implemented |
| [editors/file-browser/browsing.md](editors/file-browser/browsing.md) | The header, Places, list, tree and thumbnails, the sidebar, opening and changing files, and the keys | Implemented |
| [editors/file-browser/previews.md](editors/file-browser/previews.md) | PDFs, videos and 3D files in the browser, and recording voice notes | Implemented |
| [editors/file-browser/file-dialog.md](editors/file-browser/file-dialog.md) | The file dialog for opening and saving, on a computer and a phone | Implemented |
| [editors/file-browser/nodes.md](editors/file-browser/nodes.md) | The file nodes, paths, saving, and archives and encryption | Implemented (binary files planned) |
| [editors/file-browser/trash.md](editors/file-browser/trash.md) | JIG's trash: what's deleted kept 30 days, restored or deleted for good, in the File Browser and by nodes | Implemented |
| [editors/file-browser/api.md](editors/file-browser/api.md) | The File Browser's endpoints | Implemented |
| [editors/file-browser/departures.md](editors/file-browser/departures.md) | Where the File Browser departs from Blender, and why | Implemented |
| [editors/text-editor/](editors/text-editor/README.md) | Text Editor: text files on disk, Markdown and Fountain, and where it departs from Blender; its pages below | Implemented |
| [editors/text-editor/editing.md](editors/text-editor/editing.md) | The Text Editor's layout, Markdown's modes and Live Preview's blocks, the outline, and the CodeEditor component | Implemented |
| [editors/text-editor/fountain.md](editors/text-editor/fountain.md) | Fountain screenplays: reading a script, its printed pages, scene numbers and completion | Implemented |
| [editors/text-editor/files.md](editors/text-editor/files.md) | Open texts and changes made elsewhere, encodings, Save as Document, and the nodes | Implemented |
| [editors/docs.md](editors/docs.md) | Docs: JIG's own documentation, built in and read by agents | Implemented (the docs, their nodes, the Docs editor and its search, Search Docs, the Docs tab, the Help menu and agents' JIG Docs skill) |
| [editors/image-viewer.md](editors/image-viewer.md) | Image Viewer | Implemented |
| [editors/video-player.md](editors/video-player.md) | Media Player: video and sound files, runs' Media and a Preview's, with Blender's playback keys and scopes | Implemented |
| [editors/3d-viewer.md](editors/3d-viewer.md) | 3D Viewer: 3D files, runs' geometry and a Preview's, with Blender's navigation, shading and overlays | Implemented |
| [editors/sequencer.md](editors/sequencer.md) | Video Sequencer: a sequence's strips in video and audio channels, edited by hand, and its Preview | Implemented |
| [editors/timeline.md](editors/timeline.md) | Timeline: a sequence's range, transport and markers, which can run workflows, its clock shared by every area showing it | Implemented |
| [editors/spreadsheet.md](editors/spreadsheet.md) | Spreadsheet: a spreadsheet file viewed and edited | Implemented |
| [editors/document-viewer.md](editors/document-viewer.md) | Document Viewer: a PDF or a Word or LibreOffice document read beside any other editor, Full Screen, and a DOCX or ODT edited as Markdown and written back | Implemented |
| [editors/terminal.md](editors/terminal.md) | Terminal | Implemented |
| [editors/containers/](editors/containers/README.md) | Containers: Docker's or Podman's on JIG's machine, through the socket, opt-in and kept to this machine as the Terminal is, managed in the Containers editor and by nodes; its pages below | Implemented |
| [editors/containers/access.md](editors/containers/access.md) | When JIG may reach containers, finding the socket, and the API | Implemented |
| [editors/containers/managing.md](editors/containers/managing.md) | What's listed, JIG's own container, actions, creating, stacks, pulling, asking first, errors, and the operations and nodes | Implemented |
| [editors/containers/editor.md](editors/containers/editor.md) | The Containers editor: its lists, sidebar, undo, menus and keys, kept live by Docker's events | Implemented |
| [editors/containers/logs-and-console.md](editors/containers/logs-and-console.md) | A container's logs in a node and in Info, its console in the Terminal, Run in Container and the Run tab | Implemented |

## Status

Every document starts with a status line:

- **Implemented**: describes what JIG does now. If the code and the document disagree, one of them is a bug.
- **Planned**: a proposal for something that isn't built yet. It records the intent and the design so far, and is expected to change. It becomes *Implemented* in the change that builds it, rewritten to describe what was built.
- **Living**: a document about JIG as a whole (philosophy, roadmap, decisions) that changes as JIG does.

A document can be partly implemented. Its status line says which parts, and planned sections are headed **Planned**.

## Conventions

- **Update the documents in the same change as the code.** A change in behaviour that isn't in the documents isn't finished.
- **Blender is the reference** ([PHILOSOPHY.md](PHILOSOPHY.md), principle 0). When a document is silent, do what Blender does. A deliberate departure goes in the document's *Departures from Blender* table, with the reason. An editor Blender doesn't have follows the product its document names, with a table of departures from that ([editors/window/editor-types.md](editors/window/editor-types.md)).
- **One subject, one place.** Describe a thing fully in one document and link to it from the others, rather than repeating it. When a document grows past what one person reads in a sitting, split it.
- **A long document is a folder:** a short overview, its `README.md`, saying what the subject is and listing its pages, and a page per topic beside it, as [editors/window/](editors/window/README.md) is. The map lists the overview's row, then each of its pages right after it.
- **Every planned document says how it is reached from workflows.** A feature the user can use in the UI has node equivalents ([architecture/operations/README.md](architecture/operations/README.md)), so a planned editor lists them in its *Nodes* section.
- **Each document ends with its open questions** (a folder's are on its departures page, or at the end of its overview). Questions that cut across documents, and settled decisions, go in [DECISIONS.md](DECISIONS.md).
- **References from code** name the document and heading, relative to the repository: `docs/graph/groups.md#linked-workflows`. Headings are links, so keep them stable; if one must change, search the code for the old anchor.
- Write plainly: say what happens and why, in present tense for what exists.
