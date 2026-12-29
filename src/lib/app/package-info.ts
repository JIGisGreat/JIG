/* What a file holds, as Inspect gives it (`/api/import/inspect`,
   docs/library/sharing/importing.md): its things, who signed it, whether it updates an earlier
   import, what can act and what's here already, for the Import dialog and its parts. Re-exported by
   `sharing.svelte.ts`. */

import type { EngineList, EngineMessage } from './errors.ts';

export interface PackageItem {
	kind: string;
	id: string;
	key: string;
	name: string;
	description: string;
	author: string;
	licence: string;
	icon?: string;
	/** In a shared package: one the author chose, rather than one it carries because they use it. */
	picked: boolean;
}

/** What a file holds, before anything is imported (`/api/import/inspect`). */
export interface PackageInfo {
	format: string;
	kind: '' | 'share' | 'backup';
	name: string;
	description: string;
	jig: string;
	/** When what it carries last changed (a package from before F5b: when it was made). */
	updated: string | null;
	/** The file's SHA-256, to compare with one the author published. */
	fingerprint: string | null;
	items: PackageItem[];
	catalogues: number;
	chats: number;
	folders: number;
	database: string[];
	layout: boolean;
	/** A backup's projects and collections. */
	projects: number;
	/** A backup's calendars, and their events. */
	calendars: number;
	events: number;
	/** A backup's address books, and their contacts. */
	address_books: number;
	contacts: number;
	files: number;
	size: number;
	/** How many of its files are background pictures, which the import can leave out. */
	backgrounds: number;
	/** Image resources it carries, each with its record
	 * (docs/library/sharing/packages.md#image-resources). */
	images: number;
	conflicts: Clash[];
	/** What's here already as it is: no clash, and not written. */
	unchanged: { kind: string; id: string; name: string }[];
	/** What in it can act (docs/library/sharing/importing.md#trust-at-import). */
	acts: Acting[];
	/** What here runs what it writes (docs/library/sharing/importing.md#trust-at-import). */
	here: HereActing[];
	/** The secrets its sender's export left out, to type here
	 * (docs/library/sharing/exporting.md#secrets). */
	left_out: string[];
	/** Python Scripts' files its export couldn't carry: given by links, or not there
	    (docs/library/sharing/packages.md#scripts-carried). */
	not_carried?: string[];
	/** Who signed it, and whether JIG trusts them (docs/library/sharing/signing.md#checking-it). */
	signature: Signature;
	/** Its author's version and id (docs/library/sharing/versions.md). */
	package?: { id: string; version: string } | null;
	/** Whether it updates an earlier import of it (docs/library/sharing/versions.md#updating). */
	update?: UpdateOffer | null;
}

/** Something in a file that's here already. On an update (`UpdateOffer.conflicts`), `earlier` is
    one the earlier import brought, `changed` since it arrived; otherwise it's the user's own. */
export interface Clash {
	kind: string;
	id: string;
	name: string;
	locked?: boolean;
	earlier?: boolean;
	changed?: boolean;
}

/** A newer version of a package imported before: which import, the versions, how they compare,
    whether it's signed as that one was (`added`: only this one is), and whether it can update;
    when it can, what Update would meet: the earlier import's things it replaces unasked
    (`replaces`), and the clashes the rule decides (`conflicts`). */
export interface UpdateOffer {
	import: string;
	name: string;
	installed: string;
	version: string;
	compared: 'newer' | 'same' | 'older';
	signer: 'same' | 'added' | 'none' | 'changed';
	allowed: boolean;
	why: string;
	why_said: EngineMessage | null;
	replaces?: Clash[];
	conflicts?: Clash[];
}

/** A package's signature: `trusted` (its signer a Trusted Signer, named), `unknown` (it holds,
    by a key JIG doesn't trust), `unsigned`, or `broken`, with `why`. */
export interface Signature {
	state: 'trusted' | 'unknown' | 'unsigned' | 'broken';
	/** `own`: one of this install's SSH keys the user has signed with, trusted without being added. */
	signer: { name: string; type: string; fingerprint: string; public: string; own?: boolean } | null;
	why: string;
	why_said: EngineMessage | null;
}

/** One thing in a file that can act, as the engine lists it: a workflow's side-effect nodes and
    Run Command's commands (null for one built from links), a skill's scripts, an automation's
    trigger and what it runs, what a dashboard or widget runs when shown (`shown`), every *Never
    Ask*, and a backup's database with the tables it fills. `kind` is plural, as the engine's
    kinds. */
export interface Acting {
	kind: 'workflows' | 'skills' | 'agents' | 'automations' | 'dashboards' | 'layouts' | 'themes' | 'database';
	id: string;
	name: string;
	side_effects?: { node: string; count: number }[];
	commands?: (string | null)[];
	scripts?: string[];
	/** Each Python Script's Mode and its code or file, null when links give it (a Mode from links:
	    `mode` null), and the files it carries beside it
	    (docs/library/sharing/packages.md#scripts-carried). */
	python?: { mode: 'code' | 'file' | null; code?: string | null; file?: string | null; carried?: string[] }[];
	trigger?: string;
	/** Why an automation can't be read, so Import would refuse the package. */
	unreadable?: string;
	unreadable_said?: EngineMessage | null;
	/** `trigger` as its messages (docs/architecture/i18n/engine.md#the-engines-messages). */
	trigger_said?: EngineMessage | EngineList | null;
	runs?: string;
	enabled?: boolean;
	/** What an automation's triggers take any of, of the user's: none was chosen, or the sender's
	    were left out (docs/library/sharing/exporting.md#automations-in-a-shared-package). */
	takes_any?: ('calendars' | 'accounts' | 'sites')[];
	/** Its trigger reads the user's data, so it arrives off whatever's kept, and what it reads
	    (docs/library/sharing/importing.md#trust-at-import). */
	arrives_off?: boolean;
	reads?: ('mail' | 'calendars' | 'forms' | 'files')[];
	never?: string[];
	tables?: string[];
	shown?: Shown[];
	/** The workflows a workspace's node editors with Live on would run as soon as shown. */
	live?: string[];
}

/** A placement or data source that runs a workflow by itself: its name, the workflow's, and the
    seconds between runs (null for once when shown). `yours` is a widget here a dashboard places,
    which the import leaves as it is. One a dashboard's wires run names the placement whose event
    leads to it (`after`), and is an area widget's editor and action (`editor`, `does`) or a
    workflow (`runs`); `yours` when a widget here starts it. */
export interface Shown {
	name: string;
	runs?: string;
	every: number | null;
	yours?: boolean;
	after?: string;
	editor?: string;
	does?: string;
}

/** Something here that runs what an import writes, which the file can't show: an enabled
    automation (`off`), its *Never Ask* tools (`never`), placements or data sources that run when
    shown or on a timer (`manual`), or an agent whose behaviour runs it (`behaviour`, left as it
    is), with what it reaches by name (`uses`). `replace_only`: only Replace makes it so. A locked
    workflow is left. `kind` is singular. */
export interface HereActing {
	kind: string;
	id: string;
	name: string;
	uses: string[];
	replace_only: boolean;
	off?: boolean;
	never?: string[];
	manual?: string[];
	behaviour?: boolean;
	locked?: boolean;
}

/** A pasted fingerprint compared with the file's (`/api/import/compare`): '' with nothing pasted. */
export type Compared = '' | 'match' | 'different' | 'invalid';

/** The Keep ticks under what can act: off, automations arrive off and *Never Ask* is reset. */
export interface Keep {
	automations: boolean;
	approvals: boolean;
}
