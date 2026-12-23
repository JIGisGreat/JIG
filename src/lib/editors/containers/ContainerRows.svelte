<!-- The Containers editor's containers (docs/editors/containers/README.md), after Portainer's
     list: name, state, quick actions, stack, image, created, IP address, published ports, and
     CPU and memory while it runs; sorted by the headings, grouped under their Compose project's
     heading with the stack's Start and Stop. Only the rows in view are drawn, the next page asked
     for near the end, and those in view told to the view for their stats. JIG's own is marked,
     what would stop it disabled, saying why. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { bytes } from '#lib/utils/bytes.ts';
    import Badge from '#lib/components/Badge.svelte';
    import Button from '#lib/components/Button.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import VirtualList from '#lib/components/VirtualList.svelte';
    import { act, actOnStack } from './container-actions.ts';
    import { columnsOf, consoleWhy, dated, ipText, ownWhy, portsText, stateOf } from './container-words.ts';
    import { containers, type Container } from './containers.svelte.ts';
    import { removing, rowContext } from './containers-menus.ts';
    import { showContainerOutput } from '../info/sources.svelte.ts';
    import { openConsoleIn, terminals } from '../terminal/terminals.svelte.ts';
    import type { ContainersView, Entry } from './containers-view.svelte.ts';
    import SortRow from './SortRow.svelte';

    interface Props {
        cv: ContainersView;
    }

    let { cv }: Props = $props();

    const columns = $derived(columnsOf('containers'));
    const template = $derived(columns.map((c) => c.width).join(' '));
    const list = $derived(cv.lists.containers);

    let box: HTMLDivElement | undefined = $state();

    // Near the end, the next page; again after it comes, in case it didn't fill the view.
    function scrolled() {
        if (box && box.scrollTop + box.clientHeight > box.scrollHeight - 1200) void cv.loadMore();
    }
    $effect(() => {
        void list.rows;
        untrack(scrolled);
    });

    /** The containers drawn in view, for their stats. */
    function viewed(entries: Entry[], first: number, end: number) {
        const ids = entries.slice(first, end).flatMap((e) => ('c' in e ? [e.c.id] : []));
        if (ids.join() !== cv.inView.join()) cv.inView = ids;
    }

    function fold(project: string) {
        const f = cv.space.folded;
        cv.space.folded = f.includes(project) ? f.filter((p) => p !== project) : [...f, project];
    }

    const stats = (c: Container) => (c.state === 'running' ? containers.stats[c.id] : undefined);

</script>

