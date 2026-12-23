<!-- What a sidebar hidden for its area's size leaves (docs/editors/window/toolbar-and-sidebar.md,
     `region-fit.svelte.ts`): a thin strip at the area's edge whose button shows it over the body,
     as N over the area does, rather than closing what can't be seen. Caught before the editor's
     own N, which closes it once it's shown. A direct child of the body's flex row, as the sidebar. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { overlayOpen } from '#lib/utils/overlay_open.ts';
    import { layout, type AreaLeaf } from './layout.svelte.ts';
    import { typing } from './undo.svelte.ts';

    interface Props {
        area:    AreaLeaf;
        /** Toolbar and sidebar swapped: the hint is first in the row. */
        swapped: boolean;
        /** The sidebar is at the area's left. */
        atLeft:  boolean;
        onshow:  () => void;
    }

    let { area, swapped, atLeft, onshow }: Props = $props();

    $effect(() => {
        const key = (e: KeyboardEvent) => {
            if (e.key.toLowerCase() !== 'n' || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
            if (layout.hovered !== area.id || typing(e) || overlayOpen()) return;
            e.preventDefault();
            e.stopImmediatePropagation();
            onshow();
        };
        window.addEventListener('keydown', key, true);
        return () => window.removeEventListener('keydown', key, true);
    });

</script>

<div class="esb-hint" class:is-swapped={swapped}>
    <Button variant="ghost" size="xs" icon={atLeft ? 'lucide:panel-left-open' : 'lucide:panel-right-open'}
        aria_label={t('Show the sidebar (N)')}
        tooltip={tip('The sidebar is hidden: the area is too narrow for it. Show it over the editor (N), or widen the area.')}
        onclick={onshow} />
</div>

<style>

    .esb-hint {
        display:             flex;
        flex-shrink:         0;
        align-items:         flex-start;
        padding:             var(--space-2xs) 0;
        border-inline-start: var(--border-width-sm) solid var(--colour-border-default);
        background:          var(--colour-bg-surface);
    }

    .esb-hint.is-swapped {
        order:               -1;
        border-inline-start: none;
        border-inline-end:   var(--border-width-sm) solid var(--colour-border-default);
    }

</style>
