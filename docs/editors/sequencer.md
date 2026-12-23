# Video Sequencer

> Status: **Implemented.** Blender's Video Sequencer over a [sequence](../nodes/sequences.md): its strips in video channels over audio channels, edited by hand, each edit the operation its node makes and an undo step, and its Preview drawn in the browser from the strips' own media.

Editor type `sequencer` (`src/lib/editors/sequencer/`). As every editor keeps what it shows, an area keeps the sequence it shows, its view type, the strips selected, the frame played to and where the channels are looked at.

## Layout

- **Header:** the Sequence, View, Select, Add, Strip, Marker and Playback menus. In the middle, the sequence in a data-block selector: its browser of the sequences opened this session, New, Open, Close. On the right, the **view type**, Snapping and the toolbar's and sidebar's buttons.
- **View type**, as Blender's: **Sequencer** (the channels), **Preview** (the frame), or **Sequencer & Preview**, the Preview above and the line between them dragged.
- **Toolbar (T):** Select and Blade, and buttons for Split, Delete, Mute, Link and Cross-dissolve ([below](#the-toolbar)).
- **Sidebar (N):** its Strip, Sequence and Scopes tabs, then Docs and Editor Settings ([below](#the-sidebar)).
- **Footer:** the Timeline's [transport](timeline.md#layout) in the middle (Jump to Start, the cut before, Play or Pause, the cut after, Jump to End) and **Frame** on the right, so an area plays a sequence without a Timeline beside it. It's the window's [footer](window/area-header.md#footer), hidden and shown again from View › Footer.

With nothing shown, the editor offers Open and New. A sequence opens from Sequence › Open… (Alt+O), from the File Browser (double-click an `.otio` file, or the sidebar's Open in Video Sequencer) and from Find Anything. New… makes an empty one through New Sequence's operation and shows it. A sequence is read again when something else changes its file: a node, an agent, another area.

## The channels

- **The ruler**, along the top, is the [Timeline's](timeline.md#the-ruler). It counts frames from 1 as Blender shows them, seconds (Ctrl+T) or steps, as View says. It shows the sequence's markers with their colours and names, and the frame played to. A press or drag in it moves the playhead there.
- **The video channels** come under it, V1 just above the divider and the higher going up.
- **The audio channels** come below the divider, A1 just below it and the higher going down, as most video editors draw them ([sequences.md](../nodes/sequences.md), *Channels*).

Each section scrolls on its own and shows two channels past its highest. The divider between them is dragged.

A strip is drawn coloured by its kind (movie, sound, image; a colour strip in its colour) and named by its Name or file. Its handles are at either end when there's room. A sound strip shows its [waveform](#waveforms), and a movie or image strip its [thumbnails](#thumbnails) once the channels are tall enough. A muted strip is faded and a linked one marked.

A cross-dissolve is drawn across its cut. A click on its upper half chooses it, outlined; its lower half is left to the strips' handles there ([below](#cross-dissolves)). Frames outside the sequence's range are shaded. Only strips in view are drawn, so a long sequence costs what's on screen.

**Looking:**

- The wheel zooms about the pointer. Ctrl+wheel (or a sideways wheel) and a middle-drag pan. Shift+wheel scrolls the channels under the pointer.
- **Ctrl+middle-drag** zooms as Blender's does: to the right is closer in time, and up is taller channels (from 1.25 to 8 rem, the area keeping it), a waveform growing with them.
- Home frames the sequence and makes the channels used as tall as fits them, V1 and A1 by the divider. Numpad . frames the strips selected, and Numpad + and − zoom.

### Waveforms

A sound strip shows its sound as Blender draws it: about a line down the middle, each pixel's peaks faint and its RMS stronger over them. It's louder or quieter by the strip's Volume, from where the strip starts in its file. The [Timeline's](timeline.md#the-body) overview draws it too, in its thin bars. Only the part in view is drawn, so a long strip zoomed in costs what's on screen.

The engine reads a file's sound for it once, by FFmpeg, mixed to one channel (`media/peaks.py`, `GET /api/media/peaks`). It keeps each hundredth of a second's lowest and highest sample and its RMS: three bytes, about a megabyte for an hour. The peaks are kept in the cache, named by the file with its size and time, so a file that changes is read again. Those nothing has asked for in an hour are swept, as proxies are. A movie's sound strip reads the movie's sound. A file with no sound, or one that can't be read, is drawn without one.

### MIDI strips

A MIDI file's sound strip ([nodes/notes.md](../nodes/notes.md#in-a-sequence)) shows its notes in place of a waveform, as a piano roll. Each note is a bar from when it starts to when it ends at the sequence's Tempo, higher notes higher. Its lowest to highest pitch fills the strip, twelve rows at the least, so a few notes aren't as tall as it. The Timeline's overview draws them too.

The engine reads the file's notes once a session, and again when it changes (`GET /api/media/notes`). Only the notes in view are drawn. The strip is heard through the synth's WAV of it at the sequence's Tempo, played as a sound file is. The engine makes the WAV once in the cache when the strip is near the playhead (`GET /api/media/synth`, [nodes/notes.md](../nodes/notes.md#the-synth)).

### Thumbnails

With View › Thumbnails on (as it starts) and the channels at least 2.5 rem tall, a movie strip shows its frames side by side along it, as Blender's Thumbnails overlay draws them. Each is as wide as the file's shape at the strip's height, and shows the frame of its file at its left edge. The strip's name is over them at the top. An image strip shows its picture again and again.

Only the frames in view are drawn. A frame's time is rounded to a step of 1, 2 or 5 times a power of ten frames that's at most a thumbnail apart, so zooming in or out asks again for few.

The engine draws each frame once, by FFmpeg, as a small JPEG 64 to 512 pixels on its longer side (`media/thumbnails.py`, `GET /api/media/frame`). It keeps it in the cache's `frames/`, named by the file with its size and time, the time in it and the size. Those nothing has asked for in an hour are swept, as peaks are. A frame past a video's end is its last.

## Editing

Every edit is the operation its node makes, with the file written at once ([sequences.md](../nodes/sequences.md#editing)). Each is an undo step: the file is kept as it was before the edit and after it. Undoing writes it back as it was, so ids come back exactly, and redoing writes it as the edit left it.

Each writes only while the file is still as the step left it. Once a node, an agent or another program has changed it since, the step is refused with a message saying so, and the file is left as it is, so their change isn't lost. The step stays in the history.

A strip is edited with those linked to it, a movie with its sound.

- **Selecting**, as Blender's: a click selects a strip and those linked. Shift+click adds or takes away, and Alt+click selects the strip alone. A drag on nothing selects a box (Shift adds), and a click on nothing selects none. A, Alt+A and Ctrl+I select all, none and the rest. The active strip is the last clicked.
- **Moving:** drag a strip, or press **G** to move the selection with the pointer until a click or Enter (Esc or a right-click puts it back). Up and down change channel within its section. A move that would overlap is drawn dashed while it would. Change Strips then shuffles it to the nearest channels above with room, as Blender's does ([sequences.md](../nodes/sequences.md#editing)).
- **Trimming:** drag a strip's handle. The start moves its Start and Offset, and the end its Length, never past its file's start or end. A trim that would overlap is drawn dashed, and shuffled up as a move is.
- **Snapping** (the magnet, Shift+Tab; Ctrl while dragging the other way): a move's or trim's edges snap to other strips' ends, the playhead and the sequence's start. In steps they snap to steps, where the playhead pressed in the ruler lands too, so K cuts on one ([timeline.md](timeline.md#frames-seconds-or-steps)).
- **Split** (K) cuts the strips selected at the playhead, or every strip there when none is.
- **Delete** (X or Delete), **Mute** (H) and **Unmute** (Alt+H) act on the selection, as do Strip › Link and Unlink, and Remove Cross-dissolves.
- **Adding** (Add, Shift+A, or the channels' right-click), at the playhead:
  - **Movie…**: a video's movie in a video channel and its sound in the audio channel of the same number, linked;
  - **Sound…**: a file's sound, or a MIDI file's notes;
  - **Image…** and **Colour**;
  - **Cross-dissolve**: between two strips selected that meet, a second long or as long as the shorter.

  Files dropped from a File Browser, or from a collection in the [Resource Manager](resource-manager.md#collections), are added where they land, one after another. Each goes in the channel dropped on, or the lowest above with room. A clip dragged from a [Media Player](video-player.md#in-and-out) is added the same way, trimmed to its In and Out.

### Cross-dissolves

A cross-dissolve is chosen as Blender's effect strips are, by a click on its upper half. It's chosen alone: selecting strips puts it aside, and choosing it puts them aside.

The sidebar's Strip tab then shows it: a **Cross-dissolve** between pictures, or a **Crossfade** between sounds. It has:

- its **Length**, centred on the cut as one added is;
- its frames **Before the Cut** and **After the Cut**, which move it along.

Each stays within both strips, or the change is refused and said. **Delete** (X or Delete, or the Strip menu's, its right-click's and the sidebar's) removes it and leaves the cut. Each change is Change Transitions' operation ([sequences.md](../nodes/sequences.md#editing)) and an undo step.

## Playing

- **Space** plays and pauses.
- **Left** and **Right** go a frame back and on, and **Shift+Left** and **Shift+Right** to the sequence's start and last frame.
- **Up** and **Down** go to the next and previous cut, as Blender's Jump to Keyframe.
- The footer's transport does the same, and its Frame is typed or dragged.
- **M** adds a marker at the playhead. The [Timeline](timeline.md#markers) moves, names and colours markers, and sets one to [run a workflow](timeline.md#markers-that-run-workflows) as playback passes it, here as in any area showing the sequence.

Playback loops over the sequence's range at its frame rate.

One clock and one set of media serve every area showing a sequence, Video Sequencers and Timelines alike ([timeline.md](timeline.md#playing-together)). Space in any of them plays every Preview of it, its sound once. Where it was is kept when it stops, in every area showing it, so the layout opens it there.

### The Preview

The Preview draws the frame played to on a canvas the sequence's size, fitted to the area. Width and Height 0 take the lowest, earliest picture's size.

Each strip near the playhead gets the browser's own element: a muted video for a movie strip, a sound for a sound strip, a picture for an image strip. It plays its file as it is, or the proxy the engine makes, as a Preview of Media plays ([media/recipes.md](../nodes/media/recipes.md#playing-media)). The proxy's progress shows while it's made.

Each frame, the elements are sent to their place in their files: sought when still, and put back when they drift while playing. They're drawn over black from V1 up, fitted as the render fits them, a cross-dissolve's second strip over its first as it fades in. Each sound strip is mixed at its Volume under the [master volume](window/tray.md#volumes), crossfaded over its dissolves. Playback › Mute Sound silences it.

A scrub shows frames as fast as they're found. Each video has one seek at a time, going on to the last asked for, and its last frame stays drawn while it seeks, never black. A cross-dissolve's second strip is held still on its first frame until its start, as the render holds it.

A picture browsers can't open (TIFF, EXR, TGA, DPX) is read by the engine and shown as a PNG of it, as Load Image reads one. One that can't be read is said in the Preview. Around the frame, the area's background shows, as behind the channels ([window/backgrounds.md](window/backgrounds.md)).

It's looked at as the [Media Player's](video-player.md#looking-at-it) frame is, and the area keeps its zoom. Over it, the wheel zooms about the pointer, Alt+wheel steps a frame back or on, and a middle-drag pans. **Home** fits the frame to it again, as Blender's Preview's Frame All does. Numpad 1, 2, 4 and 8 zoom 1:1 to 1:8, and Numpad + and − zoom. View › Preview has the same. Over the channels, those keys keep looking at the channels.

It's drawn as the engine renders ([sequences.md](../nodes/sequences.md#as-media)), close but not to the frame: the render is Load Sequence and Save Media's.

## Rendering a video

**Sequence › Render Video…** (Ctrl+Alt+R) makes the sequence a video file, as Blender's Render Animation does. Its dialog asks:

- **File:**
  - the Folder and File Name: the sequence's own folder and name to start with (`holiday.otio` gives `holiday.mp4`, Container replacing the extension as [Save Media](../nodes/media/saving.md#save-media) does). A folder is shown from the files folder, and the files folder itself whole, as the File Browser shows it;
  - the **Container**: MPEG-4 to start with. Save Media's Same as Source and From File Name are left out, since they don't suit a sequence;
  - **If Exists**: Number to start with, or Overwrite or Error.
- **Quality** and **Encoding Speed**, then **Hardware**, Auto to start with.
- **Advanced**, closed to start with: Video Codec, Audio Codec and Extra Arguments.

Its menus and starting values are [Render Sequence's](../nodes/sequences.md#render-sequence), asked of the engine (`GET /api/targets/<key>`). What was chosen is kept for the sequence in the area's state, so the dialog opens with it next time. With Number, a file that's there already is kept and the new one numbered (`holiday.001.mp4`). So nothing is overwritten unless Overwrite is chosen.

**Render** starts a run of Essentials' copy of Render Sequence, by its key, with the dialog's values as its inputs (`POST /api/run` with `key`, [execution/run-queue.md](../graph/execution/run-queue.md)). Nothing is built or saved. The copy seeded among the user's workflows isn't used, so changing it doesn't change this. What's rendered is the sequence's own range, at its size and frame rate, as Load Sequence renders it, with muted strips left out.

As any run, it's in the queue and the status bar shows its progress. [System Notifications](window/status-bar.md#system-notifications)' Running list, from the status bar, has its Stop; stopping it leaves no file. When it finishes, a notification offers **Open in Media Player** and **Show in File Browser**. A failure is said as any run's is.

## The toolbar

**T** shows and hides it, at the area's left as every editor's toolbar is ([window/toolbar-and-sidebar.md](window/toolbar-and-sidebar.md)).

- **At the top**, Blender's tools: **Select**, the gestures above, and **Blade**. A click with Blade on a strip cuts it, and those linked, at the frame under the pointer, snapped as a move is. A line in the channels shows where.
- **Under them**, buttons for **Split**, **Delete**, **Mute**, **Link** and **Cross-dissolve**: the Strip and Add menus' own items, greyed as they are. Mute is **Unmute** while every strip selected is muted, and Link is **Unlink** while they're all linked together.

## The sidebar

**Scopes**: the Media Player's [Histogram, Waveform and Vectorscope](video-player.md#scopes) of the Preview's frame, while the Preview is shown.

**Strip** shows the active strip, or the cross-dissolve chosen ([above](#cross-dissolves)): Name, Mute, Linked (off unlinks it), Colour for a colour strip, Volume for a sound; Channel, Start, Duration and Offset (a movie's or sound's); and its file with Show in File Browser.

**Sequence** has Frame Rate, Width, Height, Start and End, Tempo and Steps per Beat, and **Proxy Size**: Automatic (the smallest at least 640 pixels wide) or 25, 50, 75 or 100%. With several areas showing the sequence, it's the largest any asks for.

A field dragged is sent once it settles, so a drag is one undo step.

## Menus and keys

- **Sequence:** New…, Open… (Alt+O), Export (OpenTimelineIO or CMX 3600, through Export Sequence's operation, what CMX 3600 left out said as warnings: [sequences.md](../nodes/sequences.md#edit-decision-lists)), Render Video… (Ctrl+Alt+R, [above](#rendering-a-video)), Show in File Browser, Close.
- **View:** Toolbar (T), Sidebar (N), Footer, the three view types, Frames, Seconds (Ctrl+T) and Steps, Frame All (Home), Frame Selected (Numpad .), Zoom In and Out, Preview (its Frame All, Zoom In and Out, and 8:1 to 1:8), Snapping (Shift+Tab), Thumbnails, and the area's menu.
- **Select:** All (A), None (Alt+A), Invert (Ctrl+I).
- **Add** (Shift+A): Movie…, Sound…, Image…, Colour, Cross-dissolve.
- **Strip:** Move (G), Split (K), Delete (X), Mute (H), Unmute (Alt+H), Link, Unlink, Remove Cross-dissolves, Show in File Browser. A strip's right-click offers the same, as does a cross-dissolve's, its Delete and Remove Cross-dissolves removing it; the channels' empty space, Add.
- **Marker:** Add Marker (M), Jump to Previous and Next Marker.
- **Playback:** Play or Pause (Space), Jump to Start and End, Previous and Next Frame, Previous and Next Cut, Mute Sound.

## Performance

With 500 strips all in view (headless Chromium, drawn without a GPU), zooming takes about 60 ms a step. Playing keeps 60 frames a second with the channels alone, and about 30 with the Preview too. Fewer in view is quicker. The playhead moves by a transform on a layer of its own, so playing doesn't draw the strips again. Only strips within a few seconds of the playhead hold media.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Channels | One kind of channel from 1 up | Video channels above a divider, audio channels below it | As most video editors, and Blender's typed channels proposal ([sequences.md](../nodes/sequences.md#departures-from-blender)) |
| The Preview | The sequence rendered by Blender's compositor, through the view transform, with scopes over it | Each strip's own media drawn together on a canvas in the browser, its scopes in the sidebar | Edits show at once without rendering; the render is Save Media's. Scopes beside the frame, as the Media Player's |
| The toolbar | The tools alone | The tools, then buttons for Split, Delete, Mute or Unmute, Link or Unlink, and Cross-dissolve | What's done most to strips, a click away without the keys or menus |
| Playback controls | The Timeline's, or a Playback pop-over | The Timeline's transport and Frame in its own footer too | A Video Sequencer is often alone in an area, and playing shouldn't need another |
| Choosing a cross-dissolve | Its effect strip, clicked in its channel | Its upper half, clicked, the lower half left to the strips' handles | It's at the cut, not in a channel of its own ([sequences.md](../nodes/sequences.md#departures-from-blender)) |
| The current frame | The scene's, shared by every editor | The sequence's, shared by every Video Sequencer and Timeline showing it | There's no scene |
| A move or trim that overlaps | Shuffled up, then along in time | Shuffled to the channels above; refused when there's no room | Kept simple, and Change Strips does the same for a node |
| Split with nothing selected | Splits nothing | Splits every strip under the playhead | As Split Strips' node does with no strips given |
| Delete (X) | Asks first | Deletes at once | It's one undo step |
| Thumbnails and waveforms | Drawn in strips; thumbnails at each one's own frame | A sound strip's waveform, at a hundred peaks a second; thumbnails at a round step of frames, in View rather than an Overlays pop-over | Blender reads 250 a second; a hundred is a frame's few at any zoom, a third the size. A round step lets zooming reuse the frames kept |
| Render Animation (Ctrl+Alt+R) | Renders the scene's frame range to the output path set in its Output Properties, in a render window | A dialog of where and how, kept per sequence in the area, then a run of Essentials' Render Sequence, followed in the status bar and System Notifications | A sequence is a file other editors read, so its render settings aren't written into it; a run gives progress, Stop and the outcome as any workflow's |
| Scrubbing | Plays a moment of sound | Silent | The browser's elements seek without sound |
