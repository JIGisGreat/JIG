# SSH keys

> Status: Implemented (`engine/jig/ssh/`). Native Windows lends no keys yet ([the agent](agent.md#the-agent)).

JIG keeps the SSH keys its workflows use, sealed as its secrets are, and lends them to the programs it starts. So a Git remote over SSH works in Docker without mounting a key folder, and every key is in one place to see, rotate and remove.

- **Kept and sealed.** Each key's private half is sealed with the account's data key, and locked until someone signs in, as the secrets are ([sign-in/secrets.md](../sign-in/secrets.md#secrets)). Its name, type, comment, fingerprint, public half and date are plain, so keys are listed while locked.
- **The private half never leaves.** No node, endpoint, log line or export gives it. A key wanted elsewhere too is made there and imported here.
- **Lent, never handed over:** through an [`ssh-agent` of JIG's own](agent.md#the-agent), so programs can sign with a key without reading it.

JIG also keeps the SSH hosts it trusts, checked by fingerprint, and short nicknames for them.

## Its pages

- [Keys](keys.md): how keys are kept and sealed, making and importing them, their operations and nodes, and rotating them: Rotate, installing a public key on a host, and Rotate After.
- [The agent](agent.md): JIG's own `ssh-agent`, and how Git, Run Command, Python Script, the Terminal and package signing use the keys.
- [Known hosts and nicknames](hosts.md): the SSH servers JIG trusts, scanned and confirmed by fingerprint, and short names for them.
- [Preferences › Connections › SSH Keys](preferences.md): the tab that shows and changes the keys, known hosts, host nicknames and trusted signers.
- [Departures](#departures-from-1password-and-github), below: where JIG departs from 1Password and GitHub.

## Departures from 1Password and GitHub

Blender has no such editor. JIG follows 1Password's SSH agent for keeping keys, and GitHub's key settings for showing them.

| What | They | JIG | Why |
|---|---|---|---|
| Exporting the private half | 1Password exports it | Never | A key wanted elsewhere is made there; nothing a workflow or an agent runs can take one away |
| Where keys are unlocked | 1Password asks at each use | Once per start, with the secrets | One password unlocks what JIG keeps, and automations run unattended |
| Who the agent serves | 1Password's agent is the whole system's | Only the programs JIG starts | Keys kept by JIG are for its workflows; terminals outside JIG keep their own agent |
