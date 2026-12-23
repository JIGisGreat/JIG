<!-- The Automations editor (docs/editors/automations.md): workflows that run on their own. A table
     of automations (what each runs, when, its next run and how its last one went, and a switch to
     enable it), the selected one's recent runs below (`AutomationRuns.svelte`), and its settings in
     the sidebar (N).
     Right-click a row for Run Now, Duplicate, Enable or Disable, Add to, and Delete
     (`automation-menus.ts`). Rows are selected as the File Browser's files are
     (`app/picking.svelte.ts`), the one shown among them; with several, Enable, Disable, Add to and
     Delete take every one, one undo step. On a phone, a list in the table's place that opens
     into each one's page, and New Automation a form (docs/editors/automations.md#on-a-phone). -->
<script lang="ts">
    import { missingText } from '#lib/app/errors.ts';

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import Button from '#lib/components/Button.svelte';
    import FilterButton from '#lib/components/FilterButton.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import Table, { type TableColumn } from '#lib/components/Table.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { goBack } from '#lib/app/open-editor.svelte.ts';
    import { onPhone } from '#lib/app/phone/phone.svelte.ts';
    import { Picking } from '#lib/app/picking.svelte.ts';
    import { boxSelect, nextAfter } from '#lib/app/select-many.ts';
    import { typing } from '#lib/app/undo.svelte.ts';
    import { refreshLibrary } from '#lib/editors/assets/library.svelte.ts';
    import { showWorkflow } from '#lib/graph/show-workflow.ts';
    import AutomationList from './AutomationList.svelte';
    import BrokenAutomations from './BrokenAutomations.svelte';
    import AutomationPage from './AutomationPage.svelte';
    import AutomationRuns from './AutomationRuns.svelte';
    import NewAutomation from './NewAutomation.svelte';
    import { automationsSpace, openPage, type AutomationFilter as Filter } from './automations-space.ts';
    import AutomationSidebar from './AutomationSidebar.svelte';
    import { automationItems, rowItems, severalItems, viewItems, type AutomationActions } from './automation-menus.ts';
    import {
        automations, newAutomation, deleteAutomation, deleteAutomations, duplicateAutomation, enableAutomations, findAutomation, loadAutomations,
        RUN_STATUS, summaryText, updateAutomation, type Automation
    } from './automations.svelte.ts';
    import { exact, relative, when } from '#lib/app/when.ts';
    import { filtersInHeader } from '#lib/app/interface.svelte.ts';
    import { matches } from '#lib/utils/search.ts';
    import { shows } from '#lib/app/project.svelte.ts';
    import ProjectFilter from '#lib/app/ProjectFilter.svelte';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = automationsSpace(area);
    const phone = $derived(onPhone());
    const page = $derived(phone ? space.page : undefined);

    void loadAutomations();
    void refreshLibrary();

    const failing = (a: Automation) => a.last?.status === 'failed';

    // In the window's project, its own unless All Projects is on.
    const scoped = $derived(automations.list.filter((a) => shows(`automation:${a.id}`, space.all_projects)));
    const shown = $derived.by(() => {
        return scoped.filter((a) => {
            if (space.filter === 'enabled' && !a.enabled) return false;
            if (space.filter === 'disabled' && a.enabled) return false;
            if (space.filter === 'failing' && !failing(a)) return false;
            return matches(space.query, a.name, a.description, a.summary, summaryText(a.summary, a.summary_said), a.target?.name);
        });
    });

    const selected = $derived(findAutomation(space.selected));

    const ids = $derived(shown.map((a) => a.id));
    const pk = new Picking(space, () => ids);
    const box = boxSelect('data-row', () => pk.chosen, (keys) => pk.choose(keys), () => pk.selectAll(false));

    const filters = $derived([
        { value: 'all', label: t('All') },
        { value: 'enabled', label: t('Enabled'), count: scoped.filter((a) => a.enabled).length },
        { value: 'disabled', label: t('Disabled'), count: scoped.filter((a) => !a.enabled).length },
        { value: 'failing', label: t('Failing'), count: scoped.filter(failing).length, count_colour: 'error' as const }
    ]);

    // A clock for "in 5 min": the table's times move on while it's open.
    let now = $state(Date.now());
    $effect(() => {
        const timer = setInterval(() => (now = Date.now()), 30000);
        return () => clearInterval(timer);
    });

    // ── Actions ──────────────────────────────────────────────────────────────

    async function add() {
        // On a phone, a form: there's no sidebar beside the list to set it in.
        if (phone) return openPage(area, 'new');
        const made = await newAutomation();
        if (made) {
            space.selected = made.id;
            space.sidebar = true;
        }
    }

    function remove(a: Automation | undefined) {
        if (!a) return;
        const i = shown.findIndex((x) => x.id === a.id);
        void deleteAutomation(a.id);
        const next = shown[i + 1] ?? shown[i - 1];
        space.selected = next && next.id !== a.id ? next.id : null;
    }

    async function duplicate(a: Automation) {
        const made = await duplicateAutomation(a.id);
        if (made) space.selected = made.id;
    }

    /** Every one selected, enabled or disabled, or deleted; one undo step. */
    function enableAll(enabled: boolean) {
        void enableAutomations(pk.chosen, enabled);
    }

    function removeAll() {
        const gone = pk.chosen;
        pk.clear();
        space.selected = nextAfter(ids, gone);
        void deleteAutomations(gone);
    }

    const toggle = (a: Automation) => void updateAutomation(a.id, { enabled: !a.enabled }, a.enabled ? t('Disable Automation') : t('Enable Automation'));

    /** Show what it runs in a node editor of this workspace. */
    async function open(a: Automation) {
        const wf = a.target?.workflow;
        if (wf) await showWorkflow(wf.id);
    }

    // ── Menus ────────────────────────────────────────────────────────────────

    const actions: AutomationActions = {
        chosen: () => pk.chosen, many: () => pk.many, add: () => void add(), open: (a) => void open(a),
        duplicate: (a) => void duplicate(a), toggle, remove, enableAll, removeAll
    };
    const automation_items = () => automationItems(actions, selected);

    const view_items = () => viewItems(area, space);

    // ── Table ────────────────────────────────────────────────────────────────

    const COLUMNS: TableColumn[] = $derived([
        { key: 'name', label: t('Name') },
        { key: 'runs', label: t('Runs') },
        { key: 'when', label: t('When') },
        { key: 'next', label: t('Next run') },
        { key: 'last', label: t('Last run') },
        { key: 'enabled', label: t('On'), align: 'center', width: '3rem' }
    ]);

    const asAutomation = (row: Record<string, unknown>) => row as unknown as Automation;

    function context(row: Record<string, unknown>, e: MouseEvent) {
        e.preventDefault();
        const a = asAutomation(row);
        pk.under(a.id);
        if (pk.many) openContextMenu(e.clientX, e.clientY, severalItems(actions), t(['{n} automation', '{n} automations'], { n: pk.chosen.length }));
        else openContextMenu(e.clientX, e.clientY, rowItems(actions, a), a.name);
    }

    // ── Keys ─────────────────────────────────────────────────────────────────

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || typing(e) || e.ctrlKey || e.metaKey) return;
        const key = e.key.toLowerCase();
        if (e.altKey) {
            if (key !== 'a') return;
            pk.selectAll(false);
        } else if (key === 'a' && !e.shiftKey) pk.selectAll(true);
        else if (key === 'n' && !e.shiftKey) space.sidebar = !space.sidebar;
        else if ((key === 'x' || key === 'delete') && pk.many) removeAll();
        else if ((key === 'x' || key === 'delete') && selected) remove(selected);
        else if ((key === 'arrowdown' || key === 'arrowup') && shown.length) {
            const i = shown.findIndex((a) => a.id === space.selected);
            const next = shown[Math.min(shown.length - 1, Math.max(0, i + (key === 'arrowdown' ? 1 : -1)))];
            pk.clear();
            space.selected = next.id;
        } else return;
        e.preventDefault();
    }

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} menus={() => [{ id: 'automation', label: t('Automation'), items: automation_items }, { id: 'view', label: t('View'), items: view_items }]}>
    {#snippet left()}
        {#if !phone}
            <Button size="xs" compact variant="ghost" icon="lucide:plus" tooltip={tip('New automation')} onclick={() => void add()}>{t('New')}</Button>
        {:else if !page}
            <Button size="xs" compact variant="ghost" icon="lucide:plus" aria_label={t('New')} tooltip={tip('New automation')} onclick={() => void add()} />
        {/if}
    {/snippet}
    {#snippet centre()}
        {#if !page}
        <div class="ae-tools" class:is-phone={phone}>
            <SearchInput compact aria_label={t('Search automations')} bind:value={space.query} />
            <FilterButton inline={filtersInHeader(area)} active={space.filter !== 'all'} label={filters.find((f) => f.value === space.filter)?.label} onreset={() => (space.filter = 'all')}>
                <SegmentedControl compact options={filters} value={space.filter} onchange={(v) => (space.filter = v as Filter)} />
                <ProjectFilter checked={!!space.all_projects} onchange={(c) => (space.all_projects = c)} />
            </FilterButton>
        </div>
        {/if}
    {/snippet}
    {#snippet right()}
        <!-- On a phone, only an automation's page has the sidebar. -->
        {#if !phone || (page === 'automation' && selected)}
            <HeaderToggles sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar), tooltip: tip('Sidebar: its settings ({key})', { key: t('N', null, 'key') }) }} />
        {/if}
    {/snippet}
</AreaHeader>

<div class="ae">
    <div class="ae-main">
        {#if page === 'new'}
            <NewAutomation oncreated={(a) => openPage(area, 'automation', a.id)} oncancel={() => goBack(area)} />
        {:else if page === 'automation'}
            <AutomationPage automation={selected} {now} onsettings={() => (space.sidebar = true)} />
        {:else if automations.loaded && !automations.list.length}
            <div class="ae-empty">
                <Icon icon="lucide:alarm-clock" size="2rem" colour="var(--colour-text-tertiary)" />
                <div>{t('No automations yet.')}</div>
                <div class="ae-hint">{t('An automation runs a workflow asset with the inputs you give it: on a schedule, or when JIG starts. The workflow does the work, so you can test it by hand first.')}</div>
                <Button size="sm" variant="outline" icon="lucide:plus" onclick={() => void add()}>{t('New Automation')}</Button>
            </div>
        {:else if phone}
            <AutomationList automations={shown} {now} onopen={(a) => openPage(area, 'automation', a.id)} />
            {#if !shown.length}
                <div class="ae-hint ae-none">{t('No automations match.')}</div>
            {/if}
        {:else}
            <div class="ae-table" {@attach box}>
                <Table
                    compact
                    columns={COLUMNS}
                    rows={shown as unknown as Record<string, unknown>[]}
                    row_key="id"
                    selected={space.selected}
                    marked={pk.marked}
                    onrow_click={(row, e) => pk.click(e, asAutomation(row).id)}
                    onrow_contextmenu={context}
                >
                    {#snippet cell(col, row)}
                        {@const a = asAutomation(row)}
                        {#if col.key === 'name'}
                            <div class="ae-name" class:is-off={!a.enabled}>{a.name}</div>
                        {:else if col.key === 'runs'}
                            {#if a.target?.missing}
                                <div class="ae-warn" data-tooltip={missingText(a.target)}><Icon icon="lucide:triangle-alert" size="0.9em" colour="currentColor" /> {a.target.name ?? t('Missing')}</div>
                            {:else}
                                <div class="ae-dim">{a.target?.name ?? t('Nothing yet')}</div>
                            {/if}
                        {:else if col.key === 'when'}
                            <div class="ae-dim" data-tooltip={summaryText(a.summary, a.summary_said)}>{summaryText(a.summary, a.summary_said)}</div>
                        {:else if col.key === 'next'}
                            {#key now}
                                <div class="ae-dim" data-tooltip={exact(a.next)}>{a.next ? `${when(a.next)} · ${relative(a.next)}` : '—'}</div>
                            {/key}
                        {:else if col.key === 'last'}
                            {#if a.last}
                                {@const s = RUN_STATUS[a.last.status]}
                                <div class="ae-status ae-tone-{s.tone}" data-tooltip={a.last.error ?? s.label}>
                                    <Icon icon={s.icon} size="0.9em" colour="currentColor" />
                                    {#key now}<div>{relative(a.last.at)}</div>{/key}
                                </div>
                            {:else}
                                <div class="ae-dim">{t('Never')}</div>
                            {/if}
                        {:else if col.key === 'enabled'}
                            <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
                            <div class="ae-switch" onclick={(e) => e.stopPropagation()}>
                                <Switch compact aria_label={t('Run “{name}” on its triggers', { name: a.name })} checked={a.enabled} onchange={(v) => void updateAutomation(a.id, { enabled: v }, v ? t('Enable Automation') : t('Disable Automation'))} />
                            </div>
                        {/if}
                    {/snippet}
                </Table>
                {#if !shown.length}
                    <div class="ae-hint ae-none">{t('No automations match.')}</div>
                {/if}
                <BrokenAutomations />
            </div>

            <AutomationRuns automation={selected} height={space.runs_height} onheight={(px) => (space.runs_height = px)} />
        {/if}
    </div>
    {#if space.sidebar && (!phone || (page === 'automation' && selected))}
        <EditorSidebar {area} tabs={[{ value: 'automation', label: t('Automation'), icon: 'lucide:alarm-clock' }]} onclose={() => (space.sidebar = false)}>
            <AutomationSidebar automation={selected} onopen={(a) => void open(a)} />
        </EditorSidebar>
    {/if}
</div>

<style>

    .ae {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .ae-main {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
    }

    .ae-table {
        flex:       1;
        min-height: 0;
        overflow-y: auto;
    }

    .ae-tools {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

    .ae-tools.is-phone { width: 100%; } /* On a phone, the search takes what the header leaves. */
    .ae-tools.is-phone :global(.si) { flex: 1; min-width: 0; width: auto; }

    .ae-name { white-space: nowrap; }
    .ae-name.is-off { color: var(--colour-text-tertiary); }

    .ae-dim {
        max-width:     22rem;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        color:         var(--colour-text-secondary);
    }

    .ae-warn {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        color:       var(--colour-feedback-warning-text, var(--colour-feedback-warning));
    }

    .ae-status {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        white-space: nowrap;
    }

    .ae-tone-muted   { color: var(--colour-text-tertiary); }
    .ae-tone-primary { color: var(--colour-primary); }
    .ae-tone-success { color: var(--colour-feedback-success); }
    .ae-tone-error   { color: var(--colour-feedback-error); }

    .ae-switch {
        display:         flex;
        justify-content: center;
    }

    .ae-empty {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        max-width:      30rem;
        margin:         var(--space-2xl) auto;
        padding-inline: var(--space-md);
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-sm);
        text-align:     center;
    }

    .ae-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }
    .ae-none { padding: var(--space-sm); }

</style>
