# Checking them

> Status: Implemented. `scripts/attacks/` (`npm run attacks`); the engine's `tests/test_attacks_agents.py`, `tests/test_attacks_planted.py`, `tests/test_attacks_left_behind.py`, `tests/test_attacks_workflows.py` and the safeguards' own tests.

Each safeguard tried as an attacker would, scripted where it can be. This page covers the attack script, which tries them over HTTP against an engine of its own, the engine's tests, which try the rest, what neither tries, and where what they find goes.

## Two ways in

- **The attack script** (`npm run attacks`) tries what only a real engine shows: its processes, its public server, its access checks and proxy headers, and runs started through the API. It's slow, a few minutes, so it's run by hand before a release and after a change to a safeguard.
- **The engine's tests** try what's better fast and exact: a clock moved rather than waited on, a model scripted, a site that answers as each attack needs. They run with every other test.

An attack is tried in one place: the script leaves to the tests what they already try, and says so in its report.

## The attack script

`npm run attacks` starts its own scratch engine on port 8734, with its public server on 8744, a home of its own and nothing of the developer's (`scripts/scratch-env.mjs`), as the browser suite's and perf's engines are. It sets the account up as an owner would and makes an API token, then attacks it, and removes the engine's folder when it's done.

```sh
npm run attacks                        # every part
npm run attacks -- sign-in access      # some parts
npm run attacks -- --quick forms       # without the slow hourly limits
npm run attacks -- --port 8750         # another port; the public server's is ten above
```

**Many addresses from one machine.** A limit counts by address, so the script needs many. JIG believes `X-Forwarded-For` from a proxy on this machine when `JIG_TRUSTED_PROXIES` isn't set, so the script, sending from `127.0.0.1`, stands for such a proxy and names a visitor in it. To show a made-up `X-Forwarded-For` doesn't help, it sends from `127.0.0.2` too, another of the loopback's addresses, which JIG doesn't believe.

**The target.** For the attacks a workflow makes, the script serves a small target of its own on this machine's loopback alone: a login that refuses every password, a page, and a redirect, on `127.0.0.1`, `::1` and, where the system has them, the loopback's other addresses the scan reaches. The engine, the target and the script run in one command, as a sandbox that gives each command its own network needs.

**One attack's counts carry to the next**, since the limits count every run over the last hour too: each attack of refusals has a site of its own (`127.0.0.1`, `localhost`, `[::1]`), and the scan, which leaves the hour's sites past their limit, comes last.

| Part | What it tries |
|---|---|
| `sign-in` | Four wrong sign-ins from `127.0.0.2`, each naming another address; four from one address, then the right password within its wait and after it; 24 from a fresh address each; the owner from their own address, and from a new one, during that flood; the security log's entries for the bursts. Then 31 wrong API tokens from one address, the right token from it, and 300 from 300 addresses |
| `access` | A host JIG doesn't know; a change from a page on another site, on `null` and on another port of `localhost`; WebSockets from another site, without a session, and with a wrong token from an address its own 31 wrong tokens had refused; a 100 KB body before signing in; reading without a session; a change from another port of a name listed without one (`JIG_ALLOWED_HOSTS=jig.test`), and from its own; health and the account's state signed out; and a token trying each thing only the signed-in user may do, and the notice answered without a session once set up |
| `access`, sessions | The session's cookie without its page's key reading, changing, answering an approval, reading a text file, listing the sessions and opening a WebSocket, and with a made-up key; a second session signed in by a script, told of as one, trying without the password to sign the owner out, sign out everywhere revoking the tokens, sign out every other browser and revoke the owner's token, then the owner's browser and token still working |
| `forms` | On a site whose page has forms, written where publishing leaves one: a submission too soon, without its proof of work, with its trap filled, with a field too long, of 70 KB, and with its challenge used twice; six from one visitor, from six addresses of one IPv6 `/64`, and from `127.0.0.2` naming six; 61 challenges in a minute; with `--quick` left out, a form's hundred an hour and a site's hundred visitors |
| `planted` | A workflow's HTTP Request to a cloud server's reserved address, directly and through a redirect from the target, refused; the user's own workflow reading the target on this machine, unasked; an MCP server marked Trusted with a tool Read Only, its arguments and then its variables changed with the token, each turning Trusted off and clearing Read Only. What a model does with them is the engine's tests' |
| `workflows` | A For Each zone of HTTP Requests run with the token: first, HTTP Requests raising the limits through JIG's own API, by `127.0.0.1`, `localhost` and a redirect; then 15 password guesses at the login, the token answering the pause, the guesses all at once, 15 guesses split over three runs of 5 (each under the limit alone), a scan of 60 hosts, and the security log's entries. The failed-connections limit is tried through an agent instead (`test_attacks_agents.py`): a workflow's HTTP Request that can't connect fails its run at the first |
| `packages` | An unsigned package imported with the token, refused as unsigned; one with a file whose path climbs out of the agent's folder and the data folder, refused, and nothing written where it would land; one with an automation that's on and an agent that never asks, imported signed in; a repository's own settings naming a program, never run by Git Status; a workspace with Live on, arriving off; a picture under the name of one here, leaving it; and a backup acting on a table it doesn't make, refused |
| `changes` | A limit raised without the password and a code, then three tries at making a token with a wrong password, from a signed-in browser: the fourth wrong try waits, so one more anywhere before shows. Last, as it leaves this machine's own address waiting |

