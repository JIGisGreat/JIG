# Models and the machine

> Status: Implemented.

This page covers two parts of Preferences that show what's on the engine's machine: AI › Models, the models JIG has, with their details and Add Model; and System › About's Machine panel, the state of its storage, CPU, memory and GPUs.

## Models

AI › Models shows JIG's models as cards in a grid: as many columns as fit, one in a narrow window. The cards are in a panel for each type, so a search shows the types with a match, and in each only the cards that match (all of them when the type is what matched). A type of 150 or more (a folder of LoRAs) draws a page of cards at a time as it's scrolled, always as far as the one whose details are shown.

**The panels**, in order:

- **Downloading:** downloads not finished, each with its progress and Stop, or Go On and Discard.
- **Models:** how many there are, and the room they take.
- **A panel for each type there is:** Text, Embedding and Text Adapters for llama.cpp's; then the image model files' folders (Image, Image Checkpoints, Image LoRAs, ControlNets, Text Encoders, VAEs, Image Encoders, Upscaling, Face Restoring and Detection, Depth, Background Removal, Segmentation, Speech, Music, 3D); and Unknown Kind.

**A card** has:

- the type's icon and the name, without its folder or extension, cut short, the whole in its tooltip;
- what it is, in a line (family and parameters), with a chat model's Tools, Thinking and Vision;
- a rule, then a row of facts with icons: quantization or precision, size, context, Loaded;
- what's wrong with it, if anything.

**Clicking a card** shows its **details**:

- the whole name and kind, with **Open Page**, **List in Add Model** and **Delete**;
- what it is, in rows, and where it came from;
- the user's notes;
- how much of it **fits on this machine**, as the Agents editor's sidebar says it ([agents.md](../agents.md#sidebar-n));
- a chat model's settings, with Advanced ([ai/models/model-settings.md](../../ai/models/model-settings.md)).

In an area, the details are the sidebar's **Model** tab, shown and opened to as the card is clicked, with the card outlined (`model` in the area's state). Opened on its own, or in an area too narrow to show its sidebar, Preferences shows them in place of the page, with **Back**, as an area taken over by another editor has, back to where the page was scrolled. List in Add Model goes to the Add Model tab with the source listed.

**Add Model** is a tab of its own, since adding a model is another job than looking over those there are. It lists a repository or link, each model or file with Download, Update or Add Vision, and has From a File. The button pressed becomes the download's progress, its percentage over a fill (`Button`'s `progress`), so it's seen where it was asked for. It says Go On where it stopped, and Added once it's done. The card under Downloading shows it too.

## Machine

System › About's **Machine** panel is the state of the machine the engine runs on, as the Agents editor's sidebar shows a GPU's memory ([agents.md](../agents.md#sidebar-n)). It has rows:

- **Storage:** a meter for each volume that holds JIG's folders, labelled by what JIG keeps there (Data, Files, Cache, Models) and what's free of the total, with the first one's path under it. Folders on one volume share one.
- **CPU:** its name, a meter of its use since the last reading, its cores (those the engine may use, where a container limits them), and its load over 1, 5 and 15 minutes. macOS gives no use, only the load; Windows gives no load.
- **Memory:** a meter of the system memory used, labelled with what's free of the total.
- **GPU:** each card's name, then meters of its use, its memory (Apple's as the system memory it shares) and its temperature against its limit (below), and its driver.
- **GPU limits:**
  - NVIDIA's limit is its temperature plus `temperature.gpu.tlimit`, the degrees left, asked in the same `nvidia-smi` query. A driver too old to know it refuses that query, naming the field. Then, and only then, it's asked once without it, and never again that run. A driver that can't be reached isn't asked twice.
  - AMD's is the sensor's `temp1_crit`, its critical temperature, where it shuts down rather than slows, so its meter says *critical at*.
  - With no limit, the temperature is a number without a bar.
- **Builds:** under them, llama.cpp's and PyTorch's builds installed, one that runs on the GPU saying so (*llama.cpp: CUDA 13 build, on the GPU*, *PyTorch: CPU build*, *not installed*).
- **No GPU:** it says so plainly, or that NVIDIA's tool is here but can't reach the driver (a container not given the GPU).

**Meters and colour.** Every meter has a label above it, with its value at the end, so none is told apart by colour. Colour says only how near one is to its limit: success, then warning, then error (`Meter`'s `low`, `high` and `optimum`).

- Storage past 90 % and 97 % used.
- Memory and the GPU's past 85 % and 95 %.
- A temperature within 15 °C and 5 °C of its limit.
- A use meter stays success, as a busy CPU or GPU is no problem.

**When it's read.** It's read every two seconds while the panel is in view and the page is shown. It isn't read at all when the panel is closed, scrolled away or on another tab, or when Preferences isn't open (`followMachine`, `machine.ts`). The engine's `machine.py` reads it cheaply: the GPUs and memory are `hardware.py`'s readings, kept five seconds, so the GPUs refresh about that often. The CPU's use is the busy share of its time since the last reading.

The same state is the **System State** node's (System › Programs), with the same code, and `GET /api/system/state`'s ([architecture/api.md](../../architecture/api.md)).
