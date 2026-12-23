<!-- The Layout Editor's toolbar (docs/editors/layout-editor/the-editor.md): the component
     tree as an indented list, a container's components folded away by its arrow, with Add (inside
     the selected container, or after the selected component), Move Up and Down, Move In (into the
     container above) and Out, and Delete, for every selected (./component-menu.ts), and the same
     on a right-click; on empty space, Add. Several are selected as any list's are (the editor's
     Picking). Drag a component onto the top or bottom of another to put it before or after it,
     onto a container's middle to put it inside, or below the list to put it last. Each row's eye
     hides and shows it, a drag across eyes setting them all alike as one step. In a Page, what
     does nothing once it's published is marked (./page-marks.ts). -->
<script lang="ts">

    import { SvelteMap } from 'svelte/reactivity';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { boxSelect } from '#lib/app/select-many.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import RowToggle from '#lib/components/RowToggle.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import { dragLabel } from '#lib/utils/drag_image.ts';
    import { dropZone, type DropZone } from '#lib/utils/drop_zone.ts';
    import type { ComponentSelection } from './component-selection.svelte.ts';
    import { describe, holds, showsWidget } from './components.ts';
    import { childrenOf, COMPONENT_DRAG_TYPE, dropComponents, findLayout, setVisible, walk, type LayoutComponent, type LayoutInfo } from './layouts.svelte.ts';
    import { movers } from './place-many.ts';
    import { componentMark, STILL_ICON, stillOf } from './page-marks.ts';

    interface Props {
        widget: LayoutInfo;
        /** The rows, what's selected and what acts on it. */
        sel:    ComponentSelection;
    }

    let { widget, sel }: Props = $props();

    const pk = $derived(sel.pk);
    const folded = $derived(sel.folded);
    // The toolbar's buttons, the right-click's items but Add, Hide and Show Hidden (the rows' eyes
    // and H), and Flow and Place, which the sidebar's Place has for one.
    const RIGHT_CLICK_ONLY = new Set(['add', 'flow', 'place', 'hide', 'reveal']);
    const buttons = $derived(sel.items().filter((i) => !RIGHT_CLICK_ONLY.has(i.id)));

    /** In a Page, the controls that do nothing once it's published (./page-marks.ts). */
    const still = $derived(stillOf(widget));

    /** Its Visible, as the Outliner's eye says it (docs/editors/layout-editor/layout.md#visible):
        `off` typed so, `bound` to something and shown and hidden by it, or on. A sweep across the
        eyes not yet kept (`sweeping`) is shown as it will be. */
    function seen(c: LayoutComponent): 'off' | 'bound' | '' {
        const b = c.props.visible;
        const swept = sweeping.get(c.id);
        if (swept !== undefined) return swept ? '' : 'off';
        return !b ? '' : b.kind !== 'static' ? 'bound' : b.value === false ? 'off' : '';
    }

    /** The eyes' words, worked out once rather than per row. */
    const words = $derived({
        visible: t('Visible'),
        show:    tip('Hidden: show it. Drag across other eyes to show them too.'),
        hide:    tip('Hide it. Drag across other eyes to hide them too.'),
        bound:   tip('Shown and hidden by what its Visible is bound to: change it in the sidebar’s Layout section')
    });

    /** The eyes a press and drag has set, kept as one step once it ends. */
    const sweeping = new SvelteMap<string, boolean>();

    function swept() {
        const to = [...sweeping.values()][0];
        const ids = [...sweeping.keys()];
        sweeping.clear();
        if (ids.length) void setVisible(widget, ids, to);
    }

    const box = boxSelect('data-component', () => pk.chosen, (keys) => pk.choose(keys), () => sel.none());

    // ── Dragging ─────────────────────────────────────────────────────────────

    let drop = $state<{ id: string | null; zone: DropZone } | null>(null);
    /** What a drag carries: the selected when it's one of them, else the one. */
    let dragging: string[] = [];
    /** Them and what's inside them: nothing goes into these. */
    let carried = new Set<string>();

    function dragstart(e: DragEvent, c: LayoutComponent) {
        dragging = pk.marked.has(c.id) ? pk.chosen : [c.id];
        const tops = movers(widget.components, dragging);
        carried = new Set(subtreeOf(tops));
        e.dataTransfer?.setData(COMPONENT_DRAG_TYPE, dragging.join('\n'));
        if (tops.length > 1) dragLabel(e, t(['{n} component', '{n} components'], { n: tops.length }));
        if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move';
    }

    /** Each with what's inside it. */
    function subtreeOf(tops: LayoutComponent[]): string[] {
        const under = new Set(tops.map((c) => c.id));
        for (const { c } of walk(widget.components)) if (c.parent && under.has(c.parent)) under.add(c.id);
        return [...under];
    }

    function dragover(e: DragEvent, c: LayoutComponent) {
        // Nothing goes into itself.
        if (!dragging.length || !e.dataTransfer?.types.includes(COMPONENT_DRAG_TYPE) || carried.has(c.id)) return;
        e.preventDefault();
        e.stopPropagation();
        e.dataTransfer.dropEffect = 'move';
        drop = { id: c.id, zone: dropZone(e, holds(c)) };
    }

    /** Below the rows: last in the widget's own column. */
    function dragover_end(e: DragEvent) {
        if (e.target !== e.currentTarget || !dragging.length || !e.dataTransfer?.types.includes(COMPONENT_DRAG_TYPE)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';
        drop = { id: null, zone: 'after' };
    }

    function dropped(e: DragEvent) {
        const at = drop;
        const ids = dragging;
        drop = null;
        if (!at || !ids.length) return;
        e.preventDefault();
        e.stopPropagation();
        const target = widget.components.find((x) => x.id === at.id);
        if (!target) void dropComponents(widget, ids, null, null);
        else if (at.zone === 'inside') {
            // Opened, so what's dropped in is shown and its rows can be selected.
            sel.unfold(target.id);
            void dropComponents(widget, ids, target.id, null);
        }
        else if (at.zone === 'before') void dropComponents(widget, ids, target.parent, target.id);
        else {
            const siblings = childrenOf(widget.components, target.parent);
            void dropComponents(widget, ids, target.parent, siblings[siblings.indexOf(target) + 1]?.id ?? null);
        }
        pk.choose(ids, ids[ids.length - 1]);
    }

    function dragend() {
        dragging = [];
        carried = new Set();
        drop = null;
    }

    const PROPS: Record<string, () => string> = { label: () => t('Label'), title: () => t('Title'), text: () => t('Text') };

    /** What a row says: its label, or its own text (the user's, `own`), when it has some. */
    function named(c: LayoutComponent): { text: string; own: boolean } {
        if (showsWidget(c.type)) {
            const shown = findLayout(c.widget);
            return shown ? { text: shown.name, own: true } : { text: c.widget ? t('Missing widget') : '', own: false };
        }
        for (const k of ['label', 'title', 'text']) {
            const b = c.props[k];
            if (b?.kind === 'static' && typeof b.value === 'string' && b.value.trim()) return { text: b.value.trim().split('\n')[0].slice(0, 40), own: true };
            if (b && b.kind !== 'static') {
                const prop = PROPS[k]();
                const text = b.kind === 'param' ? t('{prop} ← parameter', { prop }) : b.kind === 'output' || b.kind === 'options' ? t('{prop} ← data', { prop }) : b.kind === 'item' ? t('{prop} ← item', { prop }) : t('{prop} ← control', { prop });
                return { text, own: false };
            }
        }
        return { text: '', own: false };
    }

</script>

<div class="ct">
    <div class="ct-tools">
        <MenuButton size="xs" compact icon="lucide:plus" label={t('Add')} tooltip={tip('Add a component ({key}): inside the selected container, or after the selected component', { key: t('Shift+A', null, 'key') })} heading={t('Add')} searchable items={() => sel.addItems()} />
        <div class="ct-grow"></div>
        {#each buttons as b (b.id)}
            <Button
                size="xs"
                compact
                variant="ghost"
                icon={b.icon}
                aria_label={b.label}
                tooltip={[b.label, b.description].filter(Boolean).join(': ') + ((b.keys ?? b.hint) ? ` (${b.keys ?? b.hint})` : '')}
                disabled={b.disabled}
                onclick={() => b.onclick?.()}
            />
        {/each}
    </div>
    <div
        class="ct-list nowheel"
        class:drop-end={drop?.id === null}
        role="tree"
        aria-label={t('Components')}
        tabindex="-1"
        ondragover={dragover_end}
        ondragleave={(e) => { if (e.target === e.currentTarget && drop?.id === null) drop = null; }}
        ondrop={dropped}
        oncontextmenu={(e) => sel.menu(e, null)}
        {@attach box}
    >
        {#each sel.rows as { c, depth, kids } (c.id)}
            {@const d = describe(c.type)}
            {@const n = named(c)}
            {@const mark = componentMark(widget, c, still)}
            {@const v = seen(c)}
            <!-- A div, not a button: a drag can't start on a button in Firefox. -->
            <div
                class="ct-row"
                class:is-selected={pk.marked.has(c.id)}
                class:is-off={v === 'off'}
                class:drop-before={drop?.id === c.id && drop.zone === 'before'}
                class:drop-after={drop?.id === c.id && drop.zone === 'after'}
                class:drop-inside={drop?.id === c.id && drop.zone === 'inside'}
                role="treeitem"
                aria-selected={pk.marked.has(c.id)}
                aria-level={depth + 1}
                aria-expanded={kids ? !folded.has(c.id) : undefined}
                data-component={c.id}
                tabindex="0"
                draggable="true"
                style="padding-inline-start: calc({depth} * 0.9rem + var(--space-2xs));"
                onclick={(e) => sel.click(e, c.id)}
                oncontextmenu={(e) => sel.menu(e, c.id)}
                onkeydown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); sel.click(e, c.id); } }}
                ondragstart={(e) => dragstart(e, c)}
                ondragover={(e) => dragover(e, c)}
                ondragleave={() => (drop = drop?.id === c.id ? null : drop)}
                ondrop={dropped}
                ondragend={dragend}
            >
                <TreeArrow open={!folded.has(c.id)} leaf={!kids} ontoggle={() => sel.fold(c.id)} tooltip={folded.has(c.id) ? tip('Show what’s inside it') : tip('Fold what’s inside it')} />
                <Icon icon={d.icon} size="0.8rem" colour="var(--colour-text-secondary)" />
                <div class="ct-name">{d.label}</div>
                {#if n.text}<div class="ct-sub" translate={n.own ? 'no' : undefined}>{n.text}</div>{/if}
                {#if mark}<div class="ct-mark" role="img" aria-label={mark} data-tooltip={mark}><Icon icon={STILL_ICON} size="0.75rem" colour="currentColor" /></div>{/if}
                <div class="ct-seen" class:after={!mark}>
                    {#if v === 'bound'}
                        <RowToggle locked on icon="lucide:eye-dashed" icon_off="lucide:eye-dashed" label={words.bound} tooltip={words.bound} onset={() => {}} />
                    {:else}
                        <RowToggle on={v !== 'off'} icon="lucide:eye" icon_off="lucide:eye-closed" label={words.visible} tooltip={v === 'off' ? words.show : words.hide} onset={(on) => sweeping.set(c.id, on)} ondone={swept} />
                    {/if}
                </div>
            </div>
        {:else}
            <div class="ct-empty">{t('No components yet. Add one, starting with a layout (Column, Row, Card) or straight away with Text or a Button.')}</div>
        {/each}
    </div>
</div>

<style>

    .ct {
        display:        flex;
        flex-direction: column;
        min-height:     0;
        height:         100%;
        font-size:      var(--font-size-xs);
    }

    .ct-tools {
        display:     flex;
        align-items: center;
        gap:         1px;
        padding:     var(--space-2xs) var(--space-xs);
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
    }

    .ct-grow { flex: 1; }

    .ct-list {
        flex:           1;
        display:        flex;
        flex-direction: column;
        gap:            1px;
        min-height:     0;
        overflow-y:     auto;
        padding:        var(--space-xs);
    }

    .ct-row {
        all:           unset;
        box-sizing:    border-box;
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        min-width:     0;
        padding:       var(--space-3xs) var(--space-2xs);
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
        cursor:        default;
        user-select:   none;
        /* `all: unset` takes away what makes a draggable element drag in Chromium. */
        -webkit-user-drag: element;
    }

    .ct-row:hover { background: var(--colour-state-hover); }
    .ct-row:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .ct-row.drop-before { box-shadow: inset 0 2px 0 var(--colour-primary); }
    .ct-row.drop-after  { box-shadow: inset 0 -2px 0 var(--colour-primary); }
    .ct-row.drop-inside { box-shadow: inset 0 0 0 1px var(--colour-primary); }
    .ct-list.drop-end   { box-shadow: inset 0 -2px 0 var(--colour-primary); }

    .ct-row.is-selected {
        background: var(--colour-list-item-inner-selected);
        color:      var(--colour-list-item-text-selected);
    }

    .ct-name { flex: none; }

    .ct-sub {
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        color:         var(--colour-text-tertiary);
    }

    .ct-mark {
        display:            flex;
        flex:               none;
        margin-inline-start: auto;
        color:              var(--colour-text-tertiary);
    }

    /* The eye sits at the row's end, after a page's mark when there's one. */
    .ct-seen { display: flex; flex: none; margin-block: -0.125rem; }
    .ct-seen.after { margin-inline-start: auto; }
    .ct-row.is-off .ct-name, .ct-row.is-off .ct-sub { opacity: 0.55; }

    .ct-empty {
        padding: var(--space-xs);
        color:   var(--colour-text-tertiary);
    }

</style>
