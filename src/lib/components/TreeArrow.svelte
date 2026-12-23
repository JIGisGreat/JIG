<script lang="ts">

    /* The arrow that opens a tree row or a section: pointing right while closed (left under a
       language written right to left), turned down while open. With `ontoggle` it's a button of
       its own beside the row (the Tasks list's subtasks, the File Browser's folders); without,
       the row it's in opens it and it's only drawn (a section's head, a folder row). A row with nothing to open keeps the arrow's space, empty or with a dot
       (`leaf`), so its siblings' icons line up. It's hidden from screen readers: the row says
       whether it's open (`aria-expanded`), so the arrow isn't in its name. */

    import Icon from './Icon.svelte';

    interface Props {
        open:        boolean;
        /** Nothing to open: the space only, or a dot in it. */
        leaf?:       boolean | 'dot';
        /** Makes it a button that opens and closes the row, without selecting or opening it; given
            the click, for Shift's whole branch. */
        ontoggle?:   (e: MouseEvent) => void;
        /** The icon's size; the arrow is as wide unless `box` says otherwise. */
        size?:       string;
        box?:        string;
        /** A clearer arrow for a list of rows (the Pages tree): the text's own colour, not the faint one. */
        strong?:     boolean;
        tooltip?:    string;
    }

    let { open, leaf = false, ontoggle, size = '0.8rem', box, strong = false, tooltip }: Props = $props();

</script>

{#if leaf}
    <div class="ta" style="--ta-size: {size}; --ta-box: {box ?? size};" aria-hidden="true">
        {#if leaf === 'dot'}<Icon icon="lucide:dot" {size} colour="currentColor" />{/if}
    </div>
{:else if ontoggle}
    <button
        type="button"
        class="ta ta-button"
        class:is-open={open}
        class:is-strong={strong}
        style="--ta-size: {size}; --ta-box: {box ?? size};"
        tabindex="-1"
        aria-hidden="true"
        data-tooltip={tooltip}
        onclick={(e) => { e.stopPropagation(); ontoggle(e); }}
        ondblclick={(e) => e.stopPropagation()}
    >
        <Icon icon="lucide:chevron-right" {size} colour="currentColor" />
    </button>
{:else}
    <div class="ta" class:is-open={open} style="--ta-size: {size}; --ta-box: {box ?? size};" aria-hidden="true">
        <Icon icon="lucide:chevron-right" {size} colour="currentColor" />
    </div>
{/if}

<style>

    .ta {
        display:         flex;
        align-items:     center;
        justify-content: center;
        flex-shrink:     0;
        width:           var(--ta-box);
        height:          var(--ta-box);
        min-height:      var(--ta-size);
    }

    .ta :global(svg) {
        transition: rotate var(--duration-fast) var(--ease-out);
    }

    .ta.is-open :global(svg) { rotate: 90deg; }

    /* The arrow is mirrored under a language written right to left (`Icon`), pointing left, so
       it turns the other way to point down. */
    .ta.is-open :global(svg:dir(rtl)) { rotate: -90deg; }

    .ta-button {
        padding:       0;
        border:        none;
        border-radius: var(--radius-sm);
        background:    none;
        color:         var(--colour-text-tertiary);
        font:          inherit;
        cursor:        pointer;
    }

    .ta-button.is-strong       { color: var(--colour-text-secondary); }
    .ta-button:hover         { color: var(--colour-text-primary); }
    .ta-button:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }

</style>
