<!-- One component of a widget (docs/editors/layout-editor/layout-document.md), drawn with its
     design-system component, and the components inside it. Its properties come through its
     bindings; a control keeps its value in the instance's scope and fires its events' actions. In
     Edit mode a click selects it (the innermost under the pointer), a right-click offers what acts
     on it, and its contents are inert. -->
<script lang="ts">
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Badge from '#lib/components/Badge.svelte';
    import Card from '#lib/components/Card.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import ProgressBar from '#lib/components/ProgressBar.svelte';
    import StatCard from '#lib/components/StatCard.svelte';
    import Table from '#lib/components/Table.svelte';
    import { lineOf as line, tableOf, titledLink } from './display-items.ts';
    import { placeOf, siteLink } from './site-links.ts';
    import Tabs from '#lib/components/Tabs.svelte';
    import { textColour } from './colours.ts';
    import { ACTED } from './action-controls.ts';
    import ActionWidget from './ActionWidget.svelte';
    import { describe } from './components.ts';
    import ContainerWidget from './ContainerWidget.svelte';
    import { DRAWN } from './display.ts';
    import DisplayWidget from './DisplayWidget.svelte';
    import { CONTAINERS, PLAYED } from './media.ts';
    import MediaWidget from './MediaWidget.svelte';
    import { withinOf } from './layout.ts';
    import SurfaceEffects from './SurfaceEffects.svelte';
    import { boxStyle, effectsOf, gridColumns, gridStyle, JUSTIFY, scaled, spacerStyle, surfaceOn } from './layout-style.ts';
    import { shownOf } from './visible.ts';
    import NestedWidget from './NestedWidget.svelte';
    import RepeatWidget from './RepeatWidget.svelte';
    import ImageWidget from './ImageWidget.svelte';
    import SlotWidget from './SlotWidget.svelte';
    import TextWidget from './TextWidget.svelte';
    import WidgetControl from './WidgetControl.svelte';
    import { childrenOf, listOf, type LayoutComponent, type WidgetInstance } from './layouts.svelte.ts';
    import Self from './WidgetNode.svelte';

    interface Props {
        inst:      WidgetInstance;
        c:         LayoutComponent;
        edit:      boolean;
        marked:    ReadonlySet<string>;
        onselect?: (id: string, e: MouseEvent) => void;
        onmenu?:   (e: MouseEvent, id: string) => void;
    }

    let { inst, c, edit, marked, onselect, onmenu }: Props = $props();

    const d = $derived(describe(c.type));
    /** Its Visible: off, left out but in Edit mode, marked (./visible.ts). */
    const vis = $derived(shownOf(inst, c, edit));
    const kids = $derived(d.container ? childrenOf(inst.components, c.id) : []);
    const p = (id: string) => inst.prop(c, id);
    const str = (id: string) => String(p(id) ?? '');

    // ── Layout ───────────────────────────────────────────────────────────────

    const parent = $derived(c.parent ? inst.components.find((x) => x.id === c.parent) : undefined);

    /** What holds it lays it out as, and a grid's columns, which it spans no more of. */
    const within = $derived(withinOf(parent?.type));
    const cols = $derived(within === 'grid' && parent ? gridColumns((id) => inst.prop(parent, id)) : { columns: 12, narrow: 12 });

    const style = $derived(c.type === 'spacer' ? spacerStyle(p, within, cols.columns, cols.narrow) : boxStyle(p, c.type, within, cols.columns, cols.narrow));
    /** How it looks, on its surface when it draws one, marked in the Layout Editor's canvas. */
    const surface = $derived(surfaceOn(p, c.type, edit || inst.scope.startsWith('layout:')));
    const gap = $derived(d.container ? scaled(p, 'gap', 'space') || '0' : '');
    const effects = $derived(effectsOf(c.type, p)); // a container's (#background-effects)

    // ── Display ──────────────────────────────────────────────────────────────

    const tabs = $derived(c.type === 'tabs' ? listOf(p('labels')).map((x) => String(x)) : []);
    let tab = $state(0);

    const table = () => tableOf(listOf(p('rows')), listOf(str('columns')));

    function select(e: MouseEvent) {
        if (!edit) return;
        e.stopPropagation();
        onselect?.(c.id, e);
    }

    // The innermost under the pointer; out of Edit mode, the controls' own.
    function menu(e: MouseEvent) {
        if (!edit || !onmenu) return;
        onmenu(e, c.id);
    }

