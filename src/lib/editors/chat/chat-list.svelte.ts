/* One Chats list's state (docs/editors/chat/chats-list.md): the chats listed, Pinned, the folder
   tree and Recent's groups, the selection (several, as the File Browser selects, the one shown
   among them), renaming, dragging chats and folders, and deleting.
   ChatList.svelte makes one per list; its menus and keys are in `chat-list-menus.ts`. */

import { report } from '#lib/app/engine.svelte.ts';
import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
import { Picking } from '#lib/app/picking.svelte.ts';
import { nextAfter } from '#lib/app/select-many.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { agents, findAgent } from './agents.svelte.ts';
import {
	changeChat, changeFolder, chatFolders, chatsByMeaning, chatsSpace, deleteChat, deleteFolder, listChats, newFolder,
	type ChatFolder, type ChatsSpace, type ChatSummary, type NewChat
} from './chats.svelte.ts';
import { locale, newName, rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { shows } from '#lib/app/project.svelte.ts';

export const CHAT_DRAG = 'application/x-jig-chat';
export const FOLDER_DRAG = 'application/x-jig-chat-folder';

/** A row of the folder tree: a folder, or a chat filed in one. */
export type TreeRow = { kind: 'folder'; folder: ChatFolder; depth: number; count: number; has: boolean } | { kind: 'chat'; chat: ChatSummary; depth: number };

/** A row of the long lists, Recent's headings and chats or a search's results. */
export type Entry = { key: string; heading?: string; chat?: ChatSummary };

/** Recent's headings: Today, Yesterday, Previous 7 Days, Previous 30 Days, then by month. */
export function period(iso: string): string {
	const then = new Date(iso);
	const today = new Date();
	today.setHours(0, 0, 0, 0);
	const days = Math.floor((today.getTime() - then.getTime()) / 86_400_000) + 1;
	if (days <= 0) return t('Today');
	if (days === 1) return t('Yesterday');
	if (days < 7) return t('Previous 7 Days');
	if (days < 30) return t('Previous 30 Days');
	return then.toLocaleDateString(locale(), { month: 'long', year: 'numeric' });
}

interface Props {
	onshow: (id: string) => void;
	/** Show a new chat, saved by its first message. */
	onnew: (chat: NewChat) => void;
}

export class ChatListView {
	readonly #area: AreaLeaf;
	/** The component's props, read when used. */
	readonly #props: () => Props;
	readonly #space: ChatsSpace;

	/** Never changes: its editor is remade per area. */
	get area(): AreaLeaf {
		return this.#area;
	}

	/** The area's state for the list, kept with the layout. */
	get space(): ChatsSpace {
		return this.#space;
	}

	constructor(area: AreaLeaf, props: () => Props) {
		this.#area = area;
		this.#props = props;
		this.#space = chatsSpace(area);
		this.#space.closed ??= [];
		this.#space.open ??= [];
		this.#space.picked ??= [];
		const show = (id: string) => {
			const c = this.chats.find((x) => x.id === id);
			if (c) this.select(c);
		};
		this.pk = new Picking(this.#space, () => this.#ids, show, () => this.selectedChat?.id);
	}

	#listed = $state<ChatSummary[]>([]);
	/** The chats listed: in the window's project, its own unless All Projects is on. */
	chats = $derived(this.#listed.filter((c) => shows(`chat:${c.id}`, this.space.all_projects)));
	#asked = 0;

	/** Ask for the chats; what it reads, it's asked again when that changes. A search lists the
	 *  chats found by meaning after those found by words, once the embedding model answers. */
	loadChats(): void {
		const { space } = this;
		const req = { search: space.search, agent: space.filter !== 'all' ? space.filter : '', limit: 1000 };
		const n = ++this.#asked;
		const meant = req.search.trim() ? chatsByMeaning(req.search, req.agent) : null;
		void listChats(req).then(async (got) => {
			if (!got || n !== this.#asked) return;
			this.#listed = got.chats;
			const more = await meant;
			if (!more?.length || n !== this.#asked) return;
			const listed = new Set(got.chats.map((c) => c.id));
			this.#listed = [...got.chats, ...more.filter((c) => !listed.has(c.id))];
		});
	}

	searching = $derived(!!this.space.search.trim());
	folders = $derived(chatFolders.list);
	#folder_ids = $derived(new Set(this.folders.map((f) => f.id)));
	pinnedChats = $derived(this.chats.filter((c) => c.pinned));
	pinnedAgents = $derived(agents.list.filter((a) => a.pinned));
	#filed = (c: ChatSummary) => !c.pinned && !!c.folder && this.#folder_ids.has(c.folder);
	recent = $derived(this.chats.filter((c) => !c.pinned && !this.#filed(c)));

	/** The folder tree, walked with a stack: each folder, then its folders, then its chats. */
	tree = $derived.by((): TreeRow[] => {
		const folder_ids = this.#folder_ids;
		const subfolders = new Map<string | null, ChatFolder[]>();
		for (const f of this.folders) {
			const parent = f.parent && folder_ids.has(f.parent) ? f.parent : null;
			subfolders.set(parent, [...(subfolders.get(parent) ?? []), f]);
		}
		for (const list of subfolders.values()) list.sort((a, b) => a.name.localeCompare(b.name));
		const held = new Map<string, ChatSummary[]>();
		for (const c of this.chats) if (this.#filed(c)) held.set(c.folder!, [...(held.get(c.folder!) ?? []), c]);

		const out: TreeRow[] = [];
		type Item = { folder: ChatFolder; depth: number } | { chats: ChatSummary[]; depth: number };
		const stack: Item[] = [...(subfolders.get(null) ?? [])].reverse().map((folder) => ({ folder, depth: 0 }));
		while (stack.length) {
			const item = stack.pop()!;
			if ('chats' in item) {
				for (const chat of item.chats) out.push({ kind: 'chat', chat, depth: item.depth });
				continue;
			}
			const { folder, depth } = item;
			const inside = held.get(folder.id) ?? [];
			const subs = subfolders.get(folder.id) ?? [];
			out.push({ kind: 'folder', folder, depth, count: inside.length, has: !!(inside.length || subs.length) });
			if (!this.space.open.includes(folder.id)) continue;
			stack.push({ chats: inside, depth: depth + 1 });
			for (const sub of [...subs].reverse()) stack.push({ folder: sub, depth: depth + 1 });
		}
		return out;
	});

	// The long lists, Recent's headings and rows or a search's results, as one list for
	// `VirtualList`, drawn only where it's in view once it's long.
	entries = $derived.by((): Entry[] => {
		if (this.searching) return this.chats.map((chat) => ({ key: chat.id, chat }));
		const out: Entry[] = [];
		let label = '';
		for (const chat of this.recent) {
			const p = period(chat.updated);
			if (p !== label) out.push({ key: `heading:${(label = p)}`, heading: p });
			out.push({ key: chat.id, chat });
		}
		return out;
	});

	isClosed(section: string): boolean {
		return this.space.closed.includes(section);
	}

	toggleSection(section: string): void {
		this.space.closed = this.isClosed(section) ? this.space.closed.filter((s) => s !== section) : [...this.space.closed, section];
	}

	toggleFolder(id: string): void {
		this.space.open = this.space.open.includes(id) ? this.space.open.filter((s) => s !== id) : [...this.space.open, id];
	}

	/** The chats shown, in order, for Up and Down. */
	order = $derived<ChatSummary[]>(
		this.searching
			? this.chats
			: [
				...(this.isClosed('pinned') ? [] : this.pinnedChats),
				...(this.isClosed('folders') ? [] : this.tree.flatMap((r) => (r.kind === 'chat' ? [r.chat] : []))),
				...(this.isClosed('recent') ? [] : this.recent)
			]
	);

	selectedChat = $derived(this.chats.find((c) => c.id === this.space.selected));
	selectedFolder = $derived(
		this.space.selected?.startsWith('folder:') ? this.folders.find((f) => `folder:${f.id}` === this.space.selected) : undefined
	);

	// ── Starting chats ──────────────────────────────────────────────────────

	/** The agent a new chat starts with: the one filtered on, the selected chat's, the first
	    pinned one, or the first there is. */
	startAgent(): string {
		return findAgent(this.space.filter)?.key ?? findAgent(this.selectedChat?.agent)?.key ?? this.pinnedAgents[0]?.key ?? agents.list[0]?.key ?? '';
	}

	/** The new chat started here, until its first message makes it: then it's selected. */
	#starting: NewChat | null = null;

	start(temporary = false, agent = this.startAgent()): void {
		if (!agent) return report('info', rpt('There are no agents yet: make one in the Agents editor, or add JIG’s Assistant from a Chat editor.'), {}, 4000);
		this.#starting = { agent, temporary };
		this.#props().onnew({ agent, temporary });
	}

	/** A chat this window made (`onChatMade`): the one started here is selected, unless it's
	    temporary, which isn't listed. */
	made(c: ChatSummary): void {
		const started = this.#starting;
		if (!started || started.agent !== c.agent) return;
		this.#starting = null;
		if (!c.temporary) this.space.selected = c.id;
	}

	select(c: ChatSummary): void {
		this.#starting = null;
		this.space.selected = c.id;
		this.#props().onshow(c.id);
	}

	/** A click on a row: selected as `pk` has it, and the chat already shown here shown again,
		since the Chat editor that had it may have closed or moved on (`d697`). */
	clicked(e: MouseEvent | KeyboardEvent, c: ChatSummary): void {
		const again = c.id === this.selectedChat?.id && !(e.shiftKey || e.ctrlKey || e.metaKey);
		this.pk.click(e, c.id);
		if (again) this.select(c);
	}

	// ── Selecting several ────────────────────────────────────────────────────

	#ids = $derived(this.order.map((c) => c.id));
	/** The chats selected, the one shown among them (`pk.chosen`: what the actions take). */
	readonly pk: Picking;
	chosenChats = $derived(this.chats.filter((c) => this.pk.marked.has(c.id)));

	// ── Renaming ─────────────────────────────────────────────────────────────

	/** A chat's id, or `folder:<id>`, being renamed. */
	renaming = $state<string | null>(null);

	renamed(c: ChatSummary, text: string | null): void {
		this.renaming = null;
		const title = text?.trim();
		if (title && title !== c.title) void changeChat(c, { title }, t('Rename Chat'));
	}

	renamedFolder(f: ChatFolder, text: string): void {
		this.renaming = null;
		const name = text.trim();
		if (name && name !== f.name) void changeFolder(f, { name }, t('Rename Chat Folder'));
	}

	async addFolder(parent: string | null = null): Promise<void> {
		const made = await newFolder(newName('New Folder'), parent);
		if (!made) return;
		if (this.isClosed('folders')) this.toggleSection('folders');
		if (parent && !this.space.open.includes(parent)) this.space.open = [...this.space.open, parent];
		this.space.selected = `folder:${made.id}`;
		this.renaming = `folder:${made.id}`;
	}

	// ── Dragging chats and folders ──────────────────────────────────────────

	/** What a drag is over. */
	over = $state<string | null>(null);

	#accepts(e: DragEvent, chats_only = false): boolean {
		const types = e.dataTransfer?.types ?? [];
		return types.includes(CHAT_DRAG) || (!chats_only && types.includes(FOLDER_DRAG));
	}

	dragover(e: DragEvent, target: string, chats_only = false): void {
		if (!this.#accepts(e, chats_only)) return;
		e.preventDefault();
		e.dataTransfer!.dropEffect = 'move';
		this.over = target;
	}

	/** `target`: `folder:<id>`, `folders` (a folder to the top), `recent` (out of its folder) or
	    `pinned`. */
	/** The drag's data for a chat: every one selected, if it's one of them, a line each. */
	dragChat(e: DragEvent, c: ChatSummary): void {
		if (!this.pk.marked.has(c.id)) this.pk.choose([c.id], c.id);
		e.dataTransfer?.setData(CHAT_DRAG, this.pk.chosen.join('\n'));
		if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move';
	}

	drop(e: DragEvent, target: string): void {
		this.over = null;
		const chatIds = e.dataTransfer?.getData(CHAT_DRAG).split('\n').filter(Boolean);
		const folderId = e.dataTransfer?.getData(FOLDER_DRAG);
		e.preventDefault();
		if (chatIds?.length) {
			const cs = this.chats.filter((x) => chatIds.includes(x.id));
			void history.together(cs.length > 1 ? t('Move Chats') : t('Move Chat'), () => Promise.all(cs.map((c) => this.#dropChat(c, target))));
			if (target.startsWith('folder:') && !this.space.open.includes(target.slice(7))) this.space.open = [...this.space.open, target.slice(7)];
		} else if (folderId) {
			const f = this.folders.find((x) => x.id === folderId);
			const parent = target.startsWith('folder:') ? target.slice(7) : target === 'folders' ? null : undefined;
			if (!f || parent === undefined || parent === f.id || parent === f.parent) return;
			void changeFolder(f, { parent }, t('Move Chat Folder'));
		}
	}

	#dropChat(c: ChatSummary, target: string): Promise<void> | undefined {
		if (target === 'pinned') {
			if (!c.pinned) return changeChat(c, { pinned: true }, t('Pin Chat'));
		} else if (target === 'recent') {
			if (c.pinned || c.folder) return changeChat(c, { ...(c.pinned ? { pinned: false } : {}), ...(c.folder ? { folder: null } : {}) }, t('Move Chat'));
		} else if (target.startsWith('folder:')) {
			const id = target.slice(7);
			if (c.folder !== id || c.pinned) return changeChat(c, { folder: id, ...(c.pinned ? { pinned: false } : {}) }, t('Move Chat to Folder'));
		}
	}

	// ── Deleting ─────────────────────────────────────────────────────────────

	/** The chat Delete asks about. */
	confirm = $state<ChatSummary | null>(null);

	async reallyDelete(): Promise<void> {
		const c = this.confirm;
		this.confirm = null;
		if (!c) return;
		const { order } = this;
		const i = order.findIndex((x) => x.id === c.id);
		if (await deleteChat(c.id)) this.space.selected = (order[i + 1] ?? order[i - 1])?.id ?? null;
	}

	/** Several Delete asks about together. */
	confirm_many = $state<ChatSummary[]>([]);

	async reallyDeleteMany(): Promise<void> {
		const cs = this.confirm_many;
		this.confirm_many = [];
		const next = nextAfter(this.#ids, cs.map((c) => c.id));
		await Promise.all(cs.map((c) => deleteChat(c.id)));
		this.pk.clear();
		this.space.selected = next;
	}

	removeFolder(f: ChatFolder): void {
		if (this.space.selected === `folder:${f.id}`) this.space.selected = null;
		void deleteFolder(f);
	}
}
