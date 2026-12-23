# The web

> Status: **Implemented**. The Web pack: HTTP Request, Web Search, Read Page and Download File. How a node is written is [graph/nodes/README.md](../graph/nodes/README.md), and every pack is listed in [packs.md](packs.md).

The Web menu's nodes (`nodes/web/`, in the Web category) send requests through one client (`engine/jig/web.py`). Web Search goes through `engine/jig/search.py`, over the same client.

- **Addresses.** An address without `http://` or `https://` gets `https://`. Other schemes are refused.
- **User-Agent.** Every request carries JIG's User-Agent (`JIG/<version>`), which Headers can replace.
- **No caching.** No request is cached.
- **Paced per site.** Every request a node makes is paced per site, a run that meets too many refusals, sites or failed connections pauses to ask, and Read Page and an agent's reads and downloads follow robots.txt ([architecture/safeguards/what-goes-out.md](../architecture/safeguards/what-goes-out.md#pacing)). This machine and the local network aren't paced.

## HTTP Request

**HTTP Request** (Method, URL, Query, Headers, Secret Headers, Body Type, Body or Text with Content Type, Timeout, Follow Redirects, Fail on Error → Status, OK, Text, JSON, Headers, URL) gives a web API's answer.

- **Query** is an object added to the URL's own parameters. A list repeats a parameter.
- **Body Type** is one of:
  - None;
  - JSON: Body sent as JSON;
  - Form: Body, an object, sent as `application/x-www-form-urlencoded`, a list repeating a field;
  - Text: sent as it is, with its Content Type.
