# Builds and releases

How to set up for and run JIG's builds and releases: the image on Docker Hub, the package attached to each release on GitHub for installing without Docker, and the docs site on GitHub Pages. The design is in [deployment/releases.md](../../docs/architecture/deployment/releases.md#the-image); the install guide everyone follows is [install/README.md](../../install/README.md).

| Script | What it does |
|---|---|
| `npm run release:image -- <tag>` | Builds the tag for amd64 and arm64 and pushes it to `jigisgreat/jig` on Docker Hub as `<tag>`. A test tag must be on its version's branch (`v0.2-test.N` on `v0.2`, a patch's `v0.4.1-test.N` on `v0.4a`), a release on `main` |
| `npm run release:image -- <tag> --publish` | Points the moving tags at that build, so it's what people get: `dev` for a test build (a patch's only while no newer version's build or release is out); for a release its line's (`v0.2`), `latest` if it's the newest release, and `dev` if it's the newest build. Nothing is rebuilt ([the tags](../../docs/architecture/deployment/releases.md#the-image)) |
| `npm run release:package -- <tag>` | Builds the tag as the `jig` wheel, the editor inside, in `dist-package/`: `v0.2-test.N` is version `0.2.0.devN`, `v0.4.1-test.N` `0.4.1.devN`, a release its own ([the package](../../docs/architecture/deployment/releases.md#the-package)). The tag's rules are the image's |
| `npm run release:package -- <tag> --publish` | Attaches that wheel to the tag's release on GitHub (made if it isn't there, a test build's as a pre-release), then runs the docs site's workflow, whose package index lists it, where `uv tool upgrade jig` finds it |
| `--dry-run`, with any | Checks the tag and prints the command or the version only |
| `npm run release:docs [-- <folder>]` | Writes the docs site, the install guide its front page, to `docs-site/` or the folder named, to look at before pushing. GitHub Pages publishes it from `main` by itself (`.github/workflows/pages.yml`) |

## Prerequisites

Done once.

### Docker on this machine

Run Docker as yourself, not with `sudo`: the script runs Git too, and with `sudo` it leaves root's files in the repository. Being in the `docker` group is as good as root on this machine, which is what `sudo docker` gives anyway. Log out and back in afterwards.

```bash
sudo usermod -aG docker $USER
```

Let the machine run arm64 programs, so it can build for arm64.

```bash
docker run --privileged --rm tonistiigi/binfmt --install arm64
```

That's lost when the machine restarts. To keep it, install Fedora's package instead, which registers them at every boot:

```bash
sudo dnf install -y qemu-user-static
```

Make a builder that can build for two platforms at once (Docker's default one can't).

```bash
docker buildx create --name jig --driver docker-container --use
docker buildx inspect --bootstrap
```

`Platforms` should list `linux/amd64` and `linux/arm64`. If arm64 is missing, the step before it didn't take.

### Docker Hub

The image is `jigisgreat/jig`, public. Make the repository once, in the `jigisgreat` account: **Repositories › Create a repository**, named `jig`, **Public**. Its short description could be JIG's first line from the README.

**Your token for pushing.** **Account settings › Personal access tokens › Generate new token**: name it `jig-release`, with *Read & Write*. Copy it (it's shown once), then sign in, pasting it as the password:

```bash
docker login -u jigisgreat
```

### GitHub

The repository is `JIGisGreat/JIG`, public. The release scripts publish with GitHub's command line program, `gh` ([cli.github.com](https://cli.github.com/)): install it, then sign in once as an account that can write to the repository.

```bash
gh auth login
```

Building the package needs Node and npm, and [uv](https://docs.astral.sh/uv/), on this machine.

**The docs site.** In the repository, **Settings › Pages**: *Source* is **GitHub Actions**. Then, under *Custom domain*, enter `docs.jigisgreat.ca` and save, and tick **Enforce HTTPS** once GitHub has made its certificate (it says when, within an hour or so). At the DNS provider for `jigisgreat.ca`, add one record:

| Type | Name | Value |
|---|---|---|
| CNAME | `docs` | `jigisgreat.github.io` |

Also verify the domain, so no other account can point it at theirs: your account's **Settings › Pages › Add a domain**, which asks for a TXT record. Each push to `main` publishes the docs again, and **Actions › Docs site › Run workflow** does by hand. The site is free, as Pages is for a public repository.

## Cutting a test build

1. **Get `v0.2` ready.** Everything for the build merged, the working tree clean, and the checks passing (`npm run check`, `npm run test:engine`, `npm run test:e2e`). A patch release's test builds are cut the same way on its branch (`v0.4.1-test.1` on `v0.4a`). The build's entry in What's New (`src/lib/app/whats-new/notes.ts`) names its tag and is dated today (`date: '2026-11-20'`), committed: the scripts refuse a tag without one ([window/commands.md](../../docs/editors/window/commands.md#whats-new)).

2. **Tag it** with the next number. The last one is the highest of:

   ```bash
   git tag --list 'v0.2-test.*'
   ```

   ```bash
   git checkout v0.2
   git tag -a v0.2-test.1 -m "Test build 1"
   ```

3. **Check, then build.** The build takes a while: the engine is built twice, once emulated.

   ```bash
   npm run release:image -- v0.2-test.1 --dry-run
   npm run release:image -- v0.2-test.1
   ```

   And the package, quicker, in `dist-package/`:

   ```bash
   npm run release:package -- v0.2-test.1
   ```

4. **Push the tag.** Only `v0.2-test.1` is on Docker Hub so far: no one following `dev` has it yet.

   ```bash
   git push origin v0.2-test.1
   ```

5. **Check it's there**, for both platforms.

   ```bash
   docker buildx imagetools inspect jigisgreat/jig:v0.2-test.1
   ```

6. **Try it as someone installing it would**, in a scratch folder, on a port other than your engine's 8730:

   ```bash
   mkdir -p /tmp/jig-try/jig-data /tmp/jig-try/files
   sed 's/:latest$/:v0.2-test.1/' install/compose.yaml > /tmp/jig-try/compose.yaml
   sed 's/^PORT=.*/PORT=8740/' install/.env.example > /tmp/jig-try/.env
   cd /tmp/jig-try && docker compose up -d --pull always
   ```

   Open [http://localhost:8740](http://localhost:8740) and set up the account as the install guide has it, with the code from `docker compose logs jig | grep "setup code" | tail -n 1`: About JIG should name the build. `docker compose down` and delete the folder when done.

   The package too, run from the wheel without installing it, its folders in a new scratch one (never a `JIG_HOME` typed in: a mistyped one runs on your own folders), kept from deleting your home folder:

   ```bash
   JIG_TRY="$(mktemp -d)"
   JIG_HOME="$JIG_TRY" JIG_PROTECT_HOME=1 uvx --python 3.12 --from dist-package/jig-0.2.0.dev1-py3-none-any.whl jig --port 8741
   ```

   The setup code is in the terminal. `Ctrl+C`, then `rm -rf "$JIG_TRY"`.

7. **Publish it**, so `dev` is this build. The package's publishing attaches the wheel step 3 built to the tag's release on GitHub, nothing rebuilt, and runs the docs site's workflow, which lists it in the package index a minute or two later.

   ```bash
   npm run release:image -- v0.2-test.1 --publish
   npm run release:package -- v0.2-test.1 --publish
   ```

8. **Say there's a new build**, where those following it will see it: What's New opens on it once they've updated, with `docker compose up -d --pull always`, or without Docker `uv tool upgrade jig`. The docs site follows `main` by itself.

### Going back a build

To move `dev` back to an earlier build, publish it again. Nothing is rebuilt. The package has no moving tags: delete the newer wheel from its release on GitHub (or the release), run the docs site's workflow again (**Actions › Docs site › Run workflow**), and anyone without Docker installs the one before by its version, as their guide has it.

```bash
npm run release:image -- v0.2-test.1 --publish
```

### A release

The same, with a release's tag on `main` (`v0.2.0`). `--publish` moves its line's tag (`v0.2`), and `latest` and `dev` when it's the newest release, so those on `dev` get it too. A fix to an older line (`v0.1.1`) moves only `v0.1`. A release can't be published again over a newer one: release a fix instead.

Before it's tagged, the version has the release check: every suite, `npm run perf` against the last release's numbers ([perf/README.md](../perf/README.md)), and `npm run model-tools -- --release` on the release candidate, its score compared with the last release's and kept as the new one's ([model-tools/README.md](../model-tools/README.md#the-release-score)). Each is kept in git beside its script, as `v0.8.0.txt`, for the next release's check.

## Troubleshooting

| What it says | Why |
|---|---|
| `… has no dated entry in What's New` | The tagged commit's `notes.ts` has no entry named by the tag, or it isn't dated: add it, commit, and move the tag (`git tag -f -a …`) before pushing it. |
| `There's no tag …` | The tag isn't made yet, or was made on another clone: `git fetch --tags`. |
| `… isn't on v0.2` (or `main`) | The tagged commit isn't on that branch here: a test tag goes on its version's branch, a release on `main`. Merge first, or pull the branch. |
| `permission denied … docker.sock` | You aren't in the `docker` group yet: log out and back in. |
| `exec format error` while building | arm64 programs can't run: the binfmt step again (it's lost on restart). |
| `Multi-platform build is not supported for the docker driver` | The `jig` builder isn't in use: `docker buildx use jig`. |
| `unauthorized` or `denied` when pushing | `docker login -u jigisgreat` again, with a token that can read and write. |
| `gh: … not found` or `HTTP 401` when publishing the package | `gh` isn't installed, or isn't signed in: `gh auth login`. |
| `tag … doesn't exist` when publishing the package | The tag isn't pushed to GitHub yet: `git push origin <tag>`. |
| `uv` doesn't find a new version | The docs site's workflow hasn't run since the wheel was attached, or failed: **Actions › Docs site**. |
