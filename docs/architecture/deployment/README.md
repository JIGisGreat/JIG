# Deployment, storage and settings

> Status: Implemented.

JIG is **self-hosted and single-user**. A user installs it on their own machine, or a server they own, and uses it from a browser. In production one engine process serves both the editor and `/api` on one port. It installs as a Python package or as a Docker container.

These pages cover how JIG is installed and run, who can reach it, how its builds are released and licensed, where it keeps each kind of file, and how its settings work.

## Its pages

- [Running JIG](running.md): installing natively or in Docker, running while developing, the version and build, the helper programs the engine runs, and where each kind of file is kept.
- [Access](access.md): which requests the engine answers, the files and mail it serves safely, reaching JIG behind a domain name or a proxy, and from a phone.
- [Releases and licence](releases.md): the Docker image and the Python package, their tags and versions, how testers get them, the licence texts that come with every copy, and the source code's address.
- [Settings](settings.md): settings as environment variables, Preferences › Environment, the variables JIG reads, and the GPU in Docker.
