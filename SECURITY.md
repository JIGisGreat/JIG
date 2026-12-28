# Security

JIG runs on your own machine, reads your files and mail, and runs programs and models for you, so a hole in it matters. If you find one, please tell us privately first.

## Reporting a vulnerability

Report it through GitHub's private reporting: on this repository's **Security** tab, choose **Report a vulnerability**. Only you and JIG's maintainers see the report.

Please don't open a public issue for it, or post it anywhere else, until a fix is out.

A good report says:

- the version, from **About JIG** under the JIG menu, and whether it runs in Docker or as the Python package;
- what someone could do, and what they would need first: a signed-in session, an API token, a page they lure you to, a package or file you import, a reply from a model;
- the steps, a request or a small workflow that shows it.

You'll hear back within a week. Once it's fixed, the release notes and What's New in JIG say so, and you're credited unless you'd rather not be.

## Supported versions

JIG is in public beta, and fixes go into the newest release only. Update to it before reporting, in case it's already fixed.

## What's in scope

JIG's engine and editor, its published pages and their forms, the image and the package built from this repository, and the defaults it ships.

Out of scope are the programs and services JIG uses but doesn't make (a model server, a mail server, Docker), unless JIG uses them unsafely. So is what a workflow or agent you built yourself does with the access you gave it, within what JIG's approvals and limits say it may.

How JIG guards against misuse, and what each safeguard does, is in [the safeguards docs](docs/architecture/safeguards/README.md).
