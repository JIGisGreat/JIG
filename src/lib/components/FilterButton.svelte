<!-- Blender's filter popover: a funnel button that opens a panel of the list's filters, which
     stay open while they're changed. Highlighted while any filter narrows the list, with
     `label` saying how. Beside a `SearchInput`
     (docs/editors/window/area-header.md#search-and-filter). `inline` shows the filters themselves
     in its place, a row in the header. Another `icon` and `heading` make it any header control
     folded into a popover (a header's thumbnail size). -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import Button from './Button.svelte';
    import { portal } from '#lib/utils/portal.ts';
    import { clickedIn } from '#lib/utils/clicked_in.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** The filters, as compact controls. */
        children:    Snippet;
        /** Any filter narrows the list. */
        active?:     boolean;
        /** How it's narrowed ("Enabled", "2 conditions"), shown beside the funnel while `active`. */
        label?:      string;
        /** The panel's heading, and the button's tooltip. */
        heading?:    string;
        /** Puts every filter back; offered in the panel while `active`. */
        onreset?:    () => void;
        /** Open; bind it to open the panel from elsewhere (Add Condition). */
        open?:       boolean;
        /** The filters in a row where the funnel would be, instead of in its panel. */
        inline?:     boolean;
        /** The button's icon, the funnel unless given. */
        icon?:       string;
    }

    let {
        children,
        active  = false,
        label,
        heading: given_heading,
        onreset,
        open    = $bindable(false),
        inline  = false,
        icon    = 'lucide:funnel',
    }: Props = $props();
    const heading = $derived(given_heading ?? t('Filter'));

    let button_el: HTMLDivElement | undefined = $state();
    let panel_el: HTMLDivElement | undefined = $state();
    let width = $state(0);
    let height = $state(0);
    let anchor = $state({ centre: 0, top: 0, bottom: 0 });

    function place() {
        const r = button_el?.getBoundingClientRect();
        if (r) anchor = { centre: r.left + r.width / 2, top: r.top, bottom: r.bottom };
    }

    $effect(() => {
        if (open) place();
    });

    const style = $derived.by(() => {
        const w = width || 256;
        // Centred under the button, kept on screen.
        const left = Math.max(4, Math.min(anchor.centre - w / 2, window.innerWidth - w - 4));
        // Upward when it doesn't fit below (a header flipped to the bottom).
        const below = anchor.bottom + 2;
        const top = height && below + height > window.innerHeight - 4 ? Math.max(4, anchor.top - 2 - height) : below;
        return `left:${left}px;top:${top}px`;
    });

    function outside(e: PointerEvent) {
        if (!open || !panel_el) return;
        if (clickedIn(e, panel_el, button_el)) return;
        // A dropdown opened from inside the panel is portaled after it.
        const top = (e.target as Element).closest?.('body > *');
        if (top && panel_el.compareDocumentPosition(top) & Node.DOCUMENT_POSITION_FOLLOWING) return;
        open = false;
    }

    function keydown(e: KeyboardEvent) {
        if (open && e.key === 'Escape') {
            open = false;
            button_el?.querySelector('button')?.focus();
        }
    }

</script>

<svelte:window onpointerdown={outside} onkeydown={keydown} />

{#if inline}
    <div class="fbn-inline" role="group" aria-label={heading}>
        {@render children()}
    </div>
{:else}
    <div class="fbn" bind:this={button_el}>
        {#if active && label}
            <Button size="xs" compact variant="solid" {icon} aria_label={t('{label}: {value}', { label: heading, value: label })} tooltip={tip('{label}: {value}', { label: heading, value: label })} onclick={() => (open = !open)}>{label}</Button>
        {:else}
            <Button size="xs" compact variant={active || open ? 'solid' : 'ghost'} {icon} aria_label={heading} tooltip={heading} onclick={() => (open = !open)} />
        {/if}
    </div>

    {#if open}
        <div use:portal class="fbn-panel win-chrome" bind:this={panel_el} bind:offsetWidth={width} bind:offsetHeight={height} {style} role="dialog" aria-label={heading}>
            <div class="fbn-head">
                <div class="fbn-title">{heading}</div>
                {#if active && onreset}
                    <Button size="xs" compact variant="ghost" icon="lucide:rotate-ccw" onclick={onreset}>{t('Reset')}</Button>
                {/if}
            </div>
            <div class="fbn-body">
                {@render children()}
            </div>
        </div>
    {/if}
{/if}

<style>

    .fbn { display: inline-flex; flex-shrink: 0; }

    /* Portaled to <body>: fonts are set here, and `win-chrome` gives it the window's compact controls. */
    .fbn-panel {
        position:       fixed;
        z-index:        var(--z-popup);
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        min-width:      14rem;
        max-width:      min(40rem, calc(100vw - 8px));
        max-height:     70vh;
        overflow:       auto;
        padding:        var(--space-xs);
        background:     var(--colour-bg-surface);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-lg);
        box-shadow:     var(--shadow-lg);
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-xs);
        line-height:    var(--font-leading-tight);
        color:          var(--colour-text-primary);
    }

    .fbn-head {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        gap:             var(--space-xs);
        min-height:      var(--control-compact-height);
    }

    .fbn-title {
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
    }

    .fbn-body {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    /* A pill fills the panel's width, its choices sharing it. */
    .fbn-body :global(.sc-group) { display: flex; }
    .fbn-body :global(.sc-item)  { flex: 1; }

    .fbn-inline {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        flex-shrink: 0;
    }

    /* Each at its own width, not stretched or squeezed by the header. */
    .fbn-inline > :global(*) { flex: 0 0 auto; width: auto; }

</style>