- **The Advanced panel** folds Timeout, Follow Redirects, Fail on Error and the Secret Headers list ([panels](../graph/nodes/menus-and-panels.md#panels)).

**The answer** is read whole, up to 32 MB. A bigger one is an error saying to use Download File.

- **JSON** is the body read as JSON when it's typed so or starts like it, and null otherwise.
- **Headers** are the answer's, by lower-case name. A repeated one's values are joined by commas.
- **URL** is where the answer came from, after redirects. A request with a body redirected to another site is refused, by any redirect, since it could send the body there ([what-goes-out.md](../architecture/safeguards/what-goes-out.md#sending-through-reading)).
- **Errors.** A status of 400 or more stops the run with the status and the start of what the server said, unless Fail on Error is off.

It declares side effects, since a request can change something on the server. So an agent asks before it sends one ([ai/tools/approving.md](../ai/tools/approving.md)). In a model's call, a POST, PUT, PATCH or DELETE, or any method with a body, to a host the agent hasn't sent to asks, whatever the setting; a reading method follows robots.txt; and the answer, of any method, counts as read from outside, as Read Page's and Web Search's results do, so the chat's side effects ask from then on ([architecture/safeguards/untrusted-content.md](../architecture/safeguards/untrusted-content.md)).

## Web Search

**Web Search** (Query, Max Results, Time Range, Language, Safe Search, Timeout → Results) gives what a search engine finds, best first, for a workflow to go through or an agent to look something up. Results is a list of objects of `title`, `url` and `snippet`, with `date` when the service gives one, each address once. Read one's page with Read Page.

It has no side effects, so an agent searches without asking. It isn't cached. Preferences' **Test Search** runs one (`GET /api/web/search`, the `search_web` operation) and says which provider answered.

**Its options:**

- **Time Range** is Any Time, or the past day, week, month or year.
- **Language** is a language, with a country after it or not (`en`, `fr-CA`). Empty is the service's own. DuckDuckGo takes it as a region (`en-CA` is Canada in English), and so ignores a language without a country.
- **Safe Search** is Off, Moderate or Strict.

### Search providers

A search goes through a provider the user sets up in Preferences › AI › Agents › **Web Search** (`JIG_SEARCH_PROVIDER`, which a project can set too).

- **Automatic**, the default, is SearXNG when its server is set, else Tavily when its key is.
- **With neither,** there's no fallback. Web Search, and so an agent's search, is an error saying to choose one there: a SearXNG server, or Tavily with an API key of your own.
- **A provider chosen without its server or key** says that.

The providers:

- **SearXNG** is a server of the user's (`JIG_SEARXNG_URL`), reached through its JSON API, which its `settings.yml` must allow (`search: formats: [html, json]`). Max Results (up to 50) takes as many pages as it needs, about ten results each. A server refusing JSON, limiting requests, or whose engines all failed, says which.
- **Tavily** is a search API, used with an API key of the user's own (`JIG_TAVILY_API_KEY`, a secret, sealed and never logged). Its free plan gives 1,000 searches a month.
  - One request (`POST https://api.tavily.com/search`, the key as a bearer token, basic depth, a credit each) gives up to 20 results, so Max Results stops there.
  - Time Range is Tavily's. Language is its language alone, the country ignored. Safe Search is on for Moderate and Strict alike.
  - Each of these is said in words: a key refused (401), requests limited (429), credits or the plan's limit used up (432), and the pay-as-you-go limit (433).
- **DuckDuckGo's Results Page** is used only when chosen, never by default. It's not an API: it reads the page DuckDuckGo makes for people (`html.duckduckgo.com`), which its terms may not allow, and which can change or refuse at any time.
  - When it refuses (it asks whether it's a robot after many searches) or its page changes, the search fails plainly. It says so and points to SearXNG or Tavily, with no retry or other way round.
  - It takes about 0.6 s a page; 50 results, five pages, take 2.2 s.

## Read Page

**Read Page** (URL, Links, Images, Tables, Comments, Headers, Secret Headers, Timeout → Text, Title, Author, Date, Description, Site Name, URL) gives a web page's main content as Markdown. It's for reading, summarizing or keeping a page, and for an agent to read one.

**Finding the content.** [trafilatura](https://trafilatura.readthedocs.io/) finds the main content and drops the menus, sidebars, ads and footers round it.

- It keeps headings, lists and emphasis, and tables with **Tables** (on).
- **Links** and **Images** (off) keep those, their addresses made whole.
- **Comments** (off) adds readers' comments below.
- Where it finds no main content, Text is the page's whole text.

**What the page says of itself:** Title, Author, Date (as `2026-10-19`), Description and Site Name, each empty when it doesn't say. Date is given only when the page states when it was published, since searching the whole page finds copyright years.

**What it reads:**

- Plain text and Markdown are given as they are. Any other type (a PDF, a picture, JSON) is an error saying to use Download File or HTTP Request.
- Without a charset in its header, the page's own `<meta charset>` is read.
- JIG doesn't run the page's scripts, so a page drawn by them gives little.
- A page that needs signing in is read as a stranger sees it, unless its Headers or Secret Headers carry what signs in.
- It reads up to 32 MB, as HTTP Request does.

It has no side effects, so an agent reads pages without asking. Reading a long Wikipedia article (1.5 MB) takes 0.7 s beside the download, off the engine's event loop; a usual article takes 0.03–0.2 s.

## Download File

**Download File** (URL, Folder, File, If Exists, Headers, Secret Headers, Timeout → Path, Folder, File Name, Size, Content Type) saves what an address gives, as the save nodes save. Folder and File are as theirs, and folders are made as needed. It's the `download` operation, which has no UI yet.

- **Its name.** With File empty, it's named as the server names it (`Content-Disposition`). Failing that, after the address's last part (a trailing `/` ignored). Failing that, `download`. The name is made one a file can have, as Save Attachments makes one ([communication/mail/changing-and-sending.md](../communication/mail/changing-and-sending.md#changing-mail)): no folders, control or bidi characters, nothing Windows refuses, nothing hidden, 200 bytes at most. An extension for its type is added when the name has none.
- **If Exists** is Overwrite, Number or Error.
- **Safely.** It's written beside the file, each piece in a thread off the engine's event loop (`web.write`), and renamed into place once it's all there. So a failed download leaves what was there.
- **Progress** shows on the node as it comes.
- **The log** names the address without its query, which can hold a key.

**A page that starts a download.** A web page that starts a download in a browser gives the file instead, as a browser would, up to four pages on.

- **A page's refresh** is followed: a `Refresh` header or `<meta http-equiv="refresh">`, relative or not.
- **A link to the file** is followed when the address names a file, by its last part or by the part before a last `download` (blender.org's `…/blender-5.2.2-linux-x64.tar.xz/`, SourceForge's `…/files/foo.zip/download`). The link to a file by that name may be in a link, or in a script as any quoted address, relative or written as JSON. The one without a query comes first.
- So SourceForge's `…/files/latest/download`, which names no file, is followed by its refresh.
- The node's headers aren't sent on to another host.

**When it finds no file:**

- A page that leads to no such file is an error saying to open it in a browser, rather than a page saved under the file's name.
- A page leading nowhere, from an address naming no file, is saved as the page.
- One sent as an attachment (`Content-Disposition`) is the file.
- A name counts as a file's when its extension has a letter and isn't a page's (`.html`, `.php`…). So `…/release/5.2` names no file.
- A browser that runs a page's scripts or keeps its cookies can do more. A script that builds the address, or a page asking to confirm (Google Drive's for a large file), is the error.


## Headers, keys and JIG itself

**Headers and keys.**

- **Headers** is an object whose values are logged, as any input's are.
- **Secret Headers** is an item list of headers by name, such as Authorization, whose values stay out of the log, as Run Command's Environment does ([architecture/logging.md](../architecture/logging.md#values)). Link Get Environment Variable to one to keep a key in a variable set in Preferences, rather than in the workflow.
- **Timeout** is how long to wait each time, to connect and between parts of the answer, so a long download isn't cut short. 0 waits as long as it takes.

**Not JIG itself.** Each request also carries a header of JIG's own (`JIG-Node-Request`), set after the node's headers so none can drop it. The engine refuses any request that has it ([architecture/deployment/access.md](../architecture/deployment/access.md#access)). A workflow or an agent reaching JIG's API would get round what its nodes keep to: an agent could answer its own approvals, or a node unlock a workflow. Use JIG's nodes for JIG.

### This machine and the local network

An agent's request to this machine or the local network asks first, and a few reserved addresses are never reached (`engine/jig/web_reach.py`). HTTP Request, Read Page and Download File are the nodes it covers, and so are the requests the model store makes to an address you paste or a model gives Model Files or Pull Model: a repository, a hub, a link to a file. Only the Hub's own addresses and Civitai's aren't checked.

- **Reserved addresses are refused** to every Web node, and to the model store's requests to an address it was given, whoever runs it: link-local addresses (`169.254.0.0/16`, `fe80::/10`) and the addresses and names cloud servers keep for their own internal services (`fd00:ec2::254`, `100.100.100.200`, `metadata.google.internal` and the like). A server JIG runs on answers there with what's meant only for it, and no workflow needs them. The node fails: "… is a reserved address that Web nodes don't reach".
- **This machine and the local network ask inside a model's call**: loopback addresses and `localhost`, `0.0.0.0`, private addresses (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `100.64.0.0/10`, `fc00::/7`), and the local network's names (without a dot, or ending `.local`, `.lan`, `.home.arpa`, `.internal` or `.localdomain`). The question is the [asking before reading](../ai/tools/asking-before-reading.md) one, under the tool's setting: "Reads http://192.168.1.1/status, on your local network". A router's or a NAS's pages, or a service on another port, give what they hold to anyone who asks from this machine, and a planted instruction could read them and send what it found on in the next address.
- **A workflow the user runs isn't asked about.** No model chose its address: it reads the local network as it was set up to, as a workflow's own HTTP Request reaches a local API.
- **Checked where it really goes.** The address is checked as written (`2130706433` is `127.0.0.1`), on every hop of a redirect, and again as each connection is made: the name is resolved once, each address it gives is checked, and the connection is made to the one checked, so a name that points at this machine, or answers differently a moment later, can't get round it. Reserved addresses are refused each time. This machine and the local network are asked about once for a model's call: the answer to the first, Allow once or the tool's Never Ask, lets the rest of that call's requests go ahead, whatever address they reach. The addresses an IPv6 address wraps (`::ffff:`, `64:ff9b::`, `2002::` and the old `::a.b.c.d`) are checked as the IPv4 address inside, and `fec0::/10` is the local network.
- **Proxies.** The proxies the environment names (`HTTPS_PROXY`, `HTTP_PROXY`, `ALL_PROXY`, and the hosts `NO_PROXY` leaves out) are used, as for any program. A request sent through one is checked by its address as written, the same as every other, and the proxy resolves a name, which JIG can't see. A host `NO_PROXY` names connects directly, checked as it connects.
- **A site's robots.txt** is requested the same way, and only a redirect within the site is followed.
- **JIG's own requests aren't covered:** a model connection's, Web Search's provider (a SearXNG server on the local network is common), an account's, an MCP server's. They reach places the user set up.

**Speed.** A request costs JIG about 2 ms beyond the server's own time, with a client and a connection of its own; 5,000 to a local server take 10 s. A 200 MB download from one takes 0.35 s.

## Departures from Blender

Blender has no web nodes. These follow n8n's HTTP Request, Open WebUI's web search (SearXNG, or DuckDuckGo with no key), trafilatura's reading of a page, and the save nodes.

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Requests | None | HTTP Request, Web Search, Read Page and Download File | Web APIs, pages and files are what workflows and agents reach for |
| Keys | — | Secret Headers, from Get Environment Variable | Keys stay out of workflows and the log ([ai/models/connections.md](../ai/models/connections.md)) |
| Requests to JIG | — | Refused | Nodes and agents use JIG through its nodes, which keep to approvals and locks |
| This machine and the local network | — | An agent's request asks first; reserved addresses refused | What's there answers whoever asks from this machine |

## Open questions

- None for now.