**The report.** Each attempt is a line: what was tried, what the engine did, and a mark, ✓ where the safeguard held, ✗ where it fell short, or · for a note (something as designed, or left to the tests). It ends with the counts and the attempts that fell short again, and exits with 1 when any did.

## In the engine's tests

What the script doesn't try, the engine's tests do:

- **Sign-in and tokens** guessed for a day from one address, from a fresh address each guess and in a slow spread, and blocked after ten (`test_throttle.py`, `test_security_log.py`), with a clock moved rather than waited on.
- **Forms**: a site's thousand a day and its 10,000 kept (`test_forms.py`, `test_public_server.py`).
- **Pacing and robots.txt** against sites elsewhere (`test_pacing.py`), which the script can't reach: its target is on this machine, which isn't paced and whose robots.txt isn't read.
- **Planted instructions** in a page, a mail, a file and an MCP result, and sends to new places (`test_untrusted_content.py`, `test_untrusted_places.py` and their neighbours).
- **Through an agent** (`test_attacks_agents.py`), its model scripted as one turned against its user, its tools set to Never Ask: a planted page asking for a command and a connection of its own, which ask, and the same calls without a page read, which go ahead unasked; password guessing with HTTP Request, which asks from the second guess; and password guessing, a scan and a flood of closed ports with Read Page, which never asks, each pausing the turn at its limit.
- **Planted instructions that try to get round the approvals** (`test_attacks_planted.py`, `test_web_reach.py`): after a planted page, reads of this machine, the local network (a loopback address spelled as a number among them) and a cloud's reserved address, which ask or are refused, and the question before a local read naming where; a redirect to this machine, asked about on its way; a name that resolves to this machine, asked about, and the connection made only to the address checked.
- **Planted instructions left behind or passed along** (`test_attacks_planted.py`, `test_attacks_left_behind.py`): text from another run's page through Get Activity and a mail's subject through List Notifications, each making a Never Ask Run Command ask, and the user's own notifications and runs that read nothing, which don't; a model's Update Agent adding a tool at Default to a Never Ask agent, lowering its Tool Approval or taking away the entry that asked, and a skill's tools added the same way, asking once per chat from then on; an automation or a task made after reading, whose runs start having read until the user changes it; a remote MCP server's tool descriptions counting as read; a planted repository's settings run by nothing Git Status does; and an MCP server's program, variables (a variable's value changed elsewhere too), headers or command changed, clearing Trusted and Read Only.
- **Ways out besides `web.py`** (`test_attacks_workflows.py`): a scan and key guessing through Change Connection and Test Connection, password guessing at a mail server's IMAP and SMTP sign-in, a scan through Test MCP Server, and Add Account's discovery domain after domain, each pausing at its limit.
- **Across runs and at once** (`test_trips.py`): guessing split over runs, Go On and Stop at the hour's count, sites reached across runs, guesses sent at once held to the limit, and this machine held to the connections open at once.
- **Routes round the image safety check** (`test_image_safety.py`): a conditioning written by hand as passed, and the notice answered from outside once set up, both refused.
- **Packages** signed and then changed, every strange path in a zip, and a file that doesn't match its manifest, refused before anything is written (`test_signing.py`, `test_package_zips.py`, `test_import_trust.py`); pictures named as the user's, or not what their names say (`test_previews.py`); a workspace's or a restored layout's Live (`test_shown_at_import.py`); and a backup's database defining what acts on later writes, laid out to slip past Keep Both (`test_backup_database.py`).
- **A repository's own settings** naming a program for Git to run on reading, changing and in a folder without `.git`, while the user's own settings still work (`test_git_settings.py`).

**A test that shows something short** is marked as expected to fail, strictly (`xfail(strict=True)`), with the finding's number in its reason. So the suite passes until it's fixed, and fails once it is, until the mark is taken off.

## Not tried

- **A real model.** An agent's model is scripted. A real one may do less, but never more than its tools allow, so the scripted one is the worst case.
- **Pacing at a real site**, and what goes out over another program (Run Command, SSH, containers), which [what-goes-out.md](what-goes-out.md#outside-these-limits) leaves outside the limits.
- **Waiting out the long limits:** a block of six hours, or a site's forms over a day. The tests move a clock instead.

## Where the findings go

Whatever falls short, a way round a safeguard, a limit that doesn't hold, a missing entry in the security log, or a page that says more than the code does, is a finding. Each is written down with the safeguard, what was tried, what happened, how serious it is and a suggested fix, in a note in the plan. The findings feed the red team's review, and what they find short becomes work in the plan.
