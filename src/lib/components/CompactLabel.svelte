<!-- A compact control's label beside it, on the left of its row, in the compact label's colour and
     cut short with an ellipsis: what every compact control with its label in its row shows (all
     but TextArea, whose label sits above it). A `<label>` for an
     input given `for`, otherwise a span (valid inside a button), named by `id` for a group's
     `aria-labelledby`. -->
<script lang="ts">

    interface Props {
        text: string;
        /** The input it names, which makes it a `<label>`. */
        for?: string;
        id?:  string;
        /** Takes the row's free space, the control pushed right; otherwise at most `max` wide. */
        fill?: boolean;
        max?:  '40%' | '50%';
    }

    let { text, for: input, id, fill = false, max = '40%' }: Props = $props();

</script>

{#if input}
    <label class="compact-label" class:is-fill={fill} for={input} {id} style:--cl-max={max}>{text}</label>
{:else}
    <span class="compact-label" class:is-fill={fill} {id} style:--cl-max={max}>{text}</span>
{/if}

<style>

    .compact-label {
        display:       block;
        flex-shrink:   0;
        max-width:     var(--cl-max);
        padding:       0;
        overflow:      hidden;
        color:         var(--control-compact-label);
        font-size:     inherit;
        font-weight:   var(--font-weight-regular);
        line-height:   var(--font-leading-none);
        text-align:    start;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .compact-label.is-fill {
        flex:      1;
        min-width: 0;
        max-width: none;
    }

</style>
