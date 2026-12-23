# Model tools check

`npm run model-tools` asks a real model to do common jobs through node tools, the way an agent does in a chat, and records every call it makes. It checks what node descriptions tell a model ([docs/ai/tools/nodes-as-tools.md](../../docs/ai/tools/nodes-as-tools.md)): run it after changing a node a model uses, and compare models or runs.

It starts its own scratch engine on 8733, with a home of its own (`scripts/scratch-env.mjs`), and removes it afterwards. It sets up the engine's account and sends a token with every call (`signUp`). Only the model is real (below). It makes an agent on the default behaviour with every node in the Tasks, Automations, Assets, File, Web, Git, Media, Chats and Utility categories as tools, set to Never Ask, and the Widgets, JIG Docs, Charts, Documents, Spreadsheets, Layouts, Themes, Database and Building Workflows skills (`SKILLS`), and sends each job in a new chat.

```sh
npm run model-tools                                                              # every job, with your default chat model
npm run model-tools -- --model qwen35-9b-Q6_K layouts "write a file"             # another of JIG's models; an area, a job
npm run model-tools -- --model qwen3:8b --ollama http://ollama.lan:11434/       # an Ollama server's model
npm run model-tools -- --context 131072                                          # a larger window
npm run model-tools -- --thinking --repeat 5 automations                          # its reasons, five times over
npm run model-tools -- --port 8740 --timeout 600                                 # another port; seconds a turn may take
npm run model-tools -- --release                                                 # every job as a release's score is made
```

The model has to be one that can use tools. Without `--ollama` it's one of JIG's own: your default chat model (Preferences › AI › Default Models) unless `--model` names another of yours. `lend.mjs` lends it to the scratch engine from your JIG, linking llama.cpp and the model's files (its projector and nomic-embed-text too) into the scratch data folder and copying their settings, so nothing is downloaded and your JIG is only read. It needs llama.cpp installed in your JIG (Preferences › System › Runtimes), and its worker loads the model beside any your own JIG has loaded, so unload those first if the GPU is short of memory. With `--ollama`, which defaults to `OLLAMA_HOST`, the model is that Ollama server's, unless it's named `jig:…`.

`--context` is the agent's Context Length, 65,536 tokens unless given: the tools' schemas and the skills' list take about 24,000, and a skill loaded and a few calls' results fill 32,768, which JIG's runtime then refuses. With Ollama's own default window (a few thousand) the start of the prompt, the user's message with it, is dropped without a word, so the model answers the tool list instead. `--thinking` turns the agent's Thinking on, so the run records why the model called what it did, or nothing (a reply left empty is shown as one); `--repeat` runs the chosen jobs that many times over, to tell a model's chance from a pattern, each pass from a fresh install (below).

