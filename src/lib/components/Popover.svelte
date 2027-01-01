<script lang="ts">

    import type { Snippet } from 'svelte';
    import { fade } from 'svelte/transition';
    import { portal } from '#lib/utils/portal.ts';
    import { keep_in_view, popup_anchored } from '#lib/utils/popup_style.ts';
    import { clickedIn } from '#lib/utils/clicked_in.ts';
    import { tick } from 'svelte';

    interface Props {
        trigger:   Snippet<[{ open: boolean }]>;
        children:  Snippet;
        side?:     'top' | 'right' | 'bottom' | 'left';
        /** Lined up with the trigger, and moved only as far as it must to stay inside the window
            (`keep_in_view`): 'center' stays centred under it where it can. */
        align?:    'start' | 'center' | 'end';
        offset?:   number;
        open?:     boolean;
        /** The panel's width, as CSS. */
        width?:    string;
        /** The panel's name, as a dialog's. */
        label?:    string;
        /** A menu or picker opened from inside the panel, portaled after it, keeps it open, as
            `FilterButton`'s dropdowns do (the project selector's browser, in the tray). */
        nested?:   boolean;
        /** The space round the panel's content: 'sm' for a panel that holds one row. */
        padding?:  'sm' | 'md';
        onclose?:  () => void;
    }

    let {
        trigger,
        children,
        side    = 'bottom',
        align   = 'start',
        offset  = 6,
        open    = $bindable(false),
        width   = '20rem',
        label,
        nested  = false,
        padding = 'md',
        onclose,
    }: Props = $props();

    let trigger_el: HTMLElement | undefined = $state();
    let panel_el:   HTMLElement | undefined = $state();
    let panel_style = $state('');

    /** What can take focus in the panel, in order. */
    const stops = (): HTMLElement[] => panel_el
        ? [...panel_el.querySelectorAll<HTMLElement>('input, button, select, textarea, a[href], [tabindex]')].filter((el) => el.tabIndex >= 0 && !(el as HTMLButtonElement).disabled && el.getClientRects().length)
        : [];

    /** The panel is portaled to the page's end, outside the order Tab follows, so focus goes into
        it as it opens when it was opened by keyboard: its first control, or the panel itself. Opened
        by the pointer, focus stays where it is, so a key meant for what's under the pointer (a
        Space for the Media Player) doesn't press the panel's first switch. */
    async function open_panel(by_key: boolean) {
        if (trigger_el) panel_style = popup_anchored(trigger_el.getBoundingClientRect(), side, align, offset);
        open = true;
        await tick();
        if (by_key && open && panel_el && !panel_el.contains(document.activeElement)) (stops()[0] ?? panel_el).focus({ preventScroll: true });
    }

    /** Closed, focus back on what opened it when it was inside (Escape, Tab past either end). */
    function close(refocus = false) {
        const inside = !!panel_el?.contains(document.activeElement);
        open = false;
        onclose?.();
        if (refocus || inside) trigger_el?.querySelector<HTMLElement>('button, [tabindex]')?.focus({ preventScroll: true });
    }

    /** Tab past the panel's last control, or Shift+Tab before its first, closes it and goes on
        from what opened it, as if the panel were next to it in the page. */
    function panel_key(e: KeyboardEvent) {
        if (e.key !== 'Tab' || e.defaultPrevented) return;
        const all = stops();
        const at = all.indexOf(document.activeElement as HTMLElement);
        if (e.shiftKey ? at <= 0 : at === all.length - 1 || at < 0) {
            e.preventDefault();
            close(true);
        }
    }

    function toggle(e: MouseEvent) {
        e.stopPropagation();
        if (open) close(); else void open_panel(e.detail === 0);
    }

    function handle_outside(e: PointerEvent) {
        if (!open) return;
        if (clickedIn(e, trigger_el, panel_el)) return;
        if (nested && panel_el && portaledAfter(e, panel_el)) return;
        open = false;
        onclose?.();
    }

    /** Whether a click landed in something portaled after the panel, what it opened, by the path
        the click took (what it clicked may be off the page by now). */
    function portaledAfter(e: PointerEvent, panel: HTMLElement): boolean {
        const top = e.composedPath().find((n) => n instanceof Element && n.parentElement === document.body) as Element | undefined;
        return !!top && top !== panel && !!(panel.compareDocumentPosition(top) & Node.DOCUMENT_POSITION_FOLLOWING);
    }

    function handle_keydown(e: KeyboardEvent) {
        if (open && e.key === 'Escape' && !e.defaultPrevented) close();
    }

</script>

<svelte:window onpointerdown={handle_outside} onkeydown={handle_keydown} />

<span class="popover-root" bind:this={trigger_el} role="presentation" onclick={toggle}>
    {@render trigger({ open })}
</span>

{#if open}
    <div
        use:portal
        bind:this={panel_el}
        use:keep_in_view
        class="popover-panel"
        style="{panel_style};--popover-width: {width}"
        class:is-sm={padding === 'sm'}
        role="dialog"
        aria-label={label}
        tabindex="-1"
        onkeydown={panel_key}
        transition:fade={{ duration: 120 }}
    >
        {@render children()}
    </div>
{/if}

<style>

    .popover-root {
        display:  inline-flex;
        position: relative;
    }

    .popover-panel {
        position:      fixed;
        z-index:       var(--z-popup);
        width:         var(--popover-width);
        max-width:     calc(100vw - 2rem);
        background:    var(--colour-menu-inner);
        border:        var(--border-width-sm) solid var(--colour-menu-outline);
        border-radius: calc(var(--radius-xl) * var(--menu-roundness));
        color:         var(--colour-menu-text);
        box-shadow:    var(--shadow-md);
        padding:       var(--space-md);
        outline:       none;
    }

    .popover-panel.is-sm {
        padding: var(--space-xs);
    }

</style>
