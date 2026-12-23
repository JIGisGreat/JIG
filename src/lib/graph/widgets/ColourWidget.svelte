<!-- Colour socket: a swatch filling the row after its name, as Blender's, that opens the design
     system's colour picker. -->
<script lang="ts">

    import ColourPicker from '#lib/components/ColourPicker.svelte';
    import CompactLabel from '#lib/components/CompactLabel.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        value:    string;
        label:    string;
        onchange: (value: string) => void;
    }

    let { value, label, onchange }: Props = $props();

</script>

<div class="clw nodrag">
    <CompactLabel text={label} />
    <ColourPicker compact fill {value} {onchange}>
        {#snippet trigger()}
            <span class="clw-swatch" style="--clw-colour: {value}" aria-label={t('{label}: {value}', { label, value })}></span>
        {/snippet}
    </ColourPicker>
</div>

<style>

    .clw {
        display:         flex;
        align-items:     center;
        gap:             var(--space-xs);
        height:          var(--control-compact-height);
        font-size:       var(--control-compact-font-size);
    }

    .clw-swatch {
        display:       block;
        flex:          1;
        height:        var(--control-compact-height);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-sm);
        background:    var(--clw-colour);
    }

</style>
