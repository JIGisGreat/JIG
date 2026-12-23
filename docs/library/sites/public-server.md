# The public server

> Status: Implemented (`engine/jig/sites/public.py`).

A small server of JIG's own serves the sites' folders to the public, apart from the app. This page covers turning it on, what it can and can't reach, how it knows which site a request is for, what it sends, and running it behind a reverse proxy or in Docker.

## Turning it on

**Off by default.** `JIG_PUBLIC_PORT` turns it on. The engine starts it as it starts, on that port, at `JIG_PUBLIC_HOST` or else where the engine listens, and stops it with the engine (a helper, [deployment/running.md](../../architecture/deployment/running.md#helpers)). Both are read at start-up, from the system or Preferences › Environment.

**`JIG_PUBLIC_HOST` is the address it listens on:** `0.0.0.0` for every interface, or one interface's address. It's **never the site's name**: that's the site's Address, set in its Settings, and the proxy in front is what answers to it.

**When it can't start.** A name can't be listened on, so the server doesn't start. Nor does it on a port that can't be listened on, the engine's own or one something else holds. JIG starts without the server and says why:

- in the log (Info, at error level);
- in the Sites editor's Settings, under **Where It's Read**, as `The public server couldn't listen on jig-public.example: Name or service not known. JIG_PUBLIC_HOST is the address it listens on, such as 0.0.0.0, not the site's name, which is set as the site's Address.`;

For a port in use, the message says so, and to change `JIG_PUBLIC_PORT`.

The reason is told again by `GET /api/sites` (`public`: `running`, `url`, `error`), which the editor reads.

## Its own process

**Its own process, with nothing of the app's** (`engine/jig/sites/public.py`). It's given three folders, and none of the engine's environment, so none of its secrets:

- `data/sites/`, read for each site's address, redirects and forms;
- `data/public/`, the files;
- `data/forms/`, the one folder it writes.

It has no route to `/api`, the editor or the event socket, and runs no workflow: every path the app answers is a 404 there, as a test checks. It answers `GET` and `HEAD`, and `POST` only at a site's `_form` ([Forms](forms.md#forms)). Anything else is a 405, and a WebSocket is refused.

## Which site

**By host name.** A request whose host name is a site's address's (`mywebsite.com`) reads that site, under the address's path if it has one (`https://example.com/blog`). Of two sites at one name, the one with the longer path the request is under reads it: `example.com/blog/…` goes to the site at `https://example.com/blog`, the rest of `example.com` to the one at `https://example.com`.

**By id.** Any other name, `localhost` say, reads a site at `/<id>/`: `http://localhost:8740/4f2c…/about/`. That works because a site's pages link to each other relatively. So a site can be read before it has an address, and its pages' web addresses lead there until it does. A site's id isn't a way in at a site's own name.

**A name one site has still reads the others by id.** When one site's Address has the name readers use for the rest (the proxy's name for JIG, say), the others stay at `/<id>/` on it: a path whose first part is another site's id reads that site. The named site's own page, folder or redirect at that address comes first, and so does a path under its own when its Address has one.

**One site an address.** Two sites can't have the same Address, name and path: only one would ever be read. Create Site and Update Site refuse an Address another site has, naming it, and the host name's case, a last `/` and a port don't make one different. Two sites that share one from before are kept as they are, the first by id read there, and each one's Settings says which other site has its Address, with a button to show it.

**One inside another.** A site whose Address is inside another's (`https://example.com/blog` and `https://example.com`) is let be, since that's how a blog beside a site is served, but what the outer site publishes under `/blog/` is never read. Each one's Settings warns of the other, saying which is read there, with a button to show it (Get Site's `nested`).

**A named site's home comes first.** At a request for the bare name of a site's Address, its own home is read, even when another site's id is the same word as a path.

A change to a site is read within a second.

**At scale:** with 200 sites, a 40 KB page is sent in under a millisecond a request on this machine.

## What it sends

