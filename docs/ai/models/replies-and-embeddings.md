# Replies, context and embeddings

> Status: Implemented: JSON replies, the context check, embeddings and images in messages; Planned: more than chat.

This page covers what goes into a model and what comes out of it, beyond plain text: replies held to JSON, the context window a prompt must fit, embeddings and comparing them, and pictures sent with a message.

## JSON replies

Chat and the Agent node have a **Format**: **Text** (the default, as before), **JSON**, a JSON object, or **JSON Schema**, a JSON object matching the **Schema** input, a JSON schema typed as text or linked from any JSON output, shown only for that choice. With either JSON choice the node's **JSON** output, shown only then, is the reply parsed; Response (or Reply) is still its text, and the history keeps the text.

**Held as the server allows.** Where a server can, it holds the model to the format as it writes, so the reply can only be valid JSON:

| Connection | JSON | JSON Schema |
|---|---|---|
| JIG's own (llama.cpp) | `response_format` `json_object`, a grammar for any JSON | `response_format` `json_schema` (OpenAI's wrapper, which llama-server takes), made a grammar, the schema as written |
| Ollama | `format: "json"` | `format`: the schema |
| OpenAI-compatible | `response_format` `json_object` | `response_format` `json_schema`, `strict`, its objects closed; one strict mode still refuses (it also wants every property required) is sent without `strict`, then without `response_format` if the server takes none |
| Anthropic | asked in the prompt: it has no JSON mode | `output_config.format`, a `json_schema`, no beta header, its objects closed as it requires; one it refuses (a keyword it lacks, such as `minimum` or `oneOf`) is asked in the prompt |
| Google | `generationConfig.responseMimeType: application/json` | with `responseJsonSchema`; one it refuses is dropped, the JSON type kept |

An object is **closed** (`additionalProperties: false`) where the schema doesn't say otherwise, as Anthropic's and OpenAI's strict structured outputs require; the reply is still checked against the schema as written, which a closed reply always fits.

**Asked, and checked.** The system prompt also says *Answer with JSON only, no other words* and the schema, so a model that isn't held knows what's wanted, and one that is writes what it's held to (OpenAI's JSON mode requires the word). Whatever the server, the reply is then read: a whole reply in a Markdown code block is read inside it, and one that isn't JSON, or doesn't match the Schema, fails the node, saying where and how it begins. That's the fallback where nothing holds it (Anthropic's JSON, an older server): honest about what came back, never a guess.

**The Agent node.** Tool calls aren't held: only a reply with no tools offered is, as a server can't hold a reply to a schema and still let the model call tools (llama.cpp refuses both). Without tools, or on the round after Max Steps, the reply is held. With tools, a reply the model gives instead of calling one is checked; if it isn't JSON as asked, it's left out of the history, a line in the log says so, and the model is asked for it again with no tools and held to the format, a round counted against Max Steps.

**Streaming and thinking.** The JSON streams onto the node as it's written, and JSON is parsed once it ends. Thinking is apart from it: llama.cpp holds only the answer, after the thinking, and `<think>` tags at a reply's start are moved to Thinking before it's read; a server that held the thinking too would only lose the thinking. Tried on JIG's own llama.cpp with Qwen3 0.6B: with thinking on and off, both choices came back valid, without the prompt's words too.

**Errors before asking.** A Schema that's empty, isn't JSON or isn't a valid JSON schema, and a Grammar option with a JSON Format (both shape the reply), fail before the model is asked.

