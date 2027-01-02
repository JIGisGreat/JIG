# The AI nodes

> Status: Implemented (`nodes/ai/`).

This page covers the nodes that use a model: Chat, Agent and the rest, the **Options** they send, and the **model profiles** that keep a model's settings for each use.

Every AI node reaches its model through the connection its [model value](connections.md#the-model-value) names, of any kind ([Connections](connections.md)). The AI nodes were once Ollama's (`ollama.*`); documents with those are migrated as they're read ([graph/model.md](../../graph/model.md#versions-and-migration)).

- **Chat** (`ai.chat`): Model (a [model value](connections.md#the-model-value), empty for the default chat model), Profile ([below](#model-profiles)), System Prompt, Prompt, History (`messages`), Thinking (a toggle, off by default because thinking is slow; turning it on for a model that can't think answers without it), Seed (0 = random; the reply is still cached), Format and Schema ([JSON replies](replies-and-embeddings.md#json-replies)), and [Options](#options). Format and Schema are folded in its **Output Format** panel and Seed and Options in **Advanced** ([panels](../../graph/nodes/menus-and-panels.md#panels)); Thinking is outside them, and Options is in Advanced, its items and Add Option, as Agent's. Outputs the response, its JSON (while Format asks for JSON), the model's thinking, and the history with the prompt and response appended. Tokens stream onto the node while it runs; cancelling the run stops generation.
- **Agent** (`ai.agent`): a model that calls tools, in a loop, until it answers ([agents/behaviours.md](../agents/behaviours.md)), with the same Profile, Format and Options. The service takes the tools' schemas and returns tool calls; a model that can't use tools says so.
- **Message** (`ai.message`): appends a message with a role to a history, for building conversations by hand. **Last Message** (`ai.last_message`) takes the last one out. The nodes that join, cut, count and summarize histories are under AI › History ([context.md](../context.md#message-nodes)).
- **Format String** ([graph/nodes/item-lists.md](../../graph/nodes/item-lists.md)) is the prompt template.
- Replies are cached ([graph/execution/caching-and-live-runs.md](../../graph/execution/caching-and-live-runs.md#caching)): running again with the same model, prompts and settings reuses the reply. Change the seed, clear the node's cached result, or Run Fresh for a new one. Runs outside the node editor (automations, chats) never reuse replies.
- **List Models** (`ai.list_models`): every connection's models, or one Connection's (its id; empty for all), of a Kind (empty for every kind): each one's value, name, connection, kinds, and what its service says of its size, parameters, quantization and when it changed, and for JIG's own whether its llama.cpp loads it (`loads`) (null where it doesn't). A connection that can't be listed is left out, unless it's the one named. Values lists their model values, for a model input.
- **Loaded Models** (`ai.loaded_models`, `GET /api/models/loaded`): those loaded now by every connection that loads models (Ollama's, JIG's own), or one Connection's, with their memory, how much is in VRAM, their context and when they're unloaded. The node fails when the Connection named, or every one asked, can't say; the API, which the editor reads as each window opens, doesn't: it answers with the models known and lists each connection that couldn't say in `unreachable`, with why.
- **Load Model** and **Unload Model** (`ai.load_model`, `ai.unload_model`, `POST /api/models/load` and `/unload`): load a model now, so the run that needs it doesn't wait, or give its memory back. Ollama loads and unloads it (`keep_alive: 0`); JIG's own runtime starts and stops its [worker](runtime.md#workers). An online service's can't, and says so.
- **Model Info** (`ai.model_info`, `GET /api/models/info`): one model's details and what it costs to run: its connection and the connection's kind, size, parameters, quantization, capabilities, trained context, whether it's loaded and where, the KV cache per token of context, and, when its connection runs on this machine, the GPU's memory and the largest context that fits beside it, and for one of JIG's where it came from ([Where a model came from](model-store.md#where-a-model-came-from)), your [notes](model-store.md#notes), and whether its llama.cpp [loads it](runtime.md#installed-from-preferences) (`loads`, and `image` for an image model's file). A model on an online service has only what its list says; the rest is null. The Agents editor's sidebar shows these ([editors/agents.md](../../editors/agents.md#sidebar-n)), where the estimate is explained.
- **Model Connection** (`ai.model_connection`, `GET /api/models/connection`): the connection a Model value is on, as a run finds it ([The model value](connections.md#the-model-value)), without asking the model anything: a value naming its connection, a bare name as whichever connection has it, or an empty one as the default of its Kind (chat, embedding, vision or image), which the Model field's picker follows too ([graph/nodes/menus-and-panels.md](../../graph/nodes/menus-and-panels.md#a-model-kind-from-a-menu)). Outputs the Connection (its id, name, kind and the kind's label), Found, and its ID and Name, all empty when none is found, which isn't an error. An image model is one a connection offers (OpenAI's): JIG's own [image model files](image-runtime.md#image-model-files) aren't model values, so they're not listed or found here, and [Image Model Info](image-runtime.md#image-model-info) says what one is. The editor asks the same to dim the [options](#options) a connection doesn't send.

## Options

A model takes many settings, and each service a different set, so Chat's and Agent's are an **Options** field list ([graph/nodes/item-lists.md](../../graph/nodes/item-lists.md#field-lists)): **Add Option** under the node offers them, each a socket once picked, so a node shows only what it sets. An option not picked isn't sent, and the model's own default applies. An integer option at 0 isn't sent either, as before.

| Option | What it does | Ollama | JIG | OpenAI-compatible | Anthropic | Google |
|---|---|---|---|---|---|---|
| **Temperature** | How varied the reply is (0.8) | ✓ | ✓ | ✓ | | ✓ |
| **Top P**, **Top K**, **Min P** | Which next words it chooses among | ✓ | ✓ | Top P | | Top P, Top K |
| **Max Tokens** | The reply's length at most (0: no limit, or Anthropic's 64,000) | ✓ | ✓ | ✓ | ✓ | ✓ |
| **Context Length** | The window it runs in ([Context length](replies-and-embeddings.md#context-length)) | ✓ | ✓ | | | |
| **Stop** | Text that ends the reply, one per line | ✓ | ✓ | ✓ | ✓ | ✓ |
| **Repeat Penalty** | Less of the words it just wrote (1.0 is none) | ✓ | ✓ | | | |
| **Repeat Window** | How far back Repeat Penalty looks, in tokens (0 for none) | ✓ | ✓ | | | |
| **Presence Penalty**, **Frequency Penalty** | Less of words already used, at all or by how often | ✓ | ✓ | ✓ | | ✓ |
| **Typical P**, **Top N Sigma** | More ways to choose among the next words; Ollama deprecates Typical P, so it isn't sent there | | ✓ | | | |
| **XTC Probability**, **XTC Threshold** | Now and then leaves out the likeliest words, for less predictable writing | | ✓ | | | |
| **DRY Multiplier**, **Base**, **Allowed Length**, **Window** | Less of whole phrases repeated | | ✓ | | | |
| **Mirostat**, **Tau**, **Eta** | Keeps the reply's surprise near Tau, in place of the other choosers | | ✓ | | | |
| **Dynamic Temperature**, **Exponent** | The temperature lower where the model is sure, higher where it isn't | | ✓ | | | |
| **Grammar** | A GBNF grammar the reply must follow; not with tools, which llama.cpp refuses, nor with a JSON [Format](replies-and-embeddings.md#json-replies) | | ✓ | | | |
| **Logit Bias** | Words made likelier or less likely, one per line: `hello: -2`, or `never` | | ✓ | | | |
| **Effort** | How much a reasoning model thinks: Low, Medium, High | With Thinking on (gpt-oss) | To its template (gpt-oss) | `reasoning_effort` | `effort` | |

Seed, a socket of its own, is sent by all but Anthropic. A model that refuses one it doesn't take is asked again without it, saying nothing: an OpenAI reasoning model's temperature, a Claude model without effort.

**One a connection won't send is dimmed**, wherever it's given: on the node and its Node tab, and in the Agents editor's Model section. Its value stays, so nothing is lost when the model changes back, and its tooltip says why (*Anthropic doesn't use Temperature*). Add Option lists them last, under the connection's name, so picking one that does nothing isn't a surprise. The node knows the connection from its Model while that isn't linked, asking the engine to find it as a run does (`GET /api/models/connection`): the connection it names, the default's, or the one listing a bare name. Each input says which kinds of connection use it ([graph/nodes/menus-and-panels.md](../../graph/nodes/menus-and-panels.md#inputs-a-connection-uses)).

## Model profiles

A model's makers often publish settings for each use (thinking, coding, writing), and a profile keeps them, so a node or an agent picks *Qwen Thinking* rather than setting five options by hand each time. Preferences › AI › **Model Profiles** has a menu of the profiles to edit one, and **New**. A profile has:

- a **Name** and a **Description**;
- the **Models** it's for, model values as a model field picks them (`ollama:qwen3:8b`, or a bare name for whichever connection has it); with none, it's for every model;
- under **Add Option**, any of the [options](#options) Chat's and Agent's Add Option offers, each set to a value. The list is the nodes' own (`nodes/ai/options.py`), served beside the profiles (`GET /api/models/profiles`' `options`, as `/api/nodes` describes them), so Preferences draws each with the node's widget and a new option is offered in both at once. Values are held to the option's type, limits and choices.

**Picking one.** Chat and the Agent node have a **Profile** input, after Model: a menu of the profiles for the node's Model, as the engine matches them (`GET /api/suggest/model_profiles?by=<model>`, [graph/nodes/input-widgets.md](../../graph/nodes/input-widgets.md#suggested-values)), every profile while Model is linked; empty is None, the model's own settings. It's a socket like any other, holding the profile's **id**, made once from its first name and kept through renames, so renaming one changes nothing that uses it. An agent picks one in the Agents editor ([editors/agents.md](../../editors/agents.md#body)), as Agent Input's Profile, which the behaviours link to their Agent node ([graph/model.md](../../graph/model.md#versions-and-migration), version 15), so it's set without editing the Default Behaviours.

**What's sent.** An option added on the node wins over the profile's, and the profile's over the model's defaults: the node's picked options are laid over the profile's, and an option neither sets isn't sent. An agent's Temperature and Context Length reach its Agent node as options, so they'd always win; an agent that hasn't set its own takes its profile's instead (`Operations.agent_values`), and the Agents editor shows the profile's value in the field until one is typed.

**When it doesn't apply.** A profile that's been deleted, or isn't for the model the node runs with (the model changed, the default chat model changed, or a vision model stood in for pictures), isn't used: the node runs with the model's own settings and its own options, and says why in a warning on the node and in the log. The menus name it (*A profile that's gone*, *Qwen Thinking (not for this model)*) rather than dropping it. A profile is matched with the model a node resolves, connection and name, a bare name in a profile matching it on any connection, `qwen3` matching `qwen3:latest` as Ollama names them.

**Cached replies.** A reply made with a profile isn't reused once the profile changes: what it holds is part of Chat's cache key ([graph/execution/caching-and-live-runs.md](../../graph/execution/caching-and-live-runs.md#caching)).

**Where they're kept.** In `settings.json`, under `model_profiles`, beside the connections and the default models they're about, as MCP servers are: a profile is how this machine's models are tuned, picked by id, rather than something shared, so it isn't an asset and isn't in packages or backups; a workflow carried to another JIG names a profile that isn't there, and runs without it, saying so. They're the same in every project, and Delete Everything clears them.

**Nodes** (AI › Models): **List Model Profiles** (only those for a Model when one's given, and Options, the ids a profile can set), **Create Model Profile**, **Update Model Profile** (Changes, or fields picked) and **Delete Model Profile**, the operations Preferences uses (`GET`, `POST /api/models/profiles`, `PATCH`, `DELETE /api/models/profiles/{id}`).
