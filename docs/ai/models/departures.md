# Departures and open questions

> Status: Implemented.

JIG's image nodes follow ComfyUI's, since Blender has no such nodes. This table lists where they depart from ComfyUI on purpose, and why. There are no open questions for now.

## Departures from ComfyUI

| ComfyUI | JIG | Why |
|---|---|---|
| CLIP, CLIP Text Encode, Load CLIP | Text Encoder, Encode Prompt, Load Text Encoder | What they are, since most text encoders aren't CLIP now |
| KSamplerSelect gives Sample its sampler | Sample's Sampler is a menu | Every input is a socket, so a menu links as a value would ([graph/nodes/README.md](../../graph/nodes/README.md)) |
| A loader loads the model | A loader gives a description; the worker loads a part when a node needs it | Nothing heavy passes between nodes, and a part not used isn't loaded |
| KSampler, a node | Generate Image, a group that ships | It's made of the nodes, so it can be opened and changed |
| ModelSamplingAuraFlow sets a model's shift | The family's shift, in Basic Scheduler | One less node; a different shift comes with a node for it if it's wanted |
| Flux2Scheduler takes the picture's Width and Height for Flux.2's shift | Basic Scheduler makes the sigmas for 1,024 × 1,024, and Sample shifts them for the latent's size | One scheduler for every family, and the size isn't given twice |
| Apply ControlNet (Advanced) takes Positive and Negative and gives both | Apply ControlNet takes one Conditioning and gives it, as ComfyUI's older one | A conditioning is one value; the negative takes it by a second Apply ControlNet, or goes without |
| VAE Decode gives a batch as one value | Image, the first, and Images, a list | Save Image and a Preview take one picture, a list shows as a grid |
| CheckpointLoaderSimple loads the whole file | Load Checkpoint describes its three parts, each read from the file alone when a step needs it | A part not used isn't loaded, and on a small GPU they take turns |
| LoraLoaderModelOnly patches a LoRA into the weights, a copy kept to undo it | Load LoRA; the worker puts a LoRA beside the layers for Sample's call | Weights stay as stored (fp8, NVFP4), with nothing to copy or undo, and changing one never reloads the model |
| Upscale Image (using Model) drops a picture's alpha | Upscale Image keeps it, scaled by Lanczos | A cut-out stays one |
| EmptyHunyuanLatentVideo, Length | Empty Video Latent, Frames | What it makes, in the words people use |
| ModelSamplingSD3 sets Wan's shift of 8 | The family's shift, in Basic Scheduler | As Z-Image's, one less node |
| Wan22ImageToVideoLatent, with its own Width, Height and Length | Empty Video Latent's Start Image and VAE | One node makes a video's latent, from a picture or none |
| WanVaceToVideo attaches grey frames and an all-white mask with nothing to follow | Wan VACE to Video gives the conditionings as they are, and Sample gives VACE's blocks nothing at strength 0 | The same video, without encoding grey frames |
| A second WanVaceToVideo adds its control frames to the first's | Refused: a conditioning carries one Wan VACE to Video's | One set of control frames to reason about; more than one could come later if it's wanted |
| WanVaceToVideo gives Trim Latent, for TrimVideoLatent to drop the reference picture's frame after KSampler | The latent says so, and Sample drops it | One node fewer, and nothing to forget |
| CreateVideo, or Save Animated WEBP | Images to Video, then Save Media | A video is Media, which the Media nodes and sequences take |
