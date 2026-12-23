# Context

> Status: Implemented: history as a graph and branches (`chats/history.py`), the message nodes (`nodes/ai/messages.py`), the context window (`operations/context.py`), summaries kept (`chats/summaries.py`), compaction (the Compact History workflow), Split into Chunks (`chunking.py`, `nodes/text/chunks.py`), chats embedded (`chats/chunks.py`, `operations/chat_chunks.py`), Search Chat History (`chats/search.py`, `nodes/library/chat_search.py`), and the two default behaviours with Chat Context. Review Q7 and Q11.

This page covers what a model is sent each turn, and the history it's built from: chats kept as a graph with branches, summaries linked to what they cover, the nodes that cut and join histories, the window a model runs in, compaction, and search by meaning over chats.

What an agent's model sees is built by its behaviour, which is a workflow ([agents/behaviours.md](agents/behaviours.md)). So context management can be built rather than fixed. JIG ships two behaviours that build it differently ([below](#two-default-behaviours)), from nodes anyone can rearrange. The chat keeps everything that was said; what's sent is the behaviour's choice.

## History as a graph

A chat's messages stay `message` records in the `system` database ([architecture/database/records.md](../architecture/database/records.md#two-databases)), each numbered by its place in the conversation (`seq`). They're linked as a graph:

