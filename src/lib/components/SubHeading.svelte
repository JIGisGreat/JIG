<script lang="ts">

    import Icon from './Icon.svelte';

    interface Props {
        text?:          string;
        size?:          string;
        icon?:          string;
        icon_colour?:   string;
    }

    let {
        text,
        size        = 'var(--font-size-md)',
        icon,
        icon_colour = 'var(--colour-text-primary)',
    }: Props = $props();

</script>

<div class="sub-heading">
    {#if icon}
        <Icon icon={icon} size={size} colour={icon_colour} />
    {/if}
    {#if text}
        <span style="font-size: {size}">{text}</span>
    {/if}
</div>

<style>

    .sub-heading {
        display: flex;
        align-items: center;
        gap: var(--space-xs);
        line-height: var(--font-leading-snug);
    }

    .sub-heading span {
        color: var(--colour-text-secondary);
        font-family: var(--font-family-mono);
        font-weight: var(--font-weight-light);
        text-transform: uppercase;
        letter-spacing: var(--font-tracking-wider);
        line-height: var(--font-leading-tight)
    }

</style>