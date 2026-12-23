<script lang="ts">
    import type { Snippet } from 'svelte';
    import { fade, fly } from 'svelte/transition';
    import { cubicOut, cubicIn } from 'svelte/easing';
    import Icon from './Icon.svelte';
    import { portal } from '#lib/utils/portal.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        open?:        boolean;
        title:        string;
        description?: string;
        icon?:        string;
        divider?:     boolean;
        children?:    Snippet;
        footer?:      Snippet;
        onclose?:     () => void;
    }

    let {
        open     = $bindable(false),
        title,
        description,
        icon,
        divider  = false,
        children,
        footer,
        onclose,
    }: Props = $props();

    const _uid     = `drawer-${Math.floor(Math.random() * 1e8)}`;
    const title_id = `${_uid}-title`;

    let panel_el: HTMLDivElement | undefined = $state();

    $effect(() => {
        if (open) {
            const prev = document.body.style.overflow;
            document.body.style.overflow = 'hidden';
            panel_el?.focus();
            return () => { document.body.style.overflow = prev; };
        }
    });

    function close() {
        open = false;
        onclose?.();
    }

    function handle_keydown(e: KeyboardEvent) {
        if (open && e.key === 'Escape') close();
    }

</script>

<svelte:window onkeydown={handle_keydown} />

{#if open}
    <div
        use:portal
        class="drawer-backdrop"
        role="presentation"
        transition:fade={{ duration: 200 }}
        onclick={(e) => { if (e.target === e.currentTarget) close(); }}
        onkeydown={(e) => { if (e.key === 'Enter') close(); }}
    >
        <div
            class="drawer-panel"
            role="dialog"
            aria-modal="true"
            aria-labelledby={title_id}
            tabindex="-1"
            bind:this={panel_el}
            in:fly={{ x: 460, duration: 280, easing: cubicOut }}
            out:fly={{ x: 460, duration: 220, easing: cubicIn }}
        >
            <!-- Header -->
            <div class="drawer-header">
                <div class="drawer-header-left">
                    {#if icon}
                        <span class="drawer-icon">
                            <Icon {icon} size="1.25rem" />
                        </span>
                    {/if}
                    <div class="drawer-titles">
                        <h2 id={title_id} class="drawer-title">{title}</h2>
                        {#if description}
                            <p class="drawer-description">{description}</p>
                        {/if}
                    </div>
                </div>
                <button
                    class="drawer-close"
                    type="button"
                    onclick={close}
                    aria-label={t('Close')}
                >
                    <Icon icon="lucide:x" size="1rem" />
                </button>
            </div>

            {#if divider}
                <div class="drawer-divider" role="separator"></div>
            {/if}

            <!-- Body -->
            {#if children}
                <div class="drawer-body">
                    {@render children()}
                </div>
            {/if}

            <!-- Footer -->
            {#if footer}
                <div class="drawer-footer">
                    {@render footer()}
                </div>
            {/if}
        </div>
    </div>
{/if}

<style>

    /* ---- Backdrop ---- */

    .drawer-backdrop {
        position:        fixed;
        inset:           0;
        z-index:         var(--z-modal);
        background:      color-mix(in srgb, var(--colour-bg-base) 60%, transparent);
        backdrop-filter: blur(var(--blur-light));
    }

    /* ---- Panel ---- */

    .drawer-panel {
        position:       fixed;
        top:            1.5rem;
        inset-inline-end:          1.5rem;
        width:          27.25rem;
        max-width:      calc(100vw - 3rem);
        height:         calc(100vh - 3rem);
        display:        flex;
        flex-direction: column;
        background:     var(--colour-bg-surface);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-xl);
        box-shadow:     var(--shadow-md);
        overflow:       hidden;
        outline:        none;
    }

    /* ---- Header ---- */

    .drawer-header {
        display:         flex;
        align-items:     flex-start;
        justify-content: space-between;
        gap:             var(--space-sm);
        padding:         var(--space-lg) var(--space-lg) var(--space-md);
        flex-shrink:     0;
    }

    .drawer-header-left {
        display:     flex;
        align-items: flex-start;
        gap:         var(--space-sm);
        flex:        1;
        min-width:   0;
    }

    .drawer-icon {
        display:     flex;
        align-items: center;
        flex-shrink: 0;
        margin-top:  0.125rem;
        color:       var(--colour-text-secondary);
    }

    .drawer-titles {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        min-width:      0;
    }

    .drawer-title {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-lg);
        font-weight: var(--font-weight-bold);
        color:       var(--colour-text-primary);
        margin:      0;
        line-height: var(--font-leading-tight);
    }

    .drawer-description {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-normal);
        color:       var(--colour-text-secondary);
        margin:      0;
        line-height: var(--font-leading-normal);
    }

    .drawer-close {
        flex-shrink:     0;
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           1.75rem;
        height:          1.75rem;
        background:      none;
        border:          none;
        border-radius:   var(--radius-md);
        cursor:          pointer;
        color:           var(--colour-text-secondary);
        transition:      background var(--duration-fast) var(--ease-out),
                         color      var(--duration-fast) var(--ease-out);
    }

    .drawer-close:hover {
        background: var(--colour-state-hover);
        color:      var(--colour-text-primary);
    }

    /* ---- Divider ---- */

    .drawer-divider {
        height:     1px;
        background: var(--colour-border-default);
        flex-shrink: 0;
    }

    /* ---- Body ---- */

    .drawer-body {
        flex:       1;
        overflow-y: auto;
        padding:    var(--space-lg);
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-relaxed);
    }

    /* ---- Footer ---- */

    .drawer-footer {
        flex-shrink: 0;
        padding:     var(--space-lg);
        border-top:  var(--border-width-sm) solid var(--colour-border-default);
    }

</style>
