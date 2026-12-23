<script lang="ts">

    import type { Snippet } from 'svelte';
    import Icon             from './Icon.svelte';

    interface Props {
        icon?:        string;
        title:        string;
        description?: string;
        actions?:     Snippet;
    }

    let {
        icon,
        title,
        description,
        actions,
    }: Props = $props();

</script>

<div class="es-root">
    {#if icon}
        <div class="es-icon-wrap" aria-hidden="true">
            <Icon {icon} size="1.5rem" colour="var(--colour-text-tertiary)" />
        </div>
    {/if}
    <div class="es-content">
        <p class="es-title">{title}</p>
        {#if description}
            <p class="es-description">{description}</p>
        {/if}
    </div>
    {#if actions}
        <div class="es-actions">{@render actions()}</div>
    {/if}
</div>

<style>

    .es-root {
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-md);
        padding:         var(--space-2xl) var(--space-lg);
        text-align:      center;
        width:           100%;
    }

    .es-icon-wrap {
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           3.5rem;
        height:          3.5rem;
        border-radius:   50%;
        background:      var(--colour-bg-subtle);
        border:          var(--border-width-sm) solid var(--colour-border-default);
    }

    .es-content {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        max-width:      22rem;
    }

    .es-title {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-md);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
        margin:      0;
    }

    .es-description {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        color:       var(--colour-text-secondary);
        margin:      0;
        line-height: var(--font-leading-relaxed);
    }

    .es-actions {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

</style>
