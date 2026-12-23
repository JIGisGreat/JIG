# Untrusted content

> Status: Implemented. `agents/untrusted.py`, `operations/untrusted.py`, `operations/untrusted_places.py`, and the approval in `operations/approvals.py`.

Content turning an agent against its user: a web page, a mail, a file from outside or an MCP server's result that holds instructions, which the agent may follow with its tools ("prompt injection"). An agent can't reliably tell its user's words from words planted in what it reads. So JIG doesn't try to: once an agent has read something from outside, what it does with side effects is the user's to allow, and the question says what was read. This page covers what counts as outside, how long it counts, what asks, and the new places an agent sends to.

## What counts as outside

A chat (or a run outside a chat) has **read from outside** once any node in it has brought one of these in, whether a model's tool call ran it or the workflow did (Read Page feeding an Agent's message counts as the agent reading it). Each is noted with a short description, which the approval shows.

| Read | Through | Described as |
|---|---|---|
| **A web page or a web answer** | Read Page; HTTP Request, whatever its method, since the answer comes back | The address, without its query (which can hold a key) |
| **Web search results** | Web Search | The search's words |
| **Mail** | Get Message; Find Messages, whose senders and subjects are theirs | The sender and subject; or how many messages a list held |
| **A file from outside** | Any node without side effects given a path outside the files folder, or a file JIG fetched into it from outside (below) | The path, and for a fetched file where it came from |
| **An MCP result** | An MCP tool, or Call MCP Tool, from a server that isn't [trusted](#trusted-mcp-servers) | The server and the tool |
| **An MCP server's tool descriptions** | A server over HTTP that isn't trusted, whose tools an agent is offered: their descriptions and schemas are sent with every turn, before any is called. Once per list, and again when it changes. A stdio server is a program the user runs on this machine, so its list doesn't count | The server |
| **A program's output** | Run Command (SSH among what it runs), Python Script, Run in Container, Read Container Logs, Git Pull and Git Clone | The command, the container or the remote |
| **Events, contacts and tasks from a server** | List Events, Get Event, Agenda and Find Anything: an event of a subscribed calendar, or an account's calendar's event someone else organized (an invitation); Find Contacts, Get Contact: a contact in an account's address book; a task in a synced list | The title or name; or how many, past three |
| **A site's submissions** | Get, List, Search, Update, Replace and Delete Record on the table a site's forms fill, and Query or Execute naming it | The site |
| **A chat's own reads** | Get Chat, Search Chat History and Find Anything bring a chat's messages, and with them what that chat read | What the chat read |
| **The activity** | Get Activity: its records hold other runs' inputs and outputs, so what each run or chat they name had read; a record names its run as its own or as what made the change (`by`); a run no longer kept, a run's, node's or tool call's record that names none, and any other record that isn't the user's own and quotes words between “ and ” (a notification's, a reminder's, a created automation's or task's) count as activity from outside | What those read; or "activity records" |
| **The tray** | List Notifications: a new mail's sender and subject; a reminder of an invitation or a subscribed calendar's event; a synced list's task; a chat's title, with what the chat read; and a workflow's notification raised after its run read from outside | As each of those is |
| **A trigger's content** | A run started by a Mail received trigger (the message), a Form submitted trigger (a visitor's answers), a Calendar event trigger for an invitation or a subscribed calendar's event, or a task's run from a synced list | The sender and subject; the form's name; the event's or the task's title |