</script>

{#if vis.drawn}
<!-- svelte-ignore a11y_click_events_have_key_events -->
<div
    class="wn wn--{c.type}"
    class:is-edit={edit}
    class:is-selected={edit && marked.has(c.id)}
    class:is-container={d.container}
    class:is-off={edit && vis.off}
    class:has-effects={effects.length > 0}
    data-wc={c.id}
    data-closed={(!edit && vis.off) || undefined}
    {...vis.page}
    {style}
    role="presentation"
    onclick={select}
    oncontextmenu={menu}
>
    {#if effects.length}<SurfaceEffects layers={effects} />{/if}
    {#if d.container}
        {#snippet inside(list: LayoutComponent[])}
            {#each list as k (k.id)}
                <Self {inst} c={k} {edit} {marked} {onselect} {onmenu} />
            {/each}
            {#if edit && !list.length}
                <div class="wn-empty">{t('Empty {component}', { component: d.label })}</div>
            {/if}
        {/snippet}
        {#if c.type === 'repeat'}
            <RepeatWidget {inst} {c} {edit} {kids} {marked} {onselect} {onmenu} />
        {:else if c.type === 'card'}
            <Card compact {surface} blur={false} glow={false} gradient={false} title={str('title') || undefined} icon="" size="var(--font-size-sm)">
                <div class="wn-col" style="gap: var(--space-xs)">{@render inside(kids)}</div>
            </Card>
        {:else if c.type === 'tabs'}
            {@const at = Math.max(0, Math.min(tab, tabs.length - 1))}
            {@const site = inst.scope.startsWith('publish')}
            <div inert={edit} data-jig-moves={site ? 'tabs' : undefined}>
                <Tabs items={tabs.map((label, i) => ({ value: String(i), label }))} value={String(at)} onchange={(v) => (tab = Number(v))} />
            </div>
            <div class="wn-col wn-tab-body" style="gap: var(--space-xs)">
                {#if edit}
                    {@render inside(kids)}
                {:else if site}
                    <!-- Published, every tab's is drawn, the others marked for the site's script
                         to show (docs/library/sites/forms.md#what-a-visitor-can-use). -->
                    {#each kids as k, i (k.id)}
                        <div class="wn-tab" data-jig-tab data-closed={i !== at || undefined}><Self {inst} c={k} {edit} {marked} {onselect} {onmenu} /></div>
                    {/each}
                {:else if kids[at]}
                    <Self {inst} c={kids[at]} {edit} {marked} {onselect} {onmenu} />
                {/if}
            </div>
        {:else if CONTAINERS.has(c.type)}
            <ContainerWidget {inst} {c} {edit} {kids} {inside} />
        {:else if c.type === 'grid'}
            <div class="wn-grid" style={gridStyle(p)}>
                {@render inside(kids)}
            </div>
        {:else if c.type === 'stack'}
            <div class="wn-stack">
                {@render inside(kids)}
            </div>
        {:else}
            <div
                class="wn-{c.type === 'row' ? 'row' : 'col'} wn-align-{str('align')}"
                class:wn-wrap={c.type === 'row' && p('wrap')}
                class:wn-fill={str('justify') === 'fill'}
                style="gap: {gap}; justify-content: {JUSTIFY[str('justify')] ?? 'flex-start'}"
            >
                {@render inside(kids)}
            </div>
        {/if}
    {:else if c.type === 'spacer'}
        {#if edit}<div class="wn-spacer"></div>{/if}
    {:else}
        <div class="wn-leaf" inert={edit}>
            {#if c.type === 'text' || c.type === 'heading' || c.type === 'markdown'}
                <TextWidget {inst} {c} />
            {:else if c.type === 'slot'}
                <SlotWidget {inst} {c} {edit} />
            {:else if c.type === 'stat'}
                {@const trend = str('trend')}
                <StatCard compact {surface} label={str('label')} value={str('value') || '–'} unit={str('unit') || undefined} trend={trend === 'none' ? undefined : (trend as 'up' | 'down' | 'neutral')} trend_value={str('change') || undefined} />
            {:else if c.type === 'badge'}
                <div><Badge {surface} text={str('text')} colour={str('colour') as 'neutral'} /></div>
            {:else if c.type === 'progress'}
                <ProgressBar value={Number(p('value')) || 0} label={str('label') || undefined} show_value={!!p('show')} aria_label={str('label') || t('Progress')} />
            {:else if c.type === 'image'}
                <ImageWidget {inst} {c} {edit} />
            {:else if c.type === 'icon'}
                {@const size = Math.max(8, Math.min(512, Number(p('size')) || 24))}
                <div class="wn-icon"><Icon icon={str('icon') || 'lucide:circle-dashed'} size="{size}px" colour={textColour(str('colour'))} /></div>
            {:else if c.type === 'table'}
                {@const tbl = table()}
                {#if tbl.rows.length}
                    <div class="wn-scroll nowheel"><Table compact sticky columns={tbl.columns} rows={tbl.rows} /></div>
                {:else}
                    <div class="wn-empty">{t('No rows')}</div>
                {/if}
            {:else if c.type === 'list'}
                {@const items = listOf(p('items'))}
                {@const note = inst.postsNote(c)}
                {@const opens = inst.listsPosts(c)}
                {#snippet entry(it: unknown)}
                    {@const post = titledLink(it)}
                    {@const to = post ? siteLink(post.link, placeOf(inst.scope)) : null}
                    {#if post && opens}
                        <button type="button" class="wn-post" onclick={() => inst.openPost(c, it)}>{post.title}</button>
                    {:else if post && to?.href}
                        <a href={to.href} target={to.external ? '_blank' : undefined} rel={to.external ? 'noopener noreferrer' : undefined}>{post.title}</a>
                    {:else}
                        {post ? post.title : line(it)}
                    {/if}
                {/snippet}
                {#if p('numbered')}
                    <ol class="wn-list">{#each items as it, i (i)}<li>{@render entry(it)}</li>{/each}</ol>
                {:else}
                    <ul class="wn-list">{#each items as it, i (i)}<li>{@render entry(it)}</li>{/each}</ul>
                {/if}
                {#if note}<div class="wn-empty">{note}</div>{:else if !items.length}<div class="wn-empty">{t('No items')}</div>{/if}
            {:else if ACTED.has(c.type)}
                <ActionWidget {inst} {c} {surface} />
            {:else if c.type === 'widget'}
                <NestedWidget {inst} {c} {edit} />
            {:else if PLAYED.has(c.type)}
                <MediaWidget {inst} {c} {edit} />
            {:else if DRAWN.has(c.type)}
                <DisplayWidget {inst} {c} {edit} {surface} />
            {:else if d.value}
                <WidgetControl {inst} {c} {surface} />
            {:else}
                <div class="wn-empty" data-tooltip={tip("Made by a newer version of JIG, or a component that's gone")}>{t('Unknown component “{type}”', { type: c.type })}</div>
            {/if}
        </div>
    {/if}
</div>
{/if}

<style>

    /* A post a Posts list opens inside JIG, drawn as a link. */
    .wn-post {
        all:             unset;
        color:           var(--colour-accent);
        text-decoration: underline;
        cursor:          pointer;
    }

    .wn-post:focus-visible { box-shadow: var(--shadow-focus-ring); }

    /* The box is the component: what it draws fills it, given a size or a shape (Width, Height,
       Aspect Ratio) or not, down to its design-system component. */
    .wn {
        position:   relative;
        display:    flex;
        flex-direction: column;
        min-width:  0;
        border-radius: var(--radius-sm);
    }

    .wn > :global(*),
    .wn-leaf > :global(*) { flex: 1 1 auto; }

    .wn-leaf { display: flex; flex-direction: column; min-width: 0; }

    .wn.is-edit { cursor: default; }
    .wn.has-effects { isolation: isolate; } /* its effects under what's inside it */

    .wn.is-edit:hover:not(:has(.wn:hover)) { outline: var(--border-width-sm) dashed color-mix(in srgb, var(--colour-accent) 50%, transparent); outline-offset: 2px; }

    .wn.is-selected,
    .wn.is-selected:hover { outline: var(--border-width-md) solid var(--colour-accent); outline-offset: 2px; }

    .wn-col, .wn-row, .wn-grid {
        display:   flex;
        min-width: 0;
    }

    .wn-col { flex-direction: column; }
    .wn-row { flex-direction: row; }
    .wn-wrap { flex-wrap: wrap; }
    /* A grid's components fill their cells, a span's too, unless placed. */
    .wn-grid { display: grid; }

    /* Columns on a Phone, the editor's sheet's or a published window's
     * (docs/editors/layout-editor/layout.md#a-grid-on-a-phone). */
    @container page (width < 600px) {
        .wn-grid { grid-template-columns: repeat(var(--wn-narrow-columns, 1), minmax(0, 1fr)) !important; }
        .wn-grid > :global(.wn) { grid-column: span var(--wn-narrow-span, 1) !important; }
    }
    @media (width < 600px) {
        :global(.pub) .wn-grid { grid-template-columns: repeat(var(--wn-narrow-columns, 1), minmax(0, 1fr)) !important; }
        :global(.pub) .wn-grid > :global(.wn) { grid-column: span var(--wn-narrow-span, 1) !important; }
    }
    /* Justify's Fill: what's inside grows to share the free space. */
    .wn-fill > :global(.wn) { flex: 1 1 auto; }

    /* Each layer in the one cell, later ones over earlier ones. */
    .wn-stack {
        display:  grid;
        grid-template: minmax(0, 1fr) / minmax(0, 1fr);
        min-width: 0;
    }

    .wn-stack > :global(.wn) { grid-area: 1 / 1; }

    /* Hidden by its Visible: Edit mode draws it faded and hatched, to be picked. */
    .wn.is-off { opacity: 0.45; }
    .wn.is-off::after {
        content: '';
        position: absolute;
        inset: 0;
        pointer-events: none;
        border-radius: var(--radius-sm);
        background: repeating-linear-gradient(135deg, color-mix(in srgb, var(--colour-text-tertiary) 22%, transparent) 0 4px, transparent 4px 8px);
    }

    /* A Spacer is only space; in Edit mode it's shown, to be picked. */
    .wn--spacer.is-edit { min-width: var(--space-sm); min-height: var(--space-sm); }

    .wn-spacer {
        position:   absolute;
        inset:      0;
        border-radius: var(--radius-sm);
        background: repeating-linear-gradient(135deg, color-mix(in srgb, var(--colour-accent) 18%, transparent) 0 4px, transparent 4px 8px);
    }

    .wn-align-stretch { align-items: stretch; }
    .wn-align-start { align-items: flex-start; }
    .wn-align-center { align-items: center; }
    .wn-align-end { align-items: flex-end; }

    .wn-icon { display: flex; }

    .wn-scroll {
        max-height: 16rem;
        overflow:   auto;
    }

    .wn-list {
        margin:       0;
        padding-block:      0;
        padding-inline:      1.5em 0;
        border:       none;
        font-size:    var(--font-size-sm);
    }

    /* The base layer sizes bare list items. */
    .wn-list li {
        padding:       0;
        border:        none;
        font-size:     inherit;
        line-height:   1.5;
        overflow-wrap: anywhere;
    }

    .wn-tab-body { margin-top: var(--space-xs); }

    .wn-tab { display: flex; flex-direction: column; }

    .wn-empty {
        display:       flex;
        align-items:   center;
        gap:           var(--space-3xs);
        padding:       var(--space-2xs) var(--space-xs);
        border:        var(--border-width-sm) dashed var(--colour-border-default);
        border-radius: var(--radius-sm);
        color:         var(--colour-text-tertiary);
        font-size:     var(--font-size-xs);
    }

</style>
