<script lang="ts">
    import type { Snippet } from 'svelte';
    import { fade, fly } from 'svelte/transition';
    import { cubicOut } from 'svelte/easing';
    import Icon from './Icon.svelte';
    import { portal } from '#lib/utils/portal.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { holdFocus } from './modal-trap.ts';

    interface Props {
        open?:     boolean;
        title?:    string;
        /** Its name for a screen reader when it has no `title` shown. */
        label?:    string;
        size?:     'sm' | 'md' | 'lg' | 'xl';
        children?: Snippet;
        footer?:   Snippet;
        /** False while closing would lose something shown once: no close button, Escape or click outside. */
        closable?: boolean;
        onclose?:  () => void;
    }

    let {
        open    = $bindable(false),
        title,
        label,
        size    = 'md',
        children,
        footer,
        closable = true,
        onclose,
    }: Props = $props();

    const _uid     = `modal-${Math.floor(Math.random() * 1e8)}`;
    const title_id = `${_uid}-title`;

    let panel_el: HTMLDivElement | undefined = $state();
    let overlay_el: HTMLDivElement | undefined = $state();

    $effect(() => {
        if (open) {
            const prev_overflow = document.body.style.overflow;
            document.body.style.overflow = 'hidden';
            // Focus kept inside while it's open, and given back as it closes (./modal-trap.ts).
            const release = panel_el ? holdFocus(panel_el) : null;
            return () => { document.body.style.overflow = prev_overflow; release?.(); };
        }
    });

    function close() {
        if (!closable) return;
        open = false;
        onclose?.();
    }

    function handle_keydown(e: KeyboardEvent) {
        if (!open || e.key !== 'Escape' || e.defaultPrevented || e.isComposing) return;
        // Only the one on top: a modal opened from another closes alone.
        const overlays = document.querySelectorAll('.modal-overlay');
        if (overlays[overlays.length - 1] === overlay_el) close();
    }

</script>

<svelte:window onkeydown={handle_keydown} />

{#if open}
    <div
        use:portal
        bind:this={overlay_el}
        class="modal-overlay"
        role="presentation"
        onclick={(e: MouseEvent) => { if (e.target === e.currentTarget) close(); }}
        transition:fade={{ duration: 200 }}
    >
        <div
            class="modal-panel modal-panel-{size}"
            role="dialog"
            aria-modal="true"
            aria-labelledby={title ? title_id : undefined}
            aria-label={title ? undefined : label}
            tabindex="-1"
            bind:this={panel_el}
            in:fly={{ y: 12, duration: 220, easing: cubicOut }}
            out:fade={{ duration: 150 }}
        >
            <div class="modal-header">
                {#if title}
                    <h2 id={title_id} class="modal-title">{title}</h2>
                {/if}
                {#if closable}
                    <button
                        class="modal-close-btn"
                        class:modal-close-btn-solo={!title}
                        type="button"
                        onclick={close}
                        aria-label={t('Close')}
                    >
                        <Icon icon="lucide:x" size="1rem" />
                    </button>
                {/if}
            </div>

            {#if children}
                <div class="modal-body">
                    {@render children()}
                </div>
            {/if}

            {#if footer}
                <div class="modal-footer">
                    {@render footer()}
                </div>
            {/if}
        </div>
    </div>
{/if}

<style>

    .modal-overlay {
        position:         fixed;
        inset:            0;
        z-index:          var(--z-modal);
        display:          flex;
        align-items:      center;
        justify-content:  center;
        padding:          var(--space-lg);
        background:       color-mix(in srgb, var(--colour-bg-base) 75%, transparent);
        backdrop-filter:  blur(var(--blur-light));
    }

    .modal-panel {
        position:       relative;
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
        width:          100%;
        max-height:     80vh;
        /* The body scrolls; the title and the footer's buttons stay in view. */
        overflow:       hidden;
        background:     var(--colour-bg-surface);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-xl);
        box-shadow:     var(--shadow-md);
        padding:        var(--space-lg);
    }

    .modal-panel-sm { max-width: 22rem; }
    .modal-panel-md { max-width: 32rem; }
    .modal-panel-lg { max-width: 48rem; }
    .modal-panel-xl { max-width: 64rem; }

    .modal-header {
        flex-shrink:     0;
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        gap:             var(--space-sm);
        min-height:      1.5rem;
    }

    .modal-title {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-md);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
        margin:      0;
        line-height: var(--font-leading-tight);
    }

    .modal-close-btn {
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
        margin-inline-start:     auto;
        transition:      background var(--duration-fast) var(--ease-out),
                         color      var(--duration-fast) var(--ease-out);
    }

    .modal-close-btn:hover {
        background: var(--colour-state-hover);
        color:      var(--colour-text-primary);
    }

    .modal-close-btn:focus-visible { box-shadow: var(--shadow-focus-ring); }

    /* When there's no title, position the close button at the absolute top-right */
    .modal-close-btn-solo {
        position: absolute;
        top:      var(--space-sm);
        inset-inline-end:    var(--space-sm);
    }

    .modal-body {
        flex:        1 1 auto;
        min-height:  0;
        overflow-y:  auto;
        /* Room for focus rings at its edges, which its scrolling would clip. */
        margin:      calc(-1 * var(--space-2xs));
        padding:     var(--space-2xs);
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-relaxed);
    }

    .modal-footer {
        flex-shrink: 0;
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        padding-top: var(--space-xs);
        border-top:  var(--border-width-sm) solid var(--colour-border-default);
    }

</style>
