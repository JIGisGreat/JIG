<!-- The Spreadsheet editor's formula bar (docs/editors/spreadsheet.md#layout), as LibreOffice
     Calc's: the Name Box, the selected cell's name, where typing another (B12) and Enter goes to
     it; and the cell's contents, a formula as written, else its value, where what's typed and
     Enter or leaving it sets the cell, Esc leaving it as it was. While the cell's edited in place, it shows
     what's typed there. -->
<script lang="ts">

    import TextField from '#lib/components/TextField.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { changes, enter } from './sheet-edits.ts';
    import { editCell } from './sheet-menus.ts';
    import { cellName, parseCell } from './cells.ts';
    import { shown } from './sheets.svelte.ts';
    import type { SheetView } from './sheet-view.svelte.ts';

    interface Props {
        view: SheetView;
    }

    let { view }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = view.space;

    const here = $derived(cellName(space.cell[0], space.cell[1]));
    const contents = $derived.by(() => {
        void view.drawn;
        const [r, c] = space.cell;
        return view.formula(r, c) ?? shown(view.value(r, c));
    });
    const editable = $derived(changes(space.path));

    // What's typed in Contents, until Enter, Esc or leaving it.
    let writing = $state<string | null>(null);

    function contents_key(e: KeyboardEvent) {
        const field = e.currentTarget as HTMLInputElement;
        if (e.key === 'Escape') writing = null;
        else if (e.key === 'Enter') {
            const [r, c] = space.cell;
            if (writing !== null) void enter(view, r, c, writing);
            writing = null;
            view.move(e.shiftKey ? -1 : 1, 0);
        } else return;
        e.preventDefault();
        field.blur();
    }

    /** Leaving it sets what's typed, as leaving a cell edited in place does. */
    function leave() {
        if (writing === null) return;
        const [r, c] = space.cell;
        void enter(view, r, c, writing);
        writing = null;
    }

    /** Begin with the cell's contents as written, not as shown (a number's every digit). */
    function contents_focus() {
        if (!editable || writing !== null) return;
        editCell(view);
        writing = view.editing?.text ?? '';
        view.editing = null;
    }

    // What's typed in the Name Box, until Enter or leaving it.
    let typed = $state<string | null>(null);

    function keydown(e: KeyboardEvent) {
        if (e.key === 'Escape') {
            typed = null;
            (e.currentTarget as HTMLInputElement).blur();
        }
        if (e.key !== 'Enter') return;
        const found = parseCell(typed ?? here);
        if (found) view.go(...found);
        typed = null;
        (e.currentTarget as HTMLInputElement).blur();
    }

</script>

<div class="fb">
    <div class="fb-name" data-tooltip={tip('The selected cell: type another, B12, and press Enter to go to it')}>
        <TextField
            compact
            aria_label={t('Name Box')}
            value={typed ?? here}
            oninput={(e) => (typed = (e.currentTarget as HTMLInputElement).value)}
            onblur={() => (typed = null)}
            onkeydown={keydown}
        />
    </div>
    <Icon icon="lucide:sigma" size="0.875rem" colour="var(--colour-text-tertiary)" />
    <div class="fb-contents" translate="no">
        <TextField
            compact
            readonly={!editable}
            aria_label={t('Contents')}
            value={view.editing?.text ?? writing ?? contents}
            onfocus={contents_focus}
            oninput={(e) => (writing = (e.currentTarget as HTMLInputElement).value)}
            onblur={leave}
            onkeydown={contents_key}
        />
    </div>
</div>

<style>

    .fb {
        display:          flex;
        align-items:      center;
        gap:              var(--space-xs);
        padding:          var(--space-xs);
        border-block-end: var(--border-width-sm) solid var(--colour-border-default);
    }

    /* Sunk, as the page-wide forms' fields are: the field's own surface and outline, since the
       compact fields' fill is the window's own colour here and would not show. */
    .fb-name :global(.field-wrap),
    .fb-contents :global(.field-wrap) {
        background: var(--colour-field-inner);
        box-shadow: inset 0 0 0 var(--border-width-sm) var(--colour-field-outline);
    }

    .fb-name     { flex: 0 0 7rem; }
    .fb-contents { flex: 1; min-width: 0; }

</style>