- **`follows`** edges join each message to the one before it, so the conversation is a tree: an edit or a regenerated reply is a second message following the same one.
- **`summarizes`** edges join a summary to each message (and earlier summary) it covers ([below](#summaries)).
- **A branch** is a `branch` record: its chat, the branch it left (`parent`), the `seq` of its first message (`at`), and `left`, when it stopped being shown. Each message names its branch, and the chat names the one shown (`branch`).
- **Branches are a tree's segments.** A fork splits the branch it's on: what's from the fork on moves to a branch of its own, with the branches that left it. So a branch's children all start just after its last message. The conversation shown is then whole branches, the shown one and its ancestors. It's paged by `seq` in a query per branch, rather than a walk per message.
- **Ids in the history.** Agent Input's History gives each message its `id` (Get Chat's Messages too), and a summary its `summary` ([below](#summaries)). So nodes that cut and join histories know which is which. When a turn ends, the chat saves the History's replies and tool results that have no id: what the turn added. No model is sent the ids or the `summary` key.

Chats from before history was a graph get their edges and a branch each as the engine starts, once. A backup carries a chat's branches, which get new ids as they're restored.

## Branches

Editing an earlier message, or regenerating a reply, starts a new branch beside the old one rather than deleting it (Q11), as Open WebUI keeps them ([editors/chat/chat-editor.md](../editors/chat/chat-editor.md#branches)).

- **Versions.** An edit is a version of the message, on a branch beside the old one. A regenerated reply is a version of the reply, the user's message kept. A message with others beside it lists their branches, its own among them (`versions`), and shows `‹ 2 / 3 ›`.
- **Switching.** The arrows show another version (Update Chat's `branch`), with what followed it when it was last shown. A branch that has others leaving it shows the one shown last. The branch shown is what the next turn's History is.
- **Kept a while.** A branch not shown is kept for **Keep Old Branches** (Preferences › AI › Agents, `JIG_KEEP_BRANCHES` in days): 30 by default, or at 0 until the chat is deleted. Its time starts when it stops being shown, and showing it again stops it. The edit box says so as the user edits ("The old version is kept for 30 days").
- **The sweep** is a default automation, **Clear Old Branches**, run at start-up and each night at 1:00. It runs a default workflow on the Clear Old Branches node, as Clear Temporary Chats does ([agents/chats.md](agents/chats.md#temporary-chats)). A branch is deleted with what's only on it: its messages and their edges, its summaries and its messages' chunks. A branch that a kept branch leaves is kept with it, so what that one follows stays.

## Summaries

A summary stands for the messages before it, so a long chat can go on without sending them all.

- **In a history** a summary is an entry `{"role": "user", "content": "…", "summary": {"covers": [ids]}}`, made by Summary Message ([below](#message-nodes)) from a text and the history it covers. It's sent as a user message, since many models refuse or ignore a system message in mid-conversation. The content says it's a summary of the conversation so far.
- **Kept by the chat.** A summary without an id, in the History an Agent Output gives, is saved when a turn succeeds, as its replies are. It's saved as a `summary` record with its text and the ids it covers, and a `summarizes` edge to each. One covering none of the chat's messages or summaries has no place and isn't kept. Outside a chat (Send to Agent with none, a workflow) nothing is kept.
- **Placed** after the last message it covers, on that message's branch. An edit or a regenerated reply after that message keeps it, since both versions follow what it covers. One at or before that message leaves it with the old version, which a fork's split carries it to. Clearing a branch clears its summaries, and deleting the chat clears all of them, their chunks with them. A backup carries them, restored covering what they covered.
- **In the next turn's History** it's where it was placed, with its id (Get Chat's Messages too), so the messages after it are the ones it doesn't cover. A newer summary covers the older one and what followed, and supersedes it.
- **Shown** in the chat as a line between messages, "Earlier messages summarized", which unfolds to the summary ([editors/chat/chat-editor.md](../editors/chat/chat-editor.md#summaries)). The chat's messages stay as they were. A summary changes what's sent, not what's kept. Regenerate answers the user's last message, never a summary, and Export as Markdown leaves summaries out.

## Message nodes

The AI category has Message (append one) and Last Message. Under **AI › History** are the nodes that build and cut histories, so a behaviour can choose what's sent:

| Node | Does |
|---|---|
| **Join Messages** | Histories → History: joined in their links' order, a message already in it (by id) left out; one without an id is always kept |
| **Split History** | History, Split, Keep → Older, Recent, Summary. Split is Last Messages, Last Tokens, At the Last Summary (Recent starting with it) or After the Last Summary (Older ending with it), all of it Recent with none; it cuts only before a user's message, so a tool call is never parted from its result, keeping more than Keep rather than less. Summary is the last summary in Older and Recent, as a history of one, or empty |
| **Count Tokens** | History, System Prompt, Tools, Skills → Tokens: the estimate the Agent node checks against the window ([models/replies-and-embeddings.md](models/replies-and-embeddings.md#context-length)), pictures counted too, at 1,500 each |
| **History to Text** | History, Tool Traffic (off) → Text: each message under its role's name (`User: …`, a summary under `Summary`), pictures noted as `(2 pictures)`, for a summarizer's prompt. With Tool Traffic, the calls (`Called look with {…}`) and their results (`Tool (look): …`) |
| **Summary Message** | Text, Covers → History: a summary of Covers' messages, as one entry starting "A summary of the conversation so far:", covering those with ids ([above](#summaries)) |
| **Context Window** | Model, Context Length → Window, From ([below](#the-context-window)) |

A history converts to JSON and back, so the list nodes work on one too. JSON becomes a history if it's a list of messages, each with a role, or one message alone. Anything else stops the run.

## The context window

How much a model sees at once: what compaction measures against, and what the model must run with.

- **Context Window** (under AI › History) gives, in order:
  1. the Context Length, if it's set;
  2. at 0, what fits on this machine, for a connection that loads models here (JIG's own, an Ollama here with a GPU). That's the context the model runs with, or would be loaded with now: the most that fits on the GPU beside its weights, counting what could be unloaded, and its own memory, as free ([models/runtime.md](models/runtime.md#loading-by-demand));
  3. else the window the runtime said it used last ([models/replies-and-embeddings.md](models/replies-and-embeddings.md#context-length));
  4. else the model's trained context.

  **From** says which (`set`, `fits`, `runtime`, `trained`), and the Window is 0 when none is known.
- **The model runs with it.** At 0, JIG's runtime loads a model with what fits. An Ollama on this machine is sent it too, as `num_ctx` on every call (Ollama reloads a model sent another). So the window compaction measured is the one Ollama runs, rather than Ollama's own default of a few thousand tokens, which cuts a prompt's start without a word. Once loaded with what fits, a model keeps it, so a call that sets none doesn't reload it. A context a call set is replaced by what fits at the next call that sets none.
- **No 32k ceiling.** What fits was once held to 32k so a second model had room. Loading by demand already unloads the idle model when another needs it. **Context When Not Set** (Preferences › AI › Loading, `JIG_DEFAULT_CONTEXT`) is 0 by default: the most that fits, up to the trained context and at least 4k. It can be a number, for anyone who'd keep room free. A bigger window costs memory while loaded, and long prompts are slower and weaken a model; compaction keeps what's sent down.
- **New settings choose again.** A model of JIG's restarted for changed settings is loaded with what fits then, since its settings change what fits. One loaded with a context a call set keeps it.
- **The default behaviour** sets Context Length to 0 (it was 30,000), so the window is what fits.

## Compaction

**Compact History** (`default-compact-history`) is a workflow asset in *AI › Context*, a group anyone can open and change. It takes History, Model, Context Length, System Prompt, Tools, Skills, Threshold (0.75) and Keep (0.25), and gives a History. Its steps:

1. **Split History** at the last summary: what's after it, with it, is all that's counted or sent.
2. **Context Window** and **Count Tokens**, with the system prompt, tools and skills. Past Threshold of the window, it compacts. Under it, or with a window that can't be told (0), the history goes on as it is. The compacting is behind a Switch, so the summarizer runs only when it's needed ([graph/execution/running.md](../graph/execution/running.md#lazy-inputs)).
3. **Split History** by Last Tokens, keeping Keep of the window as it is: at least that, from the user's message it starts at. With nothing older, there's nothing to compact.
4. **History to Text** of the older part, summarized by the **Chat** node with the **Summarize Conversation** prompt (in *AI › Context* too) on the Model, the agent's in the Default Behaviour. An earlier summary is in the older part, under `Summary`, so the new one folds it in.
5. **Summary Message** over the older part, then **Join Messages** with the recent part: the history sent, which the Agent Output's History gives back with the summary in it, for the chat to keep ([above](#summaries)).

The rest of the window, a quarter by default, is room for the user's message, the reply and the turn's tool results. The message isn't counted, so one long enough to fill that room fails as it would without compaction.

## Search by meaning

Chats are found by what was said, not only its words.

- **Split into Chunks** (`text.chunk`, Text): Text, Size (512 tokens), Overlap (64) → Chunks, a JSON list. It's needed because Embed embeds only the start of a longer text ([models/replies-and-embeddings.md](models/replies-and-embeddings.md#embeddings)). Tokens are counted as Count Tokens counts them, about four characters each. A text is cut at paragraphs where it can, then lines, sentences and words, and between characters only in a word longer than a chunk. Each chunk after the first starts with up to Overlap tokens of the one before, from the coarsest boundary in that much, so a sentence cut between two is whole in one. Overlap is held to half the Size. A chunk ending in a word longer than it carries nothing over, rather than part of the word.
- **Embedded as they're saved.** When a turn is saved, its user's message and reply are split into chunks (as Split into Chunks makes them by default). They're embedded in the background with the embedding model an empty field uses. Each chunk is a `message_chunk` record in `system`, with its chat, text, place in the message, the model, and a `chunk_of` edge to its message. The vector is in a field for its dimensions (`v768`), with an HNSW index of its own.

  A message saved without a turn (Append to Chat's, or an automation's or task's question and reply posted in a chat) is embedded the same way, as is a [summary](#summaries) the turn keeps, its chunks in the same table. Tool traffic and temporary chats aren't embedded. A message or summary keeps the model it was embedded with, and its chunks are deleted with it, its branch or its chat.
- **The rest while idle.** Chats from before, their summaries too, and messages embedded with another model after the default changes (their chunks replaced), are embedded eight at a time while no run or turn is going. They're looked for when the engine starts, within a minute of the default changing, after chats are restored from a backup or a temporary chat is kept, and after a failure. They aren't looked for after each turn, whose messages are read by their ids, so a turn costs the same however many chats there are. JIG's own model isn't downloaded for this: chats wait until it's there, downloaded by Embed or a search. A failure is said once in the log and tried again later. JIG's docs come after ([editors/docs.md](../editors/docs.md#search)). JIG's embedding worker runs on the CPU when the GPU has no room, so it never unloads a chat model ([models/runtime.md](models/runtime.md#loading-by-demand)).
- **Search Chat History** (`chats.search`, `GET /api/chats/search`) takes Query, By (Words, Meaning, Both), Scope (Chat, An Agent's Chats, All Chats), Chat or Agent as Scope says, Limit (5) and Around (1). Chat and Agent are each “this” by default: the chat a turn is in, or its agent, as the other chat nodes take it. It gives Found (messages, each with its chat, and its cosine distance when found by meaning) and Chats (best first).
  - **Words** finds messages and summaries with every word, newest first.
  - **Meaning** finds the nearest chunks embedded with the embedding model, downloading JIG's own if it must.
  - **Both** joins the two by reciprocal rank, so one found both ways comes first.

  Around brings each found message's neighbours along its `follows` edges, past tool traffic, so a hit comes with what it answered. A summary found is as the chat shows it ([below](#summaries)), alone, as it stands for what came before.
- **What's searched** is what the user and agent said, and the summaries kept, on the conversation shown. Not searched: tool traffic, an earlier version of a message, a temporary chat unless it's the chat searched, and, in a chat's turn, the message it answers, which the model is sent anyway. **Leave Out**'s messages and summaries (JSON: messages, or their ids), such as the history a model is already sent, aren't found or brought along either. An empty Chat finds nothing, and Words looks for a long query's first 32 different words.
- **The Chats editor's search** lists chats found by meaning after those found by words, once the embedding model has answered. It lists those within a cosine distance of 0.45, and none until the model is there, since this search doesn't download it ([editors/chat/chats-list.md](../editors/chat/chats-list.md)).

## Two default behaviours

New › Behaviour and new agents start on the first; the second is picked in an agent's Behaviour ([editors/agents.md](../editors/agents.md#body)).

- **Default Behaviour** (`default-behaviour`): Agent Input's History goes through **Compact History** into the Agent. The Agent has the agent's model, Context Length, skills, system prompt and tools, and **Agent Memory**'s. **Name Chat** on its Group Output names the chat after the first reply ([agents/agents.md](agents/agents.md#default-content)). The usual case: everything since the last summary, compacted once it nears the window.
- **Dynamic Context** (`default-dynamic-context`): each turn's context is built afresh (Q7). It has Compact History as the default does, but at six tenths of the window, leaving room for what's found. Then comes **Chat Context**, with the message as its Query and Agent Input's Chat. Agent Memory and Name Chat are as in the default.
- **Chat Context** (`default-chat-context`), a workflow asset in *AI › Context*, runs **Search Chat History** in the Chat by Both for the Query, Limit 3 and Around 1. Its Leave Out is the History it's given, so it finds what the summary lost or what's before an earlier one. What it finds goes in as one user's message, **History to Text** under "Earlier in this conversation:". It goes after the summary (**Split History** after it, then **Join Messages**) and before the recent messages. Nothing goes in when nothing's found. The chat doesn't keep it. What's found isn't counted against the window, which Limit and Around keep small. It embeds the Query with the default embedding model, downloading JIG's own if it must, as Recall does.

## Departures

Blender has no chats; this follows Open WebUI's branches ([editors/chat/README.md](../editors/chat/README.md#departures-from-open-webui)) and, for compaction, what coding agents do, a summary in place of older turns.

| What | Open WebUI | JIG | Why |
|---|---|---|---|
| Old branches | Kept for good | Swept 30 days after they stop being shown, or kept until the chat is deleted (Keep Old Branches) | An edit is usually a correction, and a chat edited often fills with versions nobody returns to |
| Long chats | Sent whole until the model's window cuts them | Compacted by the behaviour, the summary kept and shown | A cut drops the start silently; a summary keeps its gist, and the user sees what was sent |