<!-- svelte-ignore a11y_click_events_have_key_events -->
<div class="cr" role="listbox" tabindex="-1" aria-label={t('Containers')} bind:this={box} onscroll={scrolled} style:--rows-cols={template}
    onclick={(e) => { if (e.target === e.currentTarget) cv.select(null); }}>
    <SortRow {cv} {columns} />
    {#if list.loaded && !list.rows.length}
        <div class="cr-empty">{cv.space.query.trim() || cv.show ? t('No containers match.') : t('No containers yet. Add Container makes one from an image.')}</div>
    {/if}
    <VirtualList items={cv.entries} key={(e) => e.key} estimate={32} onview={(first, end) => viewed(cv.entries, first, end)}>
        {#snippet children(e)}
            {#if 'stack' in e}
                {@const s = list.stacks[e.stack]}
                {@const open = !cv.space.folded.includes(e.stack)}
                <div class="cr-stack" role="presentation">
                    {#if e.stack}
                        <TreeArrow {open} ontoggle={() => fold(e.stack)} tooltip={open ? tip('Fold the stack') : tip('Unfold the stack')} />
                        <div class="cr-stack-name" translate="no">{e.stack}</div>
                        {#if s}<div class="cr-muted">{t('{running} of {n} running', { running: s.running, n: s.containers })}</div>{/if}
                        <Button size="xs" variant="ghost" icon="lucide:play" disabled={!!s && s.running === s.containers} tooltip={tip('Start every container of the stack')} onclick={() => void actOnStack(e.stack, 'start')}>{t('Start')}</Button>
                        <Button size="xs" variant="ghost" icon="lucide:square" disabled={!!s && !s.running} tooltip={tip('Stop every container of the stack, JIG’s own aside')} onclick={() => void actOnStack(e.stack, 'stop')}>{t('Stop')}</Button>
                    {:else}
                        <TreeArrow open leaf />
                        <div class="cr-stack-name">{t('Not in a Stack')}</div>
                    {/if}
                </div>
            {:else}
                {@const c = e.c}
                {@const st = stateOf(c)}
                {@const made = dated(c.created)}
                {@const use = stats(c)}
                {@const selected = cv.space.selected.containers === c.id}
                {@const why = c.own ? ownWhy() : undefined}
                <!-- svelte-ignore a11y_click_events_have_key_events -->
                <div class="cr-row" class:is-selected={selected} class:is-alt={e.alt} role="option" aria-selected={selected} tabindex="-1" data-container={c.id}
                    onclick={() => cv.select(c.id)} ondblclick={() => (cv.space.sidebar = true)} oncontextmenu={(ev) => rowContext(cv, c, ev)}>
                    <div class="cr-name">
                        <span class="cr-text" translate="no">{c.name}</span>
                        {#if c.own}<span data-tooltip={tip('JIG runs in this container')}><Badge compact text={t('JIG')} colour="primary" /></span>{/if}
                    </div>
                    <div class="cr-state is-{st.tone}">{st.label}</div>
                    <div class="cr-actions">
                        {#if c.state === 'running'}
                            <Button size="xs" variant="ghost" icon="lucide:square" disabled={c.own} tooltip={why ?? tip('Stop')} onclick={() => void act(c.id, 'stop')} />
                            <Button size="xs" variant="ghost" icon="lucide:rotate-cw" disabled={c.own} tooltip={why ?? tip('Restart')} onclick={() => void act(c.id, 'restart')} />
                            <Button size="xs" variant="ghost" icon="lucide:pause" disabled={c.own} tooltip={why ?? tip('Pause')} onclick={() => void act(c.id, 'pause')} />
                        {:else if c.state === 'paused'}
                            <Button size="xs" variant="ghost" icon="lucide:play" tooltip={tip('Resume')} onclick={() => void act(c.id, 'resume')} />
                        {:else}
                            <Button size="xs" variant="ghost" icon="lucide:play" tooltip={tip('Start')} onclick={() => void act(c.id, 'start')} />
                        {/if}
                        <Button size="xs" variant="ghost" icon="lucide:scroll-text" tooltip={tip('Logs')} onclick={() => void showContainerOutput(c.id, c.name)} />
                        <Button size="xs" variant="ghost" icon="lucide:square-terminal" aria_label={t('Console')} disabled={c.state !== 'running' || !terminals.available || c.shell === false} tooltip={consoleWhy(c, terminals) ?? tip('Console')} onclick={() => void openConsoleIn(c.id)} />
                        <Button size="xs" variant="ghost" icon="lucide:trash-2" disabled={c.own} tooltip={why ?? tip('Remove…')} onclick={() => removing(cv, c)} />
                    </div>
                    <div class="cr-text cr-muted" translate="no">{c.project}</div>
                    <div class="cr-text" translate="no">{c.image}</div>
                    <div class="cr-text cr-muted" data-tooltip={made.full}>{made.text}</div>
                    <div class="cr-text cr-mono" translate="no">{ipText(c)}</div>
                    <div class="cr-text cr-mono" translate="no">{portsText(c)}</div>
                    <div class="cr-num">{use ? `${use.cpu.toLocaleString(locale())}%` : ''}</div>
                    <div class="cr-num" data-tooltip={use?.limit ? tip('{used} of {limit}', { used: bytes(use.used), limit: bytes(use.limit) }) : undefined}>{use ? bytes(use.used) : ''}</div>
                </div>
            {/if}
        {/snippet}
    </VirtualList>
</div>

<style>

    .cr {
        --rows-min: 64rem;
        flex:       1;
        min-height: 0;
        overflow:   auto;
        padding:    0 var(--space-xs) var(--space-xs);
        font-size:  var(--font-size-xs);
    }

    .cr :global(.vl) { min-width: var(--rows-min); }

    .cr-row,
    .cr-stack {
        display:               grid;
        grid-template-columns: var(--rows-cols);
        align-items:           center;
        column-gap:            var(--space-sm);
        min-height:            1.75rem;
        padding:               0 var(--space-sm);
        border-radius:         calc(var(--radius-sm) * var(--list-item-roundness));
        background-color:      var(--colour-list-item-inner);
        color:                 var(--colour-list-item-text);
        cursor:                default;
        user-select:           none;
        outline:               none;
    }

    /* Every second row under its heading striped, as Blender's lists alternate theirs, so a row
       reads across the wide grid; hovering lays the hover over the stripe. */
    .cr-row.is-alt { background-color: color-mix(in srgb, var(--colour-state-hover) 50%, transparent); }
    .cr-row:hover { background-image: linear-gradient(var(--colour-state-hover), var(--colour-state-hover)); }
    .cr-row:focus-visible { box-shadow: var(--shadow-focus-ring); }
    .cr-row.is-selected { background-color: var(--colour-list-item-inner-selected); background-image: none; color: var(--colour-list-item-text-selected); }

    /* A stack's heading, a band of its own, as Blender's panel headers are. */
    .cr-stack {
        display:          flex;
        gap:              var(--space-xs);
        margin-top:       var(--space-sm);
        border-bottom:    var(--border-width-sm) solid var(--colour-border-default);
        background-color: var(--colour-state-pressed);
        color:            var(--colour-text-primary);
        font-weight:      var(--font-weight-semibold);
    }

    .cr-stack-name { margin-inline-end: var(--space-sm); }

    .cr-name {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

    .cr-text {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .cr-muted { color: var(--colour-text-secondary); font-weight: var(--font-weight-normal); }
    .cr-mono { font-family: var(--font-family-mono); }

    .cr-num {
        text-align:           end;
        font-variant-numeric: tabular-nums;
        color:                var(--colour-text-secondary);
    }

    .cr-state.is-success { color: var(--colour-feedback-success); }
    .cr-state.is-warning { color: var(--colour-feedback-warning); }
    .cr-state.is-error   { color: var(--colour-feedback-error); }
    .cr-state.is-none    { color: var(--colour-text-secondary); }

    .cr-actions { display: flex; }

    .cr-empty {
        padding:    var(--space-xl);
        color:      var(--colour-text-tertiary);
        text-align: center;
    }

</style>
