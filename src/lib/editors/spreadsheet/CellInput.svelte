<!-- A cell being edited in place (docs/editors/spreadsheet.md#editing), as in LibreOffice Calc: over
     the cell, at least as wide, growing with what's typed. Enter sets it and goes down, Tab across
     (Shift the other way), Esc leaves it as it was, and clicking elsewhere sets it; begun by typing,
     an arrow sets it and moves, begun by F2 or a double-click, the arrows move in the text. -->
<script lang="ts">

    import TextField from '#lib/components/TextField.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { enter } from './sheet-edits.ts';
    import type { SheetView } from './sheet-view.svelte.ts';

    interface Props {
        view:   SheetView;
        x:      number;
        y:      number;
        width:  number;
    }

    let { view, x, y, width }: Props = $props();

    const editing = $derived(view.editing);

    /** Focus the field, the caret after what's in it. */
    function focus(box: HTMLDivElement) {
        const input = box.querySelector('input');
        input?.focus();
        input?.setSelectionRange(input.value.length, input.value.length);
    }

    /** Set what's typed, then move `dr` rows and `dc` columns. */
    function finish(dr = 0, dc = 0) {
        const e = view.editing;
        if (!e) return;
        view.editing = null;
        void enter(view, e.r, e.c, e.text);
        if (dr || dc) view.move(dr, dc);
    }

    const ARROWS: Record<string, [number, number]> = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] };

    function keydown(e: KeyboardEvent) {
        const go = ARROWS[e.key];
        if (e.key === 'Enter' && !e.altKey) finish(e.shiftKey ? -1 : 1, 0);
        else if (e.key === 'Tab') finish(0, e.shiftKey ? -1 : 1);
        else if (e.key === 'Escape') view.editing = null;
        else if (go && view.editing?.replacing) finish(...go);
        else return;
        e.preventDefault();
        e.stopPropagation();
    }

</script>

{#if editing}
    <div
        class="ci"
        style:inset-inline-start="{x}px"
        style:inset-block-start="{y}px"
        style:min-width="{width}px"
        style:width="calc({editing.text.length + 2}ch + var(--space-xs))"
        translate="no"
        {@attach focus}
    >
        <TextField
            compact
            aria_label={t('Cell')}
            value={editing.text}
            oninput={(e) => view.editing && (view.editing.text = (e.currentTarget as HTMLInputElement).value)}
            onkeydown={keydown}
            onblur={() => finish()}
        />
    </div>
{/if}

<style>

    .ci {
        position:   absolute;
        z-index:    var(--z-raised);
        max-width:  40rem;
        box-shadow: var(--shadow-md);
        --control-compact-bg: var(--colour-bg-base);
        --control-compact-radius: 0;
    }

</style>
