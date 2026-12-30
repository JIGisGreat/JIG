# The engine's messages

> Status: Implemented (`engine/jig/messages.py`, `engine/jig/operations/errors.py`, `app/errors.ts`).

The engine stays English, but what it reports is still shown in the user's language. This page covers how the engine's errors and other text reach the editor as message ids with values, how reasons, kept errors and suggestions are sent, and what isn't translated at all.

## The engine's messages

What the engine reports, an operation's refusal or a run's failure, is translated as a node's name is. Its English is the key, with the context `engine`. So the engine stays English, and the editor translates the message as it's shown.

- **A message id with values.** An error is raised with its English written out and its values named, `Invalid("No workflow {name}", name=key)`, never formatted first: it's a `Said` (`engine/jig/messages.py`).
  - Operations' errors are `Said`s: `NotFound`, `Invalid`, `Unavailable`, `Locked`, `Taken`, `WrongPassphrase`, and for node packs `WrongType` and `Failed` (`engine/jig/operations/errors.py`).
  - So is every module's own: the accounts', mail's, calendars', contacts', the models' connections, the runtimes', packages', the media's, Git's, the database's, the files' and the programs' (`OAuthError`, `MailError`, `ProviderError`, `InstallError`, `PackageError`, `MediaError` and the rest).
  - So is a node's (`NodeError`).
  - Its text is still the English filled in, for the log, for a model reading a tool's error, and for anything else that reads it.
- **Sent beside the English.** A refusal's response has `detail` as before, and `message`, `{id, values}` ([api.md](../api.md)). The editor's `failure()` (`app/errors.ts`) shows `rpt.engine(id, values)`, Blender's `RPT_` for what the engine reports.
  - An error raised with another error's text (`raise Invalid(str(e)) from e`) carries that one's message, if it has one.
  - Where it's raised as another kind whose `said()` is read rather than the chain (a `SourceError` from Git's, a `DownloadError` from that), it's raised with that one's message: `Message.taken(str(e), e.said())`.
- **A run's failure.** A node's error is its message without its class (*No workflow “gone”*, not *Invalid: …*). An error that isn't a message is its type and text, as code's errors read (*RuntimeError: …*), shown as it came.
  - Python's own errors and other programs' words are said in JIG's ([below](#python-and-other-programs-words)).
  - `node_error` and a failed run's `error` send it as `said` beside `message`. A failed pass's adds its `passes`, which the editor adds translated (*…, in pass 2*).
  - The editor shows it through `engineText()`: on the node, in the toast, the queue, a dashboard's widget and a chat's turn.
