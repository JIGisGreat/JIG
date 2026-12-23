<!-- The Component tab's Place, for a component on a fixed-size page itself
     (docs/editors/layout-editor/pages.md#placing-on-a-page): its X, Y, Width and Height in the
     page's pixels, typed or dragged (one undo step once they settle), Align, to the page, and Flow,
     which takes its place away; one that flows is placed by Place on the Page. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import { ALIGN_NAMES } from '#lib/app/canvas/align.svelte.ts';
    import { MAX_PAGE, type Align } from './page-geometry.ts';
    import { alignComponents, flowComponents, placeBoxes, placeComponents } from './place-edits.ts';
    import type { LayoutComponent, LayoutInfo } from './layouts.svelte.ts';

    interface Props {
        widget: LayoutInfo;
        c:      LayoutComponent;
    }

    let { widget, c }: Props = $props();

    function set(k: 'x' | 'y' | 'w' | 'h', v: number) {
        if (!c.box) return;
        const n = k === 'w' || k === 'h' ? Math.max(1, Math.min(MAX_PAGE, v)) : Math.max(-MAX_PAGE, Math.min(MAX_PAGE, v));
        void placeBoxes(widget, { [c.id]: { ...c.box, [k]: n } }, t('Change Place'), true);
    }

    const placeIt = () => void placeComponents(widget, [c.id]);

    const ALIGN: { how: Align; icon: string }[] = [
        { how: 'left', icon: 'lucide:align-start-vertical' },
        { how: 'centre', icon: 'lucide:align-center-vertical' },
        { how: 'right', icon: 'lucide:align-end-vertical' },
        { how: 'top', icon: 'lucide:align-start-horizontal' },
        { how: 'middle', icon: 'lucide:align-center-horizontal' },
        { how: 'bottom', icon: 'lucide:align-end-horizontal' }
    ];

</script>

<div class="pl">
    <div class="pl-section">{t('Place')}</div>
    {#if c.box}
        <div class="pl-grid">
            <NumberField compact integer label={t('X')} soft_min={0} soft_max={widget.page?.w ?? 1000} value={c.box.x} onchange={(v) => set('x', v)} />
            <NumberField compact integer label={t('Y')} soft_min={0} soft_max={widget.page?.h ?? 1000} value={c.box.y} onchange={(v) => set('y', v)} />
            <NumberField compact integer label={t('Width')} min={1} soft_max={widget.page?.w ?? 1000} value={c.box.w} onchange={(v) => set('w', v)} />
            <NumberField compact integer label={t('Height')} min={1} soft_max={widget.page?.h ?? 1000} value={c.box.h} onchange={(v) => set('h', v)} />
        </div>
        <div class="pl-align" role="group" aria-label={t('Align with the page')}>
            {#each ALIGN as a (a.how)}
                <Button size="xs" compact variant="ghost" icon={a.icon} tooltip={tip('{align}, with the page', { align: ALIGN_NAMES[a.how]() })} onclick={() => alignComponents(widget, [c.id], a.how)} />
            {/each}
        </div>
        <div><Button size="xs" compact variant="ghost" icon="lucide:arrow-down-to-line" tooltip={tip('Take its place away, so it flows in the page’s column under what has one')} onclick={() => void flowComponents(widget, [c.id])}>{t('Flow in the Column')}</Button></div>
    {:else}
        <div class="pl-muted">{t('It flows in the page’s column, under what has a place. Drag it on the page, or place it.')}</div>
        <div><Button size="xs" compact variant="ghost" icon="lucide:move" onclick={placeIt}>{t('Place on the Page')}</Button></div>
    {/if}
</div>

<style>

    .pl {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .pl-section {
        margin-top:  var(--space-xs);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .pl-muted { color: var(--colour-text-tertiary); }

    .pl-grid {
        display:               grid;
        grid-template-columns: 1fr 1fr;
        gap:                   var(--space-2xs);
    }

    .pl-align {
        display: flex;
        gap:     var(--space-3xs, 0.125rem);
    }

</style>
