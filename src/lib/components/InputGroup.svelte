<script lang="ts">

    import type { Snippet } from 'svelte';

    interface Props {
        label?:   string;
        helper?:  string;
        error?:   string;
        prefix?:  Snippet;
        suffix?:  Snippet;
        children?: Snippet;
        id?:      string;
    }

    let {
        label,
        helper,
        error,
        prefix,
        suffix,
        children,
        id,
    }: Props = $props();

    const _uid     = `ig-${Math.floor(Math.random() * 1e8)}`;
    const field_id = $derived(id ?? _uid);
    const msg_id   = $derived(`${field_id}-msg`);

</script>

<div class="ig-field">

    {#if label}
        <label class="ig-label" for={field_id}>{label}</label>
    {/if}

    <div class="ig-wrap" class:has-prefix={!!prefix} class:has-suffix={!!suffix} class:is-error={!!error}>
        {#if prefix}
            <span class="ig-addon ig-prefix" aria-hidden="true">{@render prefix()}</span>
        {/if}

        <div class="ig-input-slot" id={field_id}>
            {@render children?.()}
        </div>

        {#if suffix}
            <span class="ig-addon ig-suffix" aria-hidden="true">{@render suffix()}</span>
        {/if}
    </div>

    {#if error}
        <span class="ig-msg ig-msg-error" id={msg_id} role="alert">{error}</span>
    {:else if helper}
        <span class="ig-msg ig-msg-helper" id={msg_id}>{helper}</span>
    {/if}

</div>

<style>

    .ig-field {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          100%;
    }

    .ig-label {
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-none);
        user-select: none;
    }

    .ig-wrap {
        display:       flex;
        align-items:   stretch;
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-lg);
        overflow:      hidden;
        background:    var(--colour-bg-surface);
        transition:    border-color var(--duration-fast) var(--ease-out),
                       box-shadow   var(--duration-fast) var(--ease-out);
    }

    .ig-wrap:focus-within {
        border-color: var(--colour-border-focus);
        box-shadow:   var(--shadow-focus-ring);
    }

    .is-error.ig-wrap,
    .is-error.ig-wrap:focus-within {
        border-color: var(--colour-border-error);
    }

    .ig-addon {
        display:         flex;
        align-items:     center;
        padding:         0 var(--space-sm);
        background:      var(--colour-bg-subtle);
        color:           var(--colour-text-secondary);
        font-family:     var(--font-family-body);
        font-size:       var(--font-size-sm);
        white-space:     nowrap;
        flex-shrink:     0;
    }

    .ig-prefix { border-inline-end: var(--border-width-sm) solid var(--colour-border-default); }
    .ig-suffix { border-inline-start:  var(--border-width-sm) solid var(--colour-border-default); }

    /* Strip border/radius from any direct input child so it merges with the wrap */
    .ig-input-slot {
        flex:    1;
        display: flex;
        min-width: 0;
    }

    .ig-input-slot :global(input),
    .ig-input-slot :global(select) {
        width:         100%;
        border:        none !important;
        border-radius: 0 !important;
        box-shadow:    none !important;
        background:    transparent;
        outline:       none;
    }

    .ig-msg {
        font-size:   var(--font-size-xs);
        line-height: var(--font-leading-snug);
    }

    .ig-msg-error  { color: var(--colour-feedback-error-text); }
    .ig-msg-helper { color: var(--colour-text-secondary); }

</style>
