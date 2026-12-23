# What goes out

> Status: Implemented. `engine/jig/limits.py`, `pacing.py`, `outgoing.py`, `trips.py`, `counted.py`, `operations/outgoing.py`, `api/limits.py`; Preferences › Account › Limits (`src/lib/editors/preferences/LimitsSection.svelte`).

Limits on what JIG sends to others: web requests, mail and paid services. The aim is that JIG is no easier or bigger an attack tool than what its user already has, and that no agent or planted instruction can make it one. This page covers the limits, how a run that meets one is asked about, who can raise them, and which ways out stay outside them.

## The limits

| Limit | Default | Ceiling | What it bounds |
|---|---|---|---|
| Requests a second, per site | 2 | 20 | [Pacing](#pacing), after a burst of five |
| Connections open at once, per site | 4 | 16 | [Pacing](#pacing) |
| Refusals from one site | 10 | 200 | [A run that looks like an attack](#a-run-that-looks-like-an-attack): in a run, and in every run over an hour |
| Sites reached | 50 | 1,000 | The same |
| Failed connections in a minute | 10 | 200 | The same |
| Recipients an hour, per mail account | 50 | 1,000 | [Mail](#mail) from runs |
| Recipients of one agent's message | 10 | 100 | [Mail](#mail): more asks first |
| Tokens a day, per paid service | 2,000,000 | 100,000,000 | [Spending](#spending) |
| Paid web searches a day | 200 | 10,000 | [Spending](#spending) |
| Follow robots.txt | On | | [Pacing](#robotstxt) |

**Raised only by the user.** The limits are in Preferences › Account › Limits, kept in the config folder's `limits.json`, which runs, agents and API tokens can't reach ([sign-in/account.md](../sign-in/account.md#operations)).

- **Lowering** one saves at once. **Raising** any, or turning robots.txt off, asks for the password and a code again, from the authenticator or a recovery code, as every other change to the account does, sharing its waits after wrong tries. With sign-in off, a confirmation stands in for them, as for trusting an MCP server, and a program on this machine can give it too ([README.md](README.md#with-sign-in-off)).
- **Never past a ceiling.** The ceilings and floors are constants in the code (`limits.py`). The engine refuses a value past one, whatever sends it, and a `limits.json` edited by hand past one is read as the ceiling.
- **Logged.** Each change is a `limits_changed` entry in the [security log](automated-attacks.md#the-security-log), naming each limit from and to ("Raised the limits on what goes out: hosts 50 → 200").
- **No node, agent or automation** reads or changes them. Changing them is `set_limits()`, deliberately not an `Operations` method, which `PUT /api/account/limits` calls only for a signed-in browser's request with the editor's client header, never a token's: an exception to the rule that a node can do what the UI can ([operations/how-it-works.md](../operations/how-it-works.md#the-exceptions)).
- **Delete Everything** puts the defaults back and forgets the counts.

## Pacing

**Every web request a node makes is paced per site** (`web.py`, through `Operations.going_out`): HTTP Request, Read Page, Download File, Web Search's requests and the requests an agent's tools make, and inside a run the rest of [what counts](#what-counts). A site is a host name, or an address however it's written, so `1572395042` and `93.184.216.34` are one site; the pace is the engine's, across every run.

- **A burst, then a steady rate.** Five requests to a site go at once; after that they go at the limit's rate, so a workflow that reads a few pages doesn't wait at all, and one that loops over a site waits half a second between requests.
- **A cap on connections open at once.** Past it, a request waits its turn, in the order they came: each place given back goes to the one that has waited longest.
- **`429` and `Retry-After` respected.** A `429`, or a `503` with `Retry-After`, holds the site for as long as it asks (in seconds or as a date), ten seconds for a `429` without one, at most an hour. A request that would wait more than a minute fails at once, saying how long the site asked for, rather than holding the run.
- **This machine and the local network aren't paced:** loopback and private addresses, however they're written (`2130706433` and `0x7f000001` are `127.0.0.1`, as the system reads them), `localhost`, names without a dot, and names ending `.local`, `.lan`, `.home.arpa`, `.internal` or `.localdomain`. They're the user's own, such as a SearXNG server, and pacing them would only slow JIG's own work. They're held only to the connections open at once, as a site elsewhere is, so a router's or a NAS's login can't be sent many guesses at once, and they still count toward [a run that looks like an attack](#a-run-that-looks-like-an-attack).

### What counts

**Every request made while a run is going**, whatever sends it, so a connection or an account a workflow or an agent points at an address reaches it no more freely than HTTP Request would:

- **A node's web requests**, through `web.py`.
- **JIG's own clients, inside a run** (`counted.py`): a model provider's requests, so Test Connection, Generate Text and listing a connection's models; Test Account and an account's servers, CalDAV, CardDAV, JMAP and Microsoft's, and Add Account's discovery (the domain's `/.well-known/` and autoconfig addresses, Thunderbird's ISPDB); signing in to IMAP and SMTP, a refused password counted as a refusal; an MCP server over HTTP as its session opens (Test MCP Server, and a call that opens one); and the model store's downloads.
- **Each holds its place** among a site's connections only until its answer starts, so a reply streamed for minutes, or an MCP server's events, doesn't hold one for its whole length.
- **Not an agent's own model.** The requests an agent's turn makes to its model aren't held to the limits: its turn needs them to answer at all, so a run stopped at a limit still lets the agent say so. Its tools' requests are.

**Outside a run**, JIG's own work isn't counted or paced: a subscribed calendar's sync, the model store's downloads started from Preferences, an account's mail and calendars kept in sync, and an MCP server's session once it's open. Those reach places the user set up, on JIG's own schedule.

### robots.txt

**Followed by default** by Read Page, and inside a model's call by Download File and HTTP Request's reading requests (GET, HEAD and OPTIONS). A workflow's own HTTP Request and Download File outside a model's call are the user's, as an API call or a download in a browser is, and don't read it.

- **Read once an hour per site** (at most 1,000 kept), paced as any request, as the robot named `JIG`, one read at a time however many requests wait for it; the User-Agent is still JIG's own ([nodes/web.md](../../nodes/web.md)).
- **An address it disallows** fails with "… asks robots not to read this address (its robots.txt)". A `4xx` answer for robots.txt allows everything; a `5xx` disallows everything until it's read again; one that can't be reached says nothing, and the request goes on; for five minutes the site's requests go on without it, and then it's read again.
- **Crawl-delay** is kept: the site's requests that follow robots.txt start that far apart, without a burst, at most 30 seconds.
- **The local network's** robots.txt isn't read.

Turning it off is raising a limit, so it asks for the password and a code.

## A run that looks like an attack

**A run pauses and asks** when, counted from the run that started it all (an automation's, a workflow's, a chat's turn), it would make another request after:

- **many refusals from one site:** `401`, `403` or `429` answers, as a password guesser or a scraper being turned away gets;
- **reaching many sites:** as a scan does;
- **a burst of failed connections** within a minute: as a scan of closed ports, or a flood, does.

Each run knows its root from when it's made, so the runs it starts count with it however long ago that root began. A node run outside any run counts by itself.

- **Across runs too.** The same limits hold for every run together over the last hour (the failed connections, over a minute): a site's refusals and the sites reached. So guessing split over many runs, the run endpoint's `count`, an automation firing every minute or a chat's turns pauses as one run's would. The question then says so ("… refused 10 requests in the last hour").
- **Requests in flight count.** A request let go and not answered yet is counted as a refusal or a failure it could still be: one that would take a count to its limit with those in flight waits for one of them to land. So requests sent at once, For Each's At Once among them, can't pass a limit together, on this machine and the local network as elsewhere.

**The question** is an approval, in the same card as an agent's ([ai/tools/approving.md](../../ai/tools/approving.md)): "… paused its run at a limit on what goes out", with what it met ("example.com refused 10 requests"). It's asked once however many of the run's requests wait (or, at the hour's count, however many runs: those waiting for its answer give up their turn in the queue, as the run asking does), with nobody there too: a toast, a warning in the log and Notifications.

- **Go On** lets that run carry on, until it meets twice as many, when it asks again. At a run's own count no other run, and no later run, is let past it. At the hour's count, every run is let on to twice as many within that hour, as the user has said the work is theirs; once the hour's count falls back under the limit, the next to meet it asks again. One question answers both counts: Go On at either lets the other go on from where it is.
- **Stop**, or nobody answering before the approval timeout (`JIG_APPROVAL_TIMEOUT`, an hour), fails the request and every later one made by the run or the runs it starts. The last 1,000 roots stopped this way are remembered, besides every root still running, so the runs a root started can't outlast its Stop. At the hour's count it holds for every run besides: a request that meets that count fails without asking, until the count falls back under the limit.
- **A question that can't be asked** (its request stopped first) isn't an answer: the run's other requests look again, and one of them asks.
- **Logged:** the pause is a `limit_met` entry in the security log and the answer a `limit_answered`, with the activity log's record of the approval. Their entries are kept with the bursts, so a run paused many times can't push out the sign-ins.
- **Only the answers above:** Allow for This Chat and Always Allow aren't offered, and the engine refuses them for a limit.

## Mail

- **Recipients an hour, per account.** A run's mail (Send Mail in a workflow, an automation or an agent's call), and mail sent with an API token, counts its recipients, To, Cc and Bcc, against the account's limit over the last hour, as it goes, whether the server takes it or not. A message that would pass it is refused, saying how many were sent and the limit, so the run fails rather than waits. The counts are kept in the data folder's `outgoing.json`, across restarts.
- **The user's own** mail, from the Mail editor in a signed-in browser, is neither counted nor limited.
- **An agent's message to many** asks first: one to more recipients than the limit asks, even when the agent has written to each before. A new recipient asks anyway ([untrusted-content.md](untrusted-content.md#new-places-ask)).

## Spending

**Paid providers are capped per day**, the day the engine's clock says.

- **Tokens, per service.** An online model service (OpenAI, Anthropic, Google, or any OpenAI-compatible one whose address isn't on this machine or the local network) counts the tokens each reply reports, sent and given. Once today's reach the limit, its next request fails, saying so; a request under way finishes. Counted by its kind and address in `outgoing.json`, so a connection changed, or removed and added again, counts on, and whether it's paid is told by its address alone, never by a connection marked as local; shown in Preferences beside the limits, by its connections' names.
- **Paid searches:** Web Search through Tavily counts each search.
- **What isn't tracked.** Money: JIG knows no prices, and they change. A reply that doesn't report its tokens isn't counted. JIG's own models and Ollama cost nothing to run elsewhere and aren't counted, nor a SearXNG server's searches or DuckDuckGo's. A service's own spending limit, set in its account, is the one that holds for money.

## Sending through reading

A planted instruction can carry data out without anything that looks like a send.

- **A redirect carrying a body.** A request with a body that's redirected can be sent again, body and all, to where the redirect says: by a `307` or `308` whatever its method, and by a `301`, `302` or `303` for some (a GET with a body keeps it, as does a PUT, PATCH or DELETE on a `301`). So any redirect of a request with a body to another site is refused (`web.kept_home`): a send asked about for one site can't reach another. Within the site, it's followed.
- **A GET with a body** is a send: HTTP Request with a body counts as sending for [new places](untrusted-content.md#new-places-ask) and once read, whatever its method.
- **Data in an address or query** isn't told apart from reading: every link followed would ask. What holds it is the pacing, the sites a run may reach, an agent's question before giving the model a secret or reading this machine or the local network ([ai/tools/asking-before-reading.md](../../ai/tools/asking-before-reading.md)), reserved addresses refused to every Web node ([nodes/web.md](../../nodes/web.md#this-machine-and-the-local-network)), and side effects asking once the chat has read from outside.

## Outside these limits

These ways out aren't limited here, and why:

| Way out | Why |
|---|---|
| Run Command, Execute, Python Script | They run programs, which reach the network as they please, outside `web.py`. What they do is the program's, as if the user ran it; their nodes have side effects, so an agent's call asks |
| SSH, containers | The same: a shell or a container is a machine of its own |
| Git's remotes and push | Git reaches the remote itself, to a place the user set up; Git Push has side effects, so it asks |
| MCP servers | A server reaches what it reaches itself; its tools' calls are asked about as any agent's ([ai/mcp/README.md](../../ai/mcp/README.md)). Opening a session with one over HTTP in a run [counts](#what-counts) |
| Model providers, outside a run | Only their [spending](#spending) is capped: they're places the user set up. In a run their requests [count](#what-counts), but an agent's own model's |
| A calendar server's invitations | JIG never writes an event's attendees, so it never asks a server to send invitations; the server's own updates for an event JIG changes are the server's |
| A published site | It serves visitors who come to it, and sends nothing ([library/sites/README.md](../../library/sites/README.md)) |

The limits are JIG's own: a program can read or change `limits.json` from the machine as the user can, but a value past its ceiling is still read as the ceiling.
