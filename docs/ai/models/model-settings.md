# Model settings

> Status: Implemented.

A language model of JIG's is loaded with settings of its own, kept on the model. This page lists them, says where they're edited and kept, and how JIG estimates what fits on this machine from them.

Everything llama.cpp lets a model be loaded with, so an advanced use needs no command line and a workflow can set it. A setting fixed when a model loads is kept **on the model**, as LM Studio keeps its load settings and Ollama a Modelfile's parameters: every chat, agent and node using it gets the same, and its worker never reloads because two callers asked differently. A setting llama.cpp takes with each call goes in the AI nodes' [Options](nodes.md#options) instead.

- **Where they're edited.** Each chat model's details in Preferences › AI › Models (its card clicked, [editors/preferences/models.md](../../editors/preferences/models.md#models)) end with its settings, the common ones first and the rest under **Advanced**. A setting shows llama.cpp's default (or *Auto*) until it's changed, with **Default** to put it back; a change is saved at once, and only those changed are kept. A setting that doesn't apply is left out: Experts on the CPU for a model without experts (its header's expert count), the split across GPUs with one GPU, the draft model's own without one. An embedding model's details have none, since JIG runs it as embeddings need.
- **Where they're kept.** `models/llm/settings.json` in the data folder, by model name, so they're kept with the models through Delete Everything and a new llama.cpp. Deleting a model deletes its settings.
- **A change** to a loaded model's restarts its worker, in the context it runs with, once the calls in flight on it are done, as a new Context Length does. The log says so, and why, if it can't restart. One not loaded loads with them. A draft model or adapter deleted since is said when the model loads.
- **What llama.cpp would refuse to start with is refused when it's set:** a quantized V cache (q8_0, q4_0…) with Flash Attention off, which llama.cpp needs for it, and an adapter whose header names another architecture than the model's (one that names none is let through).
- **What Flash Attention came to.** On Auto, llama.cpp decides as the model loads, from the GPU and the model's shape, and says so; JIG keeps what it said from the model's last load, until the engine stops. Flash Attention then shows *Auto (on)* or *Auto (off)*, and where it's off, says the device that can't run it and greys out On and a quantized cache.
- **Nodes** (AI › Models): **Model Settings** (`ai.model_settings`), a model's settings as an object, with the defaults for those not changed; **Set Model Settings** (`ai.set_model_settings`), the settings to change, by id, `null` (or its default value) putting one back to its default. The endpoints are `GET` and `PATCH /api/store/models/{name}/settings`.

The settings offered, from the pinned build's flags:

| Setting | Flag | What it does |
|---|---|---|
| GPU Layers | `--n-gpu-layers` | How many of its layers go on the GPU: Auto (llama.cpp's, as many as fit), All, or a number; the rest run on the CPU |
| Experts on the CPU | `--n-cpu-moe` | A mixture-of-experts model's experts in the first so many layers kept in system memory, so a model bigger than the GPU runs with its attention there; All for every layer |
| Flash Attention | `--flash-attn` | Auto, On or Off. Less memory and faster where the GPU has it |
| KV Cache Type | `--cache-type-k`, `--cache-type-v` | The context's precision: f16 (the default), q8_0 (half the memory, close to the same) or q4_0 (a quarter, worse); keys and values apart under Advanced |
| Threads | `--threads`, `--threads-batch` | CPU threads for writing and for reading the prompt; Auto unless set |
| Draft Model | `--model-draft`, `--gpu-layers-draft`, `--spec-draft-n-max`, `--spec-draft-n-min` | Another of JIG's models, small and of the same family, that guesses ahead for this one to check, which is faster when it guesses well |
| Reasoning Budget | `--reasoning-budget` | The most tokens it thinks before answering, unlimited unless set |
| Adapters | `--lora-scaled` | Adapters (LoRAs) among JIG's models, each with its strength |
| *Advanced* | | |
| Split Mode, Tensor Split, Main GPU | `--split-mode`, `--tensor-split`, `--main-gpu` | With more than one GPU: by layer (the default), by row, by tensor, or one GPU only, and each GPU's share |
| Context on the CPU | `--no-kv-offload` | Keep the KV cache in system memory, leaving the GPU to the weights |
| Batch Size, Micro-Batch Size | `--batch-size`, `--ubatch-size` | How much of a prompt is read at once; bigger is faster and takes more working memory |
| Load Mode | `--load-mode` | Auto (memory-mapped where it can be), memory-mapped, read in, locked in memory so the system never swaps it out, or Direct I/O |
| RoPE | `--rope-scaling`, `--rope-scale`, `--rope-freq-base`, `--rope-freq-scale`, `--yarn-orig-ctx` | Stretching a model's context past what it was trained for |
| Chat Template | `--chat-template-file` | A template of your own, for a model whose own is wrong: a file, relative to the files folder |

Vision on the CPU (`--no-mmproj-offload`, a vision model's projector kept in system memory) isn't a setting yet: a projector loads where llama.cpp puts it.

**JIG's own.** What JIG sets itself isn't offered: the model's file and its vision part, host, port, key, alias and offline; `--jinja` or `--embeddings`; the context, which [loading by demand](runtime.md#loading-by-demand) chooses or the call's Context Length sets; an embedding model's batch sizes. Nor is what a worker doesn't need: the web page, the router, built-in tools and MCP, metrics, downloads. A setting the build doesn't have can't be saved, since the build is pinned.

**Per call**, in [Options](nodes.md#options): Typical P, Top N Sigma, XTC, DRY, Mirostat, Dynamic Temperature, Repeat Window, Grammar (GBNF text) and Logit Bias. Only JIG's connection sends them; for the others they're dimmed, as any option a connection doesn't send. One that's off at llama.cpp's default starts, once picked, at a value that does something (DRY Multiplier 0.8, XTC Probability 0.5, Mirostat 2.0). Left out, DRY looks back over the whole context, which llama.cpp's API doesn't take as a number, so DRY Window counts tokens from 0, for none. A Logit Bias line it can't read fails the node, and llama.cpp refuses a grammar with tools.

## Estimates

For JIG's models, what fits ([the model store](model-store.md), Model Info, the Agents editor's sidebar and [loading by demand](runtime.md#loading-by-demand)) is counted with the model's settings, as llama.cpp places it. The weights are shared out by their tensors' sizes, read from the file's header with its metadata (every part's, for a split model): the token embeddings stay on the CPU, GPU Layers puts the last so many layers on the GPU (the output first, Auto counted as all), and Experts on the CPU keeps the first so many layers' experts back. Each layer's KV cache is where the layer is, unless Context on the CPU keeps all of it there, at its type (q8_0 about half of f16, q4_0 about a quarter).

What's kept on the CPU is counted against system memory (what's free now, and the model's own once it's loaded), and the context is the less of what fits on the GPU and what fits there; the Agents editor's sidebar says when system memory is the limit, and its bar shows what of the model is there past the GPU's segments, in a colour of its own. A model on the CPU, with no GPU or none of it on the GPU by its settings, is counted in system memory alone, with working memory, and has the context that fits there: in the sidebar, in a store line (*runs on the CPU (slower)*, with its context), and as the context it loads with.

On a Mac with Apple's chip, the GPU's memory is the system's, so the two are one pool: all of a model, what its settings keep on the CPU too, is counted against the GPU's room, which is already no more than what's available, and a model too big for it doesn't run partly in system memory instead, as that's the same memory. Loading by demand counts the same room.

A store line counts the model's settings when it has some, and its tensors' shares from the smallest quantization's header, near enough the same in each. Ollama's models are still counted whole on the GPU, at its default f16, or without a GPU whole in system memory.
