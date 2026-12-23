<script lang="ts">

    import type { Snippet } from 'svelte';

    interface Props {
        title:    string;
        count?:   number;
        colour?:  string;
        /** The drag data type cards carry (KanbanCard's `drag_type`); other drags are ignored. */
        drag_type?: string;
        /** Dense UIs: narrower, with smaller type and spacing. */
        compact?: boolean;
        ondrop?:  (card_id: string) => void;
        children?: Snippet;
    }

    let {
        title,
        count,
        colour    = 'var(--colour-accent)',
        drag_type = 'text/plain',
        compact   = false,
        ondrop,
        children,
    }: Props = $props();

    let drag_over = $state(false);

    function handle_dragover(e: DragEvent) {
        if (!e.dataTransfer?.types.includes(drag_type)) return;
        e.preventDefault();
        drag_over = true;
    }

    function handle_dragleave() {
        drag_over = false;
    }

    function handle_drop(e: DragEvent) {
        e.preventDefault();
        drag_over = false;
        const id = e.dataTransfer?.getData(drag_type);
        if (id) ondrop?.(id);
    }

</script>

<div
    class="kk-root"
    class:kk-over={drag_over}
    class:kk-compact={compact}
    ondragover={handle_dragover}
    ondragleave={handle_dragleave}
    ondrop={handle_drop}
    role="list"
    aria-label={title}
>
    <div class="kk-header" style="--kk-colour: {colour};">
        <div class="kk-indicator"></div>
        <div class="kk-title">{title}</div>
        {#if count !== undefined}
            <div class="kk-count">{count}</div>
        {/if}
    </div>

    <div class="kk-cards">
        {@render children?.()}
    </div>
</div>

<style>

    .kk-root {
        display:        flex;
        flex-direction: column;
        width:          18rem;
        flex-shrink:    0;
        background:     var(--colour-bg-base);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-xl);
        overflow:       hidden;
        transition:     border-color  var(--duration-fast) var(--ease-out),
                        background    var(--duration-fast) var(--ease-out);
    }

    .kk-over {
        border-color: var(--colour-accent);
        background:   color-mix(in srgb, var(--colour-accent) 5%, var(--colour-bg-base));
    }

    .kk-header {
        display:      flex;
        align-items:  center;
        gap:          var(--space-sm);
        padding:      var(--space-sm) var(--space-md);
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
        flex-shrink:  0;
    }

    .kk-indicator {
        width:         0.5rem;
        height:        0.5rem;
        border-radius: var(--radius-circle);
        background:    var(--kk-colour);
        flex-shrink:   0;
    }

    .kk-title {
        flex:        1;
        margin:      0;
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

    .kk-count {
        font-size:            var(--font-size-xs);
        color:                var(--colour-text-secondary);
        font-variant-numeric: tabular-nums;
    }

    .kk-compact {
        width:         auto;
        min-width:     11rem;
        flex:          1 1 0;
        border-radius: var(--radius-lg);
    }

    .kk-compact .kk-header {
        gap:     var(--space-xs);
        padding: var(--space-2xs) var(--space-sm);
    }

    .kk-compact .kk-title { font-size: var(--font-size-xs); }

    .kk-compact .kk-cards {
        gap:        var(--space-2xs);
        padding:    var(--space-xs);
        min-height: 3rem;
    }

    .kk-cards {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding:        var(--space-sm);
        overflow-y:     auto;
        flex:           1;
        min-height:     6rem;
    }

</style>
