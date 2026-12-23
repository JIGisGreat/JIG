<!-- The Layout Editor's canvas for a Page drawn in its Web Templates, or a Web Template drawn in
     its parent (docs/library/sites/building-a-site.md#slots, #templates-in-templates,
     docs/editors/layout-editor/web-pages.md#a-page-in-its-template): every template around it
     locked and dimmed, as it's saved and still (their data sources don't run here), each level's
     own components in the slots of the one around it, and only the innermost slots, those the
     page's own components fill, editable. In Edit mode a click in one selects the page's
     components, and a click on an empty one chooses it for what's added next; the templates' can't
     be selected here: Edit Template, the bar's names, a double-click or the right-click open them.
     A level with no slots has what's inside it drawn after its own. It's drawn at a width and zoom
     on a ./FlowSheet.svelte. One context fills every level's slots (./slot-fill.ts). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { setContext } from 'svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import { setLocalLook } from '#lib/components/chart-look.svelte.ts';
    import { padStyle, sticky } from './layout-style.ts';
    import { chainEffects, chainPicture, chainStyle, chainTheme } from './chain-look.ts';
    import SurfaceEffects from './SurfaceEffects.svelte';
    import { pageLook } from './page-look.ts';
    import { childrenOf, findLayout, layoutId, loadLayoutDoc, previewStarter, WidgetInstance, type LayoutComponent, type LayoutInfo } from './layouts.svelte.ts';
    import { SLOT_FILL, type SlotFill } from './slot-fill.ts';
    import { bodySlot, slotFills, slotKey, slotsIn } from './slots.ts';
    import { chainOf, givenByName } from './template-chain.ts';
    import { siteLook } from '../sites/page-template.ts';
    import type { PreviewWidth } from './flow-view.ts';
    import FlowSheet from './FlowSheet.svelte';
    import WidgetNode from './WidgetNode.svelte';

    interface Props {
        /** The Page's instance, or the template's being edited. */
        inst:     WidgetInstance;
        w:        LayoutInfo;
        /** The nearest Web Template's key, and whether it's the layout's own or its site's. */
        template: string;
        own:      boolean;
        edit:     boolean;
        marked:   ReadonlySet<string>;
        onselect: (id: string | null, e: MouseEvent) => void;
        onmenu:   (e: MouseEvent, id: string) => void;
        /** A slot clicked, by name, for what's added next; null for none. */
        onslot:   (name: string | null) => void;
        /** Open a template of the chain, to edit it. */
        onopen:   (key: string) => void;
        /** The width it's previewed at, and its zoom (./flow-view.ts). */
        width:    PreviewWidth | null;
        zoom:     number | null;
        onzoom:   (zoom: number | null) => void;
    }

    let { inst, w, template, own, edit, marked, onselect, onmenu, onslot, onopen, width, zoom, onzoom }: Props = $props();

    let sheet = $state<FlowSheet>();
    export const zoomTo = (next: number | null) => sheet?.zoomTo(next);
    export const zoomIn = () => sheet?.zoomIn();
    export const zoomOut = () => sheet?.zoomOut();

    const none: ReadonlySet<string> = new Set();

    // The templates around it, innermost first, by key; the instances change only with them.
    const keys = $derived(chainOf(template, (k) => (k === w.key ? undefined : findLayout(k))).map((x) => x.key).join('\n'));
    $effect(() => { for (const k of keys.split('\n')) if (k) void loadLayoutDoc(k); });
    // Still, as a Document Template's layer is: nothing of them runs here. Outermost first, their
    // empty values shown as samples (docs/editors/layout-editor/web-pages.md#samples-while-its-built).
    const templates = $derived(keys.split('\n').filter(Boolean).reverse().map((k) => {
        const def = () => {
            const got = findLayout(k);
            return got?.type === 'web_template' ? got : undefined;
        };
        // Given the layout's defaults by name, as it's published with them when it's given none.
        const given = () => givenByName(w.parameters, {}, def()?.parameters ?? []);
        return new WidgetInstance(def, given, `layout:${w.id}/web/${layoutId(k)}`, () => previewStarter(def()!), [], true, true);
    }));
    /** Every level, outermost first, the layout itself last. */
    const levels = $derived([...templates, inst]);
    const last = $derived(levels.length - 1);
    const comps = (i: number): LayoutComponent[] => (i === last ? w.components : (templates[i]?.def?.components ?? []));
    const slots = $derived(levels.map((_, i) => (i === last ? [] : slotsIn(comps(i)))));
    const fills = $derived(levels.map((_, i) => (i < last ? slotFills(childrenOf(comps(i + 1), null), slots[i]) : new Map<string, LayoutComponent[]>())));
    /** Level `i` and those drawn after it, while each has no slots for the next. */
    const after = (i: number): number[] => {
        const out = [i];
        while (out[out.length - 1] < last && !slots[out[out.length - 1]].length) out.push(out[out.length - 1] + 1);
        return out;
    };
    const tdef = $derived(templates.length ? templates[templates.length - 1].def : undefined);
    const nameOf = (key: string) => slots[last - 1]?.find((s) => slotKey(s) === key) ?? key;

    const host: SlotFill = {
        fills: (x) => { const i = levels.indexOf(x); return i >= 0 && i < last; },
        fill,
        pad: (x) => { const i = levels.indexOf(x); return i >= 0 && i < last ? padStyle((id) => levels[i + 1].surface(id)) : ''; }
    };
    setContext(SLOT_FILL, host);

    // In the innermost theme of those that set one, else the site's, as it's published; each
    // level's Background over the one around it, its Padding in their slots.
    const look = $derived(`${pageLook(chainTheme([...templates.map((x) => x.def ?? undefined), w], siteLook(w) ?? w))} ${chainStyle(levels, (i) => slots[i].length > 0)}`);
    setLocalLook(() => look);
    // The innermost level's effects of those that set any (#background-effects).
    const effects = $derived(chainEffects(levels));
    const picture = $derived(chainPicture(levels));

    /** The chain's names for the bar and the right-click, innermost first. */
    const chain = $derived([...templates].reverse().map((x) => ({ key: x.def ? `layout:${x.def.id}` : '', name: x.def?.name ?? '' })).filter((x) => x.key));
    const said = $derived(
        !tdef ? t('Its template is missing, or isn’t a web template: drawn alone')
            : w.type === 'web_template' ? t('Drawn in its parent, “{name}”', { name: chain[0]?.name ?? '' })
            : own ? t('Drawn in its template, “{name}”', { name: chain[0]?.name ?? '' })
            : t('Drawn in its site’s Page Template, “{name}”', { name: chain[0]?.name ?? '' })
    );

    function chose(e: MouseEvent, key: string) {
        if (!edit) return;
        e.stopPropagation();
        onslot(nameOf(key));
        onselect(null, e);
    }

    function menu(e: MouseEvent) {
        if (e.defaultPrevented || !chain.length) return;
        e.preventDefault();
        openContextMenu(e.clientX, e.clientY, chain.map((x, i) => ({
            id: `edit-template-${i}`,
            label: i ? t('Edit “{name}”', { name: x.name }) : t('Edit Template'),
            icon: 'lucide:layout-template',
            onclick: () => onopen(x.key)
        })));
    }

