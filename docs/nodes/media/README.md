# Media

> Status: **Implemented**. The Media pack: video and sound through FFmpeg.

The Media pack's nodes work on video and sound: reading files, cutting, resizing and mixing them, making sound, adding sound effects, and saving the result or its frames. They're in the Media menu (`nodes/media/`, in the Media category). How a node is written is [graph/nodes/README.md](../../graph/nodes/README.md), and every pack is listed in [packs.md](../packs.md).

**FFmpeg does the work.** The nodes run [FFmpeg](https://ffmpeg.org/)'s `ffmpeg` and `ffprobe` programs, as Run Command runs programs ([editors/terminal.md](../../editors/terminal.md#nodes)). They work over `engine/jig/media/` and the `media_info`, `load_media`, `save_media` and `extract_frames` operations, which have no UI yet. FFmpeg must be installed where the engine runs (the Docker image has it), and a node says so when it isn't.

**Paths** are relative to the files folder, as file nodes' are. FFmpeg only ever reads them as files (`file:`), never as one of its protocols or options.

**Media is a recipe.** The editing nodes don't make a new file at each step. They pass along a Media value that says what to start from and which steps to take, and Save Media or Extract Frames runs FFmpeg once for the whole recipe.

## Its pages

- [The Media value](recipes.md): what a recipe holds, how one from a link or a model is checked, how a recipe becomes one FFmpeg run, and how a Preview plays Media, with proxies.
- [Reading and editing media](reading-and-editing.md): Media Info, Load Media and Images to Video; Tone, Noise and Silence; speech and music; and the nodes that trim, speed up, transform, join, filter and mix Media and add sound effects.
- [Saving media](saving.md): Save Media's containers and codecs, its quality, speed and GPU encoding, and Extract Frames.

## Departures from Blender

Blender edits video in its Video Sequencer and writes it from its render settings, not with nodes. These nodes follow:

- Geometry Nodes' way of passing data along;
- Blender's own FFmpeg output settings (Quality, Encoding Speed, Overwrite);
- its compositor's Transform nodes (Scale, Crop, Rotate, Flip);
- its Video Sequencer's strips (Speed Control, a sound strip's Volume and fades, image sequences).

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Video and sound | The Video Sequencer and render output | Media nodes over FFmpeg | Workflows and agents convert, cut and resize files |
| Media | — | A recipe passed along and encoded once by Save Media | One FFmpeg run for a chain of steps, no files between, as Geometry Nodes passes geometry |
| A path into Media | No conversion into Geometry | A String links into a Media input | A model gives a file's name, and a path output needs no Load Media |
| Container | File Format adds its extension to the path, with File Extensions on | Container replaces a media file's extension or adds its own, and has Same as Source and From File Name | A linked path keeps its kind, or the source's, with no node between |
| Quality | An Output Quality menu (CRF presets) | One slider, 0 to 100, on each encoder's scale | It's linkable, and GPU encoders have scales of their own |
| Hardware | The CPU | A GPU's encoder when one works, with Auto | Encoding is far quicker on one, and models already use it |
| Transform | Four compositor nodes | One Transform node, its Operation a menu | Fewer nodes for one kind of step |
| Speed | The Speed Control effect strip, or a sound strip's pitch | Speed, the sound's pitch kept | Faster speech stays speech |
| Audio | A strip's Volume, Fade In and Out, and Mute | One Audio node with Normalize as well, its Operation a menu | Fewer nodes, and loudness matters for files that are published |
| Concatenate, Mix Audio and Replace Audio | Strips placed in channels on a timeline | Nodes that join recipes end to end or take another's sound, and sequences for strips in channels ([sequences.md](../sequences.md)) | Workflows join and dub files without a timeline |
| Filter | — | FFmpeg's own filters as text, those that read and write no files | What has no node is still reachable; a Preview runs it without asking ([reading-and-editing.md](reading-and-editing.md#filter-and-files)) |
| Sound effects | A sound strip's Equalizer modifier, and plug-ins in other programs | Equalizer, Dynamics, Echo, Modulation and Pitch, each with an Operation menu | Fewer nodes, and FFmpeg's filters need no plug-ins |
| Tone, Noise and Silence | Sound strips read from files; made pictures are a colour strip | Nodes that make sound as Media | Test tones, beds and pauses without a file |
| Images to Video | An image strip's sequence | A list of paths, or a folder's pictures by name | A list links from Load Folder |
| Extract Frames | Rendering an image sequence, numbered by frame | Numbered from 1 in order, One Frame or every Nth or a rate | Every and Rate pick frames, so a source frame number would skip |
| Proxies | Built by hand (Rebuild Proxy and Timecode Indices), kept beside the file in `BL_proxy/` | Made when first shown, kept in the cache and swept when nothing shows them | A Preview plays at once, and nothing is written into the user's folders |

## Open questions

- None for now.
