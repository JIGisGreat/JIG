# Safeguards

> Status: Implemented: against automated attacks, untrusted content asking first, limits on what goes out, where generated media came from, the image safety check with the notice at first start, and how the safeguards are checked.

JIG is a workbench that can reach the web, send mail, run programs and drive models. In the wrong hands, or in an agent's turned against its user, that's an attack tool. These pages say what JIG does so it isn't an easier or a bigger one than what someone already has.

## The aim

- **No easier or bigger an attack tool.** Someone with JIG shouldn't be able to do more harm to others, or do it more easily, than with the programs they already have.
- **Not turned into one.** An agent, or an instruction planted in what it reads, shouldn't be able to make JIG one either, behind its user's back.

## The attitude

JIG is self-hosted and open, so a safeguard can't stop someone set on misuse who removes it from their own copy. What the safeguards do instead:

- **Make the safe way the default.** What JIG does unasked is what's safe, and doing otherwise takes a deliberate step by the user, never by a workflow or an agent.
- **Put friction before harm to others.** What could hurt someone else is slowed, capped, or asked about first.
- **Leave a trace.** What matters is written where the user can see it: the [security log](automated-attacks.md#the-security-log), Info and the log files ([logging.md](../logging.md)).
- **Nothing reports home.** No safeguard sends anything to anyone: no content is sent to be checked, and nothing is counted or told to the makers of JIG.

## With sign-in off

**What only the user may do** (answering an agent's question or a run paused at a limit, raising the limits on what goes out, trusting a package's signer or an MCP server, [operations/how-it-works.md](../operations/how-it-works.md#the-exceptions)) is told apart from everything else by who asks: a signed-in browser with JIG's editor, never an API token.

With sign-in off (`JIG_AUTHENTICATION=0`, [sign-in/account.md](../sign-in/account.md#turning-it-off)) there's no session to tell, so every request to JIG's API is taken as the user's. A program that a run starts on this machine, through Run Command, Execute or Python Script, can then reach the API as the user and do any of these: answer its own run's questions, approve an agent's later calls, raise the limits or trust a signer. The editor's client header doesn't stand in for a session, as any program can send it.

So sign-in off suits a JIG behind a reverse proxy that signs in itself, with nothing on the machine that the user doesn't trust; with agents or workflows that run programs, keep sign-in on. With it on, a program a run starts has no session or token of the user's, and can do none of them.

## Its pages

- [Automated attacks](automated-attacks.md): someone else using a JIG. Sign-in against scripted guessing, the public server's forms limited, the security log, and the warning about plain HTTP.
- [Untrusted content](untrusted-content.md): content turning an agent against its user. Side effects asked about once a chat has read something from outside, and sending to a new place asked about.
- [What goes out](what-goes-out.md): limits on the web requests, mail and paid services JIG uses, raised only by the user, and a run that looks like an attack paused to ask.
- [Generated media](generated-media.md): what a model makes said so in its metadata and kept through saves, a model's licence shown where its file is chosen, and consent asked before a picture of someone is used to keep who's in it.
- [The image safety check](image-safety-check.md): the hard limit on image and video generation, a safety check on every prompt, models Civitai flags refused, and the notice at first start.
- [Checking them](checking.md): each safeguard tried as an attacker would, by the attack script and the engine's tests, and where what falls short goes.

## What was built before

These came before the safeguards had pages of their own, and each is described where it lives:

| Safeguard | Where |
|---|---|
| Sign-in, with its waits after wrong tries | [sign-in/signing-in.md](../sign-in/signing-in.md#wrong-tries) |
| Listening on `127.0.0.1`, answering only known names and changes only from JIG's own pages | [deployment/access.md](../deployment/access.md#access) |
| Signed packages and the Trusted Signers | [library/sharing/signing.md](../../library/sharing/signing.md) |
| Approvals that Run Node and Call MCP Tool can't get round | [ai/tools/approving.md](../../ai/tools/approving.md) |
| The home folder's guard while developing | [deployment/running.md](../deployment/running.md#deployment) |
| Runaway limits: 30 runs a minute for an automation, and time limits on a query, Execute and an MCP call | [automation/automations.md](../../automation/automations.md#runs) |
| Mail from a machine never answered, and never answering one | [communication/mail/changing-and-sending.md](../../communication/mail/changing-and-sending.md) |
| A published form's signed challenge and proof of work | [library/sites/forms.md](../../library/sites/forms.md#sending-a-form) |
| JIG's User-Agent on every web request | [nodes/web.md](../../nodes/web.md) |
| A repository's own Git settings never running a program | [nodes/git.md](../../nodes/git.md#a-repositorys-own-settings) |
