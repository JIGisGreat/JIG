# Generating video

> Status: Implemented (`serving/wan.py`, `wan_vae.py`, `vace.py`).

This page covers how video is made, and the Wan models JIG runs: Wan 2.1, Wan 2.2 TI2V and Wan VACE.

A video is made with the same nodes, from **Empty Video Latent**, whose latent has frames as well as a size, and a video model ([Wan 2.1](#wan-21), [Wan 2.2 TI2V](#wan-22-ti2v)), or from [Wan VACE to Video](#wan-vace)'s to follow control frames, as ComfyUI makes one:

- **Its latent** is the picture's, a frame of it for the first frame and for each four after, so Frames is rounded to one more than a multiple of 4 (81 is 5 seconds at Wan's 16 a second). It passes as a picture's does, with its `frames` (`operations/latents.py`), and Sample makes it with the model's channels, every frame at once. A picture's latent given to Wan is a video of one frame; a video's given to a model that makes pictures, or to its VAE, is refused.
- **A picture to start from**, Empty Video Latent's Start Image, is scaled to cover the video, cut at its middle and encoded by its VAE (linked into VAE) as the first frame, kept in the latent as `start`. Sample keeps that frame as it is while it makes the rest, which only Wan 2.2 TI2V was trained for; another model is refused one. It asks first whether a real person in it agreed ([safeguards/generated-media.md](../../architecture/safeguards/generated-media.md#consent)).
- **VAE Decode** gives every frame as a picture, in order, in Images (Image the first). It decodes a latent frame at a time, the VAE carrying what each needs of those before, and writes each frame as it comes, so a long video takes the memory of a frame; its progress is on the node a latent frame at a time.
- **Images to Video** ([nodes/media/reading-and-editing.md](../../nodes/media/reading-and-editing.md#reading-media)) takes those pictures as Media at a frame rate, for Save Media to encode or a sequence to use.
- **Generate Video**, a group that ships as a default workflow (in AI › Images), does it in one node: Mode, Image, Prompt, Negative Prompt (Wan's own, in English), Width, Height, Frames, Seed, Steps, CFG and the files (by the names ComfyUI's Wan templates give them) → Video and its Frames; as a tool, a model gives only Prompt, Image being [optional](../tools/workflows-as-tools.md) and the rest set. It uses CFG Guider (5), Euler, Simple and 30 steps, at 832 × 480, which suits each mode.
- **Its Mode** is From Text, with Wan 2.1 T2V 1.3B at 16 frames a second; From Image, with Wan 2.2 TI2V 5B at 24 starting from Image (from text alone when Image is empty); or From Frames, with Wan 2.1 VACE 1.3B at 16 following Control Frames, a list of pictures, with Image as its reference picture. Menu Switches linked from it pick each mode's diffusion model, VAE, frame rate and Image, and From Frames' Sample and VAE Decode, so only the chosen mode's files load and its steps run.

## Wan 2.1

Wan 2.1's text-to-video models, 1.3B and 14B (Apache-2.0, told apart by their width), run from their files in `diffusion_models/` (in the original names, as ComfyUI's files have them, or diffusers'), with umT5-XXL in `text_encoders/` and Wan 2.1's VAE in `vae/` (`serving/wan.py`), on diffusers' and transformers' networks, their configurations pinned:

- **Told from the header:** a Wan model by its time modulation, 2.1 T2V 1.3B and 14B and 2.2 TI2V 5B by their latents' channels and width, and its image-to-video and VACE models by what they have beside, VACE's 1.3B and 14B by their width too; its VAE by convolutions in time, 2.1's latents 16 channels and 2.2's 48; and umT5 from T5 by a relative attention bias in every block, T5's in its first alone.
- **The prompt** is read by umT5-XXL, up to 512 tokens and its end, its last hidden states; the transformer is given them padded with zeros to 512, as Wan's own code pads them. umT5's tokenizer is shipped (Apache 2.0); the SentencePiece model in ComfyUI's file isn't read. ComfyUI's scaled fp8 file works as stored.
- **Its latents** are its VAE's 16 channels, each normalized by its mean and deviation, an eighth of the picture's sides. The transformer sees the video in patches of 2 × 2, with the time as `sigma · 1000`, and gives the velocity from the video to the noise; its noise levels are shifted by 8, as ComfyUI has them.
- **The usual settings** are CFG Guider with a Negative, CFG 5 or 6, 30 steps, at 832 × 480 for 1.3B (about 8 GB of the GPU) and 1,280 × 720 for 14B. Wan 2.2's 14B experts have 2.1's shape and run as it, one at a time; the image-to-video models and Wan's LoRAs aren't run yet, and are refused when loaded. [VACE](#wan-vace) runs.
- **How long.** On the CPU, 9 frames of 256 × 256 in 12 steps with CFG: 16 s to load umT5's fp8 file, 25 s to encode two prompts, 123 s to sample, 12 s to decode.

## Wan 2.2 TI2V

Wan 2.2 TI2V 5B (Apache-2.0) makes video from text or from a picture, at 720p and 24 frames a second, from its file in `diffusion_models/` with umT5-XXL, read as [Wan 2.1](#wan-21)'s are, and Wan 2.2's own VAE in `vae/` (`serving/wan_vae.py`):

- **Its latents** are its VAE's 48 channels, normalized as 2.1's, a sixteenth of the picture's sides: the VAE sees the picture in 2 × 2 patches of it, and the transformer the latent in 2 × 2 patches, so Width and Height are multiples of 32 (1,280 × 704 for 720p), and another size is refused. Its noise levels are shifted by 5, as its own configuration has them.
- **Its VAE's file** has Wan's original names, which diffusers converts only in a script for its repository, so JIG maps them onto diffusers' network itself.
- **A picture to start from** is put back as the first frame before each step, and the transformer is given that frame's patches at the time 0, as already clean, the rest at the step's: a time for each patch, as Wan 2.2's own code gives them.
- **The usual settings** are CFG 5, 30 to 50 steps, 121 frames (5 seconds) at 1,280 × 704, in about 24 GB of the GPU, less with fp8.
- **How long.** On the CPU, 9 frames of 640 × 352 from a picture in 12 steps with CFG: 20 s to encode two prompts, 300 s to sample and 64 s to decode. At 320 × 192, 10 × 6 patches a frame, the video falls apart after its first frames, from text or a picture, so it wants about 640 × 352 at least.

## Wan VACE

Wan 2.1 VACE (1.3B and 14B, Apache-2.0) makes a video that follows control frames, a picture a frame (edges, depth or poses, from the [preprocessors](controlnets.md#preprocessing) in a For Each), as a ControlNet makes a picture follow one. It runs from its file in `diffusion_models/` with umT5-XXL and Wan 2.1's VAE, as [Wan 2.1](#wan-21)'s does, on diffusers' WanVACETransformer3DModel, its configuration pinned (`serving/vace.py`):

- **Wan VACE to Video** (`image.wan_vace_to_video`, in the Generate submenu), as ComfyUI's WanVaceToVideo: Positive, Negative, VAE, Width, Height, Frames, Batch Size, Strength, Control Frames, Control Masks and Reference Image → Positive, Negative and Latent, an empty video latent for Sample (`operations/vace.py`). It has no panels: Control Masks and Reference Image are how its modes are chosen (masked inpainting, a reference picture), so every input is shown. With nothing to follow, or Strength 0, the conditionings are given as they are.
- **What it encodes.** The control frames are scaled to cover the video and cut at their middle, grey where there are fewer than its frames; only its first Frames of the control frames and of their masks are read, sent to the worker and opened. Their masks, white where the video is made and black where the frame is kept (white throughout for none), split them into the part kept and the part made, and Wan 2.1's VAE encodes each; the mask, each 8 × 8 of its pixels as 64 channels at the latent's frames, goes beside them, 96 channels in all, as ComfyUI makes them.
- **A reference picture**, scaled to cover the video, is encoded as one more latent frame before it, with no mask. The latent says so (`trim`), and Sample makes that frame and drops it, so VAE Decode never sees it. It asks first whether a real person in it agreed, as a Start Image does.
- **It travels in the conditioning**, as a ControlNet does: what the VAE made is added to Positive's and Negative's files as one more tensor, and Strength to their metadata (`conditionings.py`). One Wan VACE to Video's at a time; a conditioning carrying one is refused another, and Sample refuses it for a model that isn't VACE's.
- **When Sample runs,** VACE's blocks, beside every second of the 1.3B's 30 layers and every fifth of the 14B's 40, see it with the video, and their hints, times Strength, are added to the transformer's layers. A row whose conditioning carries none is given nothing, at strength 0, as ComfyUI gives it. Its noise levels are shifted by 8, as ComfyUI's VACE workflow has them.
- **How long.** On the CPU, 9 frames of 416 × 240 in 12 steps with CFG: 25 s to encode the control frames, 256 s to sample and 22 s to decode.
