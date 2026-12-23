<!-- The Skills editor (docs/editors/skills.md), laid out like the Agents editor: every skill in a
     list (T), filed in folders (catalogues, `FolderTree.svelte`); the selected one's name,
     description, instructions (the rest of its SKILL.md, in the CodeEditor) and the tools it
     brings in the body, saved by hand (Ctrl+S); its catalogue, tags, users, files and size in the
     sidebar (N). The list is `SkillList.svelte` and the body `SkillBody.svelte`. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import { cataloguedBrowser } from '#lib/app/browser-entries.ts';
    import Icon from '#lib/components/Icon.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { collectionItems } from '#lib/app/collections.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { Picking } from '#lib/app/picking.svelte.ts';
    import { nextAfter } from '#lib/app/select-many.ts';
    import { typing } from '#lib/app/undo.svelte.ts';
    import FolderTree from '#lib/editors/assets/FolderTree.svelte';
    import { deleteResources, listSeveral, resourcesOf } from '#lib/editors/assets/several.ts';
    import type { Resource } from '#lib/editors/assets/resources.svelte.ts';
    import { FOLDER_WORDS, folderRows, loadEveryKind, moveToFolder, selectedFolder, shownKeys, usedCatalogues } from '#lib/editors/assets/folders.ts';
    import { createSkill, deleteSkill, library, refreshLibrary, updateSkill, type SkillAsset } from '#lib/editors/assets/library.svelte.ts';
    import { findDraft } from '#lib/app/drafts.svelte.ts';
    import { onSave } from '#lib/app/saving.svelte.ts';
    import { openInTextEditor } from '#lib/editors/files/files.svelte.ts';
    import SkillBody from './SkillBody.svelte';
    import SkillList from './SkillList.svelte';
    import SkillSidebar from './SkillSidebar.svelte';
    import { duplicateSkill, getSkill, skillDraft, skillFields, type SkillDetail, type SkillFields } from './skills.svelte.ts';
    import { skillsSpace } from './show.ts';
    import { matches } from '#lib/utils/search.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = skillsSpace(area);

    void refreshLibrary();
    loadEveryKind();

    const skills = $derived([...library.skills].sort((a, b) => a.name.localeCompare(b.name)));

    const shown = $derived(skills.filter((s) => matches(space.query, s.name, s.description)));

    /** Where it's filed: its draft's folder while that has unsaved changes. A clean draft can be
        stale, as changes made elsewhere go to the engine (`updateSkill`). */
    const folderOf = (s: SkillAsset) => {
        const d = findDraft<SkillFields>(s.key);
        return d?.dirty ? d.doc.catalogue : (s.catalogue ?? null);
    };

    let tree: FolderTree | undefined = $state();
    // Apart, so opening a folder doesn't look through every kind again.
    const filled = $derived(space.all_folders ? null : usedCatalogues());
    const rows = $derived(folderRows(shown.map((s) => ({ key: s.key, catalogue: folderOf(s) })), space, !!space.query.trim(), filled));
    /** The skills shown, in order: what Up and Down move through. */
    const order = $derived(shownKeys(rows));
    const byKey = $derived(new Map(skills.map((s) => [s.key, s])));

    const selected = $derived(skills.find((s) => s.key === space.selected) ?? (space.selected ? undefined : skills[0]));
    /** Every skill selected (`picking.chosen`), the one shown among them: what the actions take. */
    const picking = new Picking(space, () => order, select, () => selected?.key);

    // ── The selected skill, as it's edited ───────────────────────────────────
    // A draft, saved by hand (docs/editors/window/saving-and-undo.md#saving): switching skills
    // keeps it.

    let detail = $state<SkillDetail | null>(null);

    // Read again when it's chosen or changes (here or anywhere): the draft takes the engine's
    // version while it has nothing unsaved.
    $effect(() => {
        const s = selected;
        void s?.updated;
        if (!s) {
            detail = null;
            return;
        }
        void getSkill(s.key).then((d) => {
            if (selected?.key !== s.key || !d) return;
            detail = d;
            const was = findDraft<SkillFields>(d.key);
            if (was) was.adopt(skillFields(d, d.instructions));
            else skillDraft(d);
        });
    });

    const draft = $derived(selected ? findDraft<SkillFields>(selected.key) : undefined);
    const doc = $derived(draft?.doc);

    $effect(() => onSave(area.id, () => void draft?.save()));

    function select(key: string) {
        if (key === selected?.key) return;
        draft?.settle();
        space.selected = key;
    }

    function set(change: Partial<SkillFields>, step = t('Change Skill')) {
        draft?.change(change, step);
    }

    // ── Actions ──────────────────────────────────────────────────────────────

    /** A new skill, in the selected folder. */
    async function add() {
        const folder = selectedFolder(space);
        const made = await createSkill();
        if (!made) return;
        if (folder) await updateSkill(made, { catalogue: folder }, t('Move to Folder'));
        space.folder = null;
        space.selected = made.key;
    }

    async function duplicate() {
        if (!doc) return;
        const made = await duplicateSkill($state.snapshot(doc) as SkillFields);
        if (made) space.selected = made.key;
    }

    /** Deleting several, as the menu and the undo step name it. */
    const deleting = (n: number) => t(['Delete {n} Skill', 'Delete {n} Skills'], { n });

    let confirm = $state<SkillAsset | null>(null);
    /** Several to delete, asked about together. */
    let confirm_many = $state<Resource[]>([]);

    async function reallyDeleteMany() {
        const rs = confirm_many;
        confirm_many = [];
        const next = nextAfter(order, rs.map((r) => r.key));
        await deleteResources(rs, deleting);
        picking.clear();
        space.selected = next;
    }

    /** What's done to every one selected, while several are. */
    const several = (): MenuButtonItem[] => listSeveral(picking.chosen, deleting, (rs) => (confirm_many = rs));

    async function reallyDelete() {
        const s = confirm;
        confirm = null;
        if (!s) return;
        const i = order.indexOf(s.key);
        const next = order[i + 1] ?? order[i - 1];
        await deleteSkill(s);
        space.selected = next && next !== s.key ? next : null;
    }

    // ── Menus ────────────────────────────────────────────────────────────────

    function row_items(s: SkillAsset | undefined): MenuButtonItem[] {
        return [
            { id: 'duplicate', label: t('Duplicate'), icon: 'lucide:copy', disabled: !s, onclick: () => void (s && (select(s.key), duplicate())) },
            { id: 'file', label: t('Open SKILL.md'), icon: 'lucide:file-text', disabled: !s, description: tip('In a Text Editor'), onclick: () => s && void openInTextEditor(s.path) },
            { ...moveToFolder(s?.key ?? '', s ? folderOf(s) : null), separator: true, disabled: !s },
            ...(s ? collectionItems([s.key], []) : []),
            { id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: true, disabled: !s, onclick: () => s && (confirm = s) }
        ];
    }

    const skill_items = (): MenuButtonItem[] => [
        { id: 'new', label: t('New Skill'), icon: 'lucide:plus', onclick: () => void add() },
        { id: 'folder', label: t('New Folder'), icon: 'lucide:folder-plus', description: tip('Inside the selected folder'), onclick: () => void tree?.addFolder() },
        { id: 'save', label: t('Save'), icon: 'lucide:save', keys: t('Ctrl+S', null, 'key'), separator: true, disabled: !draft?.dirty, onclick: () => void draft?.save() },
        { id: 'revert', label: t('Revert'), icon: 'lucide:undo-dot', description: tip('Drop its unsaved changes'), disabled: !draft?.dirty, onclick: () => draft?.revert() },
        ...(picking.chosen.length > 1 ? several() : row_items(selected)).map((i, n) => (n === 0 ? { ...i, separator: true } : i))
    ];

    /** Every skill: a second way to switch, beside the list. */
    const browse_menu = () => cataloguedBrowser(skills, {
        icon: () => 'lucide:book-open',
        label: (sk) => findDraft<SkillFields>(sk.key)?.doc.name ?? sk.name,
        hint: (sk) => (findDraft(sk.key)?.dirty ? t('unsaved') : undefined),
        shown: selected?.key,
        show: (sk) => select(sk.key),
        context: row_items,
        create: [{ id: 'new', label: t('New Skill'), icon: 'lucide:plus', description: tip('An empty skill'), onclick: () => void add() }]
    });

    const view_items = (): MenuButtonItem[] => [
        { id: 'list', label: t('List'), keys: t('T', null, 'key'), checked: space.list, onclick: () => (space.list = !space.list) },
        { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
        { id: 'all-folders', label: t('Show All Folders'), checked: space.all_folders, separator: true, description: FOLDER_WORDS.skills.others(), onclick: () => (space.all_folders = !space.all_folders) },
        { id: 'refresh', label: t('Refresh'), icon: 'lucide:refresh-cw', onclick: () => void refreshLibrary() },
        { id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
    ];

    function context(s: SkillAsset, e: MouseEvent) {
        e.preventDefault();
        if (picking.chosen.length > 1) return openContextMenu(e.clientX, e.clientY, several(), FOLDER_WORDS.skills.count(picking.chosen.length));
        select(s.key);
        openContextMenu(e.clientX, e.clientY, row_items(s), s.name);
    }

    // ── Keys ─────────────────────────────────────────────────────────────────

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || typing(e) || confirm || confirm_many.length || e.ctrlKey || e.metaKey) return;
        const key = e.key.toLowerCase();
        if (e.altKey) {
            if (key !== 'a') return;
            space.folder = null;
            picking.selectAll(false);
        } else if (key === 'a' && !e.shiftKey) {
            space.folder = null;
            picking.selectAll(true);
        } else if (key === 'n' && !e.shiftKey) space.sidebar = !space.sidebar;
        else if (key === 't' && !e.shiftKey) space.list = !space.list;
        else if ((key === 'x' || key === 'delete') && space.folder) tree?.removeFolder(space.folder);
        else if (key === 'f2' && space.folder) tree?.rename(space.folder);
        else if ((key === 'x' || key === 'delete') && picking.chosen.length > 1) confirm_many = resourcesOf(picking.chosen);
        else if ((key === 'x' || key === 'delete') && selected) confirm = selected;
        else if ((key === 'arrowdown' || key === 'arrowup') && order.length) {
            const i = order.indexOf(selected?.key ?? '');
            space.folder = null;
            picking.clear();
            select(order[Math.min(order.length - 1, Math.max(0, i + (key === 'arrowdown' ? 1 : -1)))]);
        } else return;
        e.preventDefault();
    }

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} menus={() => [{ id: 'skill', label: t('Skill'), items: skill_items }, { id: 'view', label: t('View'), items: view_items }]}>
    {#snippet centre()}
        <DataBlockSelector
            icon="lucide:book-open"
            noun={t('skill')}
            heading={t('Skills')}
            browser={browse_menu}
            onbrowse={() => void refreshLibrary()}
            name={doc?.name ?? selected?.name}
            onrename={(name) => set({ name }, t('Rename Skill'))}
            dirty={draft?.dirty}
            onsave={() => void draft?.save()}
            save_disabled={!draft}
            onnew={() => void add()}
        />
    {/snippet}
    {#snippet right()}
        <HeaderToggles
            toolbar={{ shown: space.list, onclick: () => (space.list = !space.list), label: t('List'), tooltip: tip('List ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="sk">
    {#if space.list}
        <EditorToolbar {area} width="17rem" label={t('Skills')}>
            <SkillList {area} {rows} {byKey} selected={selected?.key} {picking} bind:tree onadd={() => void add()} oncontextmenu={context} />
        </EditorToolbar>
    {/if}

    <div class="sk-main nowheel">
        {#if selected}
            {#key selected.key}
                {#if doc && draft}
                    <SkillBody {draft} />
                {:else}
                    <div class="sk-empty"><div>{t('Loading…')}</div></div>
                {/if}
            {/key}
        {:else if library.loaded}
            <div class="sk-empty">
                <Icon icon="lucide:book-open" size="2rem" colour="var(--colour-text-tertiary)" />
                <div>{skills.length ? t('Choose a skill in the list.') : t('No skills yet.')}</div>
                <div class="sk-hint">{t('A skill is instructions for one kind of job. An agent sees each skill’s name and description, and loads the instructions when it needs them (the Agent Skills layout: a folder with a SKILL.md).')}</div>
                <Button size="sm" variant="outline" icon="lucide:plus" onclick={() => void add()}>{t('New Skill')}</Button>
            </div>
        {/if}
    </div>

    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'skill', label: t('Skill'), icon: 'lucide:graduation-cap' }]} onclose={() => (space.sidebar = false)} width="19rem">
            {#if selected}
                <SkillSidebar skill={selected} {detail} {draft} />
            {:else}
                <div class="esb-empty">{t('No skill selected.')}</div>
            {/if}
        </EditorSidebar>
    {/if}
</div>

{#if confirm_many.length}
    <ConfirmDialog
        open
        title={t(['Delete {n} skill?', 'Delete {n} skills?'], { n: confirm_many.length })}
        description={t('Their folders and SKILL.md files go with them. This can’t be undone.')}
        variant="danger"
        confirm_label={t('Delete')}
        onconfirm={() => void reallyDeleteMany()}
        oncancel={() => (confirm_many = [])}
        onclose={() => (confirm_many = [])}
    />
{/if}

{#if confirm}
    <ConfirmDialog
        open
        title={t('Delete the skill “{name}”?', { name: confirm.name })}
        description={t('Its folder, SKILL.md and other files go with it. This can’t be undone.')}
        variant="danger"
        confirm_label={t('Delete')}
        onconfirm={() => void reallyDelete()}
        oncancel={() => (confirm = null)}
        onclose={() => (confirm = null)}
    />
{/if}

<style>

    .sk {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .sk-main {
        flex:       1;
        min-width:  0;
        overflow-y: auto;
        padding:    var(--space-md);
    }

    .sk-empty {
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        height:          100%;
        max-width:       28rem;
        margin:          0 auto;
        text-align:      center;
        color:           var(--colour-text-secondary);
        font-size:       var(--font-size-xs);
    }

    .sk-hint { color: var(--colour-text-tertiary); }

</style>
