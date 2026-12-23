<!-- One fixed-size page of a layout, as Render Layout draws it
     (docs/editors/layout-editor/running-and-rendering.md#rendering): its size in the page's own
     pixels, its Background and effects behind everything, then its Page Template's components
     (docs/editors/layout-editor/pages.md#pages) on the template's own Background and Padding, then
     its own: each at its place (`box`), later ones over earlier ones, and those without a place in
     a column inside the Padding, under them. What's inside a component is laid out as a widget's
     is. A Text's `{page}` and `{pages}` are its number and the count. It's drawn in its layout's
     theme and side, on the theme's ground, and its template's layer in the template's theme, if it
     has one (./page-look.ts). -->
<script lang="ts">

    import { setContext } from 'svelte';
    import { setLocalLook } from '#lib/components/chart-look.svelte.ts';
    import { pageEffects, widgetStyle } from './layout-style.ts';
    import SurfaceEffects from './SurfaceEffects.svelte';
    import { pageLook, templateLook, type Look } from './page-look.ts';
    import { childrenOf, type LayoutComponent, type PageSize, type WidgetInstance } from './layouts.svelte.ts';
    import { PAGE_NUMBER, type PageNumber } from './text.ts';
    import WidgetNode from './WidgetNode.svelte';

    interface Props {
        inst:       WidgetInstance;
        size:       PageSize;
        /** The components on this page, the page's own and what's inside them. */
        components: LayoutComponent[];
        /** Its number, from 1, and how many pages there are. */
        number?:    number;
        count?:     number;
        /** Its Document Template, drawn under it: the template's instance. */
        template?:  WidgetInstance;
        /** Its theme and side, when not its layout's (a site's, docs/library/sites/a-site.md). */
        theme?:     Look;
    }

    let { inst, size, components, number = 1, count = 1, template, theme }: Props = $props();

    setContext<() => PageNumber>(PAGE_NUMBER, () => ({ number, count }));
    // Its charts follow its theme and side, not the window's alone (H70).
    setLocalLook(() => `${look} ${under}`);

    const none: ReadonlySet<string> = new Set();

    // A page's sizes and places are its own pixels, from its top left corner, as print has them.
    const look = $derived(`${pageLook(theme ?? inst.def)} ${widgetStyle((id) => inst.surface(id), true, 'sized')}`);
    const page = $derived(`${look}; width: ${size.w}px; height: ${size.h}px;`);
    const under = $derived(template ? `${templateLook(template.def)} ${widgetStyle((id) => template.surface(id), true, 'sized')}` : '');
    // Its effects over its Background, and its template's over the template's (#background-effects).
    const mine = $derived(pageEffects(inst));
    const theirs = $derived(template ? pageEffects(template) : []);
    const place = (c: LayoutComponent) => (c.box ? `left: ${c.box.x}px; top: ${c.box.y}px; width: ${c.box.w}px; height: ${c.box.h}px` : '');

</script>

{#snippet layer(from: WidgetInstance, list: LayoutComponent[])}
    {@const roots = childrenOf(list, null)}
    {@const flowing = roots.filter((c) => !c.box)}
    {#if flowing.length}
        <div class="pp-flow">
            {#each flowing as c (c.id)}
                <WidgetNode inst={from} {c} edit={false} marked={none} />
            {/each}
        </div>
    {/if}
    {#each roots.filter((c) => c.box) as c (c.id)}
        <div class="pp-box" style={place(c)}>
            <WidgetNode inst={from} {c} edit={false} marked={none} />
        </div>
    {/each}
{/snippet}

<div class="pp" style={page} dir="ltr">
    {#if mine.length}<SurfaceEffects layers={mine} />{/if}
    {#if template?.def}
        <div class="pp-under" style={under}>
            {#if theirs.length}<SurfaceEffects layers={theirs} />{/if}
            {@render layer(template, template.def.components)}
        </div>
    {/if}
    {@render layer(inst, components)}
</div>

<style>

    /* physical: a page is laid out from its top left corner, as print has it. */
    .pp {
        position:   relative;
        isolation:  isolate;
        box-sizing: border-box;
        overflow:   hidden;
        break-after: page;
        background:  var(--colour-bg-base);
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        color:       var(--colour-text-primary);
    }

    .pp:last-child { break-after: auto; }

    /* The template's layer fills the page, under the page's own. */
    .pp-under {
        position:   absolute;
        isolation:  isolate;
        inset:      0;
        box-sizing: border-box;
        font-family: var(--font-family-body);
        color:      var(--colour-text-primary);
    }

    /* Positioned, so the page's own column is drawn over its template's layer. */
    .pp-flow {
        position:       relative;
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .pp-box {
        position:       absolute;
        display:        flex;
        flex-direction: column;
    }

    .pp-box > :global(.wn) { flex: 1 1 auto; }

</style>
