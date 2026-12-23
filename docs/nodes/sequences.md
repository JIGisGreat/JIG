# Sequences

> Status: **Implemented**: sequences, edit decision lists, and the Render Sequence workflow. A sequence is an OpenTimelineIO file of strips in channels, as Blender's Video Sequencer holds them. The Media › Sequence nodes make and edit one, it's rendered as Media, and it's exported for other editors as edit decision lists. The [Video Sequencer](../editors/sequencer.md) edits one by hand through the same operations, and the [Timeline](../editors/timeline.md) edits its range and markers.

The Sequence submenu's nodes (`nodes/media/sequences.py`, `strips.py`, `sequence_lists.py`) work on sequences over `engine/jig/sequences/`. They use the operations in `operations/sequences.py` and `sequence_lists.py`, each with its endpoint under `/api/sequences`.

**Frames** are counted from 0 at the sequence's Frame Rate, as the Media Player counts them. An editor shows them from 1.

**Channels** are in two sections, as in most video editors and in Blender's proposed typed channels:

- **Video channels** V1, V2… hold movie, image and colour strips. A higher one is drawn over a lower.
- **Audio channels** A1, A2… hold sound strips, all mixed.

A strip's kind says which section it's in, and its channel is a number within that section, so moving a strip up or down keeps it there. A video added with its sound puts the movie in V1 and the sound in A1 (or the lowest number free in both), linked.

## The file

A sequence is an `.otio` file in the files folder. It's read and written with [OpenTimelineIO](https://opentimeline.io/) (`opentimelineio`, Apache-2.0), so other editors read it.

- **Channels** are tracks. The video channels are Video tracks from V1 up, then the audio channels are Audio tracks from A1, each named so. A channel's strips are clips, with gaps between. A file from elsewhere numbers each kind of track in turn.
- **A strip** is a clip:
  - a movie or sound strip is a file's range (its `source_range`, from Offset for Length frames);
  - an image strip is a picture;
  - a colour strip is a `SolidColor` generator.

  A file's path is written relative to the sequence's folder. It's read relative to it, or from a `file:` URL. Another machine's share, `file://host/share/…`, keeps its host as the path `//host/share/…`, and is written back as that URL.
