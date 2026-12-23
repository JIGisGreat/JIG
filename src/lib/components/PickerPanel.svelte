<!-- A picker's panel: moved to the body (`portal`), fixed where `style` puts it (`popup_below`) and
     kept inside the window. Given `onclose`, a click outside it and its `anchor` (the trigger)
     closes it, and so does Escape, focusing the trigger again. One picker is open at a time:
     opening one closes the last, as its trigger keeps the click from the window, unless the new
     one opens from inside it. What's in it lays itself out; the panel is the surface. -->
<script lang="ts" module>

    interface Open {
        el:    () => HTMLElement | undefined;
        close: () => void;
    }

    /** The panel open last, which Escape closes. */
    let current: Open | null = null;

</script>

<script lang="ts">

    import { onMount, type Snippet } from 'svelte';
    import type { HTMLAttributes } from 'svelte/elements';
    import { fade } from 'svelte/transition';
    import { portal } from '#lib/utils/portal.ts';
    import { keep_in_view } from '#lib/utils/popup_style.ts';
    import { clickedIn } from '#lib/utils/clicked_in.ts';

    interface Props extends HTMLAttributes<HTMLDivElement> {
        /** Where it's placed, from the trigger's box. */
        style:    string;
        /** What opened it: a click there isn't outside. */
        anchor?:  HTMLElement;
        compact?: boolean;
        /** Fades in and out; off for a panel that comes and goes as the user types. */
        fade?:    boolean;
        el?:      HTMLElement;
        /** A click outside, or Escape. Without it, the owner closes the panel itself. */
        onclose?: () => void;
        /** Escape, when it does other than a click outside (drops what's being picked). */
        onescape?: () => void;
        children: Snippet;
    }

    let {
        style,
        anchor,
        compact = false,
        fade:   fading = true,
        el      = $bindable(),
        onclose,
        onescape,
        children,
        ...rest
    }: Props = $props();

    const me: Open = { el: () => el, close: () => onclose?.() };

    onMount(() => {
        if (!onclose) return;
        // A panel opened from inside another leaves it open, and gives Escape back to it.
        let parent = current;
        if (parent && !(anchor && parent.el()?.contains(anchor))) {
            parent.close();
            parent = null;
        }
        current = me;
        return () => { if (current === me) current = parent; };
    });

    function outside(e: MouseEvent) {
        if (!onclose) return;
        if (!clickedIn(e, anchor, el)) onclose();
    }

    function close_by_escape(e: KeyboardEvent) {
        if (e.key !== 'Escape' || e.defaultPrevented || !onclose || current !== me) return;
        // Handled, so a dialog around the picker keeps its own Escape for the next press
        // (`Modal` skips a key already handled).
        e.preventDefault();
        (onescape ?? onclose)();
        anchor?.focus();
    }

    /** Escape from outside the panel (its trigger), caught before a dialog's window listener. */
    function escape(e: KeyboardEvent) {
        if (el?.contains(e.target as Node)) return;
        close_by_escape(e);
    }

</script>

<svelte:window onclick={outside} onkeydowncapture={escape} />

<!-- svelte-ignore a11y_no_static_element_interactions (Escape, from the controls inside) -->
<div
    use:portal
    use:keep_in_view
    bind:this={el}
    class="picker-panel"
    class:is-compact={compact}
    {style}
    onkeydown={close_by_escape}
    transition:fade|global={{ duration: fading ? 120 : 0 }}
    {...rest}
>
    {@render children()}
</div>

<style>

    .picker-panel {
        position:       fixed;
        z-index:        var(--z-popup);
        display:        flex;
        flex-direction: column;
        overflow:       hidden;
        background:     var(--colour-menu-inner);
        border:         var(--border-width-sm) solid var(--colour-menu-outline);
        border-radius:  calc(var(--radius-xl) * var(--menu-roundness));
        box-shadow:     var(--shadow-md);
        font-family:    var(--font-family-body);
        color:          var(--colour-menu-text);
    }

    .picker-panel.is-compact { border-radius: calc(var(--radius-md) * var(--menu-roundness)); }

</style>