</script>

{#snippet column(list: LayoutComponent[])}
    {#each list as c (c.id)}
        <div class="sc-item" style={sticky((id) => inst.prop(c, id)).join('; ')}><WidgetNode {inst} {c} {edit} {marked} {onselect} {onmenu} /></div>
    {/each}
{/snippet}

<!-- A level's components, those given: the innermost's editable, a template's locked. -->
{#snippet level(i: number, list: LayoutComponent[])}
    {#if i === last}
        {@render column(list)}
    {:else}
        {#each list as c (c.id)}
            <WidgetNode inst={levels[i]} {c} edit={false} marked={none} />
        {/each}
    {/if}
{/snippet}

{#snippet fill(of: WidgetInstance, key: string)}
    {@const i = levels.indexOf(of)}
    {@const list = fills[i]?.get(key) ?? []}
    {#if i + 1 === last}
        <!-- svelte-ignore a11y_click_events_have_key_events -->
        <div class="sc-fill sc-own" class:is-edit={edit} role="presentation" data-slot-fill={key} onclick={(e) => chose(e, key)}>
            {@render column(list)}
            {#if edit && !list.length}
                <div class="sc-empty">{t('The slot “{name}” is empty: click here, then add components to it', { name: nameOf(key) })}</div>
            {/if}
        </div>
    {:else if i >= 0}
        <div class="sc-fill" data-slot-fill={key}>
            {@render level(i + 1, list)}
            {#if !slots[i + 1]?.length && key === bodySlot(slots[i])}
                {#each after(i + 1).slice(1) as j (j)}
                    {@render level(j, childrenOf(comps(j), null))}
                {/each}
            {/if}
        </div>
    {/if}
{/snippet}

<FlowSheet bind:this={sheet} {width} {zoom} {onzoom} {look}
    onclick={(e) => { if (edit) { onslot(null); onselect(null, e); } }}
    ondblclick={(e) => { if (!(e.target as HTMLElement).closest('.sc-own') && chain[0]) onopen(chain[0].key); }}
    oncontextmenu={menu}>
    {#snippet top()}
        <div class="sc-bar win-chrome">
            <span class="sc-said">{said}</span>
            {#if w.type === 'web_template' && tdef && !slots[last - 1]?.length}
                <span class="sc-warn">{t('“{name}” has no slot, so this is drawn after its components', { name: chain[0]?.name ?? '' })}</span>
            {/if}
            {#each chain.slice(1) as x (x.key)}
                <Button size="xs" compact variant="ghost" tooltip={tip('Open this template here to change it; Back returns')} onclick={(e) => { e.stopPropagation(); onopen(x.key); }}>{t('in “{name}”', { name: x.name })}</Button>
            {/each}
            {#if chain[0]}
                <Button size="xs" compact variant="ghost" icon="lucide:layout-template" tooltip={tip('Open the template here to change it; Back returns')} onclick={(e) => { e.stopPropagation(); onopen(chain[0].key); }}>{t('Edit Template')}</Button>
            {/if}
        </div>
    {/snippet}
    {#if effects.length || picture}<SurfaceEffects layers={effects} {picture} flowing />{/if}
    <div class="sc-page">
        {#if tdef}
            <div class="sc-template" class:is-edit={edit}>
                {#each after(0) as j (j)}
                    {#if j < last}{@render level(j, childrenOf(comps(j), null))}{/if}
                {/each}
            </div>
        {/if}
        {#if after(0).includes(last)}
            {@render column(childrenOf(w.components, null))}
        {/if}
    </div>
</FlowSheet>

<style>

    .sc-bar {
        display:         flex;
        flex-wrap:       wrap;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-xs);
        padding:         var(--space-2xs) var(--space-sm);
        background:      var(--colour-bg-surface);
        border-bottom:   var(--border-width-sm) solid var(--colour-border-default);
        color:           var(--colour-text-secondary);
        font-size:       var(--font-size-xs);
    }

    .sc-warn { color: var(--colour-warning); }

    /* As a page that flows is drawn: as tall as the view, growing with what's on it. */
    .sc-page {
        display:        flex;
        flex-direction: column;
        flex:           1 0 auto;
        gap:            var(--space-xs);
    }

    .sc-template {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        pointer-events: none;
    }

    /* Every template's own components are locked and dimmed; their slots, and what the page fills
       its own with, aren't. Only the outermost of each that holds no slot is dimmed, so nothing is
       dimmed twice. */
    .sc-template :global(.wn:not(.wn--slot):not(:has(.wn--slot)):not(.sc-own .wn):not(.wn:not(.wn--slot):not(:has(.wn--slot)) .wn)) {
        opacity: 0.45;
    }

    .sc-template :global(.sc-own) { pointer-events: auto; }

    .sc-fill, .sc-item {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .sc-fill.is-edit {
        min-height:    2.5rem;
        outline:       var(--border-width-sm) dashed color-mix(in srgb, var(--colour-accent) 45%, transparent);
        outline-offset: 2px;
        border-radius: var(--radius-sm);
    }

    .sc-item > :global(.wn) { flex: 1 1 auto; }

    .sc-empty {
        padding: var(--space-sm);
        color:   var(--colour-text-tertiary);
    }

</style>
