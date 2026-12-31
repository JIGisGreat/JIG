# Performance scripts

`npm run perf` measures the app with a lot of data, in a real browser. Like the browser suite, it starts its own scratch engine on 8731, with a home of its own and the suite's defaults (`scripts/scratch-env.mjs`, `e2e/defaults/`), and the editor's dev server on 5199 (neither port may be in use), sets up its account and signs the browser in (`signUp`), refuses to go on unless the editor reaches that scratch engine, and removes it afterwards, so it never touches the developer's engine on 8730 ([CLAUDE.md](../../CLAUDE.md#commands)).

```sh
npm run perf                          # everything
npm run perf -- graph tasks           # some measurements
npm run perf -- open                  # opening Big Graph seven times, to compare a change by
npm run perf -- graph --throttle 4    # with the CPU at a quarter speed, a slower machine
npm run perf -- video --gpu           # WebGL on the GPU rather than in software
npm run perf -- --profile selectall   # a CPU profile of one action
npm run perf -- --trace drag          # a Chrome trace of one action: style, layout, layerizing
```

| Measurement | Seeds | What it times |
|---|---|---|
| `graph` | Big Graph: Text Basics copied 80 times, 481 nodes (and Framed Graph, the same with a labelled frame around each copy) | Opening it, panning, zooming, Select All, Ctrl+H on every node, moving (G) and dragging every node and one, letting go, both again with Live on, widening a node, the minimap shown (panning and dragging with it), the sidebar shown (selecting a node and dragging one with it), a workspace showing it opening, leaving it, and the search a link let go in empty space opens |
| `open` | Big Graph | Opening it seven times, back to Text Basics between, and the median: the first opening, with the page's code still cold, is too noisy to compare a change by |
| `organize` | Big Graph, Framed Graph, Zoned Graph, and 300 prompts | The Add menu with the prompts in two of its headings, showing 3D and Resources (the prompts' domain), opening it again on Resources, and searching; opening Framed Graph, View › Go to Frame and the sidebar's View tab with 80 frames, going to a frame from each, dragging a framed node; Shift+H on every node and back; opening Zoned Graph (Big Graph with each copy in a For Each zone) and dragging a node in a zone; opening the toolbar with the prompts in two of its sections |
| `chat` | Long chat: 500 messages of Markdown | Switching an area to Chat and opening it, scrolling it with the messages' boxes solid and see-through, and turning them see-through |
| `chats` | 500 chats: 20 pinned, 100 in 10 folders | Switching an area to Chat, with its Chats list (T) showing them, and the list on and off (switching to the Chats editor, timed before v0.7, went with it, E96) |
| `tasks` | 500 tasks | Switching an area to Tasks, making 2,500 more in one request, and selecting a task of the 3,000 and another; then 7,000 more, selecting a task of the 10,000 and another, and renaming one until the list shows it (QA-155); then, as another window's requests, 50 and 500 renamed at once, one moved to the top and one deleted (H190), and one made at the top (H196); then the board of the 10,000, To Do scrolled and its first and last cards dragged to Doing (H193) |
| `dense` | Dense Graph: 600 String nodes into one Join Strings and 400 Replace Strings, 1,001 nodes and 1,798 links | Opening it, panning, every node in view (Home) and panning, Select All, muting every node and back and undoing both, Ctrl+H on every node and undoing it (H189), moving them all (G), undoing that, each step of G and of a drag with the mouse on its own and letting go (H188), saving, and grouping them (Ctrl+G) and undoing it (QA-154) |
| `agents` | 200 agents | The engine's list of them, its size and time, and switching an area to Agents (QA-158) |
| `table` | The database's `big` table: 5,000 rows | Opening it in the Database editor |
| `toolbar` | | Opening the node toolbar (T) |
| `workspace` | | Switching from Home to Layout |
| `palette` | 300 prompts, 300 skills and 300 workflows | Opening the command palette (F3) over the node editor five times, its menus walked each time, then, opened again and settled, typing a word in it and clearing it (before E116 the typing was timed with the opening) |
| `columns` | 300 prompts, 300 skills and 300 workflows | Switching an area to the Resource Manager and showing its list, fitting a column (double-clicking its edge) and all of them (Fit Column Widths), dragging a column's edge and letting go, hiding a kind with the filter and showing it again |
| `tree` | 900 files in 30 folders | Switching an area to the File Browser, showing their folder as a tree, opening a folder in it and the other 29, selecting a file, searching the tree and clearing it, and refreshing with the 30 folders open |
| `thumbnails` | 300 prompts, 300 skills and 300 workflows | Switching an area to the Resource Manager, its thumbnails at 16, 256 and 64 px by the header's slider |
| `images` | 500 images kept as resources | Switching an area to the Resource Manager, its tiles at 256, 64 and 16 px, scrolling to the last, selecting one and the arrow key to the next; then a picture's file dialog (an area's Editor Settings › Choose) showing them as Resources, the arrow key and searching them |
| `viewer` | A 4K picture of colour ramps, saved in the files folder as an EXR in half floats | Opening it from the File Browser in the Image Viewer, panning (middle-drag) and zooming (wheel) it through the view transform, and saving it again as an EXR (half, ZIP) by Save Image's operation |
| `video` | A 4K clip, ten seconds of a moving test pattern at 30 fps with a tone (H.264, made by FFmpeg), and a sequence of it on V1 and again on V2 | Opening it from the File Browser in the Media Player, playing it five seconds and stepping 30 frames; then opening the sequence in the Video Sequencer, playing and stepping it: frame times, and the frames the clock got through and the browser dropped. It prints what draws WebGL: headless Chromium draws it in software, slower than a GPU, unless run with `--gpu` |
| `library` | 300 prompts and 300 skills | The engine making a prompt and a skill, and listing assets |
| `activity` | 20,000 messages, half from Ana, and a calendar of 3,000 events over three years, one in ten with her, and a daily series with her | The engine giving what a contact's Activity asks: her latest mail, and her events coming and past, each series once |
| `find` | 2,000 each of workflows, agents, widgets, prompts, tasks, chats, events and contacts, seeded last and measured last, so they don't slow the rest | The engine's Find Anything as the command palette asks it: the first search, then a word, two, a typo, initials, one letter, a name and number, and nothing |
| `contacts` | 50,000 contacts, the most an address book takes, imported as one file, seeded last after Find Anything's and measured last | The engine's pages of Find Contacts (the first, one halfway down, a search's and a group's), the address books with their counts, a month's Birthdays, the Contacts editor's order (all, a search, a group) and 100 of its contacts by id; then switching an area to Contacts (and when its first rows are drawn), scrolling to the end, searching, clearing it and showing a group, each until the whole order has come and the rows in view are drawn (H194) |
| `effects` | Big Canvas, and every editor's background a stack of seven moving effects, set in the saved layout | Nothing done while each is timed (frame times, and script, style and layout a second): the Layout workspace without effects, stacked, with the window hidden and under Reduce Motion; Big Canvas with its windows stacked; then each effect alone on it |
| `canvas` | A canvas of 50 windows of ten editors, 200 notes, 50 pictures of ten image resources and 500 strokes, made in the browser | Opening it at 100% and how many windows are drawn, panning with Space and a drag, Zoom to Fit (every window an outline) and zooming there, the minimap shown (View › Minimap) and dragged in, back to 100%, moving a window by its bar, going to a window and to a note from the command palette, drawing a stroke with D held, letting go and undoing it |
| `wires` | Wired: a dashboard of 100 placements of a widget, each one's parameter wired to the one before's output | Switching an area to Dashboard and opening it, typing in the first until the last shows it, and clearing it |
| `charts` | Chart chat: 50 replies with a `chart` fence each, made through `/api/chats` | Switching an area to Chat and opening it (20 charts drawn), scrolling up until all 50 are, switching the theme three times with 50 charts reading their colours, and scrolling down past them |
| `layout` | Big Widget: a grid of 30 cards of nine components each, 301 in all, and Long Widget, 1,000 Text components, made through `/api/layouts` | Switching an area to the Layout Editor and opening it, Edit mode off and on, selecting two components, typing in a Label until the change is drawn and undoing it, and scrolling the widget; then opening Long Widget and selecting one of its components (QA-159) |
| `state` | Kept State: a State zone keeping a JSON list by Key, run for 1,000 keys of 20 entries and one of 10,000, and an automation running it | The engine listing every key, and a run's own time with a key of 20 entries, of 10,000 and a new one; then opening it, State Output's sidebar showing them (50 drawn), Run Now every two seconds with the sidebar following each run (a schedule's shortest is a minute), and resetting every key |
| `sites` | Big Site: 300 draft Pages in a tree four levels deep, 500 draft posts and 101 web templates | Switching an area to Sites, its views switched between (Pages, Posts, Templates and back), scrolling Posts to their end and K twenty times (E136); folding a top Page and showing it, searching a deep one, publishing a branch of 21 and moving its top (E139) |
| `preferences` | 300 known hosts, and 300 LoRA files in the models folder | Opening Preferences › Connections › SSH Keys and AI › Models, the rows and cards drawn, scrolling each to its end, and searching Preferences for a word every host says, for the last host and for the LoRAs (E115) |
| `imports` | | A package of 1,000 workflows imported from the window, updated to a newer version that changes them all, and its import removed: the engine's time, then the window's until it's quiet (no request and no announcement for half a second), with the requests it made and the announcements it heard (H133) |
| `building` | | A workflow of 500 nodes written as an agent writes one, without positions: Check Workflow, Save Workflow making it (every node placed) and saving over it with its positions kept, and Find Node Types, each run as an agent's tool runs it (its own time); then opening it |
| `calendar` | | `.ics` imports of 10,000 events and of 50,000, the most an import takes, each into a calendar of its own, and the 50,000 again (nothing added), with `/api/health` asked every 100 ms: each import's time and the longest wait for an answer, during it and in the five seconds after; the calendars are then deleted (H197) |
| `deletes` | | A calendar of 50,000 events and an address book of 50,000 contacts, each deleted, the deletion undone, redone and undone again as the editor asks, with `/api/health` asked every 100 ms: each one's time and the longest wait for an answer (H198) |

Each browser measurement starts from the Layout workspace's top area showing a Node Editor, and prints how long the page took to settle (no requests, two frames drawn), the long tasks during it, and how much of the main thread went to script, style and layout; dragging and panning print frame times instead.

`--gpu` runs the full Chromium in its new headless mode with WebGL on the GPU through Vulkan, as a browser on the desktop draws it; without it, the numbers stay comparable with earlier runs, and where there's no GPU (a sandbox, a container) it falls back to software anyway.

`--profile` and `--trace` take an action from `profile.mjs`: `open`, `selectall`, `drag`, `zonedrag` (dragging a node in one of Zoned Graph's zones), `livedrag` (dragging one with Live on), `release` (letting go of a drag), `return` (back to a workspace with Big Graph), `leave`, `chat`, `tasks`, `taskrename`, `taskboard`, `sites` (the Sites editor's Pages to Posts, E136), `workspace`, `stroke` (letting go of a stroke drawn on Big Canvas), `relabel` (typing in a button's Label on Big Widget until it's drawn), `remove` (removing an import of 1,000 workflows), `toolbar` (opening the node toolbar), `palette` (opening the command palette), `type` (typing in it), `canvas` (opening Big Canvas), `prefsearch` (searching Preferences for a word all 300 known hosts say), and Dense Graph's `denseopen`, `denseselect`, `denseview`, `densepan`, `densemove` (G), `densedrag` (a drag of every node with the mouse), `densedrop` (Enter after G), `denserelease` (letting go of that drag), `densemute`, `densemuteundo`, `densehide` (Ctrl+H), `densehideundo`, `denseundo` and `densegroup` (Ctrl+G).

They take `hide` and `show` too, Ctrl+H on every node of Big Graph and again, as the graph measurement has it, and `tiles`, the Resource Manager's tiles from 256 px to 64 with the images, prompts, skills, workflows and agents the whole run has.

A profile lists the functions with the most time of their own and the app's and Svelte Flow's with the most in all; a trace sums what the main thread did (Layerize and HitTest show up there, and never in a profile) and lists the biggest style recalculations with how many elements each touched.

| File | |
|---|---|
| `run.mjs` | Starts and stops the servers, seeds, runs |
| `seed.mjs` | What each seed puts in the engine |
| `measures.mjs` | The measurements |
| `chat.mjs` | The Chat editor's measurements |
| `dense.mjs` | Dense Graph's measurement and its actions to profile |
| `agents.mjs` | The agents' seed and measurement |
| `tasks.mjs` | The Tasks editor's measurement and its actions to profile |
| `timing.mjs` | How they're timed and printed |
| `images.mjs` | The images measurement |
| `viewer.mjs` | The Image Viewer's measurement and its seed |
| `video.mjs` | The video measurement and its seed |
| `canvas.mjs` | The canvas measurement |
| `layout.mjs` | The Layout Editor's measurement |
| `wires.mjs` | A dashboard's wires' measurement |
| `charts.mjs` | The charts measurement |
| `state.mjs` | The State zone's seed and measurement |
| `building.mjs` | Building workflows' measurement |
| `imports.mjs` | A large import's measurement |
| `calendar.mjs` | Big calendar imports' measurement |
| `resources.mjs` | The library's and the Resource Manager's measurements |
| `finding.mjs` | Find Anything's seed and measurement |
| `contacts.mjs` | The contacts' seed and measurement |
| `preferences.mjs` | Preferences' long lists' seed and measurement |
| `sites.mjs` | The Sites editor's seed and measurement |
| `activity.mjs` | The Activity's seed and measurement |
| `app.mjs` | Getting around the app, for the measurements and the profiles |
| `profile.mjs` | The actions to profile or trace |

Numbers to compare against: each release's whole run, kept as `v0.1.0.txt`, `v0.2.0.txt` and so on for the next release's check, and in the plan's records (H7, S11 and S13).
