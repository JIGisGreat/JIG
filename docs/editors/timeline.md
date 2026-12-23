# Timeline

> Status: **Implemented.** Blender's Timeline over a [sequence](../nodes/sequences.md): its range, a transport, its markers added, named, coloured and moved, markers that run workflows as playback passes them, and the frame played to. One clock and one sound mix serve every area showing a sequence, so Space in any of them plays every Preview of it.

Editor type `timeline` (`src/lib/editors/timeline/`). As every editor keeps what it shows, an area keeps the sequence it showed, whether it's pinned, where it's looked at, its units and the markers selected.

## What it shows

Blender's Timeline shows the window's scene. JIG has no scene, so a Timeline shows the sequence of the **Video Sequencer used last**. That's the one the pointer was last over with a sequence open, or the one a sequence was last opened in. It changes when you work in another Sequencer.

- **Keep This Sequence Here** (the pin in its header) keeps the Timeline on the sequence it shows, as a Task editor keeps a task.
- Opening a sequence from the header pins it too: Open…, Alt+O, or the browser of those opened this session.
- With nothing to show, it offers Open.

## Playing together

Each sequence open in the window has one clock and one set of media, however many areas show it (`open-sequence.svelte.ts`).

- Space in a Timeline or a Video Sequencer plays every Preview of that sequence. Its sound plays once, mixed once.
- Scrubbing or stepping in one area moves the playhead in all.
- The frame played to, kept when it stops, and Mute Sound are written to every area showing the sequence, so each opens where it was left.
- Zoom, scroll, units and selection stay each area's own.
- Proxy Size is Automatic unless a Video Sequencer showing the sequence asks for a size. Then it's the largest asked for.
- The last area to stop showing a sequence lets its media go.

The Media Player keeps its own frame and transport, because it plays a clip, not a sequence.

## Layout

