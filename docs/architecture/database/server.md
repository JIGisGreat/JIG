# The server

> Status: Implemented (`database/server.py`, `database/moving.py`).

JIG's database is SurrealDB, on a server JIG installs and runs itself, or on one of the user's. This page covers why JIG has a database, why SurrealDB, the server JIG runs, moving data written by SurrealDB 2, using a server of the user's, and the one connection the engine makes and the roles it signs in as.

## Why a database

JIG keeps what the user writes as files: workflows, assets, agents, automations, tasks, settings ([deployment/running.md](../deployment/running.md#files-and-storage)). Files are easy to inspect, back up and export, and they suit documents that are edited one at a time.

Agents need something else. A chat grows with every message. Memory piles up from many runs. Retrieval needs search by meaning and by words over thousands of pieces of text. These are many small records that are added to all the time and found by query. That's a database's job, and doing it with JSON files would mean writing a weaker one.

So data is split by **who writes it**:

| Kept as | What | Why |
|---|---|---|
| **Files** | What the user writes by hand: workflows, assets, agents, prompts, skills, automations, tasks, settings, the layout | Documents edited one at a time, read and exported as they are |
| **The database** | What accumulates: chats and their messages, agent memory, embeddings and search indexes, and any tables the user or their workflows make | Many records, added to constantly, found by query |

## SurrealDB

JIG uses [SurrealDB](https://surrealdb.com) 3.3, stored on disk with SurrealKV. By default it's **JIG's own server** ([below](#jigs-own-server)), which JIG installs and runs itself, so there's nothing to set up on a fresh install.

- **Why SurrealDB:**
  - Records are schemaless documents, like the JSON JIG already uses.
  - It has graph relations for linked memory ("this note is about this project").
  - It has vector indexes (HNSW) for search by meaning, and full-text indexes for search by words.
  - Live queries can report changes.
  - That's one store instead of a document database, a vector store and a search index.
- **Where it lives:** `data/database/`, so it's backed up with the rest of `data`. Back it up with the engine stopped, or with Export Database.
- **Licence:** SurrealDB is under the Business Source License 1.1, each release becoming Apache 2.0 after four years.
  - It allows any use except as a *Database Service*: one that lets third parties, other than the user's employees and contractors, make or manage tables. The Docker image includes its server, so that limit is the user's to keep to when hosting JIG for others ([deployment/releases.md](../deployment/releases.md#licence)).
  - JIG is AGPL, which can't take a program under further terms into itself. So JIG runs SurrealDB's own program beside it and talks to it over its API, as it would to a server elsewhere (aggregation, AGPLv3 §5).
  - Its Python client, `surrealdb` 3.0.0, is Apache 2.0 and pure Python. SurrealDB's core is a separate package, `surrealdb-embedded`, which only the client's `embedded` extra installs, and JIG never does. (The 2.0 client carried the core in every wheel.)

### JIG's own server

The engine runs SurrealDB's `surreal` program as a child process over `data/database/`, as it runs `llama-server` for models ([ai/models/runtime.md](../../ai/models/runtime.md#workers)). One release is pinned: 3.3.5.

- **Installed the first time it's needed**, into `data/runtimes/surrealdb/`. It fetches this machine's release (Linux, macOS or Windows, x64 or Arm) and SurrealDB's licence, each checked against its SHA-256, as llama.cpp's builds are ([ai/models/runtime.md](../../ai/models/runtime.md#installed-from-preferences)).
  - It's about 100 MB, downloaded in the background. The engine answers at once. Until the download is done, the database is **installing** and its calls are refused at once. It opens when the download is done. The engine announces either outcome, so the Database editor follows ([operations/how-it-works.md](../operations/how-it-works.md#keeping-views-current)).
  - Offline, the database is unavailable and says why. It isn't tried again for 30 seconds, then a minute, doubling up to 10 minutes. Try Again in the Database editor tries now (`POST /api/database/retry`).
  - A new JIG that pins a newer release installs it the same way.
- **The image** installs it as the image is built, into `/opt/surrealdb` (`JIG_SURREALDB_DIR`), so a container downloads nothing. The last 2.x isn't in the image: only testers' data is from SurrealDB 2. So a container with some downloads 2.7 once, into `/jig/data/runtimes/surrealdb-2/`, to move it ([below](#data-from-surrealdb-2)).
- **Only this machine reaches it:** it listens on a free port of 127.0.0.1. Its root user is made the first time it starts and kept in the folder, so its password is made once and kept in `data/database.password`, readable only by the user. The engine connects before anyone signs in, so this can't be one of the account's secrets ([sign-in/secrets.md](../sign-in/secrets.md#secrets)). The password goes in the server's environment, never on its command line.
- **It's the engine's:**
  - It starts as the database opens, and stops with the engine, even when the engine is killed, as the engine's other [helpers](../deployment/running.md#helpers) do.
  - It never checks online for a newer version.
  - It's given only what a program needs of the environment: its path, home, temporary folder, language, and Windows' system folders. It gets none of its `SURREAL_*` settings, nor the API keys and Preferences' variables.
  - If another program takes the port between JIG choosing it and the server binding it, JIG tries once more on another port.
- **Data from SurrealDB 2** ([below](#data-from-surrealdb-2)) is moved to 3 the first time 3.3 refuses its folder. It happens in the background, like an install: the database is **moving** until it's done.
- **One engine at a time:** SurrealKV doesn't stop a second process from opening the folder. So the engine locks `data/database.lock` while its server runs (the OS lets go of the lock if the engine dies). A second engine on the same `data` folder reports the database as **busy**, with the first one's process id, and database calls fail with that reason (HTTP 503) until it's freed. Point the second engine at its own `JIG_HOME`, as development testing already does.
- **Tests and scratch engines** share one install, in the repository's ignored `.surrealdb/` (and the last 2.x in `.surrealdb-2/`) (`engine/tests/conftest.py`, `scripts/scratch-env.mjs`). The first run that needs it downloads it. Each runs its own server over its scratch folder.

### Data from SurrealDB 2

SurrealDB 3 can't read a folder 2.x wrote, nor parse all of 2.x's SurrealQL. So JIG moves what 2.x wrote by SurrealDB's own route. The last 2.x, **2.7.0**, reads it and writes it out with its `export` for 3.x, which handles what changed (`type::thing` became `type::record`, SEARCH indexes became FULLTEXT ones, ids went in backticks). Then 3.3 reads that in.

2.7.0 is pinned and installed as 3.3 is, with its SHA-256s, into `data/runtimes/surrealdb-2/` (about 26 MB), and only when something needs moving. SurrealDB's own `surreal v2` fetches whichever 2.x is newest, unchecked, so JIG doesn't use it. `database/moving.py`.

- **A folder:**
  1. `data/database/` is renamed `data/database-before-surrealdb-3.3/`, and never changed again.
  2. A copy of it in `data/database-moving/` is brought up to 2.7's storage (`surreal fix`, for a folder the embedded engine wrote before JIG ran its own server) and served by 2.7.
  3. Every database is exported, and imported into a new folder there, which becomes `data/database/` once it's whole.

  While `database-moving/` is there, the move isn't done. So a move cut short (the engine stopped, the machine off) begins again from the folder set aside. The old folder can be deleted once all is well. If it's there already from an earlier move, nothing is moved over it: the database says to move one aside.
- **A file:** an export JIG made under 2.x (an Export Database file, or a backup's database) has no `-- SurrealDB 3` line in its header; JIG's exports carry that line from 3.3 on. When imported, such a file is read into a 2.7 server in memory, exported for 3.x, read into a 3.3 server in memory, and written out as JIG exports. Then it's imported as any other. A backup's is checked again first.
- **MTREE indexes,** which 3.x dropped and 2.7's export leaves as they were, become HNSW indexes with the same fields, dimension and distance. JIG makes only HNSW ones, so an MTREE index is one the user made with Execute.
- **Offline,** with 2.7 not installed, the move waits and is tried again as an install is. A 2.x file isn't imported, and JIG says why.

### A server of the user's

Preferences › Database can point at a SurrealDB server instead, with a user name. Its password is set only in the system's environment, since the engine connects before anyone signs in ([sign-in/secrets.md](../sign-in/secrets.md#secrets)), and the page says whether it's set. The page shows the server on one line (JIG's own, or the address), where it is, whether it's connected, and Test Connection, with its fields under it.

- The settings are environment variables, like every setting ([deployment/settings.md](../deployment/settings.md#settings)): `JIG_DATABASE_URL`, `JIG_DATABASE_USER` and `JIG_DATABASE_PASSWORD` (secret).
- The address is `ws://` or `wss://`. An `http://` or `https://` address is taken as the same server's WebSocket endpoint. JIG changes who it's signed in as from call to call ([below](#connection-and-roles)), which needs a session that HTTP doesn't keep.
- The server must be SurrealDB 3, as JIG's SurrealQL is 3's. The user must be able to define database users (root, or an owner of the namespace).
- The compose file includes a commented-out `surrealdb` service for anyone who wants one.
- Changing a setting reconnects on the next call, and JIG's own server stops. JIG doesn't copy data between the two; Export and Import Database do that.

## Connection and roles

The engine has **one connection** and makes each call as one of three roles:

| Role | Signed in as | Used for |
|---|---|---|
| root | The root user of JIG's own server, or the configured server user | JIG's own tables in `system`, and reading them for the Database editor |
| writer | `jig_writer`, an owner of `user` and nothing else | Every change to `user`, and Execute |
| reader | `jig_reader`, a viewer of `user` | Query |

- The writer and reader are defined on each connect with fresh random passwords that are never stored. Their sign-in tokens last a day and are renewed when one runs out.
- **Query is read-only because the database says so.** A viewer can't create, change, delete or define anything, whatever the SurrealQL says. Writes are refused: a definition by the database's own error, and a statement that would change records (CREATE, UPDATE, UPSERT, DELETE, INSERT, RELATE), which the database answers with no records as though it had worked, by Query, which marks it failed with "Refused: Query only reads, so nothing was changed. Execute changes records." (`database.statements`), so a model isn't told it worked (sent with `error_said`, so it's translated). Query only reads which statement is which to say so; what runs is still the database's to refuse.
- **Only top-level statements are read.** A write inside an `IF`, a `FOR` or a `RETURN` block, or in a subquery, still comes back as the database gave it, empty as though it had worked, though it changed nothing.
- **Execute can't leave `user`.** A database owner can't `USE` another database, so `USE DB system; DELETE chat` changes nothing.
- **One connection, not one per role.** Switching roles on it costs a fraction of a millisecond, and keeps one order for every call. The cost is that **calls run one at a time**. That's fine for a single user, but a long query delays the next call.
- **A call that's cancelled still waits for its answer**, such as when its run is stopped or the engine is stopping. The server goes on running it, and the next call would otherwise change who the connection is signed in as underneath it. (The 1.x client also stopped reading answers for good when one came for a call that had gone, so every call after it waited for ever.)
- **A call waits a long time, but not for ever.** A Query is stopped after 60 seconds and an Execute after 10 minutes, since an import or a big Execute can take minutes: the connection is closed, which ends it on the server (JIG's own server is stopped and started again by the next call), and the call says it took too long. A call whose run is cancelled is waited for 10 seconds, then cut off the same way, so one slow Query can't hold the database for everyone. Calls made by JIG's own code, such as an import, have no limit. The client's own reconnecting and token renewal are off. A dropped connection is opened again by the next call, signed in afresh, which starts JIG's own server again if it stopped. The engine signs in again when a token runs out.
