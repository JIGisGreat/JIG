# Notes and MIDI

> Status: **Implemented**. Notes are a value that nodes and agents write, read from MIDI files and write to them, and play by JIG's own synth as Media. A MIDI file is a strip in a [sequence](sequences.md), heard by the synth. A piano roll to write them by hand isn't planned for now.

The Media › Notes submenu's nodes (`nodes/media/notes.py`, `synth.py`) work over `engine/jig/music/` and the `load_midi`, `save_midi` and `render_notes` operations (`operations/notes.py`, `synth.py`). MIDI files are read and written with [mido](https://mido.readthedocs.io/) (`mido`, MIT), and notes are played in NumPy, in Python. So nothing else is installed: no SoundFonts and no system libraries.

## Notes

**Notes** is a socket type (`notes`). Its value is a list of notes, in order of when they start, each as MIDI has it (`music/notes.py`):

```json
[{"pitch": 60, "start": 0, "length": 4, "velocity": 100, "channel": 1}]
```

- **Pitch** is a MIDI note number, 0 to 127, or its name with its octave, as scientific pitch has it. Middle C is C4 and 60. `F#3`, `Bb2` and `c-1` (0) are names too. A name is made its number.
- **Start** and **Length** are in steps, counted from 0. A step is a part of a beat, as the Timeline counts in steps ([timeline.md](../editors/timeline.md#frames-seconds-or-steps)): at 4 Steps per Beat, a step is a sixteenth note in 4/4. A step may be a fraction, for what isn't on the grid. Seconds come from a Tempo only where notes are played or written, so the same notes play faster in a faster sequence.
- **Velocity** is how hard a note is played, 1 to 127; 100 when it's left out.
- **Channel** is 1 to 16; 1 when it's left out. 10 is General MIDI's drums.

**Checked as it comes.** A note without its start is at 0, and without its length is a step long. Anything else, such as a field it doesn't take or a number out of range, is an error saying what it takes. JSON links into Notes (`conversions.py`), so a model's list of notes, or one note alone, is checked and made whole as it comes. Notes links out as JSON, for the list nodes. A list holds at most 100,000 notes, more than a long piece has.

## Patterns

**Notes from Pattern** (Pattern, Pitch, Velocity, Accent, Step Length, Start, Repeat, Channel → Notes, Steps) writes notes as a step sequencer or a tracker has them (`music/patterns.py`). Each line is a voice, and all lines start together. Each token on a line is a step:

- **A note's name or number** plays it (`C4`, `F#3`, `60`). `@` gives its velocity (`C4@80`), and `+` plays several at once (`C4+E4+G4`).
- **`x`** plays the line's pitch at Velocity, and **`X`** the same at Accent. A token of only `x`, `X`, `.` and `-` is a step for each character, so `x...x...` is eight steps.
- **`-`** holds what's playing a step longer, and **`.`** is a rest.
- **`|`** is a bar line, there to read. A line starting with `#` is a comment.
- **A line's pitch.** A line may start with its pitch for `x` and a colon (`36: x...`). Or it may start with a drum's name, which plays its General MIDI note on channel 10: kick, rim, snare, clap, hat, pedal, open (an open hat), tom, low tom, high tom, crash, ride, tambourine, cowbell. A line without one plays `x` at Pitch on Channel.

**Timing.** Each token is Step Length steps long (1 is a step; 4 is a beat at 4 Steps per Beat). The pattern starts at step Start and plays Repeat times. Its length is the longest line's. Steps is where it ends, its rests at the end included, for Save MIDI's Length.

A token that isn't one of these is an error naming its line.

```
kick:  x... x... x... x...
snare: .... x... .... x...
hat:   x.x. x.x. x.x. x.x.
```

## MIDI files

- **Load MIDI** (Path, Steps per Beat → Notes, Tempo, Steps, Beats) reads a `.mid` or `.midi` file's notes, every track's, in steps at Steps per Beat. A note's channel is numbered from 1.
  - **Tempo** is the file's first Set Tempo, 120 when it has none. Later changes aren't followed, since notes are played at the tempo they're given.
  - **Steps and Beats** are how long it is: its longest track's length, or where its last note ends.
  - **Note ends.** Each Note Off, or Note On with velocity 0, ends the earliest note of its pitch and channel still playing. A note never ended ends with its track.
  - **A damaged file** is refused, saying why: one that ends before its tracks do, or a header with no tracks.
  - It isn't cached, since the file can change.
- **Save MIDI** (Notes, Folder, File, Tempo, Steps per Beat, Length, If Exists → Notes, Path, Folder, File Name) writes notes as a type 1 MIDI file: a track for the tempo and 4/4, then a track for each channel, named for it, at 960 ticks a beat.
  - **Length** is how long the file is, in steps, so a pattern's rests at its end are kept. 0 ends it with the last note.
  - **File** is given `.mid` when it hasn't `.mid` or `.midi`.
  - **If Exists** overwrites, numbers the name or stops, as the other save nodes do.

The Video Sequencer reads a MIDI file's notes through `GET /api/media/notes`, as Load MIDI does.

## The synth

**Render Notes** (Notes, Tempo, Steps per Beat, Waveform, Attack, Decay, Sustain, Release, Cutoff, Resonance, Volume, Channel, Drums, Length → Media, Seconds) plays notes by JIG's synth (`music/synth.py`). It gives Media of one channel of 16-bit samples at 48 kHz, to save, mix or change as any Media.

- **Timing.** Each step is 1 / Steps per Beat of a beat at Tempo. The sound lasts until its last note dies away, or Length steps when that's longer, so a pattern's rests at its end are kept.
- **Panels.** Its [panels](../graph/nodes/menus-and-panels.md#panels) fold the instrument's shape: **Envelope** holds Attack, Decay, Sustain and Release, and **Filter** holds Cutoff and Resonance.

How it sounds:

- **The instrument.** Each note is Waveform's oscillator at its pitch, with A4 at 440 Hz in equal temperament.
  - Waveform is Sine, Square, Sawtooth or Triangle. The Square and Sawtooth are band-limited at their jumps (PolyBLEP), so high notes don't alias.
  - An ADSR envelope shapes it: Attack is the seconds to its loudest, Decay the seconds down to Sustain's level, which is held while the note is, then Release once it ends.
  - A resonant low-pass filter (RBJ's biquad) takes away what's above Cutoff Hz. It rings there as Resonance (Q) is raised. At 20,000 it takes nothing away.
  - A note is as loud as its velocity times Volume.
- **Instruments.** Channel plays only that channel's notes; 0 plays every one. A Render Notes is an instrument, so several, each with its Channel and sound, are put together by Mix Audio.
- **Drums.** With Drums on, channel 10's notes are General MIDI's drums. They're made of tones swept and noise, as drum machines make them: kicks, snares, rim, clap, hats closed, pedal and open, toms at their pitches, crash, splash, china and ride cymbals, tambourine and cowbell, and a short tick for another note. A drum sounds for its own length, whatever its note's.
- **Loudness.** Notes played together add. What adds past full scale is bent down softly from 90%, rather than clipped.

**Speed and the cache.** A voice depends only on its pitch and how long it's held. So each is made once a render and added at each note's start, and a pattern repeated costs what one bar does.

- What's rendered is written once as a WAV in the cache's `synth/`, named by the notes and settings that made it. So the same notes rendered again are the same file.
- The file is made again if it was swept. One nothing has asked for in an hour is swept, as peaks are.
- Render Notes isn't cached for that reason. It runs each time, quickly once the file is there.
- At most 20 minutes is rendered, since that's what's held in memory while it's made.

## In a sequence

A MIDI file added to a sequence, by Add Strip or dropped in the Video Sequencer, is a **sound strip** in an audio channel, as a sound file is (`operations/sequences.py`).

- **Its length.** Its notes' beats are played at the sequence's Tempo, so its length is the file's beats at the Tempo when it's added: eight beats at 120 are four seconds.
- A file with no notes isn't added.
- It's moved, trimmed and split as any sound strip. The Video Sequencer and the Timeline draw its notes in it ([sequencer.md](../editors/sequencer.md#midi-strips)).

**How it's heard.** The synth plays it, at the sequence's Tempo and as long as the file, with Render Notes' defaults: a Triangle with a short attack and release, and the drum kit on channel 10 (`render_midi`). Load Sequence's Media has the WAV in its place. The Video Sequencer plays it as a sound file, asking for it with `GET /api/media/synth`.

A MIDI file's programs aren't followed, so every channel but the drums' is the one instrument. For a sound of its own, use Load MIDI, a Render Notes for each channel, and Mix Audio.

## Departures from step sequencers, trackers and synths

Blender has no notes, so JIG follows the tools that write them as text, step sequencers' `x...` and trackers' rows, and plays them as a simple subtractive synth does: an oscillator, an envelope and a filter.

| Behaviour | Them | JIG | Why |
|---|---|---|---|
| Time | Ticks (MIDI), rows (trackers), steps of a fixed sixteenth | Steps at Steps per Beat, a fraction allowed | One count with the Timeline's, whatever the grid |
| A pattern's voices | A track or a column each, in a grid | A line each, in text | Agents and workflows write it, and a person reads it |
| A drum's pitch | Picked from a kit | Its General MIDI name, `kick:` | It reads as what it is, and plays on any General MIDI kit |
| Sound | A SoundFont, or a synth's patch per program | JIG's synth, an instrument a Render Notes, programs not followed | Nothing to install, and every setting a socket a workflow or agent sets |

## Open questions

- None for now.