- **Whole sentences.** A value is a name, a number, or text from elsewhere (a server's answer), never words the code picks. A message that changes by a word is a message of its own. One chosen before it's raised, from a table or passed to the code that raises it, is written out in `msg("…")`, which marks it for the template.
- **What else the engine says.** Some text is kept in the engine rather than raised: a word in a table, a model setting's label and description, an account kind's and its hint, an encoding's name, an archive format's, a runtime's description, a prompt's Text output. It's written `msg("…")` where it's kept, and drawn with `t.engine()` or `tip.engine()`.
  - Text with values is a `Message`, sent as `said` beside its English: a trigger's `said`, an automation's `summary_said`, a task's, an event's and a contact's history entry's `said`, a runtime's, an image model file's, a tool's and the Terminal's `why_said`, and a file's `error_said`.
  - It's shown through `engineText(english, said, t.engine)`: a trigger in words, a change in a history, why a build was chosen, why an image model file can't be run, why a tool can't be used, why the Terminal is off.
- **Words in their place.** A value may be words of the engine's own: a message, a list of them (`Listed`, sent as `{list, or}`, joined as the language joins a list), a day and time (`Dated`, `{date}`), a time of day (`Clocked`, `{time}`, a trigger's “08:00”), or a number (`Numbered`, `{number}`), each written as the language writes one. Each is translated where it goes, so its phrases stay whole. A mail trigger is "when mail comes to the Inbox", then "{mail} of {accounts}", then "{mail} from {senders}". An error given another that's a message as a value carries it the same way.
- **A context.** `contextual("Open", "task")` is sent with `context` and looked up as `engine-task`.
- **Plurals** are the English pair, as the editor's are ([below](#plurals)).
- **Braces are the engine's.** As with a node's text, only a value given fills its `{name}`, and any other brace is as it reads, so an id needs no escaping. A value is text as the English has it: a name in quotes keeps them, and a number isn't formatted for the language. Quoted names are in curly quotes ([below](#python-and-other-programs-words)).
- **In the template.** `python -m jig.i18n` finds, in the engine's source, each `Said` raised with its id written out, each `Message`, and each `msg()`, used by its file (`engine/jig/operations/tasks.py`). A class counts if it derives from `Said`, followed through the modules' imports. One raised with text made elsewhere (a library's) has no catalogue entry, and shows as it came.

### Plurals

A message with a number of things says it in plural forms, as the editor's keys do: `counted("{n} hour", "{n} hours", n=n)` (`engine/jig/messages.py`), or chosen from a table as `plural("every hour", "every {n} hours")`. The singular is its id, and the English is the singular for 1 and the plural otherwise. It's sent with `plural` beside its id, `n` among its values, and the editor looks it up as a plural key, so `n` picks the form by the language's rules, however many it has: French's singular takes 0 and 1. The template has its plural, from `python -m jig.i18n`.

A count's singular keeps `{n}` ("{n} address book", not "1 address book"), so a language whose singular takes other numbers says them. A test's findings (mail folders, calendars, address books, task lists, a connection's models, an MCP server's tools), a trigger's times (2 hours before events start) and what an edit decision list leaves out ("{n} muted strip in V1") are. The exception is a fixed phrase whose English singular has no number ("every hour", "every day"), where the count is never 0 and the singular is only for 1. What's said only to the log, in English, keeps its own wording.

### Python and other programs' words

What failed is said in JIG's words, and what Python or a program said is kept for the log.

- **Python's own errors of working something out** are said in JIG's words instead, their own kept as the error's `detail`, which a failed run's log entry carries (Info's Show details, and the log files): a number too large (`OverflowError`), one divided by zero, not enough memory, and a value that's NaN or infinity (`calls.plain_words`). A script's own `ValueError` keeps its words, which say what its author meant.
- **A program's or library's words** are kept for the log the same way, the message saying what failed in JIG's: FFmpeg's (`media.reason`, its known phrases, such as *moov atom not found*, as *it's cut short or damaged*, the rest without where in FFmpeg each was said or the file's path), a spreadsheet's reader's, and USD's (the first of its errors, a parse error's line and column).
- **Quoted names.** A name or value quoted in a message is in curly quotes, as the rest of JIG's words are (`quoted()`, *input “Image” must be linked*), never Python's `repr` (*'Image'*). The compiler's messages are, and code that still uses `repr` changes as it's touched.

### Reasons, errors and suggestions

What the engine keeps, or sends to be shown later, is a message too, sent beside its English as above.

- **What's wrong with a workflow.** A compile issue is a message, sent as `said` beside its English, and shown on its node and in the Can't run toast. So is why a linked group is missing (`/api/links`' `missing_said`). Several errors are one message, `{error}; {more}`, each translated in its place (`errors_in`, `engine/jig/compiler/plan.py`).
- **Suggestions.** A suggested value's label, detail or heading in the engine's words (a task status's category, Open and Any, a calendar's kind, a shipped default's state) is a `Message` in its source. It's sent as its English, with `label_said`, `detail_said` or `group_said` beside it (`suggest.sent_items`), as an automation's summary is: an import's time is "Imported {date}". A node's name or category (Run Node's, List Nodes') is the nodes' own text, sent with `node`, and drawn through `t.node()`. A source that fails sends its `error_said`.
- **Reasons and kept errors.**
  - Why a target can't run (a task's, a dashboard's, a widget's, an automation's, an agent's behaviour) is sent as `missing` with `missing_said` (`messages.why_missing`).
  - An error kept with what failed is sent as `error` with `error_said` (`said_of`). That's a run that couldn't start (in an automation's runs, and a chat's saved turn), a tool call's, a sync's (mail folders, calendars, address books, task lists), a download's, a runtime's, the database's, and an automation or task list that can't be read, its validator's error a `Wrong`.
  - A test's result (an account's, a connection's) is `message` with `said`.
  - The queue's Went ahead is `reason` with `reason_said`.
  - A node's progress in the engine's words (a zone's Pass 2 of 5, Step 3 of 20, Until 09:00) is `said` beside its `message`.

  The editor shows each through `missingText()` and `errorText()` (`app/errors.ts`).

## What isn't translated

- **What the user made:** names, notes, workflows, chats, a node's own label. Shipped workflows, behaviours and prompts are the user's once installed, and stay as shipped. The built-in themes' names and descriptions stay as shipped too: a theme is named as the user's are, and a copy keeps the name.
- **What a model reads:** tool descriptions, which are the nodes' English descriptions ([ai/tools/nodes-as-tools.md](../../ai/tools/nodes-as-tools.md)), and the shipped prompts, so a model's work doesn't change with the language.
- **The engine's logs**, what an earlier version kept (a chat's failed turn it saved), and a validator's plain `ValueError` (a cron expression's, a widget's or dashboard's id).
- **Other programs' text**, shown as it came where JIG has no words of its own for it: a library's or Python's errors, the database's, a model's.
- **Ids and keys:** socket ids, node types, settings' names, file names, icons' names (Lucide's own, searched in English). Search matches a node's translated name and its English one, so a name from a tutorial still finds it.
- **The docs and the command line.**

Where the editor shows such text among its own, the element is marked `translate="no"`, as HTML has it. So a browser's own translation leaves it too, and the sweep passes over it: Info's messages from the engine, a widget's text, an interface's sockets.
