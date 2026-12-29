# The Media value

> Status: Implemented.

This page covers Media, the value the media nodes pass along: what a recipe holds, how a recipe from a link or a model is checked, how Save Media turns a recipe into one FFmpeg run, and how a Preview plays Media. Where these depart from Blender, and why, is in [Departures from Blender](README.md#departures-from-blender).

## A recipe

**Media** is a socket type (`media`). Its value is a recipe: what it starts from, and the steps to take.

```json
{"source": "/files/clip.mp4", "steps": [{"op": "trim", "start": 1, "end": 5}, …]}
```

A recipe starts from one of:

- **a file** (`source`);
- **a sequence of pictures** (`images` and `frame_rate`, from Images to Video);
- **other recipes end to end** (`concat`, from Concatenate);
- **a sequence's strips** (`sequence`, from Load Sequence, [sequences.md](../sequences.md#as-media));
- **sound made** (`generate`, [Generating sound](reading-and-editing.md#generating-sound)).

Mix Audio's, Replace Audio's and Reverb's steps hold the recipe their sound comes from, so a recipe is a tree.

The editing nodes only add steps, as Geometry Nodes passes geometry along. Save Media or Extract Frames runs FFmpeg once for the whole tree, and nothing is decoded twice.

**A path is Media too,** with no steps. A String or a path output links into a Media input, and a model can give a file's name.

## Checking a recipe

A recipe from a link or a model is checked before it's used:

- **Each step's fields** are checked with it. A field a recipe or step doesn't take is an error saying what it does take, rather than being left out.
- **Every file it reads** must be there. So Trim on a wrong path is an error at once, rather than at Save Media.
- **Recipes inside recipes** are checked, and compiled, with a stack rather than recursion, so a tree thousands deep is no different.

## What a model gives

- **JSON.** A model may write a recipe as JSON text, or wrapped as the tool result that gave it (`{"Media": {…}}`).
- **Mistakes it's told about.** A model that starts a relative path with the files folder's own name (`files/clip.mp4`) is told to leave it off. One that gives `"Media"`, the output's name, is told to give its value.
- **A list of Media** is joined end to end, as Concatenate joins them. This is because a [multi-input socket](../../graph/nodes/special-sockets.md#multi-input-sockets) keeps Concatenate from being a tool ([ai/tools/nodes-as-tools.md](../../ai/tools/nodes-as-tools.md)). Media written as text with commas (`clip.mp4,clip.mp4`), when each part is a file, gets a message to give a list.
- **References.** A tool's Media is given to a model as `media:<id>`, which a Media input takes back whole ([images/image-values.md](../../graph/images/image-values.md#media-as-references)). Its schema types it as an object, a string or a list.

## The filter graph

**The filter graph** is how a recipe becomes one FFmpeg run.

- **Inputs.** Each file a recipe reads is an input of its own. Each is probed once (a few at a time) for the sizes, rates and lengths the steps need.
- **One graph.** The steps are one `-filter_complex` graph. A stream's filters are chained until a filter that joins streams (`concat`, `amix`) needs the stream by name.
- **Only what's there.** Only the streams the file holds are made, since FFmpeg refuses a filter's output that goes nowhere.
- **Long graphs.** A graph too long for a command line (past 30,000 characters, about 400 parts) is given to FFmpeg as a file.

Converting a whole folder, and taking a video's frames through picture nodes and back, wait for loops and picture nodes, and should need no more FFmpeg nodes.

**Timings**, for a 10-minute 720p video (570 MB):

- reading it takes FFprobe 0.1 s;
- saving its last 10 s takes 1 s;
- scaling all of it to 320 wide takes 20.8 s, as `ffmpeg` alone takes with the same options. JIG's part, beyond FFmpeg's, is under a millisecond, plus 0.1 s the first time to list FFmpeg's encoders (0.4 s with Hardware Auto, which tries each GPU);
- its last 10 s at twice the speed take 1.2 s, and with music mixed in and faded 1 s;
- Extract Frames takes one frame from the middle in 0.14 s, and a frame a second, 600 pictures, in 3.2 s.

Concatenating 300 parts is 5 ms of JIG's and 7 s of FFmpeg's, for 2 minutes of 320×240; 1000 parts, its graph a file, take 11 s. Images to Video with 3000 pictures checks them in 34 ms and encodes them in 1.7 s.

## Playing media

A Preview of Media plays it, as do Run to Here's outputs and the results. It uses the design system's video player (or its sound player, for sound alone), at the node's width and the video's shape. Right-clicking it opens it in the [Media Player](../../editors/video-player.md).

**Played as it is.** The browser plays the file as it is when the recipe has no steps and the file is one the browser's own `<video>` plays:

- H.264 in 4:2:0 and 8 bits, or VP9 or AV1, in an MP4, QuickTime or WebM file (Matroska isn't played everywhere), with AAC, MP3, Opus, Vorbis or FLAC sound, or none;
- or sound alone in MP3, M4A, Ogg, WAV or FLAC.

FFprobe's container and codecs say which (`media/proxies.py`). The file is sent from `/api/files/raw` in the byte ranges asked for, so it plays as it loads, and seeks.

**Proxies.** Anything else, and any recipe with steps, is encoded once as a proxy, as Blender's Video Sequencer makes them.

- **What it is:** H.264 with every frame a keyframe, so a seek lands on its frame at once, with AAC sound (an M4A for sound alone). It's at 25, 50, 75 or 100% of the size; a Preview asks for the smallest at least 640 pixels wide.
- **When it's made:** on the CPU, when first shown, with its progress on the Preview.
- **Where it's kept:** in the cache's `proxies/`, named by the recipe, the size, and each file it reads with its size and time, so a changed file gets a new one.
- **How long:** showing it keeps it, as does an open Preview, which asks every ten minutes. One nothing has shown for an hour is swept.
- **When it fails,** it says why, and is tried again when next shown.

A proxy is the cache's, not the user's data, so it has no node or operation of its own (`POST /api/media/playback`, `GET /api/media/proxies/<id>`): Save Media is how a workflow writes Media. A proxy of 10 s of 720p (FFmpeg's test pattern) takes 0.7 s, and finding that a file plays as it is takes 0.1 s.

**In the window, by a workflow.** The **Play Media** node (System › Notifications, beside Play Sound) plays Media's sound in the window the run came from, or the window used most recently from an automation's run, with no Preview open ([operations/window.md](../../architecture/operations/window.md#play-media)). It plays what a Preview would, but a recipe that needs a proxy gets one of its sound alone, an M4A, named apart from its video's: a video's picture isn't encoded only to be left unseen.
