<script lang="ts" module>

    /* A press on one and a drag across others (a sweep): each one swept is set as the first was,
       and every list it touched is told once it ends, so it can make them one change. */
    let sweep: { on: boolean; ends: Set<() => void> } | null = null;

    function finish() {
        const ends = sweep?.ends;
        sweep = null;
        ends?.forEach((end) => end());
    }

</script>

<script lang="ts">

    /* A tree row's switch drawn as an icon at the row's end, the eye a component tree hides and
       shows by, as an Outliner's: a button of its own, which neither selects nor drags the row.
       Pressing it and dragging across others in any row sets each as the first was set
       (`onset`), and `ondone` is called once the press ends, for a list to keep the changes as one
       step. With `locked` it's only drawn (a value that's set elsewhere), its tooltip saying why. */

    import Icon from './Icon.svelte';

    interface Props {
        on:        boolean;
        /** The icons while on and off. */
        icon:      string;
        icon_off:  string;
        /** What it switches, for screen readers (`aria-label`; `aria-pressed` says on or off). */
        label:     string;
        tooltip?:  string;
        /** Only drawn: neither pressed nor swept. */
        locked?:   boolean;
        size?:     string;
        /** Set to `on`, by a press on it or a sweep over it. */
        onset:     (on: boolean) => void;
        /** The press that set it, or swept over it, has ended. */
        ondone?:   () => void;
    }

    let { on, icon, icon_off, label, tooltip, locked = false, size = '0.75rem', onset, ondone }: Props = $props();

    function set(to: boolean) {
        if (ondone) sweep?.ends.add(ondone);
        onset(to);
    }

    function down(e: PointerEvent) {
        if (e.button !== 0) return;
        e.stopPropagation();
        sweep = { on: !on, ends: new Set() };
        window.addEventListener('pointerup', finish, { once: true });
        window.addEventListener('pointercancel', finish, { once: true });
        set(!on);
    }

    function enter(e: PointerEvent) {
        if (sweep && e.buttons & 1 && on !== sweep.on) set(sweep.on);
    }

    /** A click no pointer made (a screen reader's, `detail` 0) sets it on its own; a pointer's
        press has already. */
    function click(e: MouseEvent) {
        e.stopPropagation();
        if (e.detail !== 0) return;
        onset(!on);
        ondone?.();
    }

</script>

{#if locked}
    <div class="rt is-locked" style="--rt-size: {size};" role="img" aria-label={label} data-tooltip={tooltip}>
        <Icon icon={on ? icon : icon_off} {size} colour="currentColor" />
    </div>
{:else}
    <button
        type="button"
        class="rt"
        class:is-off={!on}
        style="--rt-size: {size};"
        tabindex="-1"
        aria-label={label}
        aria-pressed={on}
        data-tooltip={tooltip}
        onpointerdown={down}
        onpointerenter={enter}
        onmousedown={(e) => e.preventDefault()}
        onclick={click}
        ondblclick={(e) => e.stopPropagation()}
    >
        <Icon icon={on ? icon : icon_off} {size} colour="currentColor" />
    </button>
{/if}

<style>

    .rt {
        display:         flex;
        align-items:     center;
        justify-content: center;
        flex-shrink:     0;
        width:           calc(var(--rt-size) + 0.25rem);
        height:          calc(var(--rt-size) + 0.25rem);
        padding:         0;
        border:          none;
        border-radius:   var(--radius-sm);
        background:      none;
        color:           var(--colour-text-tertiary);
        font:            inherit;
        cursor:          pointer;
        touch-action:    none;
    }

    .rt:hover         { color: var(--colour-text-primary); }
    .rt:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }
    .rt.is-off        { color: var(--colour-text-secondary); }
    .rt.is-locked     { cursor: default; }
    .rt.is-locked:hover { color: var(--colour-text-tertiary); }

</style>
