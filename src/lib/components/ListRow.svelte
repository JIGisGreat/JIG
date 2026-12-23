<!-- One row of a ListView: its icon, then a ListCell for the name and each shown column. Anything
     else given (role, handlers, draggable, data attributes) goes on the row. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import type { HTMLAttributes } from 'svelte/elements';

    interface Props extends HTMLAttributes<HTMLDivElement> {
        selected?: boolean;
        /** Something dragged over it would drop into it, or before or after it (a line along its
            top or bottom, a list that reorders). */
        drop?:     boolean | 'before' | 'after';
        /** Drawn faded: hidden, or cut and waiting to be pasted. */
        dim?:      number;
        /** The grab cursor, for rows that are dragged somewhere to be used. */
        grab?:     boolean;
        /** The heading row; ListView's own. */
        head?:     boolean;
        children:  Snippet;
    }

    let {
        selected = false,
        drop     = false,
        dim,
        grab     = false,
        head     = false,
        children,
        ...rest
    }: Props = $props();

</script>

<div
    {...rest}
    class="lr"
    class:is-selected={selected}
    class:is-drop={drop === true}
    class:is-drop-before={drop === 'before'}
    class:is-drop-after={drop === 'after'}
    class:is-grab={grab}
    class:is-head={head}
    style:opacity={dim}
>
    {@render children()}
</div>

<style>

    .lr {
        display:               grid;
        grid-template-columns: subgrid;
        grid-column:           1 / -1;
        align-items:           center;
        min-height:            1.6rem;
        padding:               0 var(--lv-pad);
        border-radius:         calc(var(--radius-sm) * var(--list-item-roundness));
        background:            var(--colour-list-item-inner);
        color:                 var(--colour-list-item-text);
        cursor:                default;
        user-select:           none;
    }

    .lr:not(.is-head):hover { background: var(--colour-state-hover); }
    .lr:focus-visible       { box-shadow: var(--shadow-focus-ring); outline: none; }

    .lr.is-grab        { cursor: grab; }
    .lr.is-grab:active { cursor: grabbing; }

    .lr.is-selected,
    .lr.is-selected:hover { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }

    .lr.is-drop        { box-shadow: inset 0 0 0 var(--border-width-md) var(--colour-primary); }
    .lr.is-drop-before { box-shadow: inset 0 var(--border-width-md) 0 var(--colour-primary); }
    .lr.is-drop-after  { box-shadow: inset 0 calc(-1 * var(--border-width-md)) 0 var(--colour-primary); }

    .lr.is-head {
        position:      sticky;
        top:           calc(-1 * var(--lv-inset));
        z-index:       var(--z-raised);
        background:    var(--colour-bg-base);
        color:         var(--colour-text-tertiary);
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
        border-radius: 0;
    }

</style>