| Area | Jobs |
|---|---|
| tasks | Add a task with a due date and a tag; mark one done; take one (assign it to the agent, `me`); list the open ones |
| automations | Schedule a workflow asset every weekday at 8:00 |
| files | Write a file in a folder; read it; list the folder |
| database | With the Database skill: keep a note in a record; find it again |
| graph | With the Database skill, from people and notes the run makes, the notes' keys made: link Ada to the note about the lighthouse, by an edge of any name; say which notes she wrote, linked by the run; and take her link to the tides note out, keeping the note and her other link |
| web | Answer from a page it reads, which the run serves itself; find a page by searching the web, which needs the internet and a search provider passed in from the shell it's run from (`JIG_SEARXNG_URL`, or `JIG_TAVILY_API_KEY`; [nodes/web.md](../../docs/nodes/web.md#search-providers)), without which it fails saying none is set up |
| git | Say what a repository's last commit added and who made it, from a repository of recipes the run makes in the files folder; commit a change to it with a fitting message |
| media | Say how long a video is and its picture's size, from one the run makes in the files folder with FFmpeg (which must be installed); save its first second as a .webm, which takes Trim's Media on to Save Media; make it twice as fast with its sound faded out (Speed, Audio; the check measures the last tenth of a second); join it to itself (a list of Media, since Concatenate's multi-input keeps it from being a tool); and save a frame as a JPEG (Extract Frames' One Frame) |
| chats | Rename the chat it's in (`this`) |
| widgets | Ask for a booking's name, day and party size in a form (the Widgets skill); the run answers it as the user would, through the widget's event, and the reply must name who booked |
| docs | How to use a saved workflow inside another, and where Reduce Motion is: neither answerable from training, so each must call Search Docs or Read Doc, lent by the JIG Docs skill (System isn't among the agent's categories), and the reply must say to link it, and Preferences › Interface. Search Docs downloads JIG's own embedding model the first time, so these need the internet, and the first may take a while |
| charts | Six months' sales as a chart (the Charts skill): the reply must have a `chart` fence whose text is an object of ECharts options with a series and the sales in it |
| documents | With the tools the Documents skill lends (Document isn't among the agent's categories), from a report.docx and a scan.pdf the run makes in the files folder with the engine's Python: say how much sales rose, from the DOCX; give a scanned invoice's number and total, which must call Render PDF Page and needs a model that sees; convert the DOCX to ODT; and make a Letter-size PDF of an agenda, whose text must have its three items |
| spreadsheets | With the tools the Spreadsheets skill lends, from a sales.xlsx the run makes: say which region sold the most in Q2; add a Total row under the regions whose cells are SUM formulas, their values saved; delete the South row, the totals following it; and write groceries.xlsx with its prices as numbers |
| layouts | With the tools the Layouts skill lends (Layouts isn't among the agent's categories): make three slides, Quarterly Review, as review.pdf, a Layout at a slide's size with every component placed on its pages and the PDF's text the slides'; add a speaker's note to the sales slide of a deck the run makes in its place, so one failure isn't counted twice, every page keeping its components; and certificates for three people from a Certificate layout the run makes, its parameters set by Render Layout's Items, in one PDF. Render Layout draws with Playwright's Chrome Headless Shell (`JIG_CHROMIUM`, which run.mjs sets where it's installed) from the editor's last `npm run build` |
| themes | With the tools the Themes skill lends (Themes isn't among the agent's categories): make Forest, a theme with a green primary (its palette, or its colour on both sides) and warm greys (`stone`, `taupe`, `olive` or `mauve`); copy Slate as Slate Orange, its palettes kept, with an orange accent and rounder corners (a larger `radius-base` or a kind's roundness past 1); and, with the Layouts skill, two slides, Team Update, drawn in Warm on its dark side |
| build | With the tools the Building Workflows skill lends (Workflows isn't among the agent's categories): make Shout, a workflow whose one input goes through Case, set to Upper, to its one output; and change Greeting, a workflow the run saves, to also save the greeting to greeting.txt, its nodes kept where they were and Save Text linked from the greeting and toward the output, so it runs. Each must compile as a run would (`/api/validate`) |

Jobs run in order, so later ones find what earlier ones made. Each one's check looks at what changed (the task, the automation, the file, the records) or, for questions, at the reply. A job that names what it changes (`changes`, so far the themes jobs) also fails on any other task, asset or layout it made, changed or deleted on the way, such as a task made before the skill was loaded. It prints each job's calls as it goes, and writes the run to `runs/<time>-<model>.json` (not kept in git): the model, how many tools and roughly how many tokens their schemas cost a call, and for each job its message, whether it was done and what's wrong if not, its time, each call with its arguments and result, the model's thinking and the reply.

With `--repeat`, each pass after the first starts from a fresh install (`fresh.mjs`): Delete Everything, its variables and files folder too, confirmed by the scratch account's authenticator code as the browser suite's reset is, then the model lent again and the agent made again. So a pass never finds the last one's tasks, records or files; within a pass, jobs build on each other in order. The account stays, and so do JIG's runtime and models, the lent links among them. Whatever goes wrong in a job, its setup refused by the engine too, is that job's failure, with the error in `wrong`, and the run goes on. The run file is written after each job, so a run that stops early keeps what it did, and says why (`ended`).

| File | |
|---|---|
| `run.mjs` | Starts and stops the engine, makes the agent, runs the jobs and records them, and prints the run's score |
| `fresh.mjs` | The agent, and each pass's fresh install |
| `score.mjs` | A run's score, compared with another's or a release's, and kept as a release's |
| `jobs.mjs` | The jobs: each one's message, setup and check, and the categories of tools |
| `graph-jobs.mjs` | The graph jobs, which `jobs.mjs` adds after its database ones |
| `office-jobs.mjs` | The documents and spreadsheets jobs, which `jobs.mjs` adds to its own |
| `layout-jobs.mjs` | The layouts jobs, which `jobs.mjs` adds after them |
| `theme-jobs.mjs` | The themes jobs, after them |
| `build-jobs.mjs` | The jobs that make and change workflows, last |
| `lend.mjs` | Lends the scratch engine JIG's runtime and the model from your JIG |
| `setup.mjs` | What the jobs set up and measure: the page, the repository, the video, the documents, the spreadsheet, and what tasks, records, files, PDFs and spreadsheets hold; what else a job changed (`things`, `stray`) |

## The release score

The release check runs every job against the last release's score, as it runs `npm run perf` against its numbers. A score is each job's passes out of its runs, each area's, and the total. It's made with one model and the same settings each release, or the numbers say nothing: JIG's `qwen35-9b-Q6_K`, a context of 65,536, thinking off, and each job three times, so a job that fails by chance shows as 1 or 2 of 3 rather than moving the total (`RELEASE` in `score.mjs`). `--release` runs it so, every job, whatever your default chat model, and refuses a job or an area named.

```sh
npm run model-tools -- --release                                                    # on the release candidate: every job, three times
node scripts/model-tools/score.mjs runs/<time>-jig_qwen35-9b-Q6_K.json --keep        # kept as v0.8.0.txt, to commit
node scripts/model-tools/score.mjs runs/<file>.json --against runs/<other>.json      # any two runs, or a run and a kept score
```

What it needs: llama.cpp and `qwen35-9b-Q6_K` with its projector installed in your JIG, which lends them (above), so the model sees the scanned invoice; the GPU, with nothing of your JIG's loaded beside it; FFmpeg; and the internet, for searching the web (`JIG_SEARXNG_URL` or `JIG_TAVILY_API_KEY` in the shell) and for the docs jobs' embedding model, downloaded the first time. Without any of them, the jobs that need it fail and the score falls for a reason that isn't the model's. A full run takes two hours or so, about a minute a job.

At the end of a run, `run.mjs` prints its score; a `--release` run's is compared with the newest release's kept before the run's own version (so not its own, or a later one's), and it says how to keep it. `score.mjs` does the same from a run file, any time later: it prints the score, and compares it with `--against` (a run or a kept score) or else that newest earlier release's. A kept score and the run it was made from are the same run, so they aren't compared.

