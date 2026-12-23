# Reading and editing media

> Status: Implemented.

This page covers the nodes that give Media and change it: reading files, making sound, speech and music, and editing Media and its sound. Each editing node adds a step to the [recipe](recipes.md); nothing is encoded until Save Media or Extract Frames. Where these depart from Blender, and why, is in [Departures from Blender](README.md#departures-from-blender).

## Reading media

- **Media Info** (Path → Duration, Width, Height, Frame Rate, Frames, Video Codec, Audio Codec, Sample Rate, Channels, Bit Rate, Streams, Tags) says what a video, sound or picture file holds, read by FFprobe.
  - Width and Height are the first video stream's as shown. So a phone's video filmed on its side (a display matrix of 90°) is taller than wide. A cover picture in a song isn't video.
  - Frames is the file's count, or the duration times the frame rate when the file doesn't give one.
  - Streams is an object for each stream: `index`, `type` and `codec`, with `width`, `height` and `frame_rate`, or `sample_rate` and `channels`, and `language` when tagged.
  - Tags are the file's own (title, artist…).
  - What the file hasn't is 0 or empty.

  It has no side effects, so an agent reads files without asking. It isn't cached.
- **Load Media** (Path → Media) gives a file as Media, once FFprobe has read it. So a file that isn't media is an error here rather than at the save. Its first video stream and first sound stream are what's used. It isn't cached, since the file can change.
- **Images to Video** (Images, Folder, Frame Rate → Media) gives pictures as Media, a picture a frame at Frame Rate (24, Blender's default).
  - **Images** is a list of their paths in order (Load Folder's Contents), or of pictures made in a run (VAE Decode's Images, a video's frames, [ai/models/video.md](../../ai/models/video.md)), which an Image links into as JSON.
  - With no Images, it takes every picture in **Folder** by name, numbers as numbers (`shot2` before `shot10`).
  - It reads PNG, JPEG, WebP, BMP, TIFF, TGA, EXR and DPX. Each picture is fitted to the first's size, its shape kept with black bars.
  - FFmpeg reads them through a list file (its concat demuxer, a picture a frame). Its filter graph is kept as it is when a picture's size differs, which would otherwise drop frames.
  - It isn't cached, since a folder's pictures can change.

## Generating sound

Tone, Noise and Silence make sound rather than read it. They give Media that starts from `generate`:

```json
{"generate": {"kind": "tone", "waveform": "sine", "frequency": 440, "amplitude": 0.5, "duration": 5}, "steps": []}
```

So their sound is saved, joined, mixed and changed as any other. It's made by FFmpeg's source filters in the same run as the rest (`media/generators.py`). Each is stereo at 48 kHz, with no video, for Duration seconds (5 by default, at most ten hours). Amplitude is from 0 to 1, full scale; its default, 0.5, is 6 dB under it.

- **Tone** (Waveform, Frequency, Amplitude, Duration → Media) plays Sine, Square, Sawtooth or Triangle at Frequency Hz, 1 to 20,000 (by default 440, the A above middle C), by `aevalsrc`. The waveforms are the simple ones, which alias a little at high frequencies.
- **Noise** (Colour, Amplitude, Seed, Duration → Media), by `anoisesrc`, the same on both sides:
  - **White** has every frequency alike (a hiss);
  - **Pink** has less of the high ones (rain);
  - **Brown** has less still (a rumble).

  The same Seed makes the same noise, so a result is cached and a proxy reused.
- **Silence** (Duration → Media) is a pause to put between Media with Concatenate, where it's black when the rest has video; or sound for Media that has none. It's made by `anullsrc`.

## Speech

The Speech submenu's **Load Speech Model** and **Transcribe Audio** (Speech Model, Media, Language → Text, Segments, Language) hear what's said in Media's sound with Whisper. They run on JIG's image runtime rather than FFmpeg alone: FFmpeg makes the sound, after the recipe's steps, into a 16 kHz mono WAV for it.

**Speak Text** (Speech Model, Text, Voice, Seed → Media, Seconds) says English text with Phonon. It gives Media for Save Media and the other nodes here.

They're described with the other models JIG runs, in [ai/models/sound-and-3d.md](../../ai/models/sound-and-3d.md#transcribing) and [speaking](../../ai/models/sound-and-3d.md#speaking).

## Music

The Music submenu's **Load Music Model** and **Generate Music** (Music Model, Caption, Lyrics, Language, Duration, BPM, Key, Seed → Media, Seconds) make music from a caption and lyrics with ACE-Step 1.5, on JIG's image runtime. They give a 48 kHz stereo WAV as Media, for Save Media and the other nodes here. They're described with the other models JIG runs, in [ai/models/sound-and-3d.md](../../ai/models/sound-and-3d.md#making-music).

Notes played by JIG's synth are [Render Notes](../notes.md#the-synth).

## Editing media

- **Trim** (Media, Start, End → Media) keeps Start to End seconds (End 0 is to the end), video and sound together. A trim after another counts from where that one starts.
  - **As a seek.** A trim before any step that changes timing, other than Speed, becomes the input's seek (`-ss`, `-t`) rather than a filter. FFmpeg goes straight to Start, frame-exact, so the last 10 s of a 10-minute video take a second, not the time to read the rest. Speed only scales time, so a trim after it is a seek too, its times scaled back.
  - **As a filter.** After a step that changes timing otherwise (Fade, Mix Audio, Concatenate, Filter…), a trim is FFmpeg's `trim` and `atrim` filters.
- **Speed** (Media, Factor → Media) makes it faster or slower by Factor: 2 is twice as fast and half as long. Video (`setpts`) and sound (`atempo`, which keeps its pitch, chained below a half) change together. The frame rate stays, with frames dropped or shown twice to keep it (`fps`).
- **Transform** (Media, Operation, Width, Height, X, Y, Angle, Axis → Media) changes the picture by its Operation menu. Sound passes through.
  - **Scale** to Width × Height in pixels. Either 0 keeps the shape from the other (and even, as encoders need).
  - **Crop** to Width × Height at X, Y from the top left. 0 is to the right or bottom edge. Going past the frame is an error naming the frame's size.
  - **Rotate** by Angle degrees counter-clockwise, as Blender's Rotate node turns a picture. 90, 180 and 270 turn the frame; other angles keep its size, with black corners.
  - **Flip** X (left and right), Y (top and bottom) or both, Blender's Flip node's axes.
- **Concatenate** (Media, a [multi-input socket](../../graph/nodes/special-sockets.md#multi-input-sockets) → Media) puts Media end to end, in its links' order, with FFmpeg's `concat` filter.
  - Each part is fitted to the first video's size (its shape kept, with black bars) and frame rate.
  - A part with no video is black, and one with no sound is silence, for its length.
  - Each part's sound is made as long as its video (padded, or cut), so the next part starts on time though a sound encoder's padding makes it longer.
  - A Concatenate of Concatenates is one join.
- **Filter** (Media, Video, Audio → Media) gives FFmpeg's own filters, for what has no node.
  - Video and Audio are each one chain, as after `-vf` and `-af` (`eq=brightness=0.1,hue=s=0`, `highpass=f=200`), added to the video or the sound in turn. Empty leaves it as it is. A `;` or a `[label]`, which would leave the chain, is an error.
  - Only filters that read and write no files are taken ([below](#filter-and-files)).
  - FFmpeg says when a filter is wrong, at Save Media. A filter that changes timing isn't known to the steps after it.
- **Audio** (Media, Operation, Volume, Loudness, Fade In, Fade Out → Media) changes the sound by its Operation menu. Video passes through.
  - **Volume** multiplies it, as Blender's strip Volume does: 2 is twice as loud, 0 silent.
  - **Normalize** makes it as loud as Loudness says, in LUFS: -16 by default, for speech and the web; -23 for broadcast. It uses FFmpeg's EBU R128 `loudnorm` in one pass, bringing loud and quiet parts closer, and returns to the sound's sample rate after.
  - **Fade** brings it up from silence over Fade In seconds, and down over the last Fade Out seconds.
  - **Mute** silences it, keeping the track. Save Media's Audio Codec None, by contrast, leaves sound out.
- **Mix Audio** (Media, Audio, Volume, Start → Media) mixes another Media's sound into Media's own (`amix`, at their own levels rather than halved), from Start seconds and at Volume, for as long as Media lasts. With no sound of its own, Media gets the other's, made up to its length with silence. Media's video is kept, and the other's isn't used.
- **Replace Audio** (Media, Audio, Start → Media) gives Media's video with another's sound instead of its own, from Start seconds, cut where Media ends.

### Filter and files

A Preview plays Media by encoding it ([recipes.md](recipes.md#playing-media)), and Filter isn't a side-effect node, so it runs without asking, in a live run too. So Filter's chains can't touch files:

- **Only filters on a list are taken**, those that read and write no files: colour, shape, time, blur and sharpening, interlacing, drawing and scopes, and the sound filters. Anything else is refused, `movie`, `amovie`, `subtitles`, `ass`, `lut1d`, `lut3d`, `metadata`, `sendcmd`, `zmq`, `ladspa` and `frei0r` among them, and so is a filter FFmpeg adds later until it's added here. The list is `ALLOWED` in `engine/jig/media/user_filters.py`.
- **Options that name a file are refused** on the filters that have one: Curves' `psfile` and `plot`, Draw Text's `fontfile` and `textfile`, `loudnorm`'s `stats_file` and `firequalizer`'s `dumpfile`. Those filters take their options by name, since one given by its place could be the file. Any option written `/name=`, which FFmpeg reads from a file, is refused on every filter.
- **The chain is read as FFmpeg reads it**, its `\` escapes and `'…'` quotes taken out at both of its levels, so a quoted or escaped name (`'mov'ie`) is checked as the filter it is.
- **Save Media's Extra Arguments** take only options on a list, none of them filters or inputs (`-vf`, `-filter_complex`, `-i` are refused) or files ([saving.md](saving.md#extra-arguments)).

Subtitles burned in from a file, a 3D LUT and a Photoshop curve need nodes of their own, which would take the file as a path in the files folder.

## Sound effects

Equalizer, Dynamics, Echo, Modulation and Pitch change Media's sound with FFmpeg's audio filters. Video passes through. Each is a step in the recipe (`{"op": "dynamics", "kind": "compressor", "threshold": -20, …}`, `media/effects.py`), run in the same FFmpeg run as the rest.

- **Operation menus.** Each but Pitch has an Operation menu, as Audio has. An input only some of its operations use is hidden for the others.
- **Checked.** A step a model writes is checked as the others are, each number against its range.
- **Length kept.** Each keeps the sound's length: the repeats of Echo, Chorus and Reverb that would ring past the end are cut there.

The nodes:

- **Equalizer** (Media, Operation, Frequency, Q, Gain → Media) uses FFmpeg's two-pole filters at Frequency Hz (1000 by default). Q is how narrow (0.707, even, by default). Frequency is under half the sound's sample rate.
  - **Low Pass** keeps what's under Frequency, and **High Pass** what's over it.
  - **Band Pass** keeps what's around it, and **Notch** takes it out.
  - **Low Shelf** and **High Shelf** raise or lower everything under or over it by Gain dB, as bass and treble do. **Peak** does so to what's around it.
- **Dynamics** (Media, Operation, Threshold, Ratio, Attack, Release, Makeup → Media):
  - **Compressor** lowers what's over Threshold dB by Ratio (`acompressor`);
  - **Limiter** keeps every peak under Threshold, from -24 dB (`alimiter`, its own levelling off);
  - **Gate** lowers what's under Threshold, such as the hiss between words, by Ratio (`agate`).

  Attack and Release are milliseconds, a limiter's Attack at most 80. Makeup raises it all after, in dB.
- **Echo** (Media, Operation, Delay, Decay, Room, Impulse, Mix → Media):
  - **Echo** repeats the sound every Delay ms, the first at Mix and each after Decay times the last, until they're under -60 dB (`aecho`).
  - **Reverb** convolves it with an impulse (`afir`). The impulse is the Impulse linked, a recording of a place's sound: any Media, its first 30 seconds. With none linked, it's a room made of noise, different on each side, dying away to -60 dB over Room seconds and softened above 6 kHz.

  Mix is how much is the effect; the sound itself is at 1 - Mix.
- **Modulation** (Media, Operation, Rate, Depth → Media) moves the sound Rate times a second, by Depth from 0 to 1:
  - **Chorus** as two more voices;
  - **Flanger** and **Phaser** as a sweep (their Rate at most 10 and 2);
  - **Tremolo** its volume, and **Vibrato** its pitch.
- **Pitch** (Media, Semitones → Media) makes it higher or lower by Semitones (12 an octave), up to two octaves either way, keeping its length. It's played at another rate (`asetrate`), then brought back to its length with `atempo`, as Speed is, so it needs no library FFmpeg may lack.