- **A cross-dissolve** is an SMPTE dissolve between two clips, `in_offset` frames before the cut and `out_offset` after.
- **Markers** are the stack's. Each has its name, frame and one of OpenTimelineIO's colours, and what it runs as playback passes it, if anything ([editors/timeline.md](../editors/timeline.md#markers-that-run-workflows)).

**JIG's own data** is in metadata under `jig`: each strip's id, kind, link, volume and file length; each transition's and marker's id; a marker's run and its signature; and the sequence's frame rate, size, range, Tempo and Steps per Beat (for counting in steps, [timeline.md](../editors/timeline.md#frames-seconds-or-steps)).

**A file from elsewhere** is read as it is. Its clips' kinds come from their tracks and files, and they're given ids. Its other metadata is kept when JIG writes it back. A nested stack or an effect isn't edited yet: saying so is better than losing it. A clip that lasts no frames, or fewer, is left out with a warning in Info naming it, as it can't be drawn or played, and the rest of the sequence opens.

## Making and reading one

- **New Sequence** (Folder, File, If Exists, Frame Rate, Width, Height → Sequence) makes an empty sequence. `.otio` is added to File when it hasn't it. Width and Height 0 take the lowest, earliest video's or picture's size when it's rendered.
- **Sequence Info** (Sequence → Name, Frame Rate, Width, Height, Start, End, Frames, Duration, Channels, Strips, Transitions, Markers, Tempo, Steps per Beat) says what it holds: each strip (with its file's length in frames, where it's known), transition and marker, with the id the edits take.
- **Change Sequence** (Sequence, Changes and Fields → Sequence) changes its name, frame rate (its strips keep their frames, as Blender's do), size, range (Start and End; End 0 ends it with its last strip), Tempo and Steps per Beat.
- **Load Sequence** (Sequence, Frame Rate → Media) gives the sequence as Media ([below](#as-media)), or reads another editor's list ([below](#edit-decision-lists)).
- **Export Sequence** (Sequence, Format, Folder, File, If Exists → Path, Left Out) writes the sequence as an edit decision list ([below](#edit-decision-lists)).

## Editing

Each edit reads the file, changes it whole, checks it and writes it back, one at a time per file. It's logged and announced as any file's change.

A strip can't overlap another in its channel. A move or trim onto others is shuffled up; any other edit that would overlap says which strips.

- **Add Strip** (Sequence, Kind, Path, Colour, With Sound, Channel, Frame, Length, Offset, Name → Sequence, Strips, End) adds a strip by Kind:
  - **File** adds a video's movie strip, with its sound in a sound strip in the audio channel of the same number, linked so they move together (With Sound off leaves the sound out). A sound file or a MIDI file ([notes.md](notes.md#in-a-sequence)) gives a sound strip, and a picture an image strip.
  - **Sound** adds only a file's sound.
  - **Colour** adds a colour strip.

  It goes at Frame (-1 is after the last strip) in Channel, or in the lowest channel above with room in each section it goes in, as Blender puts a strip where another is. Length 0 is the rest of the file from Offset, or Blender's 25 frames for a picture or a colour. The first movie in a sequence gives it its frame rate, as Blender's Use Movie Framerate does.
- **Change Strips** (Sequence, Strips, Move, Channels, Changes and Fields → Sequence):
  - Move and Channels move strips, as G does. Start, Channel, Length and Offset trim and place them. A strip's linked strips go with it.
  - Name, Mute, Volume and Colour are each strip's. Linked false unlinks them, and true links them.
  - Strips moved or trimmed (Move, Channels, Start, Channel, Length or Offset) onto others go up together to the nearest channels above with room in each section, as Blender's shuffle puts them and as most video editors do. The edit is refused when there's none.
- **Split Strips** (Sequence, Strips, Frame → Sequence, Strips) cuts each strip crossing Frame in two, as K does, and those linked to them too (every strip there, when Strips is empty). The right part is a new strip, linked with the right parts of its linked strips, and keeps the cross-dissolve after it.
- **Remove Strips** (Sequence, Strips → Sequence, Removed) removes strips with their linked strips and their cross-dissolves.
- **Add Transition** (Sequence, Strips, Length → Sequence, Transition) and **Remove Transitions** add and remove a cross-dissolve at the cut where one strip ends and the next starts in a video channel, or a crossfade in an audio channel, centred on the cut. One whose strips no longer meet, after a move or a trim, is let go, as Blender lets go of an effect whose strips are gone.
- **Change Transitions** (Sequence, Transitions, Changes and Fields → Sequence) sets Length, centred on the cut as one added is, then Before and After, its frames before the cut and after it. A change that would reach past either strip's end, or leave it no frames, is refused, and the file is left as it was.
- **Add Marker** (Sequence, Name, Frame, Colour → Sequence, Marker), **Change Markers** and **Remove Markers**:
  - a marker left unnamed is named as Blender names one, `F_01` for frame 0;
  - Change Markers' Changes take `run` too: a workflow asset's key and its inputs' bindings (`{"workflow": …, "inputs": {…}}`, values or the marker's event fields), or null;
  - a run a node sets waits for the Timeline's Allow ([timeline.md](../editors/timeline.md#markers-that-run-workflows)).

## As Media

Load Sequence gives a recipe whose source is a sequence ([media/README.md](media/README.md)). It holds:

- its file's name, which messages call it by (Save Media's "Saved holiday.otio as …");
- what's drawn and heard of it: its frame rate, size and range;
- its strips that aren't muted, with their files' full paths (for a MIDI file, the synth's WAV of it, [notes.md](notes.md#in-a-sequence));
- its cross-dissolves.

Save Media renders it in one FFmpeg run, and Previews and the Media Player play it through a proxy. The Media nodes add steps to it as to any Media. A recipe's sequence is checked as any recipe is (`media/sequences.py`): fields known and in range, files there, no overlaps, and each cross-dissolve at a cut.

It's compiled (`media/sequence_graph.py`) the way Blender's Sequencer draws:

- **Pictures.** Each video channel's pictures go end to end, clear between, with `xfade` at its cross-dissolves. They're fitted to the sequence's size with clear bars (Blender's Scale to Fit), and laid over black from V1 up with `overlay`.
- **Files.** A strip's file is read from its Offset. Where a cross-dissolve reaches past the file's start or end, its first or last frame is held.
- **Sound.** Every sound strip is mixed at its own level (`amix`), placed with `adelay`, at its Volume, and faded in and out over its cross-dissolves. The sound is as long as the range.

### Render Sequence

**Render Sequence** is a default workflow asset, in *Media* ([sharing/defaults.md](../library/sharing/defaults.md)). It's Load Sequence → Save Media: a sequence made a video file.

- **Its Group Inputs** are the Sequence and Save Media's settings (Folder, File, Container, If Exists, Video Codec, Audio Codec, Quality, Encoding Speed, Hardware, Extra Arguments and Timeout). If Exists is Number rather than Save Media's Overwrite, so a render never replaces a file.
- **Its outputs** are Save Media's (Media, Path, Folder, File Name and Encoder).
- **Who runs it.** The Video Sequencer's Render Video runs Essentials' copy of it ([editors/sequencer.md](../editors/sequencer.md#rendering-a-video)). An agent or another workflow can too, by its key (`lib@essentials:default-render-sequence:root`, with Run Workflow) or the user's copy's.

## Edit decision lists

Export Sequence, and the Video Sequencer's Sequence › Export, write a sequence for another editor (`sequences/lists.py`). Folder empty is the sequence's own, File empty is its name, and the format's extension is added.

- **OpenTimelineIO** (`.otio`): the sequence as it is, everything in it, with its files' paths relative to the list's folder.
- **CMX 3600** (`.edl`), through `otio-cmx3600-adapter`: V1's strips that aren't muted, as events, with their cross-dissolves and the markers on them (`LOC`, in capitals, as the format has them).
  - The gap before the first strip, and each colour strip, are black (`BL`), so the record times hold.
  - Each file is a reel, named in its name's letters and digits, eight at most and none shared. Its path is in a `FROM CLIP` comment.

**Cross-dissolves.** A cross-dissolve's list starts the incoming clip early in its file. When its file has too few frames before the cut, the dissolve starts at the cut instead.

**What's left out.** What CMX 3600 can't hold is said, a sentence each, in Left Out and in the Sequencer's warnings: strips above V1, sound strips (JIG lists only the picture), muted strips, colours, reels named apart from their files, a dissolve moved, and markers away from V1's strips.

**Reading a list.** Load Sequence reads another editor's list too: an `.otio`, or a CMX 3600 `.edl` at Frame Rate, which the format doesn't say.

- An `.edl`'s black is nothing there.
- A cross-dissolve's incoming clip takes its file from its `TO CLIP` comment, since the adapter gives it the outgoing clip's.
- Markers on another editor's clips become the sequence's, once each.
- A file the list names that isn't there, or a clip with no file, is looked for beside the list and then among the files, by its file's name, its name or its reel. One that isn't found is said, by its reel.
- A list's source times are frames into each file, so a file whose own timecode doesn't start at zero isn't offset by it yet.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Where a sequence lives | A scene in a `.blend` file | An `.otio` file of its own | Other editors read it, and edit decision lists come from it |
| Cross-dissolves | An effect strip in a channel above two overlapping strips | A transition at the cut between two strips of a channel | OpenTimelineIO's and edit decision lists' way |
| Frames | Counted from 1, the scene's start | Counted from 0 in the file, shown from 1 | As the Media Player counts them |
| Channels | One kind of channel, any strip in any of them, a movie's sound added below it | Video channels over audio channels, a movie in V1 and its sound in A1 | As most video editors, OpenTimelineIO's tracks and CMX 3600's channels have them, and as Blender's typed channels proposal (2022 VSE workshop) would |
| Linked strips | Connected strips (4.3), or a movie's sound by selection | A shared link that moves, trims, cuts and removes them together | An agent edits one strip and its sound follows |
| Strip kinds | Effects, text, scenes, masks, meta strips and more | Movie, sound, image and colour strips | The kinds OpenTimelineIO and edit decision lists hold, first |
