# Sign-in

> Status: Implemented (`engine/jig/account/`, `src/lib/app/account/`).

JIG has one account, with a password and an authenticator's code. Everyone who reaches JIG signs in, sessions and API tokens let browsers and scripts in, and the secrets Preferences saves are sealed with a key the password unlocks.

JIG has one user. Before sign-in, it kept everyone else out only by listening on this machine ([deployment/access.md](../deployment/access.md#access)). Sign-in lets it be reached from other machines, and gives the secrets it keeps a key the user holds.

- **Always on.** The first start makes the account, and every browser signs in, on `localhost` too, as Home Assistant and n8n ask. `JIG_AUTHENTICATION=0` turns it off ([Turning it off](account.md#turning-it-off)).
- **Two factors at every sign-in:** a password, and a six-digit code from an authenticator app (TOTP). The password is what the user brings, so it's also what unlocks the secrets. The code is what makes a guessed or reused password not enough. Passkeys wait, since browsers allow them only on HTTPS or `localhost`.
- **Secrets sealed at rest.** The variables Preferences saves that are secrets are encrypted in `settings.json` with a key the password unlocks. So a copy of the config folder, or a backup of it, gives them to no one ([Secrets](secrets.md#secrets)).
- **No nodes.** Signing in, the password, the authenticator, recovery and tokens are the account's. A workflow that could change them could lock the user out or let someone in. So they're one of [the exceptions](../operations/how-it-works.md#the-exceptions), with unlocking a workflow, trusting a package's signer and signing a package.

## Its pages

- [The account](account.md): what the account holds, setting it up with the code from the log, recovering from a lost authenticator or password, Preferences › Account, turning sign-in off, the account's operations, and the files (the config folder, the logs and the key file) that runs and agents are refused.
- [Signing in](signing-in.md): the sign-in page, how wrong tries are slowed and blocked, addresses behind a proxy, and the sign-in screen's background.
- [Sessions and API tokens](sessions.md): sessions, their cookie and the page's key, signing out, what's open without a session, and the API tokens scripts use.
- [Secrets and limits](secrets.md): which secrets are sealed and how, locked until the password is given, the key file for unattended restarts, and what sign-in doesn't protect against.

## Departures from Home Assistant

JIG's sign-in follows Home Assistant's onboarding and sign-in: an account made on first run, every browser signing in, long-lived tokens for scripts.

| Home Assistant | JIG | Why |
|---|---|---|
| Onboarding is open to whoever reaches it first | Setup asks for a code from the log | A JIG reached from the network before setup could be claimed from another machine |
| Several users | One | JIG is single-user (decision 7) |
| An authenticator is optional | Required | One factor would guard the Terminal and Run Command |
| Secrets in `secrets.yaml`, plain | Sealed with a key the password unlocks | A copy of the config folder shouldn't give them away |

## Open questions

- **Passkeys**, once JIG is commonly reached over HTTPS.
- **Several users**, if JIG becomes a team's.
