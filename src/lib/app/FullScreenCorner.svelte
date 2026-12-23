<!-- The button in a full-screen area's top corner, as Blender's: faint until the pointer comes
     near, so it's there to find on a touch screen without being in the way of a wall display
     (docs/editors/window/workspaces.md#full-screen). -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';

    interface Props {
        icon:    string;
        label:   string;
        onclick: () => void;
    }

    let { icon, label, onclick }: Props = $props();

</script>

<div class="fsc win-chrome">
    <Button size="sm" variant="ghost" {icon} aria_label={label} tooltip={label} {onclick} />
</div>

<style>

    .fsc {
        position:      fixed;
        inset-block-start: var(--space-xs);
        inset-inline-end:  var(--space-xs);
        z-index:       var(--z-overlay);
        padding:       var(--space-xs);
        border-radius: var(--radius-md);
        opacity:       0.15;
        transition:    opacity var(--duration-fast) var(--ease-out), background var(--duration-fast) var(--ease-out);
    }

    .fsc:hover,
    .fsc:focus-within {
        opacity:    1;
        background: color-mix(in srgb, var(--colour-bg-base) 80%, transparent);
    }

</style>
