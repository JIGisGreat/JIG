# Logging and activity

> Status: Implemented: records of runs, nodes, tool calls, approvals, operations and the log; the rotated files; the Info view of a run's nodes; saves that change nothing record nothing, and a workflow's save says what changed; the activity records' own limits; the Log and Get Activity nodes (`activity.py`, `log.py`). Planned: Info reading older records back from the files.

JIG records everything it does, with enough detail to trace any result back to what caused it. This page covers what's recorded, how values are kept safe and small, what Info shows, the log files, and the nodes that read them.

## The idea

JIG runs things the user didn't start by hand: automations, widget timers, agents choosing tools. The user should always be able to see what ran, with what, why, and who allowed it. The same record serves two needs: debugging ("why did this give that?") and trust ("what did the agent do while I was away?").

So **everything that happens is recorded**: every run, every node that executes in it, every operation on the user's data, every approval. Info shows it, and log files on disk keep it.

## Activity records

An activity record is one structured entry. These are the kinds:

| Kind | Recorded |
|---|---|
| **Run** | Workflow, source ([automation/triggers.md](../automation/triggers.md#sources)), inputs, queued and started times, duration, outcome, nodes run and cached, error, its class in the queue (`klass`: interactive or background) and why it went before older runs (`reason`, [run priority](../graph/execution/run-queue.md#run-priority)) |
| **Node** | Node (type, label, path through group instances), inputs as resolved, outputs, time taken, cached or not, its side effects, error. Messages it writes (`ctx.log`) are log records naming the run and node |
| **Tool call** (`tool_call`) | The run and the agent node that made it, the call's number, the tool (key and name), its arguments, how it was allowed, whether it worked (or the error) and its time. The tool's own nodes are ordinary node records under the agent node's path (`<agent>/call<n>/<node>`) |
| **Operation** | What was changed through the engine (a workflow saved, a file written, an automation created, a task completed), by whom (the user through the UI, or the run and node that called it) |
| **Approval** (`approval`) | The run, node and call, the tool, the setting that applied, the answer (`once`, `chat`, `always`, `deny` or `timeout`), when it was asked and answered ([ai/tools/approving.md](../ai/tools/approving.md)). The answer is also an operation in the log, by whoever gave it |
| **Log** | Every Info entry: engine start and stop, run outcomes and results, compile problems, node messages, and warnings and errors from Python `logging`, with tracebacks |

Each record is one line of `activity.jsonl` with a `kind` (`run`, `node`, `operation`, `log`) and a `time`. Info's entries for operations are `operation` records. Everything else Info shows is a `log` record.

**Cause.** Every run and operation records what started it. So a chain can be followed back to a person or a trigger:

```jsonc
"cause": { "source": "chat:9f2c…", "by": "agent", "run": "r_118", "node": "n_4", "tool_call": "tc_2" }
// the user sent a message in chat 9f2c; run r_118's Agent node n_4 called a tool,
// whose nested run wrote a file, recorded as an operation with this cause
```

Sources are those of [automation/triggers.md](../automation/triggers.md#sources): the user, an automation (with which trigger fired), a task's Run button, another run's node, a dashboard's form or widget, the Layout Editor's canvas, and chats and agents. What's built so far:

- A run's record has its `source`.
- An operation's cause names the run and node that called it, and that run's `source` when it wasn't the user. So a file written by a workflow that an automation ran says which automation.
- Log entries about a run started by anything but the user carry its source as `origin`, since an entry's own `source` is the logger that wrote it. Info shows it on the run's outcome and results.

## Saves

A record of a change should say what changed, and only a real change should leave a record (review Q19):

- **Saving what's already saved records nothing.** The engine compares the document with the one it has. When they're the same, it doesn't write it, record it or announce it. The save answers `"saved": false`, and Ctrl+S says “Untitled Workflow” is already saved. Changing a dashboard, widget, agent or automation to what it already is is the same: dropping a widget back where it was leaves nothing in Info.
- **A workflow's save says what changed**, from the saved document and the new one (`workflow_diff.py`): "Saved “Summarize a File”: added Math, String and 2 links, changed 3 values, moved a node". It names what was added and removed: nodes by their names (counted when there are more than three kinds), groups, and interface sockets. It counts links, values and moved nodes. It says when a node was renamed, muted or made to look different, and when the workflow was renamed or its settings (asset, catalogue) changed. Every group is compared, nested ones too. So the activity becomes a history of how a workflow got where it is. The first save says "Saved the new workflow “…”".

## Values

Inputs and outputs are what make the record useful. They're also what make it big or sensitive, so they're recorded with care:

- **Large values are cut.** Text over 2,000 characters is cut, with its full length noted. Lists and JSON are cut by size the same way. Images and files are recorded by path or reference, never content.
- **Secrets are never written.** Environment variable values are never logged. Sockets declared `secret=True` (`Input` or `Output`; Get and Set Environment Variable's values) and item lists declared so (`Items`; Run Command's Environment, and the Web nodes' Secret Headers) are recorded as `•••`. Run Command's sudo password is never an input at all: the node names the variable that holds it ([editors/terminal.md](../editors/terminal.md#sudo)). A widget's Password control is hidden wherever its value turns up in the run's records and log entries, not only at its socket ([editors/layout-editor/running-and-rendering.md](../editors/layout-editor/running-and-rendering.md#running)). Otherwise the hint covers only the socket itself. A secret the user links on into other nodes, or into the workflow's results, is shown there, as they wired it.
- **Cached nodes** are recorded as cached, with their outputs, so the record is complete without repeating the work.

## In Info

Info ([editors/info.md](../editors/info.md)) shows the log, and also:

- Changes made by workflows say which: "Added the catalogue “Notes” · by “Tidy Up” › Add Catalogue".
- A run's finished, failed or cancelled entry opens to show **what each node did**: its name, its time (or *cached*), what it changes if it has side effects, and its error. Each node opens to its inputs and outputs. These come from the run; the engine keeps the last 50 runs (`GET /api/runs/{id}/activity`).
- An entry with a traceback opens to show it.
- A run that the user didn't start says what did on its outcome and results: "· from Morning summary (schedule)".
- The same entry again and again shows once with a count ([editors/info.md](../editors/info.md#repeats)).
- Entries the engine marks `notify` (an automation's failures, or every outcome when it says *always*; a task's run that fails) are shown as toasts in every open editor too ([automation/automations.md](../automation/automations.md#runs)).

A chat shows a turn's calls and their nodes ([editors/chat/chat-editor.md](../editors/chat/chat-editor.md#activity)). **Planned:** Info showing an agent's tool calls nested under its node too; filters by source, workflow and failures; successful background runs collapsed to one line, with failures always in full; scrolling back into the files past what the engine keeps in memory.

## Log files

The engine writes to a new **`logs`** location ([deployment/running.md](deployment/running.md#files-and-storage)):

| File | Contents |
|---|---|
| `activity.jsonl` | The activity records, one JSON object per line, for tools and for JIG to read back |
| `security.jsonl` | The [security log](safeguards/automated-attacks.md#the-security-log): sign-ins, new browsers, tokens, signers trusted, the secrets unlocked, one JSON object per line, read back by Info's Security source. Not rotated: rewritten to its newest entries (the bursts kept apart from the rest) once it's past 2 MB, as the engine runs and as it starts. The entries are in neither the activity records nor Info's JIG log; `jig.log` has a line each |
| `jig.log` | A readable engine log: start and stop, runs in one line each, warnings and errors with tracebacks. Also written to standard error, so `docker logs` shows it. A line per request goes to the console (standard output) only while developing (`--reload`), never to `jig.log`, so it doesn't bury the setup code and warnings |

**Rotation** is built in. So nothing outside JIG (no `logrotate`) is needed, and it works the same in Docker:

- A file that reaches the size limit (10 MB by default) is renamed with a number and compressed, and a new one is started (Python's `RotatingFileHandler`, with gzip).
- Old files are removed beyond a count (10 per log) or an age (30 days), whichever comes first.
- The limits are environment variables read when the engine starts. Preferences › File Paths shows the folder, its files' size and each log's limits (`GET /api/logs`).
- **Each log has its own limits.** The activity records are kept longer than the engine log: they're what's looked back on (what ran, what it gave, what changed), while `jig.log` is for what went wrong lately. A busy automation's node records can fill the activity files' count before their age.

| Log | Size (MB) | Old files kept | Days |
|---|---|---|---|
| `activity.jsonl` | `JIG_ACTIVITY_MAX_MB` (10) | `JIG_ACTIVITY_KEEP` (100) | `JIG_ACTIVITY_DAYS` (365) |
| `jig.log` | `JIG_LOG_MAX_MB` (10) | `JIG_LOG_KEEP` (10) | `JIG_LOG_DAYS` (30) |

- **No Clear button.** The record is there so the user can see what happened, including what workflows and agents did. JIG offers no way to erase it, neither in the UI nor to nodes. The files are the user's to delete by hand.
- The age check runs at start-up and on every rotation.

## Nodes

The log is data, so workflows and agents can read it too ([operations/README.md](operations/README.md)):

| Node | Does |
|---|---|
| Log | Writes a message at a level, as nodes do through `ctx.log` |
| Get Activity | Records matching a filter (kind, level, workflow, failures only), newest first, from the current file |

An agent with Get Activity can answer "what ran overnight, and did anything fail?".

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| What's logged | Operator reports and Python output in Info, not saved | Every run, node, tool call and change, with values and causes, saved to rotated files | JIG runs things unattended and lets models act; the user needs to see what happened after the fact |
| Saving what's saved | Ctrl+S writes the file again and reports "Saved" | Nothing is written or recorded, and Ctrl+S says it's already saved | The log is a history of real changes; a save that changes nothing would fill it with entries that say nothing |
| What a save reports | "Saved “file.blend”" | What changed: nodes added and removed, links, values, moves | So the log shows how a workflow got where it is |
| Repeated entries in Info | Each one listed | Folded into one row with a count, opening to each time | Browser consoles' way; a dashboard edited or a schedule firing would otherwise bury everything else |

## Open questions

- **Full values of past runs: not kept** (review Q18). Records keep values cut as [above](#values), and the engine keeps the last 50 runs for Info. That's enough for building a workflow and finding out why one failed. A result worth keeping is saved by the workflow, with a side-effect node, as any result is.
- **Fewer, better entries** (review Q19): built, as [Saves](#saves), Info's [repeats](../editors/info.md#repeats) and the logs' own [limits](#log-files).
