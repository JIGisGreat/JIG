# Agents

> Status: **Implemented** (`src/lib/editors/agents/`, editor type id `agents`). An editor for agents ([ai/agents/agents.md](../ai/agents/agents.md)): the list of agents, one agent's settings, and what its model costs to run. An agent's settings are edited here and nowhere else. The Resource Manager's Open and the Chat editor's Edit Agent show an agent here.

Blender has nothing to copy for agents. So the Agents, Skills and Prompts editors follow **Open WebUI's Workspace**: its Models, Tools and Prompts ([window/editor-types.md](window/editor-types.md)).

## Header

- **On the left:** the Agent and View menus.
- **In the middle:** the [selector](window/area-header.md#the-data-block-selector). Its browser lists every agent ([window/area-header.md](window/area-header.md#browsers): New Agent, Recent for the last saved, All by catalogue, Assets), a second way to switch beside the list. Then the agent's name, which you edit to rename it, and New.
- **On the right:** the header says Saved instead of having Save, because an agent is a record, saved as it changes. Then the list and sidebar toggles.

## List (T)

The list shows every agent as a row (`AgentRow.svelte`):

- its **avatar** (its picture, or its icon);
- its **name**;
- the start of its **description** (or greeting);
- its **model**, or *Default* when it uses the default chat model;
- a **green dot while its model is loaded** and ready, as Open WebUI shows it. The model can be loaded by JIG or by a provider that loads its own (Ollama). Nothing shows when it isn't loaded. While a list is shown, loaded models are read from every such connection every 10 seconds (`GET /api/models/loaded`).

At the top are a search field (over name, description and model), New Folder and New Agent. Agents are filed in **folders**, which are catalogues ([library/assets.md](../library/assets.md#folders)).

- **Click** an agent to edit it. Up and Down move through the list. Double-click starts a chat with it.
- **Right-click** (or the Agent menu) offers:
  - **Chat with It**: a new chat with it, shown in this workspace's Chat editor; in a workspace without one (the Agents workspace), the window goes to the Chat workspace and shows it there, rather than popping a Chat editor up over the agent;
  - **Pin in Chats:** at the top of the Chats list, to start a chat in a click;
  - **Duplicate:** its pictures are copied too;
  - **Move to Folder**;
  - **Mark as Asset** or **Clear Asset:** whether it's offered as a tool to other agents ([library/assets.md](../library/assets.md#kinds));
  - **Add to** and **Remove from:** a project or collection ([library/projects.md](../library/projects.md#collections));
  - **Delete** (X): its chats stay, and undo brings it back with its pictures.
- **The same row** is used for an agent in the Chat editor's sidebar and for pinned agents in the Chats list ([chat/chats-list.md](chat/chats-list.md)). Chats' rows are drawn like it.

## Body

The body is the selected agent's settings, as a page-wide form ([window/forms.md](window/forms.md#forms)): labels above the fields, and each section's description under its header. It sits on a panel, as the toolbar and sidebar do when they overlap (Preferences › Interface's **Opacity** and **Blur**, [window/toolbar-and-sidebar.md](window/toolbar-and-sidebar.md#overlap-and-sides)), so it reads over the background behind it. Typing is saved once it settles, and every change is an undo step.

- **Name**, **Icon** and its colour, and **Description**.
  - The icon shows when the agent has no picture, and where a picture doesn't fit. It's chosen in the Icon dialog ([window/forms.md](window/forms.md#icons)).
  - The description is shown in lists. It's also what another agent reads when this one is offered as a tool.
- **Avatar:** a picture, chosen in the file dialog from the files or the images kept as resources ([file-browser/file-dialog.md](file-browser/file-dialog.md)). Files can also be dropped there from the computer to upload them. PNG, JPEG, GIF or WebP, up to 20 MB.
- **Chat:**
  - the **Greeting** that opens a new chat;
  - the **Voice** its replies are [read aloud](chat/composer.md#reading-aloud) in, one of Speak Text's (Default is Easton), with **Try** to hear its greeting in it;
  - a **Background** picture shown behind its chats, with its own **Dim** and **Blur**: half dimmed and sharp until set. These are the controls the area's background has ([chat/chat-editor.md](chat/chat-editor.md)); Dim and Blur belong to their picture.

  The editor draws the selected agent's background behind itself, as its chats show it, with the area's effect over it. So Dim and Blur are seen as they're set. An agent without a background shows the area's.
- **Model:**
  - the model. Under it, a warning when the model the agent will use (its own, or else the default chat model) says it can't use tools (Model Info's capabilities): the agent can only talk, and its tools are never called. With no model and no default, it says to choose one that can, or set a default in Preferences › AI;
  - its **Profile**: None, or one of the [model profiles](../ai/models/nodes.md#model-profiles) for its model. A profile that's gone, or isn't for this model now, is named so and isn't used;
  - the **Behaviour**, with Open;
  - the **System Prompt** (below);
  - how the model runs: **Max Steps**, **Temperature**, **Context Length** and **Thinking**, as many to a row as fit, filling it. Temperature and Context Length show the profile's value until the agent sets its own, which then wins. An option the model's connection doesn't send is greyed out, its value kept, and its tooltip says why ([ai/models/nodes.md](../ai/models/nodes.md#options)).
- **System Prompt** is a menu: **Written Here**, with the text under it, or any prompt asset ([ai/prompts.md](../ai/prompts.md)), searched by name.
  - A prompt's **variables** are fields under the menu, as many to a row as fit, filling it. Each has its type's control and shows the prompt's default until it's set. So one prompt serves many agents, each with values of its own.
  - The agent keeps only the values set (`prompt_variables`, by the variable's id, so renaming one in the prompt keeps its value). A value set back to the default isn't kept. The rest follow the prompt's defaults when they change. Values are kept when another prompt is chosen, and come back with it.
  - The prompt is filled in with the values every turn, so the agent follows the saved prompt. Under the fields the form shows the prompt as it's sent, dimmed and read-only; typing there points to where it's changed. Open beside the menu changes it in the Prompts editor.
  - The text written here is kept, so Written Here brings it back.
  - A prompt that's been deleted is named as gone. The agent's chats can't run until another is chosen, as with a behaviour that's gone.
- **Tools:** first **Approval**: how the tools set to Default ask before a call that changes things. Default there means Preferences' setting. Then the tool picker, where each tool's own Ask wins ([ai/tools/approving.md](../ai/tools/approving.md)).
- **Skills**, and the behaviour's own inputs as **Other Settings**, drawn with the same widgets as a group instance's ([ai/agents/agents.md](../ai/agents/agents.md)). The behaviour's own outputs are listed as **Other Outputs**, with their types: what each turn gives besides the reply.
- **Notes:** anything else the user keeps with the agent, as Blender's custom properties. Each has a name, a kind (Text, Number or Link) and a value, added and removed freely. A link has a button that opens it in a new tab. Agents don't read notes: a behaviour has its own inputs, and couldn't know what an arbitrary note means (review Q10). So notes are the user's, and named for it.

### Pictures

Pictures are copied into the agent's own folder, `data/agents/<id>/`, beside its `<id>.json`. So they stay with the agent whatever happens to the file picked.

- A copy is named by its content (`avatar-<hash>.png`), so a name always means the same picture. Undo shows the earlier one, which is still in the folder.
- A deleted agent's folder is kept in `data/agents/.deleted/`, so undoing the delete brings its pictures back.
- Both are cleared when the engine starts, since the undo history doesn't outlive the editor ([window/saving-and-undo.md](window/saving-and-undo.md#undo)). Pictures no agent shows are removed then.

## Sidebar (N)

The sidebar shows what the agent costs to run. It's read from its model's connection (`GET /api/models/info`), and read again every 10 seconds while shown.

- **Model:** one line with a status icon, the model and its connection, or that there's none or it can't be reached. Then its parameters and quantization, family, size on disk, the context length it was trained for, and its capabilities.
  - A model without `tools` is flagged: the agent can only talk.
  - One of JIG's models says where it came from, with a link to its page, its licence, base model and description ([ai/models/model-store.md](../ai/models/model-store.md#where-a-model-came-from)). It also shows your notes on it, written on its card in Preferences ([ai/models/model-store.md](../ai/models/model-store.md#notes)).
- **Loaded** (with the green dot) or **Not loaded:** how much of the model is in VRAM and how much in system memory, its context, and when it's unloaded. The part in system memory is flagged, because it runs on the CPU.
- **Every call:** what's sent before the conversation each time the agent is called, roughly in tokens (four characters a token). That's the system prompt, the tools' schemas, and the skills' list with the load-skill tool (`GET /api/agents/<id>/size`).
- **Context memory:** the cache's type, what each 1,000 tokens of context takes, a sliding window's fixed share, and the whole trained context.
  - Only layers that keep a KV cache count. Layers without KV heads (linear attention, convolutions, as in Qwen 3.5 and LFM2) keep none.
  - Sliding-window layers (Gemma) keep only their window, plus the micro-batch past it: 512 tokens unless a JIG model's settings say otherwise.
  - The per-layer figures come from `/api/show` with `verbose`, which also sends the tokenizer (megabytes). So they're asked for once per model version (by digest) and kept while the engine runs.

At its bottom is the **Asset** section every sidebar has: Mark as Asset, or the asset metadata (catalogue, tags, author, licence, copyright; the description is in the agent's form) and Clear Asset ([library/assets.md](../library/assets.md#assets)).

### Fits on this machine

The sidebar gives the largest context that fits in the GPU's memory beside the model, or says that its whole context does. Then comes a bar of the GPU's memory:

- in segments that add up to its total: Other Programs, Other Models (while any are loaded), This Model, and Free;
- This Model is the model's memory once it's loaded, in green, and its weights on the GPU before;
- each segment's size is written in it where it fits;
- under the bar, a legend of the segments' colours and sizes, and the Total.

After the bar come the GPU and system memory.

- **The estimate** is the GPU's total, less what other programs use now, the model's weights on the GPU, the sliding window and some working memory (512 MB), divided by the memory per token on the GPU.
  - An Ollama model is counted whole, at its default f16. `OLLAMA_KV_CACHE_TYPE` on the server can halve it, which can't be seen from here.
  - One of JIG's models is counted with its settings ([models/model-settings.md](../ai/models/model-settings.md#estimates)).
  - Other models not in use count as free, since [loading by demand](../ai/models/runtime.md#loading-by-demand) unloads them to make room.
  - A model whose weights alone don't fit is flagged.
  - Other programs can't be unloaded by JIG. When they cost the model its whole context, or more than a tenth of the context it would have with the GPU to itself, a note in the info colour gives that context, while the model isn't loaded.
  - Losing room for its weights is a warning: part of the model would run on the CPU.
- **On the CPU:** what a JIG model's settings keep there is counted against system memory, and a note says when that limits the context.
  - Past the GPU's end, the bar shows in a colour of its own what of the model is In System Memory. Once it's loaded, that's what its settings keep there at the context it loaded with (of an Ollama model, what isn't in VRAM). Before, it's the weights its settings keep on the CPU and those that don't fit on the GPU.
  - A model without a GPU, or with none of it on the GPU, is counted in system memory alone, with a note that it runs on the CPU, and no bar.
- **On a Mac with Apple's chip,** the bar is the [one pool](../ai/models/model-settings.md#estimates) macOS lets the GPU keep. The whole model is in This Model, none past its end, and Loaded is what's in memory. A model too big is flagged as that, not as running partly on the CPU.

**The GPU is read on the engine's machine** (`hardware.py`): by `nvidia-smi`, the AMD driver's files in `/sys/class/drm`, or on a Mac with Apple's chip the system memory Metal lets it keep ([ai/models/model-settings.md](../ai/models/model-settings.md#estimates)). It's read only when the model's connection runs here: JIG's own, or one with **Runs on This Machine** on in Preferences › AI. That's on by default when the connection's address is this machine, and `JIG_OLLAMA_LOCAL` sets it for an Ollama at `OLLAMA_HOST` ([ai/models/connections.md](../ai/models/connections.md)). With it off, the fit isn't shown and the sidebar says why. In Docker the container needs the GPU passed through to read it ([architecture/deployment/settings.md](../architecture/deployment/settings.md#the-gpu-in-docker)).

## Nodes

The agent nodes ([ai/agents/chats.md](../ai/agents/chats.md#nodes)):

- **List Agents**.
- **Create Agent:** can take a prompt asset as its system prompt, with a socket per variable as Fill Prompt has, and its tool approval.
- **Update Agent:** also sets its notes, its prompt's variables as `prompt_variables`, and its Icon and Icon Colour.
- **Delete Agent**.
- **Set Agent Picture:** a picture file or image, such as a resource, as its avatar or its chats' background, copied into its folder. A background comes with its Dim and Blur, which Update Agent also sets as `background_dim` and `background_blur`.
- **Agent Size:** what it sends every call.

The model figures come from **Model Info** and **Loaded Models** ([ai/models/nodes.md](../ai/models/nodes.md)).

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| The user's own fields | *Custom Properties*, which drivers and scripts read | **Notes**, which nothing reads | An agent's behaviour has its own inputs, so a note can't be used as a setting; the name says what they're for (review Q10) |

## Departures from Open WebUI

| Behaviour | Open WebUI | JIG | Why |
|---|---|---|---|
| How an agent works | A model, a system prompt and tools, run by a fixed loop | The same, and a **behaviour**: a workflow that is its loop, which the user can open and change ([ai/agents/behaviours.md](../ai/agents/behaviours.md)) | The user decides how an agent thinks ([PHILOSOPHY.md](../PHILOSOPHY.md#agents-are-workflows)) |
| Tools | Python functions written for it | Nodes and saved workflows | Everything the UI can do is already a node, so an agent can use it without a tool being written |
