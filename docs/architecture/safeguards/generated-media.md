# Generated media

> Status: Implemented. `engine/jig/provenance/`, `runtimes/licences.py`, `operations/likeness.py`; Preferences › AI › Models and Add Model (`src/lib/editors/preferences/LicenceDetails.svelte`); the question on the approval card (`src/lib/editors/chat/ApprovalCard.svelte`).

Where pictures, video and sound JIG makes came from. This page covers the mark written into what a model makes, how it's kept through edits and saves, a model's licence shown where its file is chosen, and consent asked before a picture of someone is used to keep who's in it.

## Made by a model, and said so

**What a model makes says so in its own file**: JIG and its version, the model files' names, and that a model made it. The mark is written as the picture or sound is kept in the cache, so it travels with the image reference or the Media, and whatever is saved of it carries it.

- **Made** is IPTC's digital source type `trainedAlgorithmicMedia`: what a model made whole. VAE Decode's pictures of a sampled latent (a video's frames too), Speak Text's speech and Generate Music's music. Sample notes the diffusion model and its LoRAs in the latent it gives, so VAE Decode knows them; a latent only encoded and decoded again, never sampled, carries the mark its picture had, and none if it had none.
- **Edited** is `compositeWithTrainedAlgorithmicMedia`: a picture a model changed. Upscale Image and Restore Faces, named by their model's file, and a latent VAE Encode made of a picture a model didn't make whole, sampled again: image to image, inpainting, and a video from a Start Image. A picture already made by a model stays made, its models and the editor's both named.
- **Its words** are "Made by a model with JIG 0.8.0: z_image_turbo.safetensors" (or "Edited by a model…"), the models after the colon.
- **No prompt.** The prompt, the seed and the settings aren't written: a picture shared shouldn't tell what its maker typed. The mark says only that a model made it, which one, and with what.
- **The model files' names travel with it.** Every picture, video or sound shared carries the names of the files that made it, LoRAs' too, so a file named for someone or something says so wherever the picture goes. Rename a file before using it if its name shouldn't be shared.
- **A name is kept whole.** The text is UTF-8, so a name in any script stays as it was, and a name with a comma in it is quoted, as CSV quotes it, so the list reads back as the names it was.

### By format

| Format | What it holds |
|---|---|
| PNG | XMP in an `iTXt` chunk (`XML:com.adobe.xmp`: `xmp:CreatorTool`, `Iptc4xmpExt:DigitalSourceType`, `Iptc4xmpExt:AISystemUsed`, the models), and `iTXt` Software, Source (the models) and Comment (the words) |
| JPEG, WebP | The same XMP, and EXIF's Software |
| EXR | Header attributes: `comments` (the words), `software`, `digitalSourceType`, `aiSystemUsed` |
| WAV | Its `LIST` `INFO` chunk, one it had or one added: ICMT (the words) and ISFT |
| Video and sound Save Media writes | FFmpeg's `comment` (the words) in every container that keeps one (MP4, MOV, Matroska, WebM, MP3, M4A, WAV, FLAC, Ogg, Opus); `digital_source_type` and `ai_system_used` too where the container keeps tags of its own (Matroska, WebM, MP3, FLAC, Ogg, Opus) |

GIF and raw AAC keep no metadata, so a video saved as one carries no mark. C2PA's signed manifests aren't written: they need a signing certificate and a package JIG doesn't ship.

**What someone else wrote stays.** JIG writes its own mark again where it finds one (in any of PNG's text chunks), but never replaces a comment, an XMP packet or a WAV's comment a person or another program wrote: its own field is added only where there's none, so a picture whose Comment is the user's carries the mark in its XMP alone. **Another program's mark is carried as it was written**: its XMP packet, read wherever it gives IPTC's digital source type, goes on into what's made of the picture, and JIG's words and software aren't added, as JIG didn't make it.

### Kept through Save

- **Save Image** copies a PNG saved as PNG byte for byte, whoever marked it, so its chunks stay. A picture it writes anew (a JPEG, a WebP, a PNG of another format) is stamped with the mark read from the picture it saves, and an EXR carries its source's mark, an EXR's attributes as they were written, in the one pass that writes it. The rest of a picture's metadata (a camera's EXIF) still isn't kept, as before.
- **Save Media** reads the mark of what its recipe reads: a picture's or a WAV's in the file (every picture of a sequence, not only its first), a video's or sound's in its tags, as FFprobe gives them. Pictures and sound that all carry "made" save as made; made media joined with anything that isn't (a recording, another clip, a frame no model made) saves as edited, naming every model.
- **Reading a mark** reads only what holds it: a picture's chunks before its pixels, an EXR's header, a WAV's chunk headers and `INFO`, off the engine's event loop.

### Edits

**A picture edited but not generated keeps the mark it came with.** Crop, Rotate, Flip, Scale, the colour nodes, Separate Colour and Draw Annotations carry their picture's; the compositing nodes (Mix, Alpha Over, Set Alpha, Combine Colour) join their pictures' as Save Media does. Remove Background's picture and Segment's keep their own, being the same picture cut out. A picture loaded from a file keeps whatever mark its file has, another program's too: the mark is read from IPTC's digital source type wherever it's written. One layer of an EXR kept on its own keeps the file's mark, and an image resource (and so a package) keeps it too, as JIG writes it, whatever else the picture's metadata held being dropped.

### What isn't marked

- **Maps and masks** made for the next step: Estimate Depth, the preprocessors (Canny, Line Art, Soft Edge, Scribble, Estimate Pose), Segment's and Remove Background's masks. They're a model's reading of a picture, not media to share.
- **Extract Frames' pictures**, which FFmpeg writes with no metadata, and **3D models** from Generate Geometry, which have no field for it in glTF that JIG writes.
- **Pictures made only to be shown**: the PNG a browser is given of a TIFF or an EXR, in a chat or a preview. It's never saved or shared; the picture it shows keeps its mark.
- **Media an MCP server or an online service made**: their own makers say what they made.

## Licences

**A model's licence and what it restricts are shown where its file is chosen**, from what its card says (`runtimes/licences.py`):

- **Add Model** lists it above the files a repository or a Civitai model offers, before anything is downloaded. A hub repository's is asked of the Hub's API as it's listed (its card's `license`, or `license_name` for "other"); Civitai's are its permissions, which its API gives on the model.
- **A model's details** in Preferences › AI › Models show it under Where It Came From, kept in its record from the download; its line's tooltip says it in one line.
- **A loader's File** in the node editor (Load Diffusion Model, Load VAE, Load Upscale Model and the rest) shows each file's licence in one line beside its name in the list.

