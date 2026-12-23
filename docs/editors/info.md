# Info

> Status: **Implemented**. The activity log, replacing the results panel, and a container's output.

Everything that happened, newest at the bottom, from the engine and the editor:

- runs starting, finishing, failing or being cancelled (with times and how many nodes were cached), and what started a run when it wasn't the user ("· from Morning summary (schedule)", [automation/triggers.md](../automation/triggers.md#sources));
- **results**: a run's Group Output values by socket name, shown as Preview nodes show them; a viewer run's value;
- compile errors and warnings, node errors (with the node's name) and node messages (`ctx.log`, the Log node);
- every change to the user's data (saves, deletions, assets, catalogues, environment variables, cache clears), saying which workflow and node made it when one did ("· by “Tidy Up” › Add Catalogue");
- the editor's own reports, which are also shown as toasts, as are the outcomes of automations' runs that ask for it ([automation/automations.md](../automation/automations.md#runs)).

A run's finished, failed or cancelled entry opens (the chevron on the right) to show **what each node did**: its time or *cached*, what it changes, its error, and its inputs and outputs. An entry with a traceback opens to show it. The same records, and everything else here, are written to the log files ([architecture/logging.md](../architecture/logging.md)).

After the source, the header's middle has the [search and filter](window/area-header.md#search-and-filter). The search finds messages, nodes and workflows. The filter shows one kind: All, Info, Warnings, Errors or Results, each with its count in a badge of its kind's colour (blue, amber, red, green). The kinds are a bar beside the search, so their counts stay in sight. Unlike the other lists, Info's view option **Filters** starts In the Header; In a Menu puts them in the funnel, for a narrow area (Preferences › Interface for every Info editor, Editor Settings › View for one, or View › Filters in the Header). On the right is clearing the log. View has the same filters and Clear Log, and right-clicking the list shows it.

The list follows new entries while scrolled to the end, and stays at the end when the area is resized. Only scrolling up yourself stops it, never rows changing height as they're drawn. Scrolling back to the end starts it again. Only the entries in view are drawn.

## Sources

The header's middle starts with the **source**: **JIG**, the activity log above; **Security**, the [security log](../architecture/safeguards/automated-attacks.md#the-security-log) (sign-ins, new browsers, tokens, signers trusted, the secrets unlocked), read back across restarts and followed as entries happen (in no other log, and sent only to a signed-in browser), with the same filter and search and no Clear Log, since nothing clears it; or one container's output, listed by name with its state while Docker or Podman can be reached ([Containers](containers/README.md)). View › Source has the same. The source is the area's, kept with the workspace, and an exported workspace leaves it out, as it does the search.

## A container's output

What the container writes, newest at the bottom, each line with its time as Docker gives it, shown as the log's times are. The kinds filter becomes **stdout** and **stderr**, each with its count, and the search finds lines. A line written to stderr is marked with a small *err* in the times' muted ink, never drawn as an error: many programs (Portainer, most Go and Python servers) write all their logging there, so stderr's count has no colour either.

Lines show in the colours the program wrote them in. ANSI's SGR codes are drawn: the sixteen colours (30–37, 90–97), 256 colours and true colour (`38;5`, `38;2`), bold, dim, italic and underline. The sixteen come from the same theme tokens as the [Terminal's](terminal.md), so they read on light and dark themes and follow a palette change. Backgrounds aren't shown, and every other escape (cursor moves, titles, links) and control character but tab is dropped. Each line is read once as it comes (`utils/ansi.ts`): the search, the filter and copying use its plain text, and the 512 KB kept is counted on it.

It's read first from Read Container Logs (the last 5,000 lines, at most about 512 KB of them), then followed as the engine streams it ([Logs](containers/logs-and-console.md#logs)). A line both give is passed over the second time: the same time, stream and text. A line that's only stamped earlier than the latest is never passed over, since Docker stamps stdout and stderr apart. The last 512 KB or so is kept in memory, shared by every area showing the container, the oldest let go and said so at the top. It follows the end, and draws only the lines in view, exactly as the log does. Nothing of it reaches JIG's log or its files.

What becomes of the container is said in place, under its lines: stopped (and followed again when it starts), removed (what it wrote until then kept), or Docker out of reach. A container's **Logs**, on its row's quick actions, its right-click and the Containers sidebar, shows it in this workspace's Info editor used last, else as Preferences › Interface › Open Editors says ([window/editor-types.md](window/editor-types.md#opening-editors)).

## Repeats

Entries one after another that say the same (the same kind, message, node, and who or what did it) show as **one row** with a count badge and the latest time, as browser consoles fold repeats. Its chevron opens it to each time. A run's outcome and its results never fold, since each opens to its own nodes and values. Only the view folds them: they're counted one by one in the filter's badges, and the files keep every record. Folding goes by what's shown, so with a filter or a search on, entries the filter hides don't break a run of repeats.

A save that changes nothing leaves no entry at all, and a workflow's save says what changed ([architecture/logging.md](../architecture/logging.md#saves)).

## Memory

The engine keeps the last 2,000 entries in memory and sends them to the editor over `WS /api/events` ([architecture/api.md](../architecture/api.md)). Python `logging` records from JIG, and warnings and errors from any library, are included.

## Planned

- Agents' tool calls and their approvals under their nodes; filters by source, workflow and failures; successful background runs collapsed; scrolling back into the log files ([architecture/logging.md](../architecture/logging.md#in-info)).
- Blender's Info editor shows the Python for each operator the user ran. The equivalent here would be offering the node for an action the user just took in the UI, to help turn a manual process into a workflow.
