<!-- Edit Statuses… (docs/editors/tasks.md#statuses): a list's statuses grouped by category, as
     Linear's team workflow settings are. Add one to a category, rename one, its icon and colour
     (the Icon dialog, with the theme's colours), drag it within its category, delete it, asking
     where its tasks go when it has some, and Copy From another list or the default set. A status
     moves a place with ↑ and ↓ on its grip, or Move Up and Move Down in its menu, from a click on the
     grip or a right-click on the row (B92). Nothing is
     kept until Done, one undo step (`status-draft.svelte.ts`). From a list's right-click and the
     List menu. -->
<script lang="ts">

    import { tick } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import IconDialog from '#lib/app/IconDialog.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import { dragLabel } from '#lib/utils/drag_image.ts';
    import { StatusDraft, type DraftStatus } from './status-draft.svelte.ts';
    import { CATEGORIES, statusColour, tasks, type Category, type TaskListInfo } from './tasks.svelte.ts';

    interface Props {
        list:    TaskListInfo;
        onclose: () => void;
    }

    let { list, onclose }: Props = $props();

    // svelte-ignore state_referenced_locally
    const draft = new StatusDraft(list);

    const CATEGORY: Record<Category, { label: () => string; means: () => string }> = {
        planned:   { label: () => t('Planned'), means: () => t('Not ready to start yet') },
        open:      { label: () => t('Open'), means: () => t('Ready to start') },
        active:    { label: () => t('Active'), means: () => t('Under way, in review or held') },
        done:      { label: () => t('Done'), means: () => t('Finished') },
        cancelled: { label: () => t('Cancelled'), means: () => t('Set aside for good') }
    };

    /** A status's icon when it has none of its own. */
    const PLAIN = 'lucide:circle';

    /** Icons for a step of work. */
    const STATUS_ICONS = [
        'lucide:circle-dashed', 'lucide:circle', 'lucide:circle-dot', 'lucide:circle-ellipsis', 'lucide:badge-check',
        'lucide:circle-check', 'lucide:circle-pause', 'lucide:circle-slash', 'lucide:circle-x', 'lucide:circle-alert',
        'lucide:circle-help', 'lucide:eye', 'lucide:hammer', 'lucide:rocket', 'lucide:flag', 'lucide:clock',
        'lucide:hourglass', 'lucide:ban', 'lucide:archive', 'lucide:sparkles', 'lucide:lightbulb', 'lucide:bug',
        'lucide:package', 'lucide:send'
    ];

    const COLOURS = $derived([
        { value: '', label: t('Default') },
        { value: 'primary', label: t('Primary') },
        { value: 'accent', label: t('Accent') },
        { value: 'success', label: t('Success') },
        { value: 'warning', label: t('Warning') },
        { value: 'info', label: t('Info') },
        { value: 'secondary', label: t('Muted') },
        { value: 'tertiary', label: t('Faint') }
    ]);

    let body: HTMLDivElement | undefined = $state();
    let icon_for = $state<DraftStatus | null>(null);
    /** The status being deleted while it asks where its tasks go, and where. */
    let deleting = $state<{ row: DraftStatus; to: string } | null>(null);

    async function add(c: Category) {
        const row = draft.add(c);
        await tick();
        const input = body?.querySelector<HTMLInputElement>(`[data-row="${row.key}"] input`);
        input?.focus();
        input?.select();
    }

    function remove(row: DraftStatus) {
        if (!draft.count(row)) return draft.remove(row);
        const to = draft.group(row.category).find((r) => r.key !== row.key);
        deleting = { row, to: String(to?.key ?? '') };
    }

    function moveTasks() {
        if (!deleting) return;
        const { row, to } = deleting;
        draft.remove(row, draft.rows.find((r) => String(r.key) === to));
        deleting = null;
    }

    const copies = $derived([
        { id: 'default', label: t('The Default Set'), icon: 'lucide:list-restart', onclick: () => draft.copy(null) },
        ...tasks.lists.filter((l) => l.id !== list.id).map((l, n) => ({ id: l.id, label: l.name, separator: n === 0, onclick: () => draft.copy(l) }))
    ]);

    async function done() {
        if (await draft.save()) onclose();
    }

    // ── Moving a place (B92) ────────────────────────────────────────────────

    function menu(row: DraftStatus): MenuButtonItem[] {
        const group = draft.group(row.category);
        const at = group.findIndex((r) => r.key === row.key);
        return [
            { id: 'up', label: t('Move Up'), icon: 'lucide:arrow-up', keys: t('Up', null, 'key'), disabled: at === 0, onclick: () => draft.step(row, -1) },
            { id: 'down', label: t('Move Down'), icon: 'lucide:arrow-down', keys: t('Down', null, 'key'), disabled: at === group.length - 1, onclick: () => draft.step(row, 1) },
            { id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', separator: true, disabled: !draft.removable(row), onclick: () => remove(row) }
        ];
    }

    // A right-click in its name keeps the field's own menu.
    function rightclick(e: MouseEvent, row: DraftStatus) {
        if ((e.target as HTMLElement).closest('input')) return;
        e.preventDefault();
        openContextMenu(e.clientX, e.clientY, menu(row), row.name);
    }

    // Under the grip, by a click or Enter on it.
    function gripmenu(e: Event, row: DraftStatus) {
        const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
        openContextMenu(r.left, r.bottom, menu(row), row.name);
    }

    function gripkey(e: KeyboardEvent, row: DraftStatus) {
        if (e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
        if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
            e.preventDefault();
            draft.step(row, e.key === 'ArrowUp' ? -1 : 1);
            // Its row put back in its new place loses the focus, so the grip takes it again.
            void tick().then(() => body?.querySelector<HTMLElement>(`[data-row="${row.key}"] .sd-grip`)?.focus());
        } else if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            gripmenu(e, row);
        }
    }

    // ── Dragging within a category ───────────────────────────────────────────

    let dragged = $state<DraftStatus | null>(null);
    let over = $state<{ key: number; after: boolean } | null>(null);

    function dragover(e: DragEvent, row: DraftStatus) {
        if (!dragged || dragged.category !== row.category) return;
        e.preventDefault();
        const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
        over = { key: row.key, after: e.clientY > r.top + r.height / 2 };
    }

    function drop(e: DragEvent, row: DraftStatus) {
        if (!dragged || !over) return;
        e.preventDefault();
        const group = draft.group(row.category);
        const before = over.after ? (group[group.indexOf(row) + 1] ?? null) : row;
        draft.move(dragged, before);
        dragged = over = null;
    }

</script>

<Modal open title={t('Statuses of “{name}”', { name: list.name })} size="md" {onclose}>
    <div class="sd" bind:this={body}>
        {#each CATEGORIES as c (c)}
            <div class="sd-group" role="group" aria-label={CATEGORY[c].label()}>
                <div class="sd-head">
                    <div class="sd-title">{CATEGORY[c].label()}</div>
                    <div class="sd-means">{CATEGORY[c].means()}</div>
                    <Button size="sm" variant="ghost" icon="lucide:plus" tooltip={tip('Add a status to {category}', { category: CATEGORY[c].label() })} onclick={() => void add(c)} />
                </div>
                <div class="sd-rows" role="list" aria-label={CATEGORY[c].label()}>
                    {#each draft.group(c) as row (row.key)}
                        {@const n = draft.count(row)}
                        {#if deleting?.row.key === row.key}
                            <div class="sd-row sd-ask" role="listitem">
                                <div class="sd-ask-text">{t(['Move its {n} task to', 'Move its {n} tasks to'], { n })}</div>
                                <div class="sd-ask-to">
                                    <Select compact aria_label={t('Where its tasks go')} value={deleting.to}
                                        options={draft.rows.filter((r) => r.key !== row.key).map((r) => ({ value: String(r.key), label: r.name, icon: r.icon || PLAIN, icon_colour: statusColour(r.colour) }))}
                                        onchange={(o) => o && deleting && (deleting.to = o.value)} />
                                </div>
                                <Button size="sm" compact variant="ghost" onclick={() => (deleting = null)}>{t('Cancel')}</Button>
                                <Button size="sm" compact variant="danger" onclick={moveTasks}>{t('Delete')}</Button>
                            </div>
                        {:else}
                            <div class="sd-row" role="listitem" data-row={row.key}
                                class:is-before={over?.key === row.key && !over.after} class:is-after={over?.key === row.key && over.after}
                                oncontextmenu={(e) => rightclick(e, row)}
                                ondragover={(e) => dragover(e, row)}
                                ondragleave={() => (over = null)}
                                ondrop={(e) => drop(e, row)}>
                                <!-- A div, not a button: a drag can't start on a button in Firefox. Only the grip
                                     drags, so the name's text stays selectable. -->
                                <div class="sd-grip" role="button" tabindex="0" draggable="true" aria-haspopup="menu"
                                    aria-label={t('Move “{name}”', { name: row.name })}
                                    data-tooltip={tip('Drag, or Up and Down, to reorder within its category. Click for its menu')}
                                    onclick={(e) => gripmenu(e, row)} onkeydown={(e) => gripkey(e, row)}
                                    ondragstart={(e) => { dragged = row; dragLabel(e, row.name); }}
                                    ondragend={() => (dragged = over = null)}><Icon icon="lucide:grip-vertical" size="var(--size-sm)" /></div>
                                <Button size="sm" variant="ghost" aria_label={t('Icon for “{name}”', { name: row.name })} tooltip={tip('Icon and colour')} onclick={() => (icon_for = row)}>
                                    <Icon icon={row.icon || PLAIN} colour={statusColour(row.colour)} />
                                </Button>
                                <div class="sd-name">
                                    <TextField compact aria_label={t('Name')} value={row.name} oninput={(e) => draft.change(row, { name: (e.currentTarget as HTMLInputElement).value })} />
                                </div>
                                {#if n}<div class="sd-count">{t(['{n} task', '{n} tasks'], { n })}</div>{/if}
                                <Button size="sm" variant="ghost" icon="lucide:trash-2" disabled={!draft.removable(row)}
                                    tooltip={draft.removable(row) ? tip('Delete “{name}”', { name: row.name }) : tip('Every category keeps a status')}
                                    onclick={() => remove(row)} />
                            </div>
                        {/if}
                    {/each}
                </div>
            </div>
        {/each}
        {#if draft.issue}<div class="sd-issue" role="alert">{draft.issue}</div>{/if}
    </div>
    {#snippet footer()}
        <div class="sd-foot">
            <MenuButton size="sm" label={t('Copy From')} icon="lucide:copy" items={copies} tooltip={tip('Take another list’s statuses: tasks keep the one of their name, else their category’s first')} />
            <div class="sd-grow"></div>
            <Button size="sm" variant="ghost" onclick={onclose}>{t('Cancel')}</Button>
            <Button size="sm" variant="solid" disabled={!draft.changed || !!draft.issue || !!deleting} onclick={() => void done()}>{t('Done')}</Button>
        </div>
    {/snippet}
</Modal>

{#if icon_for}
    {@const row = icon_for}
    <IconDialog
        title={t('Icon for “{name}”', { name: row.name })}
        icon={row.icon}
        colour={row.colour}
        icons={STATUS_ICONS}
        placeholder={PLAIN}
        none={t('Default Icon')}
        colours={COLOURS}
        paint={statusColour}
        onchange={(icon, colour) => draft.change(row, { icon, colour })}
        onclose={() => (icon_for = null)}
    />
{/if}

<style>

    .sd {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
    }

    .sd-head {
        display:     flex;
        align-items: baseline;
        gap:         var(--space-xs);
    }

    .sd-title { font-weight: var(--font-weight-semibold); font-size: var(--font-size-sm); }

    .sd-means {
        flex:      1;
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
    }

    .sd-rows {
        display:        flex;
        flex-direction: column;
        margin-top:     var(--space-2xs);
    }

    .sd-row {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        padding:       0 var(--space-2xs);
        border-radius: var(--radius-sm);
    }

    .sd-row:hover, .sd-ask { background: var(--colour-bg-surface); }

    .sd-row.is-before { box-shadow: inset 0 2px 0 var(--colour-primary); }
    .sd-row.is-after  { box-shadow: inset 0 -2px 0 var(--colour-primary); }

    .sd-grip {
        display:       flex;
        border-radius: var(--radius-sm);
        color:         var(--colour-text-tertiary);
        cursor:        grab;
    }

    .sd-grip:focus-visible {
        box-shadow: var(--shadow-focus-ring);
        outline:    none;
    }

    .sd-name { flex: 1; min-width: 0; }

    .sd-count, .sd-ask-text {
        color:       var(--colour-text-secondary);
        font-size:   var(--font-size-xs);
        white-space: nowrap;
    }

    .sd-ask-to { flex: 1; min-width: 0; }

    .sd-issue {
        color:     var(--colour-feedback-error);
        font-size: var(--font-size-xs);
    }

    .sd-foot {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        width:       100%;
    }

    .sd-grow { flex: 1; }

</style>
