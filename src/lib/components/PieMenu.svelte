<!-- Blender's pie menu: up to eight items round the pointer (`PieRing`, in Blender's order), the
     one its direction points to lit, named in the centre. As Blender's: press its key and let go,
     then click (anywhere: the direction picks); or hold the key, move toward an item and let go;
     or press an item's number, the number pad's key in its direction (on the number pad or
     the main row). Esc, a
     right-click or a click in the centre closes it. A null item leaves its slot empty, a ghost
     the pointer's direction passes over. Render it to open and remove it on
     `onclose`; its layout is `pie-menu.ts`. -->
<script lang="ts">

    import { onMount, type Snippet } from 'svelte';
    import PieRing from './PieRing.svelte';
    import { centreName, sliceAt, sliceForKey } from './pie-menu.ts';
    import type { PopupMenuItem } from './popup-menu.ts';
    import { portal } from '#lib/utils/portal.ts';

    interface Props {
        /** The point it opens round, in screen coordinates; moved to keep it on screen. */
        x:         number;
        y:         number;
        /** In slot order (`PIE_ANGLES`); a null leaves its slot empty. */
        items:     (PopupMenuItem | null)[];
        /** Its name, shown in the centre while nothing is pointed at. */
        title?:    string;
        /** The key that opened it (a `KeyboardEvent.code`): held past a tap, letting it go picks
            the item pointed at, or closes it with none. */
        hold?:     string;
        /** Shown in the centre when there are no items. */
        empty?:    Snippet;
        onpick:    (item: PopupMenuItem) => void;
        onclose:   () => void;
    }

    let { x, y, items, title, hold, empty, onpick, onclose }: Props = $props();

    /** Blender's pie defaults: a key held longer than this is a hold, not a tap (Tap Key
        Timeout); the ring's radius (Radius); and how far from the centre the pointer must be
        for a direction to count (Threshold), here in rem. */
    const TAP_MS = 200;
    const RADIUS = 11;
    const THRESHOLD = 0.75;

    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
    const outer = RADIUS * rem;
    const cx = $derived(Math.max(outer + 4, Math.min(x, window.innerWidth - outer - 4)));
    const cy = $derived(Math.max(outer + 4, Math.min(y, window.innerHeight - outer - 4)));

    // svelte-ignore state_referenced_locally
    let pointer = $state({ x, y });
    let moved = false;
    const opened = performance.now();
    const active = $derived(sliceAt(pointer.x - cx, pointer.y - cy, items.length, THRESHOLD * rem, (i) => !!items[i]));
    const pointed = $derived(active >= 0 ? items[active] : undefined);

    function pick(i: number) {
        const item = items[i];
        if (!item || item.disabled) return;
        onpick(item);
        onclose();
    }

    function move(e: PointerEvent) {
        pointer = { x: e.clientX, y: e.clientY };
        if (active >= 0) moved = true;
    }

    function keydown(e: KeyboardEvent) {
        if (e.ctrlKey || e.metaKey) return; // the window's own (save, run)
        e.stopPropagation(); // keys are the pie's while it's open
        e.preventDefault();
        if (e.repeat) return;
        if (e.key === 'Escape') return void onclose();
        if (e.key === 'Enter') return void (active >= 0 && pick(active));
        const i = sliceForKey(e.code, items.length);
        if (i >= 0) pick(i);
    }

    function keyup(e: KeyboardEvent) {
        if (!hold || e.code !== hold) return;
        const held = performance.now() - opened > TAP_MS;
        if (active >= 0 && (held || moved)) pick(active);
        else if (held) onclose();
    }

    /** A click picks by direction, as Blender's; in the centre it closes. */
    function click(e: MouseEvent) {
        e.stopPropagation();
        if (active >= 0) pick(active);
        else onclose();
    }

    onMount(() => {
        const opts = { capture: true };
        window.addEventListener('keydown', keydown, opts);
        window.addEventListener('keyup', keyup, opts);
        return () => {
            window.removeEventListener('keydown', keydown, opts);
            window.removeEventListener('keyup', keyup, opts);
        };
    });

</script>

<!-- Over everything, so a press anywhere is the pie's and nothing under it starts. -->
<div
    use:portal
    class="pie"
    role="presentation"
    onpointermove={move}
    onpointerdown={(e) => { e.stopPropagation(); e.preventDefault(); }}
    onclick={click}
    oncontextmenu={(e) => { e.preventDefault(); e.stopPropagation(); onclose(); }}
>
    <div class="pie-at win-chrome" style:left="{cx - outer}px" style:top="{cy - outer}px" role="menu" aria-label={title}>
        <PieRing {items} {active} radius={RADIUS} onpick={pick}>
            {#snippet centre()}
                {#if pointed}
                    <div class="pie-name">{centreName(pointed.label)}</div>
                {:else if !items.some(Boolean) && empty}
                    <div class="pie-name pie-name--hint">{@render empty()}</div>
                {:else if title}
                    <div class="pie-name pie-name--title">{title}</div>
                {/if}
            {/snippet}
        </PieRing>
    </div>
</div>

<style>

    .pie {
        position: fixed;
        inset:    0;
        z-index:  var(--z-popup);
        cursor:   default;
    }

    .pie-at { position: fixed; }

    /* The centre's name is drawn as PieRing's `.pie-name`: the item pointed at in full, or the
       pie's name. */
    .pie-name--title { font-weight: var(--font-weight-semibold); }

    .pie-name--hint { font-size: var(--font-size-xs); font-weight: normal; }

</style>
