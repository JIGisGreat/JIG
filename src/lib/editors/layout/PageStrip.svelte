<!-- A Layout's strip of pages under the canvas
     (docs/editors/layout-editor/pages.md#the-page-strip), as Canva's and PowerPoint's: each page
     small, as Render Layout draws it (./PrintPage.svelte), over its Document Template, drawn once
     it's scrolled into view. Clicking one shows it; dragged, it moves; its right-click adds a page
     after it, duplicates, deletes or moves it and sets its template (./page-menu.ts, the header's
     Page menu too); + adds a page after the one shown. Each change is an undo step
     (./page-edits.ts). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import { dragLabel } from '#lib/utils/drag_image.ts';
    import { page_rtl } from '#lib/utils/popup_style.ts';
    import PrintPage from './PrintPage.svelte';
    import { addPage, movePage } from './page-edits.ts';
    import { pageItems } from './page-menu.ts';
    import type { LayoutInfo, WidgetInstance } from './layouts.svelte.ts';

    interface Props {
        /** The Layout, its pages. */
        w:         LayoutInfo;
        inst:      WidgetInstance;
        /** Each Document Template's instance, by key. */
        templates: Record<string, WidgetInstance>;
        /** The page shown. */
        current:   string | null;
        onshow:    (id: string) => void;
    }

    let { w, inst, templates, current, onshow }: Props = $props();

    const PAGE_DRAG_TYPE = 'application/x-jig-page';

    let thumbH = $state(0);
    const size = $derived(w.page ?? { w: 1280, h: 720 });
    const scale = $derived(thumbH ? thumbH / size.h : 0);

    // Drawn once seen: a long Layout's pages off to the side cost nothing.
    let seen = $state<Record<string, boolean>>({});
    const watch = (id: string) => (el: HTMLElement) => {
        const io = new IntersectionObserver((got) => {
            if (got.some((e) => e.isIntersecting)) {
                seen[id] = true;
                io.disconnect();
            }
        });
        io.observe(el);
        return () => io.disconnect();
    };

    // Keep the page shown in view as it changes.
    let list = $state<HTMLDivElement>();
    $effect(() => {
        const id = current;
        list?.querySelector(`[data-page="${CSS.escape(id ?? '')}"]`)?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    });

    const show = (id: string | null) => id && onshow(id);

    function menu(e: MouseEvent, id: string) {
        e.preventDefault();
        e.stopPropagation();
        onshow(id);
        openContextMenu(e.clientX, e.clientY, pageItems(w, id, current, onshow), t('Page'));
    }

    // ── Dragged into order ───────────────────────────────────────────────────

    let dragging = $state<string | null>(null);
    let over = $state<{ id: string; after: boolean } | null>(null);

    function start(e: DragEvent, id: string, n: number) {
        if (!e.dataTransfer) return;
        e.dataTransfer.setData(PAGE_DRAG_TYPE, id);
        e.dataTransfer.effectAllowed = 'move';
        dragLabel(e, t('Page {n}', { n }));
        dragging = id;
    }

    function hover(e: DragEvent, id: string) {
        if (!dragging || !e.dataTransfer?.types.includes(PAGE_DRAG_TYPE)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';
        const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
        // The line's end is the right, or the left in a language written right to left.
        const past = e.clientX > r.left + r.width / 2;
        over = { id, after: page_rtl() ? !past : past };
    }

    function drop(e: DragEvent) {
        e.preventDefault();
        const id = e.dataTransfer?.getData(PAGE_DRAG_TYPE);
        const at = over;
        end();
        if (!id || !at) return;
        const i = w.pages.findIndex((p) => p.id === at.id);
        const before = at.after ? (w.pages[i + 1]?.id ?? null) : at.id;
        movePage(w, id, before);
    }

    function end() {
        dragging = null;
        over = null;
    }

</script>

<div class="ps win-chrome" role="toolbar" aria-label={t('Pages')}>
    <div class="ps-list" role="list" bind:this={list}>
        {#each w.pages as p, i (p.id)}
            <div
                class="ps-item"
                class:is-before={over?.id === p.id && !over.after}
                class:is-after={over?.id === p.id && over.after}
                class:is-dragged={dragging === p.id}
                data-page={p.id}
                role="listitem"
                draggable="true"
                ondragstart={(e) => start(e, p.id, i + 1)}
                ondragover={(e) => hover(e, p.id)}
                ondragleave={() => over?.id === p.id && (over = null)}
                ondrop={drop}
                ondragend={end}
                oncontextmenu={(e) => menu(e, p.id)}
            >
                <button
                    class="ps-thumb"
                    class:is-current={p.id === current}
                    style:aspect-ratio="{size.w} / {size.h}"
                    aria-label={t('Page {n}', { n: i + 1 })}
                    aria-current={p.id === current ? 'page' : undefined}
                    bind:clientHeight={thumbH}
                    onclick={() => onshow(p.id)}
                    {@attach watch(p.id)}
                >
                    {#if seen[p.id] && scale}
                        <div class="ps-draw" style="transform: scale({scale})" inert>
                            <PrintPage {inst} {size} components={p.components} number={i + 1} count={w.pages.length} template={p.template ? templates[p.template] : undefined} />
                        </div>
                    {/if}
                </button>
                <div class="ps-number">{i + 1}</div>
            </div>
        {/each}
    </div>
    <Button size="sm" variant="ghost" icon="lucide:plus" aria_label={t('Add Page')} tooltip={tip('Add a page after the one shown')} onclick={() => show(addPage(w, current ?? w.pages.at(-1)?.id ?? null))} />
</div>

<style>

    .ps {
        flex:        none;
        display:     flex;
        align-items: center;
        padding-inline-end: var(--space-xs);
        border-top:  var(--border-width-sm) solid var(--colour-border-default);
        background:  var(--colour-bg-surface);
    }

    .ps-list {
        flex:        1;
        min-width:   0;
        display:     flex;
        align-items: center;
        gap:         var(--space-sm);
        padding:     var(--space-xs) var(--space-sm);
        overflow-x:  auto;
        overflow-y:  hidden;
    }

    .ps-item {
        position:       relative;
        flex:           none;
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-3xs);
    }

    .ps-item.is-dragged { opacity: 0.5; }

    /* Where a dragged page goes: a line at this one's start or end. */
    .ps-item.is-before::before, .ps-item.is-after::after {
        content:          '';
        position:         absolute;
        inset-block:      0;
        width:            0.125rem;
        background:       var(--colour-accent);
    }

    .ps-item.is-before::before { inset-inline-start: calc(-1 * var(--space-sm) / 2 - 0.0625rem); }
    .ps-item.is-after::after   { inset-inline-end:   calc(-1 * var(--space-sm) / 2 - 0.0625rem); }

    .ps-thumb {
        position:      relative;
        flex:          none;
        box-sizing:    content-box;
        height:        4.75rem;
        padding:       0;
        overflow:      hidden;
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-xs);
        background:    var(--colour-bg-surface);
        cursor:        pointer;
    }

    .ps-thumb.is-current {
        outline:        var(--border-width-md) solid var(--colour-accent);
        outline-offset: 0.0625rem;
    }

    .ps-thumb:focus-visible { box-shadow: var(--shadow-focus-ring); }

    /* physical: the page is drawn from its top left corner, as print has it. */
    .ps-draw {
        position:         absolute;
        top:              0;
        left:             0; /* physical: as the page is drawn */
        transform-origin: top left;
        pointer-events:   none;
    }

    .ps-number {
        color:     var(--colour-text-secondary);
        font-size: var(--font-size-2xs);
    }

</style>