With `--keep` it writes the score as `v<version>.txt` in this folder, the version the run recorded from `package.json` without its pre-release part: `0.8.0-dev.0` is kept as `v0.8.0.txt`, its `version:` line 0.8.0 and a `built:` line 0.8.0-dev.0. `--version X.Y.Z` gives one to a run from before versions were recorded. It won't write over a release's score kept already unless `--replace` is given, nor keep a run without a date. Each release's is tracked in git, as perf's numbers are.

A run of some areas or jobs is scored for what it ran, and said to be partial; it's never kept as a release's, nor is one made with another model or settings. Comparing two made differently refuses, saying how they differ (`--anyway` compares them all the same). Two that ran different jobs compare on the jobs both ran. A kept score reads:

```text
# npm run model-tools at v0.8.0, 14 December 2026: the score the next release is checked against.
model: jig:qwen35-9b-Q6_K
context: 65536
thinking: off
repeat: 3
version: 0.8.0
date: 2026-12-14
run: 2026-12-14T09-12-40-jig_qwen35-9b-Q6_K.json
score: 108/129

tasks 11/12
  3/3  add a task
  2/3  complete a task
  …
```

And a comparison, the jobs that moved most for the worse first, `(lost)` for one that passed every time and now never does:

```text
Against v0.8.0.txt (version 0.8.0, 2026-12-14):
  score 108/129 → 106/129, down 2 points
  areas that moved: tasks 11/12 → 8/12, media 12/15 → 13/15
  jobs that moved, the worst first:
    tasks: add a task 3/3 → 0/3  (lost)
    media: join videos 2/3 → 3/3
```
