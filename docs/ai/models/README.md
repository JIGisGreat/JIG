# AI models

> Status: Implemented; Planned: embeddings over files, chats and the asset library ([Replies, context and embeddings](replies-and-embeddings.md#planned-more-than-chat)).

JIG is for working with **local** models first ([PHILOSOPHY.md](../../PHILOSOPHY.md#local-first-self-hosted-single-user)), and runs them itself: nothing else is needed for a model. Other programs and services, Ollama among them, are offered beside its own through connections, never instead of them.

- **Connections.** Every model is reached through a connection: JIG's own runtime, an Ollama server, an OpenAI-compatible server, Anthropic or Google. A **model value** names a model on a connection, and each kind of model has a default.
- **JIG's own runtime.** JIG installs llama.cpp for language models (chat, agents, vision and embeddings) and PyTorch for pictures, video, sound and 3D. Its models are added from Hugging Face, any hub that answers its API, a Git repository, a link or a file, and loaded and unloaded as they're needed.
- **The AI nodes.** Chat, Agent, Embed and the rest use whichever connection their model is on, with the options it sends, and profiles that keep a model's settings for each use.

## Its pages

- [The AI nodes](nodes.md): Chat, Agent and the nodes that list, load and describe models; the Options each connection sends or dims; model profiles.
- [Replies, context and embeddings](replies-and-embeddings.md): replies held to JSON, the context window a prompt must fit, embeddings and comparing them, and pictures sent with a message.
- [Connections](connections.md): the kinds of connection and their settings, the online services, and the model value with its picker and defaults.
- [JIG's own runtime](runtime.md): llama.cpp installed from Preferences, the workers models run in, tool calls held to their schemas, the embedding model that ships, and loading and unloading by demand.
- [Model settings](model-settings.md): everything llama.cpp loads a model with, kept on the model, and the estimates of what fits made from them.
- [The model store](model-store.md): adding models from a hub, a Git repository, a link or a file, the store's nodes, and the record of where a model came from, with your notes.
- [Converting from safetensors](converting.md): a language model, its projector or a LoRA adapter made a GGUF file by llama.cpp's converter.
- [The image runtime](image-runtime.md): PyTorch installed from Preferences, its worker, weights as stored, and the image model files it runs.
- [Generating images](generating-images.md): the image nodes, LoRAs, and Z-Image, Stable Diffusion, Flux.2 and Krea 2.
- [ControlNets and preprocessing](controlnets.md): pictures that follow another's structure, and the edges, lines, poses and depth they follow.
- [Generating video](video.md): video latents, and Wan 2.1, Wan 2.2 TI2V and Wan VACE.
- [Editing images](editing-images.md): upscaling, restoring faces, removing backgrounds and segmenting.
- [Sound and 3D](sound-and-3d.md): transcribing, speaking, making music and generating geometry.
- [Departures and open questions](departures.md): where the image nodes depart from ComfyUI, and why.
