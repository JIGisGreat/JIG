<!-- What an area corner drag will do (area-drag.svelte.ts): the split line, the part of an
     area a join will close (darkened, with an arrow from the area that grows; what's trimmed
     off isn't), the two areas a swap trades, or the window an area taken out onto a canvas
     becomes, its place darkened. -->
<script lang="ts">

    import Icon from '#lib/components/Icon.svelte';
    import { areaDrag, type Box } from './area-drag.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    const style = (b: Box) => `left: ${b.left}px; top: ${b.top}px; width: ${b.width}px; height: ${b.height}px;`;

    /** The arrow points from the source into the target. */
    const arrow = $derived.by(() => {
        const s = areaDrag.keepBox ?? areaDrag.sourceBox;
        const t = areaDrag.takeBox ?? areaDrag.targetBox;
        if (!s || !t) return 'lucide:arrow-right';
        const dx = t.left + t.width / 2 - (s.left + s.width / 2);
        const dy = t.top + t.height / 2 - (s.top + s.height / 2);
        if (Math.abs(dx) > Math.abs(dy)) return dx > 0 ? 'lucide:arrow-right' : 'lucide:arrow-left';
        return dy > 0 ? 'lucide:arrow-down' : 'lucide:arrow-up';
    });

</script>

{#if areaDrag.active && areaDrag.sourceBox}
    {@const s = areaDrag.sourceBox}
    <div class="ado" aria-hidden="true">
        {#if areaDrag.mode === 'split'}
            {#if areaDrag.dir === 'row'}
                <div class="ado-line ado-line--v" style="left: {s.left + s.width * areaDrag.ratio}px; top: {s.top}px; height: {s.height}px;"></div>
            {:else}
                <div class="ado-line ado-line--h" style="top: {s.top + s.height * areaDrag.ratio}px; left: {s.left}px; width: {s.width}px;"></div>
            {/if}
        {:else if areaDrag.mode === 'join' && areaDrag.keepBox && areaDrag.takeBox}
            <div class="ado-box ado-box--keep" style={style(areaDrag.keepBox)}></div>
            <div class="ado-box ado-box--close" style={style(areaDrag.takeBox)}>
                <div class="ado-badge"><Icon icon={arrow} size="2.5rem" colour="currentColor" /></div>
            </div>
        {:else if areaDrag.mode === 'swap' && areaDrag.targetBox}
            <div class="ado-box ado-box--swap" style={style(s)}><Icon icon="lucide:arrow-left-right" size="2.5rem" colour="currentColor" /></div>
            <div class="ado-box ado-box--swap" style={style(areaDrag.targetBox)}><Icon icon="lucide:arrow-left-right" size="2.5rem" colour="currentColor" /></div>
        {:else if areaDrag.mode === 'detach' && areaDrag.ghost}
            <div class="ado-box ado-box--close" style={style(s)}></div>
            <div class="ado-box ado-box--swap" style={style(areaDrag.ghost)}><Icon icon="lucide:app-window" size="2.5rem" colour="currentColor" /></div>
        {:else if areaDrag.mode === 'blocked' && areaDrag.targetBox}
            <div class="ado-box ado-box--blocked" style={style(areaDrag.targetBox)}>
                <div class="ado-note">{t("These areas can't be joined")}</div>
            </div>
        {/if}
    </div>
{/if}

<style>

    .ado {
        position:       fixed;
        inset:          0;
        z-index:        var(--z-overlay);
        pointer-events: none;
        font-family:    var(--font-family-body);
    }

    .ado-box {
        position:        fixed;
        display:         flex;
        align-items:     center;
        justify-content: center;
        border-radius:   var(--window-area-radius);
    }

    .ado-box--keep  { box-shadow: inset 0 0 0 2px var(--colour-primary); }

    /* The area that closes: dimmed, with an arrow from the one that grows (Blender). */
    .ado-box--close {
        background: color-mix(in srgb, black 60%, transparent);
        box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--colour-primary) 50%, transparent);
    }

    .ado-badge {
        display:       flex;
        padding:       var(--space-sm);
        border-radius: 50%;
        background:    var(--colour-primary);
        color:         white;
        box-shadow:    var(--shadow-md);
    }

    .ado-box--swap {
        background: color-mix(in srgb, var(--colour-primary) 15%, transparent);
        box-shadow: inset 0 0 0 2px var(--colour-primary);
        color:      var(--colour-primary);
    }

    .ado-box--blocked {
        background: color-mix(in srgb, var(--colour-feedback-error) 12%, transparent);
    }

    .ado-note {
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        background:    var(--colour-bg-surface);
        color:         var(--colour-text-secondary);
        font-size:     var(--font-size-xs);
    }

    .ado-line {
        position:   fixed;
        background: var(--colour-primary);
    }

    .ado-line--v { width: 2px; margin-inline-start: -1px; }
    .ado-line--h { height: 2px; margin-top: -1px; }

</style>