- **Header:** the View, Marker and Playback menus. In the middle, the sequence in a data-block selector, and the pin. On the right, the range's **Start** and **End**, Snapping and the sidebar's button.
- **The body:** the [ruler](#the-ruler) along the top, with a line down from each of its ticks. Under it, an [overview of the strips](#the-body), with the frames outside the range shaded, and the markers along the bottom. The area's background shows through ([window/backgrounds.md](window/backgrounds.md)).
- **Footer:** the **transport** in the middle, Blender's: Jump to Start, the cut before, Play or Pause, the cut after, Jump to End. **Frame** is on the right. It's the window's [footer](window/area-header.md#footer), as Blender's Timeline keeps its Playback Controls in one, hidden and shown again from View › Footer.
- **Sidebar (N):** its Marker and Playback tabs, then Docs and Editor Settings ([below](#the-sidebar)).

## The ruler

The ruler has ticks at least 64 pixels apart, in the area's units. The frame played to is written over the ticks in the same units, hiding the labels it covers. The Video Sequencer's ruler is the same component, as audio's and animation's will be.

### Frames, seconds or steps

- **Frames**, counted from 1 as Blender shows them.
- **Seconds** (Ctrl+T, as Blender's Show Seconds): `m:ss`, with `+ff` for frames past a second.
- **Steps**: beats at the sequence's **Tempo** (120 by default), each of **Steps per Beat** (4), counted `beat.step` from 1. Steps are for cutting to music, and are what audio and animation count in.

In steps, while Snapping is on (Ctrl the other way):

- the playhead pressed or dragged lands on a step, so Split (K) cuts on one;
- moves and trims in the Video Sequencer snap to steps, beside strips' ends.

Tempo and Steps per Beat are the sequence's, kept in its file (Change Sequence's). They're set in either editor's sidebar.

## The body

- **A press or drag** anywhere but on a marker moves the playhead, as in Blender's Timeline.
- **The wheel** zooms about the pointer. Ctrl+wheel (or a sideways wheel) and a middle-drag pan. Alt+wheel steps frames, as in Blender.
- **Home** frames the range.
- **Up and Down** go to the cuts, where strips start and end, as Blender's Jump to Keyframe.

Under the ruler, each strip is a thin bar where it runs, coloured by kind as in the Video Sequencer. The video channels used are at the top, highest first, over the audio channels used. A muted strip is fainter, and a sound strip shows its [waveform](sequencer.md#waveforms). Only the channels with strips are drawn, so a short sequence's overview is a few lines.

**Clicking a strip** selects it, and those linked to it, in every Video Sequencer showing the sequence, and moves the playhead to its start. Elsewhere, a press moves the playhead as before. A strip selected in a Sequencer is outlined here.

## Markers

A marker has a name, a frame and one of OpenTimelineIO's colours, kept in the sequence's file ([sequences.md](../nodes/sequences.md#editing)). Each edit is Add Marker's, Change Markers' or Remove Markers' operation, and an undo step, as the Sequencer's edits are.

- **Add** (M, here or in a Video Sequencer): at the playhead, red, named as Blender names one (`F_26` at frame 26).
- **Select:** a click selects one, and Shift+click adds or takes away. A click on the row's empty space selects none. A and Alt+A select all and none.
- **Move:** drag one, or press **G** to move those selected with the pointer until a click or Enter (Esc puts them back). They snap to cuts, the playhead, the range's ends, other markers and, in steps, steps.
- **Rename** (F2, or a double-click): typed in place. Enter keeps it, Esc doesn't. The sidebar's Name renames too.
- **Colour:** Marker › Colour, the right-click's, or the sidebar's.
- **Delete** (X or Delete).
- **Jump to Previous and Next Marker**, in both editors' Marker menus.

### Markers that run workflows

A marker can name a workflow asset to run when playback passes it: a [trigger](../automation/triggers.md#kinds) of its own. It's set in the sidebar's **Run**: the workflow, and each of its inputs, as a value or a field of the marker's event, with ⚡, as an automation's inputs are ([automations.md](../automation/automations.md#inputs)).

- **The event's fields** are its `name`, `frame` (from 0), `time` (seconds from frame 0), `sequence` (the file's path) and `marker` (its id).
- **Run Nothing** clears it.
- A marker that runs something shows ⚡ on its row.
- **Passing it:** playback passes a marker on the frame it reaches as it goes on, round the loop too, or the frame it starts on. A frame typed, stepped or scrubbed to passes nothing. One clock serves every area showing the sequence, so each marker starts its run once, however many show it.
- **The run** is an interactive run in the engine, as a widget's control event starts one (`POST /api/sequences/markers/run`, `operations/marker_runs.py`). It's in the window's project, and its source is the marker (*the marker “Drop” in “cut”*). It shows in the queue and Info. A marker sets nothing but its run's inputs; changing anything else is the workflow's to do, through nodes.
- **Allowed when you set it.** A sequence is a file that can come from anywhere. So when you set what a marker runs, in the sidebar or through the API, the engine signs it with a key of its own (`marker-runs.key` in the data folder, readable only by you). It keeps the signature in the file. The signature covers what the run is given as well as the run: the marker, its name and frame, the sequence's frame rate and its path.
  - A run it didn't sign doesn't run. That covers one from someone else's file or another JIG, changed by hand, copied from another marker, in a copy of the file or one moved elsewhere, or set or renamed or moved by a node (Change Markers in a workflow, or an agent's call). So nothing sets up a run that starts on playback without you seeing it.
  - The sidebar says so, with **Allow**, which sets it again as yours. Its ⚡ is faint.
  - Your own moving and renaming, a change of frame rate and undo keep it allowed: the engine signs it again.

## The range

The range is the sequence's Start and End. Playback loops over it, and the render keeps to it.

- Type them in the header or the sidebar, or set them at the playhead with **Ctrl+Home** and **Ctrl+End**, as Blender's Set Start Frame and Set End Frame.
- End 0 ends the range with the last strip.
- The frames outside it are shaded.

## The sidebar

- **Marker:** the active marker's Name, Frame and Colour, then **Run**, what it runs as playback passes it ([above](#markers-that-run-workflows)).
- **Playback:** Start and End, what the area counts in, Tempo and Steps per Beat.

A field dragged is sent once it settles, so a drag is one undo step.

## Menus and keys

- **View:** Sidebar (N), Footer, Frames, Seconds (Ctrl+T) and Steps, Frame All (Home), Zoom In and Out, Snapping (Shift+Tab), and the area's menu.
- **Marker:** Add Marker (M), Jump to Previous and Next Marker, Move (G), Rename… (F2), Colour, Delete (X), Select All (A), Select None (Alt+A). Right-clicking a marker or the markers' row offers the same.
- **Playback:** Play or Pause (Space), Jump to Start and End (Shift+Left, Shift+Right), Previous and Next Frame (Left, Right), Previous and Next Cut (Down, Up), Set Start and End Frame (Ctrl+Home, Ctrl+End), Mute Sound.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| What it shows | The window's scene | The sequence of the Video Sequencer used last, or one pinned | There's no scene |
| Keys drawn | The selected objects' keyframes | An overview of the strips, a click selecting one in the Video Sequencer | A sequence has no keyframes; its strips say where its cuts are, and Up and Down still go to those |
| Steps | Not offered | Frames, seconds or steps at a Tempo | For cutting to music, and audio's and animation's steps to come |
| Markers' colours | One colour, selected or not | OpenTimelineIO's eleven, kept in the file | They travel with the `.otio` and its edit decision lists |
| Rename | A pop-up with the name | The name typed in place on the marker | Nothing pops up over the playhead |
| Markers that run workflows | Not offered | A marker can start a run as playback passes it | Markers are cues: a sequence can drive work as it plays |
| Box select, Duplicate Marker | B and Shift+D | Not offered yet | Kept small; Shift+click selects several |
| Playing backwards, Preview Range, keying | In its header | Not offered | The browser's media doesn't play backwards; there's nothing to key yet |