- **A page**, as `about/` for `about/index.html`.
- **An address without its last `/`**, sent on to it with a 301.
- **An address a page moved from**, sent on to where it went.
- **An address that isn't there**: the site's [missing page](publishing-basics.md#a-missing-page), with a 404.

**Headers.** Everything comes with `X-Content-Type-Options: nosniff`, and no `Server` header. Its `Content-Security-Policy` lets only the site's own scripts run (its [search](posts.md#search) and its [forms](forms.md#forms)'), lets a form be sent only to the site, and lets no other site frame it.

**Caching.** What's in `assets/` is named by its contents, so it's kept for a year (`immutable`). A page is asked about again each time (`no-cache`), and its `ETag` makes that a 304 when nothing changed. Files are read from the folder each time, not kept in memory, and what it's asked isn't logged.

## Behind a reverse proxy

**Behind a reverse proxy**, it's left on `127.0.0.1`, and the proxy handles HTTPS and passes the host name on. Caddy does by default:

```
mywebsite.com {
	reverse_proxy 127.0.0.1:8740
}
```

nginx needs `proxy_set_header Host $host;` and `proxy_set_header X-Forwarded-For $remote_addr;` beside `proxy_pass http://127.0.0.1:8740;`. Nginx Proxy Manager is [below](#nginx-proxy-manager).

- Without the name, the proxy's address reaches only `/<id>/`.
- The proxy passes the path whole: a site at `https://example.com/blog` is read under `/blog`, so a proxy that strips it reaches nothing.
- Its redirects are paths, never whole addresses, so they keep the proxy's HTTPS.

**A form's limits** fall on each visitor by the address the proxy passes on, believed from a proxy in `JIG_TRUSTED_PROXIES` (by default, one on this machine), as JIG's own sign-in does ([deployment/access.md](../../architecture/deployment/access.md#access)). From any other proxy, every visitor is the proxy's one address, and five forms in ten minutes is the limit for them all. Both are tested with the server as the engine runs it.

**Without the public server.** A site can be served without it too: its folder is a plain static site, which any web server can serve as it is, though without the 301s. Its `404.html` is what most static hosts answer a missing address with, and nginx does with `error_page 404 /404.html;`.

### Nginx Proxy Manager

**Nginx Proxy Manager**, in its own container, makes a Proxy Host for the site's name (`mywebsite.com`, the site's Address), with:

- Scheme `http`;
- **Forward Hostname**: JIG's container name (`jig`, the service's name in `compose.yaml`);
- **Forward Port**: the public server's (`8740`);
- a certificate on its SSL tab.

**A shared network.** The two containers must share a Docker network, which each lists under `networks:` (an external one both join, say): a name resolves only on a network both are on. It's not `127.0.0.1`: in a container, that's the proxy's own, where nothing listens on 8740, and publishing the port on the host doesn't change what `127.0.0.1` is inside the proxy.

**Which headers it believes.** Its Proxy Host passes the name as `Host`, and adds the visitor's address to `X-Forwarded-For`, as it is.

- The server reads the site by the `Host` it gets, and never `X-Forwarded-Host`.
- It believes `X-Forwarded-For` (and `X-Forwarded-Proto`) only from a proxy in `JIG_TRUSTED_PROXIES`, taking the last address in the list that isn't one of them as the visitor's.
- So name the proxy's address on the shared network (`docker network inspect` has it, as does the log's "Signed in, from …"). It's the only thing to trust, since anything trusted could tell JIG any address. Left out, each form's limit falls on the proxy's one address, shared by every visitor.
- JIG's own address, `JIG_PUBLIC_HOST`, stays `0.0.0.0` inside the container.

### In Docker

**In Docker**, `compose.yaml` has the lines to turn it on, commented out: `JIG_PUBLIC_PORT: "8740"`, and the port published on `127.0.0.1` beside JIG's, for a proxy on the host. The image listens on `0.0.0.0` inside the container, as JIG does, which only the published port reaches. A proxy on the host reaches it from the Docker network's gateway, not from `127.0.0.1`, so name that address in `JIG_TRUSTED_PROXIES` (the one the log's "Signed in, from …" names) for forms' limits to fall on each visitor.