**Not in profiles.** A [profile](nodes.md#model-profiles) holds sampling settings for a model, and Format is what a workflow needs of a reply, which its next node reads, so it's an input of the node and never a profile's.

## Context length

A model sees a window of tokens at once: the Context Length option, or without it (or at 0), what fits on this machine: JIG's own loads a chat model with the most that fits beside it ([Loading by demand](runtime.md#loading-by-demand)), and an Ollama on this machine with a GPU is sent it ([context.md](../context.md#the-context-window)). An Ollama elsewhere decides its own (`OLLAMA_CONTEXT_LENGTH`, or a size of its own, often a few thousand). Ollama cuts the start of a prompt that doesn't fit without a word, and the cut takes the user's message with it. An agent's tools' schemas alone can be bigger than the default, at about 9,700 tokens for 67 tools, and the model then answers the tool list (in one trial, gemma4:12b did 1 of 11 jobs this way). So **Chat** and the **Agent** node count what they send and fail rather than send what won't fit:

- **The estimate** is about four characters a token for the messages, tool calls and tools' schemas, as Agent Size counts ([editors/agents.md](../../editors/agents.md#sidebar-n)), and 1,500 tokens a picture, near what Claude counts for one at the size it's sent (Gemma's are 256, Qwen's thousands for a big one). **Count Tokens** gives the same estimate in a workflow. It's rough, and it's meant to catch a prompt plainly too big, not one at the edge.
- **With a Context Length set**, a prompt bigger than it fails before it's sent. The Agent node checks every round, since each call and its result add to the conversation.
- **With 0**, the window isn't known until the runtime has loaded the model for the call. So once a prompt is over 2,048 tokens (the smallest default Ollama has had), the first call is followed by asking the window it used: Ollama's from `/api/ps`, JIG's its worker's. A prompt bigger than that fails, and later rounds are checked before they're sent. A model unloaded straight away, or a connection that doesn't say (an online service's), isn't checked.
- **The error** gives the estimate, the window, and a Context Length to set, the next power of two above half as much again, which leaves room for the reply. For an agent with tools, it also says how much of the estimate the tools are.

Neither node changes the window itself: a bigger one can reload the model and take more memory, which is the user's choice. **Context Window** says what the window is and where it came from ([context.md](../context.md#the-context-window)), and Model Info's Context That Fits how big a window fits the GPU.

## Embeddings

**Embed** (`ai.embed`): a model (an embedding model, a [model value](connections.md#the-model-value), empty for the default embedding model, or without one [JIG's own](runtime.md#the-embedding-model)) and a text in; the text's **vector** (`json`, a list of numbers) and its **dimensions** out, from its connection (Ollama's `/api/embed`). Texts alike in meaning get vectors near each other, so storing a vector in a record (Create Record) and finding the nearest (Search Records by Vector) is search by meaning ([architecture/database/records.md](../../architecture/database/records.md#operations)). A model that can't embed says so. A text longer than the model takes is cut to fit, as Ollama cuts one, and Embed warns that only its first tokens were embedded, so split a long text to embed it all (Split into Chunks, [context.md](../context.md#search-by-meaning)) (Ollama's models are asked not to cut it first, so a cut is known). Like a reply, a vector is cached in the node editor.

### Comparing embeddings

Two nodes compare embeddings with no table to search, over one module (`similarity.py`):

- **Similarity** (`ai.similarity`): a Model and two inputs, A and B, each a text or an embedding (Embed's Vector, linked as JSON); how alike they are in meaning, from 0 to 1, out. It's their vectors' cosine similarity, with below 0 counted as 0, so it's 1 less the cosine distance Search Records by Vector gives. A text is embedded as Embed embeds it (the same download, warning and errors); an embedding is used as it is, so one embedded once can be compared with many. Vectors of different lengths are from different models, and the node says so.
- **Classify** (`ai.classify`): a Model, a Text (or an embedding) and Labels, one a line or a JSON list (trimmed, the empty and repeated left out); the nearest **Label**, its **Score** as Similarity gives it, and every label's **Scores**, an object nearest first. A label is embedded as it's written, so one that says what it means ("a question about billing") does better than a word.

A text model rarely scores two texts much below 0.3, so a score is read beside others, not alone: Classify's scores, or a threshold found by trying a few. Each text is embedded once a run, and the scores are cached in the node editor as Embed's vectors are.

## Images in messages

Chat, Agent and Send to Agent take **Images** (`image`, one or a list: references, or files' paths read into the cache), which go with the prompt. A message in a history keeps its images as references (`"images": ["image:…"]`, as Ollama's messages keep theirs), so a conversation carries them without their bytes. Only what's sent has the pictures (`operations/vision.py`), each read from the cache or the run's chat's folder and made to fit (`images.for_model`): a PNG or JPEG as it is, anything else, or one past 2,000 pixels on its longer side or 3.75 MB, turned as its EXIF says, scaled, and saved as PNG when it has transparency, else JPEG. Each connection sends them as it takes them: Ollama's `images`, an OpenAI-compatible server's and JIG's `image_url` parts (data URLs), Anthropic's `image` blocks before the text and Google's `inline_data`.

- **Which models can see.** The `vision` kind: Ollama's capability, every Claude model, Google's chat models, and JIG's when it has its projector, `<name>.mmproj.gguf` beside it, which the store downloads with it (F16 when a repository has several) and its worker is started with (`--mmproj`). A model added before the store downloaded projectors shows **Add Vision** in its repository's row, which downloads only the projector. Given images, a model that can't see fails saying so rather than answering without them. An OpenAI-compatible server's list doesn't say, so its models are sent them and its server answers.
- **The default vision model** is set beside the chat model's in Default Models. An empty Model given pictures uses the default chat model when it can see, else the default vision model.
- **A tool's result** with an Image output gives the model the reference, which an Image input takes back (its schema a string or a list), and to a model that can see, or one given pictures already, the pictures too: kept on the result in the history, and sent in a user's message after the results, naming them, as services don't all take pictures in a result.
- **In a chat**, a picture pasted, dropped or attached goes with the message ([editors/chat/composer.md](../../editors/chat/composer.md#pictures)), which keeps it as a reference; Agent Input's **Images** give them to the behaviour, and one that doesn't link them refuses pictures, saying so. A chat keeps a copy of every picture its messages name in its folder (`chats/<id>/images/`), which runs of it and its view find once the cache has let one go.

## Planned: more than chat

- **Embeddings** over files, chats and the asset library, as default workflows built on Embed and the database ([above](#embeddings)).
- **Structured output**: a JSON schema on the chat node, so replies parse into `json`.
