# Media Player

> Status: **Implemented.** Blender's Movie Clip Editor, for playing: video and sound files, runs' Media results, and the Media a Preview showed last, drawn through the Image Viewer's view transform, with Blender's playback keys and the Sequencer Preview's scopes.

Editor type `video` (`src/lib/editors/video/`). As every editor does, an area keeps what it shows, where it's looked at and where it's played to.

## Layout

- **Header:** the Clip, View and Playback menus. In the middle, the clip shown, in a data-block selector (its browser, Open, Close). On the right, as the [Image Viewer](image-viewer.md)'s: the zoom, Colour Management, Display Channels, Follow Previews and the sidebar's button.
- **Body:** the frame shown, drawn with WebGL2. Sound alone shows that it's sound. With nothing shown, the body has Open and a word on dropping a file.
- **Transport**, along the bottom: a scrub bar, the playback buttons, the frame, the timecode and length, Set In and Set Out with the clip to drag ([below](#in-and-out)), Loop, Speed and Volume ([below](#playing)).
- **Sidebar (N):** its Footage and Scopes tabs, then Docs and Editor Settings ([below](#the-sidebar)).

## What it shows

- **A file** of video or sound (MP4, QuickTime, Matroska, WebM, AVI, MPEG, MP3, M4A, WAV, FLAC, Ogg and the like). It's opened with Clip › Open… (Alt+O), from the File Browser (double-click, Enter, or the sidebar's View), from Find Anything, or dropped from a File Browser.
- **A run's Media result**: the header's browser lists the Media in the latest runs' results in the log, each by its output and workflow.
- **A Preview's Media**: the Preview's right-click has Open in Media Player.
- **The Media a Preview showed last**, while the player follows Previews, as the Image Viewer follows a Preview's image ([image-viewer.md](image-viewer.md#following-a-preview)). Turn it on with the header's eye, View, or the browser's first item.

The browser's sections are Follow Previews, what was opened this session, and Run Results.

The engine says how the browser plays the media, as a Preview of Media plays ([nodes/media/recipes.md](../nodes/media/recipes.md#playing-media)). It plays the file as it is when the browser can play it. Otherwise the engine makes a proxy in the cache, and its progress shows in the body until it's ready. A file is asked about again when it changes on disk.

## Looking at it

Each frame the `<video>` shows is put on the GPU and drawn as the Image Viewer draws a picture (`src/lib/colour/gl-picture.ts`):

- The wheel zooms about the pointer, and a middle-drag pans.
- Home frames it at the largest power of two that fits, and Shift+Home fits it.
- Numpad 1, 2, 4 and 8 zoom to 1:1 to 1:8.
- It's all drawn through the area's **Colour Management** (View Standard, AgX or Raw, Exposure and Gamma, [image-viewer.md](image-viewer.md#colour-management)) and **Display Channels**: Colour, Red, Green or Blue, as the Movie Clip Editor's R, G and B.
- A left-drag **samples** the frame shown. Its pixel's values as stored and its colour as shown appear along the bottom.

## Playing

Blender's playback keys work over the area:

- **Space** plays and pauses.
- **Left** and **Right** go a frame back and on.
- **Shift+Left** and **Shift+Right** go to the first and last frame, or to In and Out while they're set.
- **Alt+wheel** steps frames, as in Blender.

The transport has the same as buttons (Jump to Start, Previous Frame, Play, Next Frame, Jump to End), and:

- **Scrub bar:** a press or drag goes there, and playing starts again after the drag if it was playing. What's loaded is shaded. One seek is under way at a time, going on to the last asked for. So a drag shows frames as they're found, and the last stays drawn meanwhile.
- **Frame:** the frame shown, counted from 1 as Blender's are. Type or drag it to go there. Then the **timecode**, Blender's SMPTE `HH:MM:SS:FF`, and the length.
- **Loop:** on by default, as Blender's playback loops. The time and the bar start again with it.
- **Speed:** from 0.25× to 2×.
- **Volume:** with Mute, under the window's [master volume](window/tray.md#volumes).

Frames are counted at the media's frame rate. Sound alone has none, so it steps at Blender's default, 24 a second. A step lands in the middle of its frame, and the frame number is the frame drawn, as the browser says when it shows it. Where it was is kept when it stops or is moved, so the layout opens it there.

## Full screen

**Ctrl+Alt+Space** ([Toggle Full Screen Area](window/workspaces.md#full-screen)) shows the player alone. Its transport fades out as the area goes full screen. It comes back while the pointer moves or a key is pressed, and fades again after a couple of seconds' stillness, unless the pointer is over it. The pointer fades with it. Outside full screen the transport is always shown (`controls-fade.svelte.ts`).

## In and Out

In and Out mark a stretch, as a source monitor's do in Premiere or Resolve:

- **I** sets In at the frame shown, and **O** sets Out, Out's frame included. An Out before a new In, or an In after a new Out, is cleared.
- **Shift+I** and **Shift+O** go to them, and **Alt+X** clears both. Alt+O stays Blender's Open.
- While either is set, playing keeps to the stretch. With Loop, it plays again from In at Out. Without Loop, it stops at Out. Play at Out starts from In, as a preview range does in Blender's timeline.
- The area keeps them, and showing something else clears them.
- The scrub bar brackets the stretch, and the transport's Set In and Set Out buttons are lit while each is set.

Beside them is the **clip**, a file's, with the stretch's length:

- **Dragged** onto a [Video Sequencer](sequencer.md#editing)'s channels, it's added where it lands as strips trimmed to In and Out, a video's movie and sound linked. This uses Add Strip's Offset and Length, counted in the sequence's frames at its frame rate.
- **Pressed**, or with Clip › Add to Sequence, it's added at the playhead of the sequence the Video Sequencer used last, while an area shows it.
- With neither In nor Out set, it's the whole file.
- **Dropped** on a File Browser or a Node Editor, it's the file, as one dragged from a File Browser.

## The sidebar

**Footage** is like the Movie Clip Editor's Footage Settings and Proxy panels. It shows:

- its name and where it came from: a file and its path, a run result with its workflow and output, or a Preview with its node;
- its size, frame rate, length and frames;
- for a file, what Media Info says (`GET /api/media/info`, Media Info's operation): its codecs, sample rate, channels and bit rate;
- whether it plays as it is or through a proxy, and at what size;
- **Proxy Size**: Automatic (the smallest at least 640 pixels wide), or 25, 50, 75 or 100%.

### Scopes

**Scopes** are the Sequencer Preview's:

- a **Histogram** of red, green and blue;
- a **Waveform**: each column's luma, Rec. 709's, from the bottom;
- a **Vectorscope**: each pixel by its Cb and Cr, with a circle and the skin tone line.

They show the frame shown as the view transform shows it, so Exposure moves them (`src/lib/colour/scopes.ts`). The frame is read at 256 pixels wide, a few times a second while it plays. They're drawn on black in the channels' own colours, as Blender's are, whatever the theme.

## Menus and keys

- **Clip:** Open… (Alt+O), Show in File Browser (a file's), Set In (I), Set Out (O), Clear In and Out (Alt+X), Add to Sequence, Close.
- **View:** Sidebar (N), Follow Previews, Frame All (Home), Frame All Fit (Shift+Home), Zoom In and Out, Fractional Zoom, Display Channels, and the area's menu.
- **Playback:** Play or Pause (Space), Jump to Start (Shift+Left), Previous Frame (Left), Next Frame (Right), Jump to End (Shift+Right), Jump to In (Shift+I), Jump to Out (Shift+O), Loop and Mute.
- **Right-click** on the frame: Play, Show in File Browser and Display Channels.

## Departures from Blender

| Feature | Blender | JIG | Why |
|---|---|---|---|
| Which editor | The Movie Clip Editor for a clip, the Sequencer's Preview for a sequence | One Media Player, the Movie Clip Editor's layout with the Preview's scopes | A clip is what's played; the [Video Sequencer](sequencer.md) shows sequences |
| Scopes | A Preview's display mode (Waveform, Vectorscope, Histogram) in place of the picture, one at a time | All three in the sidebar's Scopes tab, beside the picture | Seen together without a second area, which would play a second time |
| Playback controls | In the Timeline, and the scene's frame range | A transport in the player, over the media's length | There's no scene; the [Timeline](timeline.md) plays sequences, and a clip keeps its own frame |
| Playing backwards | Shift+Ctrl+Space | Not offered | The browser's `<video>` doesn't play backwards |
| Proxies | Built per clip in the Proxy panel, at sizes picked, then used | Made by the engine when first shown, at the size asked for, and swept when unused | Proxies are the cache's ([nodes/media/recipes.md](../nodes/media/recipes.md#playing-media)) |
| In and Out | None in the Movie Clip Editor; a strip is trimmed in the Sequencer once added | I and O mark a stretch, and the clip drags onto a sequence trimmed to it; Alt+X clears | A source monitor's way (Premiere, Resolve), so a long take isn't trimmed after it's added |
| Tracking, masks, stabilizing | The Movie Clip Editor's modes | Not offered | JIG plays media; edits are nodes |
