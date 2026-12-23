# A chat with an agent that works on files

> Status: Implemented.

This walk-through sets up a language model, makes an agent that can list, read and save files, and has a chat in which it reads one of your files and writes another. It takes about fifteen minutes, plus the model's download. You need JIG installed and signed in ([Getting started](README.md#before-you-start)).

## A model

An agent needs a model that can use **tools**, the things a model can call to act rather than only talk. These steps set up JIG's own runtime, which needs nothing else installed. If you'd rather use an Ollama server or an online service, skip to [Another provider](#another-provider).

1. **Open Preferences:** **Edit › Preferences…** in the top bar. It opens over the window, its categories down the left ([editors/preferences/](../editors/preferences/README.md)).
2. **Install llama.cpp:** choose **System**, then its **Runtimes** tab. llama.cpp's line has the **Build** that suits this machine already chosen, with its download's size, and what GPU it found. Press **Install** and wait for the progress bar under it to finish ([ai/models/runtime.md](../ai/models/runtime.md#installed-from-preferences)). Without a graphics card, or with one the build can't use, models run on the processor: slower, but they work.
3. **Find a model:** choose **AI**, then its **Add Model** tab. In **Repository or Link**, type a Hugging Face repository, such as `unsloth/Qwen3-8B-GGUF`, and press **List Models** ([ai/models/model-store.md](../ai/models/model-store.md#adding-a-model)).
4. **Pick a size:** each line is one size of the model (a quantization), with its download's size and whether it runs here: *fits on the GPU*, *fits, partly on the CPU (slower)*, *runs on the CPU*, or *won't fit*. Smaller files run faster and know a little less. Press **Download** on one that fits. The button shows its progress; the download is several gigabytes, and goes on from where it stopped if it's interrupted.
5. **Make it the default:** on the **Default Models** tab, choose it under **Chat**. Agents that don't name a model of their own use this one ([ai/models/connections.md](../ai/models/connections.md#the-model-value)). Or, with no default chosen yet, the chat on Home offers the first model that can use tools: press **Use** and its name ([editors/chat/chat-editor.md](../editors/chat/chat-editor.md#no-model-yet)).

The model's card is now on the **Models** tab, under Text, with *Tools* on it if it can use tools. Agents' memory uses a small embedding model JIG ships, downloaded by itself the first time it's needed.

### Another provider

- **Ollama:** on **AI › Model Providers**, **Add Connection** › Ollama, then its **Address** (empty means `localhost:11434`), and **Test Connection**, which says how many models it has. In Docker, Ollama on the same machine is at `http://host.docker.internal:11434` ([Installing JIG](../../install/README.md#ollama-if-you-use-it)).
- **OpenAI, Anthropic or Google:** **Add Connection** › the service, then its **Key**, saved as the connection's variable and never shown again ([ai/models/connections.md](../ai/models/connections.md#online-services)). What you send the agent, and the files it reads, go to that service.

Then choose one of its models under **Default Models › Chat**, one that can use tools.

## Some files to work with

The agent works in JIG's **files folder**, where file nodes read and write when given a path that isn't whole. In Docker, it's the `files` folder beside your `compose.yaml`; without Docker, `~/JIG` ([Installing JIG](../../install/README.md#set-up)).

1. **Open the Files workspace:** click **Files** in the workspace tabs along the top. It has a File Browser showing the files folder (**Home** in its Places), with a Text Editor beside it ([editors/file-browser/browsing.md](../editors/file-browser/browsing.md)).
2. **Add a file or two:** drop text or Markdown files from your computer onto the File Browser, and they're uploaded into the folder it shows. Or copy them into the files folder on your machine; the list shows them as they arrive. A meeting's notes, a to-do list or a draft letter will do. This walk-through calls one `notes.md`.

## The agent

JIG ships an agent called **Assistant**, with tools for tasks and summaries but none for files. Here you make one of your own that has them.

1. **Open the Agents workspace:** click **Agents** in the workspace tabs. The Agents editor is on the left: the list of agents, and the selected one's settings beside it ([editors/agents.md](../editors/agents.md)).
2. **Make an agent:** press **New Agent** at the top of the list. It's selected, its settings in the body. Every change is saved as you make it, and **Ctrl+Z** undoes it.
3. **Name it:** type *Files* in **Name**, and a line in **Description**, such as *Lists, reads and writes my files*.
4. **Its model:** under **Model**, leave the model empty to use the default chat model you chose. If a line under it says to choose a model, no default is set yet: go back to [A model](#a-model). A line saying the model can't use tools means the agent can only talk: choose another. The sidebar (**N**) shows the model it will use, and flags one that can't use tools, which can only talk ([Sidebar](../editors/agents.md#sidebar-n)).
5. **Its instructions:** **System Prompt** is set to **Written Here**. Type what it's for, such as: *You help me with the files in my files folder. Use your tools to list, read and save files. Say which files you read and wrote.*
6. **Its tools:** under **Tools**, press **Add Node**. The menu lists the nodes by category: open **File** and pick **Load Folder**. Add **Load File** and **Save Text** the same way ([ai/tools/choosing-tools.md](../ai/tools/choosing-tools.md)). Each has an **Ask** setting at **Default**. Leave it: Save Text, which changes things, then asks you before each call, and the two that only read don't ask ([Approving side effects](../ai/tools/approving.md)).

**Every File node**, at the top of the File menu, gives it all of them, deleting and moving included. Start with the three: an agent should have the tools its job needs and no more, as each tool's description is sent with every message.

## The chat

1. **Start a chat:** right-click **Files** in the list and choose **Chat with It**, or double-click it. A chat with it opens in the **Chat** workspace, which has room for its steps ([editors/chat/](../editors/chat/README.md)). **Pin in Chats**, on the same menu, keeps it at the top of the Chats list, to start the next chat in a click ([editors/chat/chats-list.md](../editors/chat/chats-list.md)).
2. **Ask it something:** in the composer at the bottom, type *What's in my files folder? Read notes.md and save a three-line summary of it as summary.md.* **Enter** sends; **Shift+Enter** makes a new line ([editors/chat/composer.md](../editors/chat/composer.md#composer)).
3. **Watch it work:** its reply streams in. The sidebar (**N**) shows each step of the turn: each tool it called, with what it was given and what came back ([editors/chat/chat-editor.md](../editors/chat/chat-editor.md)). Load Folder and Load File run at once.
4. **Approve the save:** when it calls Save Text, the call waits above the composer, with what it's about to save and where. **Allow Once** lets this one call run; **Allow for This Chat** stops it asking in this chat; **Always Allow** sets the tool to never ask; **Deny** tells the agent you refused, and it carries on without it. Choose **Allow Once**.
5. **Check its work:** the reply says what it did. In the Files workspace, `summary.md` is in the files folder; click it to open it in the Text Editor.

A file can also go with a message: press the paper clip (**Attach**) under the message, or drop a file onto the composer. One from your computer is saved in the files folder under `Chat Attachments/` first, and the agent is given its path to read with its tools ([Files](../editors/chat/composer.md#files)).

## If it goes wrong

- **It answers but uses no tools:** check its model can use tools (the Agents editor's sidebar, **N**, flags one that can't), and say what you want plainly, naming the file.
- **It can't find a file:** paths are taken from the files folder, so `notes.md` is the files folder's `notes.md`. In Docker, JIG sees only the folders `compose.yaml` gives it ([More folders](../../install/README.md#more-folders)).
- **It's slow:** a model on the processor is. A smaller size of the same model is quicker; the Agents editor's sidebar says how much of the model fits on the GPU ([Fits on this machine](../editors/agents.md#fits-on-this-machine)).

## Next

- [A workflow on a dashboard](workflow-on-a-dashboard.md) builds a workflow, which an agent can use as a tool too: **Add Workflow** under its Tools.
- [Agents](../ai/agents/agents.md) covers an agent's settings, memory and skills; [Tools and approvals](../ai/tools/README.md) every way of giving it tools.
