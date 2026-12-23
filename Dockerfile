# JIG: the editor and engine in one image (DESIGN §7.1, §7.2).
#
# Everything JIG keeps lives under /jig (config/, data/, cache/): mount a volume
# there to keep and back it up. /files is the default folder for relative paths in file
# nodes; mount whatever folders you want workflows to reach. See compose.yaml.

# ── Editor build ─────────────────────────────────────────────────────────────
# On the build machine's own platform: its output is the same JS and CSS for every platform, so
# a multi-platform build (scripts/release/image.mjs) runs npm only once, and never emulated.
FROM --platform=$BUILDPLATFORM node:24-trixie-slim AS editor
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# ── Engine ───────────────────────────────────────────────────────────────────
FROM python:3.12-slim
# Time zone data, so TZ (compose.yaml) sets the clock nodes and schedules read; Git and SSH for
# the Git nodes; FFmpeg for the Media nodes, with Mesa's VA-API drivers to encode on AMD GPUs
# (NVIDIA's NVENC comes with the driver the NVIDIA Container Toolkit passes in); and OpenMP,
# which llama.cpp's builds need when Preferences installs one (docs/ai/models/runtime.md#jigs-own-runtime).
# The libraries Chrome Headless Shell needs when Preferences installs it for Render Layout, as
# Playwright lists them for Debian 13, and fonts for text no font of the page's has
# (docs/editors/layout-editor/running-and-rendering.md#rendering). nss_wrapper names the uid the container runs as
# (entrypoint.sh), linked where the entrypoint finds it on every platform.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata git openssh-client ca-certificates \
        ffmpeg mesa-va-drivers libgomp1 libnss-wrapper \
        libasound2t64 libatk-bridge2.0-0t64 libatk1.0-0t64 libatspi2.0-0t64 libcairo2 \
        libcups2t64 libdbus-1-3 libdrm2 libgbm1 libglib2.0-0t64 libnspr4 libnss3 \
        libpango-1.0-0 libx11-6 libxcb1 libxcomposite1 libxdamage1 libxext6 libxfixes3 \
        libxkbcommon0 libxrandr2 fonts-liberation fonts-noto-color-emoji \
    && rm -rf /var/lib/apt/lists/* \
    && ln -s "$(dpkg -L libnss-wrapper | grep '/libnss_wrapper\.so$')" /usr/local/lib/libnss_wrapper.so
# uv, and uvx, which runs the MCP servers published as Python packages (docs/ai/mcp/servers.md#servers),
# its tools cached under the home folder, /jig.
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /uvx /usr/local/bin/
# Node, with npm and npx, which run the MCP servers published as npm packages, the same image's
# and Node version as the editor's build above, so it's the official build for each platform; npm
# and corepack are copied as folders and linked as that image does. Its downloads (npx's cache,
# ~/.npm) go under the home folder, /jig, as uv's do.
COPY --from=node:24-trixie-slim /usr/local/bin/node /usr/local/bin/node
COPY --from=node:24-trixie-slim /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
    && ln -s ../lib/node_modules/corepack/dist/corepack.js /usr/local/bin/corepack

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH=/app/.venv/bin:$PATH

WORKDIR /app/engine
COPY engine/pyproject.toml engine/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY engine/ ./
RUN uv sync --frozen --no-dev
# JIG's own database server, SurrealDB's `surreal` with its licence, put in by the engine's own
# installer, so the image runs the release JIG pins and checks (docs/architecture/database/server.md#jigs-own-server).
RUN python -m jig.database.releases /opt/surrealdb
ENV JIG_SURREALDB_DIR=/opt/surrealdb
COPY --from=editor /src/build /app/build
# JIG's licence, which AGPLv3 §4 asks to come with it, and its NOTICE; the editor's build has the
# NOTICE beside it too (docs/architecture/deployment/releases.md#licence).
COPY LICENSE NOTICE /app/
# The licences of the programs copied in above from other images, which leave them behind: Node's
# (its tarball's, at the top of the node image's /usr/local), which covers what Node is built
# with, OpenSSL, ICU, V8 and more; and uv's, whose image has only its two programs, kept in the
# repository's licences/. Debian's packages keep theirs in /usr/share/doc/<package>/copyright,
# and SurrealDB's is beside it in /opt/surrealdb (docs/architecture/deployment/releases.md#licence).
COPY --from=node:24-trixie-slim /usr/local/LICENSE /app/licences/node.txt
COPY licences/uv.txt /app/licences/uv.txt
# JIG's own docs, which it shows and its agents search, where a source tree has them beside the
# engine (docs/editors/docs.md#the-docs).
COPY docs /app/docs
COPY install/*.md /app/install/

# The build's name from `git describe` (the image has no .git to ask), which JIG shows beside
# its version and the image is labelled with (docs/architecture/deployment/running.md#version).
ARG JIG_BUILD=""
ENV JIG_BUILD=$JIG_BUILD
LABEL org.opencontainers.image.title="JIG" \
      org.opencontainers.image.version=$JIG_BUILD

# The container may run as any uid (compose passes the host user's), so the folders it
# writes to are open to everyone; mounted volumes take their owner from the host.
RUN mkdir -p /jig /files && chmod 0777 /jig /files

ENV JIG_HOME=/jig \
    JIG_FILES_DIR=/files \
    JIG_STATIC_DIR=/app/build \
    JIG_HOST=0.0.0.0 \
    JIG_PORT=8730 \
    HOME=/jig

VOLUME ["/jig"]
# 8740 is the public server's, when JIG_PUBLIC_PORT turns it on (docs/library/sites/README.md).
EXPOSE 8730 8740
ENTRYPOINT ["/app/engine/entrypoint.sh"]
CMD ["jig"]
