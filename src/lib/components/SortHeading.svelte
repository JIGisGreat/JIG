<!-- A column's heading that sorts by it: a button with an arrow on the column sorted by, pointing
     up for ascending and down for descending. Table's and ListView's headings. -->
<script lang="ts">

    import Icon from './Icon.svelte';

    interface Props {
        label:    string;
        /** The column the rows are sorted by, which way; null when it isn't. */
        sorted?:  'asc' | 'desc' | null;
        /** Where the label sits in the heading, to line up with its column's values. */
        align?:   'left' | 'center' | 'right';
        tooltip?: string;
        /** The whole heading sorts, not only its label: the button's hit area covers its
            nearest positioned box (Table's heading, whose edge stays above it). */
        cover?:   boolean;
        onclick:  () => void;
    }

    let {
        label,
        sorted  = null,
        align   = 'left',
        tooltip,
        cover   = false,
        onclick,
    }: Props = $props();

</script>

<button
    type="button"
    class="sh"
    class:is-sorted={!!sorted}
    class:is-right={align === 'right'}
    class:is-center={align === 'center'}
    class:is-cover={cover}
    data-tooltip={tooltip}
    {onclick}
>
    <div class="sh-label">{label}</div>
    {#if sorted}
        <Icon icon={sorted === 'desc' ? 'lucide:arrow-down' : 'lucide:arrow-up'} size="0.85em" colour="currentColor" />
    {/if}
</button>

<style>

    .sh {
        display:     inline-flex;
        align-items: center;
        gap:         var(--space-3xs);
        max-width:   100%;
        padding:     0;
        border:      none;
        background:  none;
        font:        inherit;
        color:       inherit;
        cursor:      pointer;
        white-space: nowrap;
    }

    /* Too narrow, the label is cut at its end with an ellipsis, never from its start. */
    .sh-label { min-width: 0; overflow: hidden; text-overflow: ellipsis; }

    /* The arrow goes on the side away from the values, so the label stays over them. */
    .sh.is-right  { flex-direction: row-reverse; }
    .sh.is-center { justify-content: center; }

    .sh.is-cover::after {
        content:  '';
        position: absolute;
        inset:    0;
    }

    .sh:hover,
    .sh.is-sorted { color: var(--colour-text-primary); }
    .sh:focus-visible { box-shadow: var(--shadow-focus-ring); border-radius: var(--radius-sm); outline: none; }

</style>
