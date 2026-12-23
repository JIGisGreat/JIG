<!-- A dashboard's grid (docs/editors/dashboard/dashboards.md#layout): each placement in its cells,
     with its title and Run (a widget: Refresh) in a header. In Edit mode, drag a header to move it
     and its corner to resize it; what it lands on moves down. A workflow or a widget dragged in
     (from the toolbar or the Resource Manager) is placed where it's dropped, and so is an editor
     (an area widget). A placement's header can be hidden (outside Edit mode), and a widget whose
     Background is None has no card. When a placement's runs by hand end, its outline shows how for
     a moment. In a narrow area, outside Edit mode, they stack in one column. Past NESTED_DASHBOARDS
     dashboards deep (a dashboard inside a widget, maybe itself), placements are drawn as
     scaffolding: outlines with their titles, nothing run or shown inside. A placement just placed
     (`revealed`) is scrolled to and outlined a moment, wherever it landed. -->
<script lang="ts">

    import { direction, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { drawnScale } from '#lib/utils/drawn_scale.ts';

    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import {
        cancelForm, outcomes, resultOf, settle, updateDashboard, type DashboardInfo, type Placement
    } from './dashboards.svelte.ts';
    import { findLayout, refreshScope } from '#lib/editors/layout/layouts.svelte.ts';
    import { dashboardDepth, NESTED_DASHBOARDS } from './area-widgets.svelte.ts';
    import { isArea, isWidget, placeable, placeDropped, placementIcon as icon, placementTitle as title } from './grid-placing.ts';
    import { carryWires, placementInstance } from './carrying.svelte.ts';
    import { Revealing } from './revealing.svelte.ts';
    import AreaWidget from './AreaWidget.svelte';
    import WidgetPlacement from './WidgetPlacement.svelte';
    import WorkflowForm from './WorkflowForm.svelte';
    import { hasSources } from '#lib/editors/layout/nesting.ts';

    interface Props {
        dashboard: DashboardInfo;
        /** The area showing the dashboard. */
        host:      string;
        edit:      boolean;
        selected:  string | null;
        onselect:  (id: string | null) => void;
        /** More for a placement's right-click menu (Open in Node Editor, Remove). */
        items:     (p: Placement) => MenuButtonItem[];
        /** A workflow was dropped in: Edit mode goes on. None: nothing can be dropped in (a
            view-only dashboard's). */
        onplaced?: (id: string) => void;
        /** The placement just placed, scrolled to and outlined. */
        revealed?: string | null;
    }

    let { dashboard, host, edit, selected, onselect, items, onplaced, revealed = null }: Props = $props();

    const depth = dashboardDepth();
    const scaffold = depth > NESTED_DASHBOARDS;

    // Its wires, while it's shown (carrying.svelte.ts); scaffolding runs nothing.
    $effect(() => (scaffold ? undefined : carryWires(dashboard.id)));

    let grid = $state<HTMLElement>();
    let width = $state(0);
    const narrow = $derived(!edit && width > 0 && width < 560);

    const step = () => {
        const cols = dashboard.columns;
        const gap = dashboard.gap;
        const col = (width - gap * (cols - 1)) / cols;
        return { x: col + gap, y: dashboard.row_height + gap };
    };

    // ── Moving and resizing (Edit mode) ──────────────────────────────────────

    /** `k`: the grid's zoom on a canvas, the pointer's movement divided by it (drawn_scale.ts). */
    let drag = $state<{ id: string; mode: 'move' | 'resize'; x0: number; y0: number; k: number; orig: Placement; now: Placement } | null>(null);

    const shown = $derived(drag ? settle(dashboard.placements, drag.now) : dashboard.placements);
    const ordered = $derived(narrow ? [...shown].sort((a, b) => a.y - b.y || a.x - b.x) : shown);
    const rows = $derived(Math.max(1, ...shown.map((p) => p.y + p.h)) + (edit ? 3 : 0));

    function down(p: Placement, mode: 'move' | 'resize', e: PointerEvent) {
        if (!edit || e.button !== 0) return;
        if ((e.target as HTMLElement).closest('button') && mode === 'move') return;
        e.preventDefault();
        e.stopPropagation();
        (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
        onselect(p.id);
        const orig = { ...p };
        drag = { id: p.id, mode, x0: e.clientX, y0: e.clientY, k: drawnScale(grid), orig, now: orig };
    }

    function move(e: PointerEvent) {
        if (!drag) return;
        const s = step();
        const dx = Math.round((e.clientX - drag.x0) / drag.k / s.x);
        const dy = Math.round((e.clientY - drag.y0) / drag.k / s.y);
        const o = drag.orig;
        const cols = dashboard.columns;
        if (drag.mode === 'move') {
            drag.now = { ...o, x: Math.max(0, Math.min(cols - o.w, o.x + dx)), y: Math.max(0, o.y + dy) };
        } else {
            drag.now = { ...o, w: Math.max(1, Math.min(cols - o.x, o.w + dx)), h: Math.max(1, o.h + dy) };
        }
    }

    function up() {
        if (!drag) return;
        const { mode, orig, now } = drag;
        const list = settle(dashboard.placements, now);
        drag = null;
        if (now.x === orig.x && now.y === orig.y && now.w === orig.w && now.h === orig.h) return;
        void updateDashboard(dashboard, { placements: list.map(({ target: _t, ...p }) => p) }, mode === 'move' ? t('Move Widget') : t('Resize Widget'));
    }

    // ── Dropping workflows in ────────────────────────────────────────────────

    let ghost = $state<{ x: number; y: number } | null>(null);

    function cell(e: DragEvent): { x: number; y: number } {
        const r = grid!.getBoundingClientRect();
        const k = drawnScale(grid);
        const s = step();
        const w = Math.min(4, dashboard.columns);
        const x = Math.max(0, Math.min(dashboard.columns - w, Math.floor((e.clientX - r.left) / k / s.x) - 1));
        return { x, y: Math.max(0, Math.floor((e.clientY - r.top) / k / s.y)) };
    }

    function dragover(e: DragEvent) {
        if (!onplaced || !placeable(e)) return;
        e.preventDefault();
        e.dataTransfer!.dropEffect = 'copy';
        if (!narrow) ghost = cell(e);
    }

    async function drop(e: DragEvent) {
        if (!onplaced) return;
        const at = ghost ?? undefined;
        ghost = null;
        const id = await placeDropped(dashboard, e, at);
        if (id) onplaced?.(id);
    }

    // ── Each placement ───────────────────────────────────────────────────────

    const reveal = new Revealing();
    $effect(() => reveal.follow(grid, ordered.length ? revealed : null));

    const forms: Record<string, WorkflowForm> = $state({});

    function context(p: Placement, e: MouseEvent) {
        // An area widget's editor (its header, a node) may have answered it already.
        if (e.defaultPrevented || (e.target as HTMLElement).closest('input, textarea, [contenteditable]')) return;
        // Inside an area widget's editor, the editor's menus (outside Edit mode, where it's live).
        const inner = (e.target as HTMLElement).closest('[data-area]');
        if (inner && (e.currentTarget as HTMLElement).contains(inner)) return;
        const list = items(p);
        if (!list.length) return;
        e.preventDefault();
        onselect(p.id);
        openContextMenu(e.clientX, e.clientY, list, title(p));
    }

</script>

<div
    class="dg"
    dir="ltr"
    class:is-edit={edit}
    class:is-narrow={narrow}
    bind:this={grid}
    bind:clientWidth={width}
    role="presentation"
    style="--dg-cols: {dashboard.columns}; --dg-row: {dashboard.row_height}px; --dg-rows: {rows}; --dg-gap: {dashboard.gap}px;"
    onpointerdown={(e) => { if (edit && e.target === e.currentTarget) onselect(null); }}
    ondragover={dragover}
    ondragleave={(e) => { if (e.target === e.currentTarget) ghost = null; }}
    ondrop={drop}
>
    {#each ordered as p (p.id)}
        {@const r = resultOf(dashboard, p)}
        {@const going = r?.status === 'queued' || r?.status === 'running'}
        {@const area = isArea(p)}
        {@const ended = outcomes[`${dashboard.id}/${p.id}`]?.status}
        {@const bare = !scaffold && isWidget(p) && placementInstance(dashboard.id, p.id).surface('background') === 'none'}
        <div
            class="dg-item board-card"
            dir={direction()}
            class:is-selected={edit && selected === p.id}
            class:is-bare={bare}
            class:is-dragging={drag?.id === p.id}
            class:is-succeeded={ended === 'succeeded'}
            class:is-failed={ended === 'failed'}
            class:is-placed={reveal.flashed === p.id}
            data-placement={p.id}
            role="group"
            aria-label={title(p)}
            style="grid-column: {p.x + 1} / span {p.w}; grid-row: {narrow ? 'auto' : p.y + 1} / span {p.h};"
            onpointerdown={() => edit && onselect(p.id)}
            oncontextmenu={(e) => context(p, e)}
        >
            <!-- An area widget's editor has a header of its own: the widget's shows only in Edit
                 mode, to move it by, or when it has a title. Another's shows unless it's hidden
                 (Show Header), and always in Edit mode. -->
            {#if edit || scaffold || (area ? !!p.title : p.header !== false)}
                <div
                    class="dg-head board-card-head"
                    role="presentation"
                    onpointerdown={(e) => down(p, 'move', e)}
                    onpointermove={move}
                    onpointerup={up}
                    onpointercancel={up}
                >
                    <div class="dg-title board-card-title" data-tooltip={title(p)}>{title(p)}</div>
                    {#if area || scaffold}
                        <!-- nothing to run -->
                    {:else if isWidget(p)}
                        {#if hasSources(findLayout(p.source))}
                            <Button size="xs" compact variant="ghost" icon="lucide:refresh-cw" aria_label={t('Refresh')} tooltip={tip('Run its data sources again')} onclick={() => refreshScope(`${dashboard.id}/${p.id}`)} />
                        {/if}
                    {:else if going}
                        <Button size="xs" compact variant="ghost" icon="lucide:square" aria_label={t('Stop')} tooltip={tip('Stop the run')} onclick={() => void cancelForm(dashboard, p)} />
                    {:else}
                        <Button size="xs" compact variant="ghost" icon="lucide:play" aria_label={t('Run')} tooltip={tip('Run')} disabled={!!p.target?.missing} onclick={() => forms[p.id]?.run()} />
                    {/if}
                </div>
            {/if}
            {#if scaffold}
                <div class="dg-scaffold" role="img" aria-label={t('Dashboards nested this deep are outlines: open it to see it')} data-tooltip={tip('Dashboards nested this deep are outlines: open it to see it')}>
                    <Icon icon={icon(p)} size="1rem" colour="var(--colour-text-tertiary)" />
                </div>
            {:else if area}
                <div class="dg-body dg-body--area">
                    <AreaWidget {dashboard} placement={p} {host} {depth} {edit} />
                    {#if edit}
                        <div class="dg-cover" aria-hidden="true"></div>
                    {/if}
                </div>
            {:else if isWidget(p)}
                <div class="dg-body dg-body--widget nowheel">
                    <WidgetPlacement {dashboard} placement={p} />
                </div>
            {:else}
                <div class="dg-body nowheel">
                    <WorkflowForm bind:this={forms[p.id]} {dashboard} placement={p} />
                </div>
            {/if}
            {#if edit}
                <div
                    class="dg-resize"
                    role="separator"
                    aria-label={t('Resize')}
                    data-tooltip={tip('Drag to resize')}
                    onpointerdown={(e) => down(p, 'resize', e)}
                    onpointermove={move}
                    onpointerup={up}
                    onpointercancel={up}
                ></div>
            {/if}
        </div>
    {/each}
    {#if ghost}
        <div class="dg-ghost" style="grid-column: {ghost.x + 1} / span {Math.min(4, dashboard.columns)}; grid-row: {ghost.y + 1} / span 3;"></div>
    {/if}
</div>

<style>

    .dg {
        position:              relative;
        display:               grid;
        grid-template-columns: repeat(var(--dg-cols), minmax(0, 1fr));
        grid-template-rows:    repeat(var(--dg-rows), var(--dg-row));
        gap:                   var(--dg-gap);
        min-height:            100%;
        align-content:         start;
    }

    .dg.is-narrow {
        grid-template-columns: minmax(0, 1fr);
        grid-template-rows:    none;
        grid-auto-rows:        var(--dg-row);
    }

    .dg.is-narrow .dg-item { grid-column: 1 / -1 !important; }

    /* Edit mode shows the cells. */
    .dg.is-edit {
        background-image:
            linear-gradient(to right, color-mix(in srgb, var(--colour-border-default) 60%, transparent) 1px, transparent 1px);
        background-size: calc((100% + var(--dg-gap)) / var(--dg-cols)) 100%;
    }

    .dg-item {
        position:        relative;
        display:         flex;
        flex-direction:  column;
        min-width:       0;
        min-height:      0;
        overflow:        hidden;
    }

    /* None: no card, so the background shows through; in Edit mode an outline to find it by. */
    .dg-item.is-bare {
        border-color:    transparent;
        background:      none;
        backdrop-filter: none;
    }

    .is-edit .dg-item.is-bare { border: var(--border-width-sm) dashed var(--colour-border-default); }

    .dg-item.is-selected { outline: 2px solid var(--colour-primary); outline-offset: 1px; }
    /* Its runs by hand just ended: the outline says how, then fades. */
    .dg-item.is-succeeded { --dg-ended: var(--colour-feedback-success); }
    .dg-item.is-placed    { --dg-ended: var(--colour-primary); outline-width: 3px; }
    .dg-item.is-failed    { --dg-ended: var(--colour-feedback-error); }

    .dg-item.is-succeeded,
    .dg-item.is-failed,
    .dg-item.is-placed {
        outline:        2px solid var(--dg-ended);
        outline-offset: 1px;
        animation:      dg-ended 2.5s ease-in forwards;
    }

    @keyframes dg-ended {
        0%, 60% { outline-color: var(--dg-ended); }
        100%    { outline-color: transparent; }
    }

    .dg-item.is-dragging { opacity: 0.85; z-index: var(--z-raised); box-shadow: var(--shadow-md); }

    .is-edit .dg-head { cursor: move; touch-action: none; }

    .dg-body {
        flex:       1;
        min-height: 0;
        overflow-y: auto;
        padding:    var(--space-xs) var(--space-sm);
    }

    /* A widget pads itself, on its own background. */
    .dg-body--widget {
        display:        flex;
        flex-direction: column;
        padding:        0;
    }

    .dg-body--area {
        position:       relative;
        display:        flex;
        flex-direction: column;
        padding:        0;
        overflow:       hidden;
    }

    /* Edit mode: the editor is inert, and pressing it selects the widget. */
    .dg-cover {
        position:   absolute;
        inset:      0;
        z-index:    var(--z-raised);
        background: color-mix(in srgb, var(--colour-bg-base) 25%, transparent);
    }

    .dg-scaffold {
        display:         flex;
        flex:            1;
        align-items:     center;
        justify-content: center;
        min-height:      0;
        margin:          var(--space-2xs);
        border:          var(--border-width-sm) dashed var(--colour-border-default);
        border-radius:   var(--radius-sm);
    }

    .dg-resize {
        position:     absolute;
        z-index:      calc(var(--z-raised) + 1);
        right:        0; /* physical: the grid is left to right */
        bottom:       0;
        width:        0.9rem;
        height:       0.9rem;
        cursor:       nwse-resize;
        touch-action: none;
        clip-path:    polygon(100% 0, 100% 100%, 0 100%);
        background:   color-mix(in srgb, var(--colour-text-primary) 30%, transparent);
    }

    .dg-resize:hover { background: var(--colour-primary); }

    .dg-ghost {
        border:        2px dashed var(--colour-primary);
        border-radius: var(--radius-md);
        background:    color-mix(in srgb, var(--colour-primary) 10%, transparent);
        pointer-events: none;
    }

</style>
