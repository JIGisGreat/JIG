/* What the engine announces when the user's data changes (`engine.svelte.ts` follows them and
   `onDataChange` passes them on,
   docs/architecture/operations/how-it-works.md#keeping-views-current). */

import type { Cause } from './engine.svelte.ts';
import type { EngineMessage, KeptError } from './errors.ts';
import type { InstallProgress } from '#lib/editors/preferences/runtimes.svelte.ts';
import type { Task } from '#lib/editors/tasks/tasks.svelte.ts';

/** A change to the user's data, announced by the engine. `what: '*'` after reconnecting: anything
    may have changed while the editor wasn't listening. */
export interface DataChange {
	what:
		| 'workflow'
		| 'catalogues'
		| 'environment'
		| 'workspaces'
		| 'files'
		/** JIG's trash, put into, restored from, deleted from or emptied
		    (docs/editors/file-browser/trash.md). */
		| 'trash'
		| 'terminals'
		| 'automations'
		| 'tasks'
		/** Calendars, and their events (docs/communication/calendar/operations.md). */
		| 'calendars'
		| 'calendar_events'
		/** Address books, and their contacts (docs/communication/contacts.md#operations-and-nodes). */
		| 'address_books'
		| 'contacts'
		/** A `.vcf` import begun into `address_book`, of `count` contacts. */
		| 'contacts_import'
		/** Accounts' mail folders, and their messages
		 * (docs/communication/mail/changing-and-sending.md#operations-and-nodes). */
		| 'mail_folders'
		| 'mail'
		| 'database'
		| 'agents'
		| 'assets'
		| 'chats'
		| 'approvals'
		| 'chat_folders'
		| 'prompt'
		| 'dashboards'
		| 'layouts'
		/** The window's layout, saved by a tab (docs/editors/window/saving-and-undo.md#saving). */
		| 'window'
		/** Sites, their pages published, moved and unpublished (docs/library/sites/a-site.md#nodes):
		    `key` is the site's. */
		| 'sites'
		/** Themes (docs/library/themes.md): `key` is the theme's. */
		| 'themes'
		/** Fonts (docs/library/fonts.md): `key` is the font's. */
		| 'fonts'
		| 'connections'
		/** Asset libraries set in Preferences (docs/library/assets.md#asset-libraries). */
		| 'libraries'
		/** The tray's notifications (docs/editors/window/tray.md). */
		| 'notifications'
		/** JIG's own runtimes: installed, removed, a worker changed, or an install's `progress`. */
		| 'runtimes'
		/** JIG's own models: added, deleted, or a download's progress, `download`
		    (docs/ai/models/model-store.md). */
		| 'models'
		/** Docker's or Podman's: what its event stream says changed, a container's `stats` or
		    output (`logs`), or an image pull's progress, `pull`
		    (docs/editors/containers/editor.md#kept-live). */
		| 'containers'
		/** Images kept as resources (docs/graph/images/image-values.md#images-as-resources). */
		| 'images'
		/** A proxy of Media being made, `proxy` (docs/nodes/media/recipes.md#playing-media). */
		| 'proxies'
		/** An image's annotation layers (docs/editors/annotations.md#on-an-image): `key` is the
		    image's, a file's whole path or a reference. */
		| 'annotations'
		| 'projects'
		/** Zone state, kept by a run or reset (docs/graph/zones/kinds.md#the-state-kept):
		    `workflow` is its workflow's id. */
		| 'zone_state'
		/** The limits on what goes out, changed in Preferences
		    (docs/architecture/safeguards/what-goes-out.md#the-limits). */
		| 'limits'
		/** Delete Everything: every window starts again. */
		| 'reset'
		| '*';
	/** `agents`, `prompt`, `dashboards`: the agent's, prompt's or dashboard's key;
	    `zone_state`: the key reset. */
	key?: string;
	/** `chats`: the run a message started or a reply came from. */
	run?: string;
	id?: string;
	/** `tasks`: the list it's in. */
	list?: string;
	/** `tasks`: whether the list's order or set of tasks changed (a task made, moved or deleted);
	    the tasks changed, as `GET /api/tasks` gives them, in the list's order, with the list's
	    counts: in place, or, where tasks were made or moved, each with the task before it (`after`,
	    null for the first), and the ids moved out (`removed`); or the ids of those deleted (subtasks
	    too), `removed`. None for a change to many, to the list itself or by a sync: the lists are
	    read again. */
	order?: boolean;
	tasks?: Task[];
	after?: Record<string, string | null>;
	removed?: string[];
	open?: number;
	count?: number;
	unsent?: number;
	/** `calendar_events`: the calendar it's in. */
	calendar?: string;
	/** `contacts`: the address book they're in. */
	address_book?: string;
	/** `mail_folders`, `mail`: the account, and for `mail` the folder's path. */
	account?: string;
	folder?: string | null;
	/** `dashboards`: only an area widget's editor was saved, which is view state. */
	view?: boolean;
	/** `dashboards`, `window`, `workflow`: the document's revision now, and for an area widget's
	    save or a workflow's `place` the one it replaced
	    (docs/architecture/operations/how-it-works.md#whole-document-writes). */
	revision?: string;
	was?: string;
	/** `workflow`: it was renamed or filed and nothing else, `revision` and `was` either side
	    (docs/editors/window/saving-and-undo.md#saving). */
	place?: { name?: string; catalogue?: string | null };
	/** `database`: which database and table (docs/architecture/database/records.md#operations). */
	database?: string;
	table?: string | null;
	/** `zone_state`: its workflow, and the states a run kept, or the zone and `key` reset
	    (none: every one). */
	workflow?: string;
	states?: { zone: string; key: string }[];
	zone?: string;
	action?:
		| 'saved'
		| 'deleted'
		| 'locked'
		| 'unlocked'
		| 'ran'
		| 'list'
		| 'created'
		| 'updated'
		| 'executed'
		| 'imported'
		| 'message'
		| 'replied'
		| 'asked'
		| 'answered'
		/** `projects`: only what one points to changed. */
		| 'items'
		/** `zone_state`: forgotten, to start again. */
		| 'reset';
	name?: string;
	/** `runtimes`: how an install is going, and the `runtime`'s id (`llama.cpp`, `pytorch`). */
	progress?: InstallProgress;
	runtime?: string;
	/** `models`: how a download is going. */
	download?: { name: string; step: 'download' | 'check'; done: number; total: number };
	/** `models`: a download or a conversion that finished, for its sound
	 * (docs/editors/window/tray.md#sounds). */
	finished?: 'download' | 'conversion';
	/** `containers`: how a pull is going, bytes `done` of `total` known. */
	pull?: {
		image: string;
		step: 'download' | 'extract' | 'done' | 'failed' | 'stopped';
		done: number;
		total: number;
		layers?: number;
		error?: string;
	};
	/** `containers`: the `kind` of thing Docker's events name (or the `daemon`, `lost` and
	    `back`), the `event` (start, die, destroy…), and for a network's the `container`. */
	kind?: 'container' | 'image' | 'network' | 'volume' | 'daemon';
	event?: string;
	container?: string;
	/** `containers`: a container's CPU (a percentage of one of its `cpus`) and memory `used` of
	    its `limit`, about once a second while it's shown. */
	stats?: { id: string; cpu: number; cpus: number; used: number; limit: number };
	/** `containers`: a container's output while an Info editor shows it, by the `id` it was
	    asked by: `lines` as [stream, time, text] and how many a batch let go (`skipped`), or its
	    `state` as it changes (docs/editors/containers/logs-and-console.md#logs). */
	logs?: {
		id: string;
		lines?: [stream: 'stdout' | 'stderr', time: string, text: string][];
		skipped?: number;
		state?: 'running' | 'stopped' | 'gone' | 'lost';
		name?: string;
	};
	/** `containers`: a command from the Containers sidebar's Run tab, by the `id` the editor gave it:
	    what it wrote (`out`, [stream, text] pieces), then how it ended once it has, the `ending`
	    of what still ran when it was stopped
	    (docs/editors/containers/logs-and-console.md#the-run-tab). */
	container_run?: {
		id: string;
		out?: [stream: 'stdout' | 'stderr', text: string][];
		step?: 'done' | 'failed' | 'timeout' | 'stopped';
		exit_code?: number;
		duration_ms?: number;
		cut?: string[];
		error?: string;
		error_said?: EngineMessage | null;
		ending?: '' | 'gone' | 'ended' | 'killed' | 'left' | 'no_shell';
	};
	/** `proxies`: how one is going, made, or why it couldn't be. */
	proxy?: { id: string; progress?: number; ready?: boolean } & KeptError;
	/** `files`: the folders touched, and the paths changed (docs/editors/file-browser/README.md). */
	paths?: string[];
	by?: Cause;
}
