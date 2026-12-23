# Saving media

> Status: Implemented.

This page covers the two nodes that run a [recipe](recipes.md) through FFmpeg and write files: Save Media, with its containers, codecs, quality, speed and GPU encoding; and Extract Frames, which saves Media's frames as pictures. Where these depart from Blender, and why, is in [Departures from Blender](README.md#departures-from-blender).

## Save Media

**Save Media** (Media, Folder, File, Container, If Exists, Video Codec, Audio Codec, Quality, Encoding Speed, Hardware, Extra Arguments, Timeout → Media, Path, Folder, File Name, Encoder) is the encode. It saves as the save nodes save: Folder and File are as theirs, and If Exists is Overwrite, Number or Error, as Download File's.

- **Safely.** It's written beside the file and renamed into place when FFmpeg has finished. So a failed or cancelled save leaves what was there, and a save may replace its own source.
- **Progress** shows on the node, from FFmpeg's `-progress` against the result's length.
- **Outputs:** the file as Media, to go on from; its path, folder and name; and the video encoder used.
- **Panels.** Its [panels](../../graph/nodes/menus-and-panels.md#panels) fold the rest: **Encoding** holds Video Codec, Audio Codec, Quality, Encoding Speed and Hardware, and **Advanced** holds Extra Arguments and Timeout.

**Timeouts.** Save Media's and Extract Frames' Timeout stops FFmpeg after that many seconds. 0, the default, waits as long as it takes, since an encode can take hours. FFprobe has a minute to read a file, for a network folder that stalls.

**Extra Arguments** are more FFmpeg output options, as on its command line (`-r 30`, `-b:a 320k`, `-map 0:s?`), from a list ([below](#extra-arguments)). They come after Save Media's own, so they win. Save Media declares side effects, so an agent asks before it saves.

**Kinds of file.** Container says what to write, and gives File its extension, as Blender's File Format does its output path. A media file's extension is replaced (`holiday.mov` saved as MPEG-4 is `holiday.mp4`), and anything else's is kept (`holiday.v2` is `holiday.v2.mp4`). Container is one of:

- **MPEG-4** (the default, with File `output`), Matroska, QuickTime, WebM or GIF;
- for sound alone, MP3, M4A, AAC, WAV, FLAC, Ogg or Opus;
- **Same as Source**, which keeps the source file's kind (with Copy codecs, a cut that isn't encoded again). It's an error when that's one Save Media doesn't write (`.avi`);
- **From File Name**, which lets File's own extension decide, as a path linked in gives it.

Container is a socket like any other, so it decides even when File is linked. From File Name is how a linked path decides instead.

**Codecs.** Auto codecs are each kind's usual ones:

- `.mp4`, `.m4v` (From File Name only), `.mov` and `.mkv`: H.264 and AAC;
- `.webm`: VP9 and Opus;
- `.gif`: GIF, with a palette made for the clip, and no sound;
- for sound alone, `.mp3`, `.m4a` and `.aac` (AAC), `.wav` (16-bit PCM), `.flac`, `.ogg` and `.opus` (Opus).

Any other extension is an error listing these. Video Codec is Auto, H.264, H.265, AV1, VP9, ProRes, Copy or None. Audio Codec is Auto, AAC, Opus, MP3, FLAC, PCM, Copy or None. None leaves that stream out. FFmpeg says when a container can't hold a codec.

**Copy** keeps a stream as it is.

- It's quick: a 10-minute 720p video in 0.6 s.
- A copied stream can't be changed by any step but a Trim before the rest (Video Codec Copy, say, with Audio's steps); trying is an error.
- A Trim is cut at the keyframe before Start.

**Streams.** Only the first video and first sound stream are kept. Others (subtitles, more sound) need Extra Arguments' `-map`.

**Pixel formats.** A source that isn't 4:2:0 (pictures, ProRes) is made so for H.264, H.265, AV1 and VP9, as players expect. It keeps 10 bits for all but H.264. An odd width or height loses its last pixel.

### Extra Arguments

**Only options on a list are taken**, each with as many values as it takes (`check_extra`, `engine/jig/media/extra_arguments.py`). Many of FFmpeg's options read or write a file of their own, and an argument that isn't an option's value is another output, written where it names. So anything else is refused, and so is an option FFmpeg adds later until it's added here. The list:

- **Codecs and encoding:** `-c` (`-codec`, `-vcodec`, `-acodec`, `-scodec`), a codec's name only; `-b`, `-maxrate`, `-minrate`, `-bufsize`, `-crf`, `-cq`, `-qp`, `-q` (`-qscale`), `-qmin`, `-qmax`, `-global_quality`, `-preset`, `-profile`, `-tune`, `-level`, `-tier`, `-rc`, `-rc-lookahead`, `-cpu-used`, `-deadline`, `-speed`, `-quality`, `-usage`, `-row-mt`, `-tile-columns`, `-tile-rows`, `-lag-in-frames`, `-aq-mode`, `-spatial-aq`, `-temporal-aq`, `-b_ref_mode`, `-multipass`, `-compression_level`, `-application`, `-vbr`, `-cutoff`, `-frame_duration`, `-g`, `-keyint_min`, `-bf`, `-refs`, `-sc_threshold`, `-force_key_frames`, `-flags`, `-threads`, `-strict`.
- **x264's and x265's own settings:** `-x264-params`, `-x264opts` and `-x265-params`, `key=value:key=value`, with only keys that read and write no file (rate, GOP, motion, psychovisual, colour and HDR settings; not `stats`, `qpfile`, `cqmfile`, `csv`, `analysis-save` or `zonefile`), and no `/` in a value.
- **Pictures:** `-r`, `-s`, `-aspect`, `-pix_fmt`, `-color_primaries`, `-color_trc`, `-colorspace`, `-color_range`, `-chroma_sample_location`, `-field_order`, `-fps_mode` (`-vsync`).
- **Sound:** `-ar`, `-ac`, `-sample_fmt`, `-ch_layout` (`-channel_layout`).
- **How much:** `-t`, `-to`, `-frames` (`-vframes`, `-aframes`), `-fs`, `-shortest`.
- **Streams and the container:** `-map`, `-map_metadata`, `-map_chapters`, `-metadata`, `-disposition`, `-tag` (`-vtag`, `-atag`), `-an`, `-vn`, `-sn`, `-dn`, `-movflags`, `-brand`, `-write_tmcd`, `-timecode`, `-avoid_negative_ts`, `-max_muxing_queue_size`, `-muxdelay`, `-muxpreload`, `-id3v2_version`, `-write_id3v1`, `-write_xing`, `-cues_to_front`, `-reserve_index_space`, `-fflags`.

Each may have a stream after it (`-b:v`, `-metadata:s:a:0`). Not on it: filters and inputs, which go through Filter and Media ([reading-and-editing.md](reading-and-editing.md#filter-and-files)); the container (`-f`), which is Container's; and two-pass encoding, presets from files, progress and statistics files, reports, SDP files, bitstream filters and the segment and HLS muxers' options.

## Quality, speed and GPUs

**Quality and speed.** Quality is one slider for every encoder, from 0, smallest, to 100, best; a value outside it, linked or typed, is refused rather than clamped. It's put on each encoder's own scale:

- CRF 51 to 0 for x264 and x265 (55 is CRF 23, FFmpeg's own default);
- 63 to 0 for SVT-AV1 and VP9;
- NVENC's `-cq`, VA-API's and AMF's QP, Quick Sync's ICQ, and VideoToolbox's `-q:v`;
- ProRes's profile (Proxy, LT, standard, HQ, by quarters).

Sound is AAC at 192 kb/s, Opus at 128 kb/s, or MP3's VBR quality 2.

Encoding Speed is Blender's Slowest, Good or Realtime: x264's and x265's `slower`, `medium` or `superfast`, NVENC's `p7`, `p4` or `p1`, and the like for the rest. Slower makes a smaller file at the same Quality.

**GPUs.** Hardware is what encodes the video:

- **Auto** (the default) uses a GPU's encoder when one works here for the codec, and the CPU otherwise. It tries NVIDIA's NVENC, VA-API (Intel and AMD on Linux), Intel Quick Sync, AMD's AMF and Apple's VideoToolbox, in turn.
- **CPU** never uses a GPU.
- **Picking a GPU** uses only it. When it can't, it's an error saying why: FFmpeg wasn't built with its encoder, it has none for the codec, or it didn't work here.

FFmpeg lists the encoders it was built with whether or not the machine has the GPU. So whether one works is found by encoding a few frames with it, once while the engine runs. Frames are decoded and filtered on the CPU and handed to the GPU to encode (`hwupload` for VA-API and Quick Sync). Encoder says which was used. In Docker the GPU must be passed through ([architecture/deployment/settings.md](../../architecture/deployment/settings.md#the-gpu-in-docker)).

## Extract Frames

**Extract Frames** (Media, Mode, Time, Every, Rate, Folder, File, Format, Quality, Overwrite, Timeout → Paths, Folder, Count) saves Media's frames as pictures. Its steps run in the same FFmpeg run, with progress on the node.

Mode is one of:

- **One Frame**, at Time seconds. It's a seek, so it's quick anywhere in a long video.
- **Every Nth Frame**: 1 is every frame, 10 the 1st, 11th, 21st…
- **At a Rate** of frames a second: 1, the default, is a frame a second; 0.1 is one every 10 s.

**Names.** File names them as Blender names an image sequence. The last run of `#`s is the number, as wide as the run: `frame_####`, the default, gives `frame_0001.png`. A name without one has four digits added, except for One Frame. They're numbered from 1, in order.

**Format** (PNG, JPEG, WebP, as Blender's File Format) gives the extension, replacing a picture's. Quality is JPEG's and WebP's.

**Writing.** They're written to a hidden folder beside them, and moved into place when FFmpeg has finished. With Overwrite (Blender's, on by default) off, a picture already there is an error, and none are moved. Overwrite and Timeout are folded in its **Advanced** panel ([panels](../../graph/nodes/menus-and-panels.md#panels)).

The outputs are the pictures' paths in order, their folder, and how many. It declares side effects.