**What's shown** is the licence's name and each restriction in words: not for commercial use; some uses forbidden by its licence (the OpenRAIL licences, Llama's and Gemma's); terms of its own to read (any licence named that JIG doesn't know); credit its author; changes shared under the same licence; no merges shared. Civitai's permissions add pictures it makes not to be sold, not to be run as a paid service, it and its merges not to be sold, and merges shared under the same permissions. A permissive licence (MIT, Apache 2.0) has no restrictions beyond keeping its notice.

**Unknown is said to be unknown.** A model with no card, a link to a file that isn't on a hub, or one added from a file or uploaded, says its licence isn't known and to check its page. A Git repository's isn't known while Add Model lists it; once downloaded, its README's card gives it, as a hub's does. JIG never guesses one.

**Worded once.** The engine words each restriction and the one-line licence (`runtimes/licences.py`), and Add Model, a model's details, its tooltip and a loader's File all show those words, translated as the engine's messages are.

## Consent

**A picture used to keep who's in it asks first whether a real person in it agreed** (`operations/likeness.py`). Two features do that today:

- **Wan VACE to Video's Reference Image**, which the video takes its look from, keeping the subject.
- **Empty Video Latent's Start Image**, which the video starts from and moves.

**How it's asked.** Once the node's own checks pass (its VAE, its Strength, its conditionings), before it uses the picture, its run asks where every approval is asked ([ai/tools/approving.md](../../ai/tools/approving.md)): the card above a chat's composer, Notifications and the queue's pop-over, with the picture (a file's read into the cache, as Load Image reads it, so the card can show it), what it's used for, and **Go On** or **Stop**. Runs that ask about the same picture at once share one question and its answer. Go On lets that picture, by its content, be used again without asking while JIG runs; Stop, or nobody answering before the approval timeout, fails the node, saying it wasn't said that the person agreed. Each answer is in the log.

- **The user's alone.** No node, operation, agent or automation answers it, as no approval is answered by one ([operations/how-it-works.md](../operations/how-it-works.md#the-exceptions)). An agent that uses either node asks the user the same way.
- **Asked every time JIG starts,** and forgotten by Delete Everything: the answer is about a picture, not a setting.

**What doesn't copy anyone.** Speak Text's voices are embeddings of Phonon's 37 voices, never a recording of someone ([ai/models/sound-and-3d.md](../../ai/models/sound-and-3d.md#speaking)), and Generate Music takes no reference sound. Restore Faces gives a face back sharper as the same person and can't put one on another ([ai/models/editing-images.md](../../ai/models/editing-images.md#restoring-faces)). ControlNets and Estimate Pose take a pose or an outline, not who someone is. JIG has no face swap, no voice cloning and no reference-face adapter.

**What would have to ask if added:** a voice cloned from a recording (a reference sound for speech or music's timbre), a face or a person's look kept from a reference picture (face ID or IP-Adapter conditioning, Klein's reference pictures, a face swap), and a LoRA trained in JIG on pictures of someone. Each asks as these two do, where it's used.