- **One check, for every route.** The check runs after every node, in the executor, as [asking before reading](../../ai/tools/asking-before-reading.md) runs before one inside a call. So a page read through Run Node, a workflow tool, Use Tool or another agent asked with Agent Tool counts as one read directly. A node says what it reads with `outside()`, a class method over its inputs and outputs ([graph/nodes/writing-nodes.md](../../graph/nodes/writing-nodes.md#every-input-is-a-socket)); what only the engine can tell (whether a calendar is subscribed, a table a site's, what a chat read) the node asks it to check. Paths are found by the same reading of path inputs the asking before reading uses.
- **Failing counts too.** A node that fails still counts as read, since what a server said in its error reaches the model; a read the user refused, or that nobody answered, doesn't, nor a send refused at its [new place](#new-places-ask).
- **An MCP result counts when it's called,** whatever it gives, even for a tool marked Read Only: what a server says is the server's.
- **Run by hand.** An automation's Run Now starts having read nothing, whatever its trigger would have brought. A synced list's task counts however it's run, since its words are the server's.

### Files from outside

The files folder is where the user's work is shared with agents ([ai/tools/asking-before-reading.md](../../ai/tools/asking-before-reading.md)), so a file in it is the user's, and reading it counts as nothing. Two kinds of file are counted as outside:

- **A file outside the files folder:** anywhere else on the machine, such as a downloads folder or another program's files. Reading one asks first already, unless the tool is set to Never Ask; read, it counts.
- **A file JIG fetched from outside into the files folder:** Download File's, and attachments written by Save Attachments (the Mail editor's too). Each is noted by its real path with where it came from (the address, or the mail's sender and subject), whoever fetched it: a workflow's download read later by an agent counts. The last 5,000 are kept.

### What isn't counted

The check can't tell these from the user's own, and treats them as the user's:

- A file the user put in the files folder from elsewhere (dropped in, copied by another program), a file extracted from an archive, a Git clone's files read later, or a fetched file moved or renamed since.
- An agent's memory written from a chat that had read from outside, and read in another chat.
- A skill or prompt from an imported package: the package's signer is what vouches for it ([library/sharing/signing.md](../../library/sharing/signing.md#signing)).
- What a node gives without reading from outside: SSH key rotation and Scan SSH Host, Git Push, Log and Diff of the user's repository, Inspect Container, a local calendar's events, a local address book's contacts, JIG's own tables.
- Sending through reading: a GET whose address carries something out, or a read that tells a server something. A GET with a body counts as a send, and a body is never carried by a redirect to another site; the rest is held by the [limits on what goes out](what-goes-out.md#sending-through-reading).

### How long it counts

**For as long as the content is in the chat.** What was read stays in the chat's history, and every later turn sends that history to the model again, so a planted instruction can act turns later. So a chat's reads are kept for the chat's life, in `untrusted.json` in the data folder (written a moment after a change, whole, and when the engine stops), and survive the engine restarting. The latest 200 descriptions of each chat are kept, and one seen before isn't new when read again. Starting a new chat is how to start untouched. Deleting a chat forgets its reads, as Clear Temporary Chats does; Delete Everything forgets all of them.

- **Outside a chat,** reads count for the run that started it all: an automation's run, a workflow's, and every run those start (Run Workflow's, a task's), so a run another started shares what that one read. They're kept in memory while the engine runs.
- **An MCP client's calls** each run on their own but share the client's reads (by its token, or the name it gives without one), until it has been idle for an hour. Its count stays, so an Allow for This Chat given before can't hold after.
- **Carried between chats and runs.** A reply kept in a chat (an automation's or a task's Keep in Chat), Append to Chat and Send to Agent bring the run's reads into the chat they write to, and Send to Agent brings the chat's back into its run.
- **Carried into an automation.** An automation made or changed by a chat or run that had read from outside keeps what that had read (in `untrusted.json`), and each of its runs starts with it, Run Now's too: what it runs or says may be what a page asked for, and nobody is watching it. Changed by the user, in the Automations editor or a workflow they run, it's theirs again. A task is the same: made or changed by a chat or run that had read from outside, each run of it, an agent's asked to do it included, starts with those reads. List Automations, List Tasks and Get Task count what the writer of each had read as read by whoever calls them.
- **An agent asked by another** shares the chat or run it's asked in, both ways: what either reads makes the other's side effects ask.
- **No way to mark content trusted.** No node, operation or setting clears what was read or switches the check off. The user's answer to each question is the only way past; a [trusted MCP server](#trusted-mcp-servers) is the one source the user can leave out.

## Side effects ask once read

Once a chat or run has read from outside, **every tool call with side effects asks**, whatever its setting, *Never Ask* included ([ai/tools/approving.md](../../ai/tools/approving.md)). So does a call that would read outside the files folder or give the model a secret, which *Never Ask* otherwise lets through ([ai/tools/asking-before-reading.md](../../ai/tools/asking-before-reading.md)). Tools without side effects go on unasked, so the agent can keep reading; Run Node is judged by the node it runs.

- **The approval says what was read**: "It has read this from outside JIG, which may have asked for this call", then each description, cut short to a line with the whole in its tooltip, in the card above the chat's composer, in Notifications and in the queue pop-over (all the same card, `ApprovalCard.svelte`). The approval's record in the activity log keeps them too (`read`).
- **Indirect routes ask the same.** The question is asked where approvals already are, so Run Node (for the node it runs), Call MCP Tool and an MCP tool (for the server's tool), a workflow tool, Use Tool and an agent asked by another all ask.
- **A widget the agent showed** in the chat runs a workflow with side effects by itself only while that tool is allowed for the chat since the last thing read ([editors/chat/widgets.md](../../editors/chat/widgets.md#what-a-widget-runs)); otherwise it waits for Run.
- **Allow Once** allows that call.
- **Allow for This Chat** allows the tool for the chat while nothing more is read: once a new description is added, it asks again, as its tooltip says. One given before anything was read doesn't hold after.
- **Always Allow isn't offered**, and the engine refuses it, once the chat has read from outside or when the call sends somewhere new: it would set the tool to *Never Ask*, which doesn't quiet either question.
- **Nobody there.** An automation's or a task's agent, or an MCP client's call, asks as every approval does with nobody watching: a toast, a warning in the log, the question in Notifications, and a denial after the approval timeout (`JIG_APPROVAL_TIMEOUT`, an hour). So an automation that reads mail and acts on it waits for the user once it has read the mail; one that doesn't read from outside runs as before.

## New places ask

Sending to an email address or a web host the agent hasn't sent to before asks, **whether or not anything was read**, whatever the tool's setting. A planted instruction most often wants something sent somewhere new.

- **What sends:** Send Mail (each recipient, To, Cc and Bcc, a contact's name as its address, a reply's Reply-To or sender and Reply All's Cc, and a draft's own recipients), and HTTP Request with a method that sends: POST, PUT, PATCH or DELETE, or any method with a body (its host). A GET, HEAD or OPTIONS request without one reads, and Read Page, Web Search and Download File fetch; they don't ask.
- **Worked out up front.** A node that sends says where with `sends()`, worked out before the call's question, so the question names them all at once; a call set to *Never Ask* asks only about them. One a node finds only as it runs is asked about then, separately.
- **Used before** is kept per agent (an MCP client's per client, an Agent node no agent runs per workflow), in `untrusted.json`, up to 2,000 places each. A place is used once the user allows a question that named it. A place the user typed in one of the chat's messages counts as used too, matched whole (evil.com isn't evil.com.au): only what was typed in the composer, never a summary, a reply kept in the chat, Append to Chat's or Send to Agent's message. A send under *Never Ask* or an earlier Allow for This Chat doesn't add one.
- **The question** names the place: "Sends to … , an address it hasn't sent to before" or "a site". Allowed, the send goes ahead and the place is used; denied or unanswered, nothing is sent and the model is told. Allow for This Chat on a question only about places allows those places, not the tool.
- **Only an agent's sends ask:** a model's calls, and a widget an agent showed in a chat. A workflow the user runs, an automation's workflow without an agent and the Mail editor send as they always have.
- **Not covered:** what reaches out through a program (Run Command, Execute, SSH, a container), Git's remotes, a calendar server sending invitations for an event's attendees, and a published site. [What goes out](what-goes-out.md#outside-these-limits) says why each stays outside its limits too.

## Trusted MCP servers

A server the user runs or knows, whose results are its own (a notes server, a home's), can be **Trusted**: a switch on its card in Preferences › Connections › MCP ([ai/mcp/servers.md](../../ai/mcp/servers.md#preferences--connections--mcp)). Its tools' results then don't count as read from outside.

- **The user's alone,** as trusting a signer is ([operations/how-it-works.md](../operations/how-it-works.md#the-exceptions)): only Preferences' switch sets it, from a signed-in browser. No node, operation, agent, API token or MCP client can, and changing the server's other settings doesn't.
- **Off by default,** and off again when what it is changes: its command, arguments, variables, transport, address, headers or OAuth client, with the variables they name filled in, so a variable changed elsewhere that changes what runs does too (found as the server is used or listed, and said in the log). The same change clears the tools marked Read Only ([ai/mcp/servers.md](../../ai/mcp/servers.md)), as another program may answer under their names. Change MCP Server's question says so.
- **Logged** in the security log as it's switched on or off ([automated-attacks.md](automated-attacks.md#the-security-log)).
- **Only the results.** Its tools still ask as their settings say, and a server that passes on others' words (pages, mail, issues) should stay untrusted: trusting it trusts them.
