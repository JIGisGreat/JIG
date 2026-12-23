# Signing in to MCP servers

> Status: Implemented: `mcp/oauth.py`, `operations/mcp_sign_in.py`, `sealed.py`.

How a hosted server asks JIG to sign in with MCP's own OAuth 2.1, and how the tokens are kept and used.

## Signing in

A hosted server may ask JIG to sign in with MCP's own OAuth 2.1, through the SDK's client (`mcp/oauth.py`). It refuses a request without a token, with a `WWW-Authenticate: Bearer` challenge, and its card says *Needs Sign-in*. A 401 without that challenge is a key that's wrong, said as Test Server says it.

- **Sign In** sends the server a request without a token, and its refusal starts the sign-in:
  1. the server's metadata is found (RFC 9728, then its authorization server's, RFC 8414);
  2. JIG registers itself as a client (RFC 7591, a public one named JIG);
  3. the authorization server's page opens in a new tab, with PKCE and a `state` made for this sign-in.

  A server that lets JIG in without signing in says so instead.
- **The callback**, `/api/mcp/oauth/callback`, is where that page sends the browser back once the user agrees: JIG's address as the window has it. It's open without a session, as accounts' is ([communication/accounts.md](../../communication/accounts.md#oauth)). It's let in by the `state`, which is used once and kept ten minutes. The code becomes tokens, and the tab says the server is signed in.
- **Kept sealed**: the tokens, the client and the metadata found, under `mcp_tokens` in `settings.json`, sealed with the account's data key as accounts' refresh tokens are (`sealed.py`, [architecture/sign-in/secrets.md](../../architecture/sign-in/secrets.md#secrets)). While the secrets are locked, a signed-in server isn't reached.
- **Used**: a session's requests carry the access token. It's renewed from the refresh token as it runs out, and once more if the server refuses it. A refusal after that marks the server *Needs Sign-in*, and its calls fail with why. A session never opens a page to consent on.
- **The user's own client**, for a server that doesn't register clients: its **Client ID**, and its **Client Secret** as a variable (`${MCP_CLIENT_SECRET}`), never the secret itself. The card shows the callback to add to its redirects.

A new address, client or transport signs the server out and drops a sign-in still waiting for the browser, as **Sign Out** does. Removing a server forgets its sign-in.

A token goes only to the address signed in to, its variables filled in. If a variable now fills in another address, no token is sent, and the server asks to sign in again. So does a callback for an address that changed while the user was on the consent page.

As for accounts, finishing a sign-in has no node, since consent is the user's. **Sign In to MCP Server** gives the page's address for the user to open, and **Sign Out of MCP Server** forgets the sign-in. An authorization server may refuse a callback at `http://` on an address other than `localhost`. Reach JIG over HTTPS, or sign in from this machine.
