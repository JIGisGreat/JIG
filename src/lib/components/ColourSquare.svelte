<!-- ColourPanel's square of saturation and value and the hue bar under it, dragged or moved with
     the arrow keys (1%, or 10% with Shift). Each change is passed on at once. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** 0–360. */
        hue:      number;
        /** 0–1. */
        sat:      number;
        /** 0–1. */
        val:      number;
        onchange: () => void;
    }

    let { hue = $bindable(), sat = $bindable(), val = $bindable(), onchange }: Props = $props();

    let sv_el:  HTMLElement | undefined = $state();
    let hue_el: HTMLElement | undefined = $state();

    let dragging_sv  = $state(false);
    let dragging_hue = $state(false);

    const clamp = (n: number, max = 1) => Math.max(0, Math.min(max, n));

    // ---- Drag ----

    function update_sv(e: MouseEvent) {
        if (!sv_el) return;
        const rect = sv_el.getBoundingClientRect();
        sat = clamp((e.clientX - rect.left) / rect.width);
        val = clamp(1 - (e.clientY - rect.top) / rect.height);
        onchange();
    }

    function update_hue(e: MouseEvent) {
        if (!hue_el) return;
        const rect = hue_el.getBoundingClientRect();
        hue = Math.round(clamp((e.clientX - rect.left) / rect.width) * 360);
        onchange();
    }

    $effect(() => {
        if (!dragging_sv && !dragging_hue) return;
        const mm = (e: MouseEvent) => {
            if (dragging_sv)  update_sv(e);
            if (dragging_hue) update_hue(e);
        };
        const mu = () => { dragging_sv = dragging_hue = false; };
        window.addEventListener('mousemove', mm);
        window.addEventListener('mouseup',   mu);
        return () => {
            window.removeEventListener('mousemove', mm);
            window.removeEventListener('mouseup',   mu);
        };
    });

    // ---- Keys ----

    function sv_keydown(e: KeyboardEvent) {
        const by = e.shiftKey ? 0.1 : 0.01;
        if      (e.key === 'ArrowLeft')  sat = clamp(sat - by);
        else if (e.key === 'ArrowRight') sat = clamp(sat + by);
        else if (e.key === 'ArrowDown')  val = clamp(val - by);
        else if (e.key === 'ArrowUp')    val = clamp(val + by);
        else return;
        e.preventDefault();
        onchange();
    }

    function hue_keydown(e: KeyboardEvent) {
        const by = e.shiftKey ? 36 : 3.6;
        if      (e.key === 'ArrowLeft'  || e.key === 'ArrowDown') hue = clamp(hue - by, 360);
        else if (e.key === 'ArrowRight' || e.key === 'ArrowUp')   hue = clamp(hue + by, 360);
        else return;
        e.preventDefault();
        onchange();
    }

    const hue_colour = $derived(`hsl(${hue}, 100%, 50%)`);

</script>

<div
    bind:this={sv_el}
    class="cs-sv"
    style="--hue-colour: {hue_colour}"
    role="slider"
    tabindex="0"
    aria-label={t('Saturation and brightness')}
    aria-valuenow={Math.round(sat * 100)}
    aria-valuetext="Saturation {Math.round(sat * 100)}%, brightness {Math.round(val * 100)}%"
    onmousedown={(e) => { dragging_sv = true; update_sv(e); }}
    onkeydown={sv_keydown}
>
    <div class="cs-thumb" style="left: {sat * 100}%; top: {(1 - val) * 100}%"></div>
</div>

<div
    bind:this={hue_el}
    class="cs-hue"
    role="slider"
    tabindex="0"
    aria-label={t('Hue')}
    aria-valuemin={0}
    aria-valuemax={360}
    aria-valuenow={Math.round(hue)}
    onmousedown={(e) => { dragging_hue = true; update_hue(e); }}
    onkeydown={hue_keydown}
>
    <div class="cs-thumb" style="left: {hue / 360 * 100}%; top: 50%"></div>
</div>

<style>

    .cs-sv {
        position:      relative;
        width:         100%;
        height:        9rem;
        border-radius: var(--radius-md);
        cursor:        crosshair;
        user-select:   none;
        background:
            linear-gradient(to bottom, transparent, black),
            linear-gradient(to right, white, var(--hue-colour));
        overflow: visible;
    }

    .cs-hue {
        position:      relative;
        width:         100%;
        height:        0.75rem;
        border-radius: var(--radius-pill);
        cursor:        pointer;
        user-select:   none;
        background: linear-gradient(to right,
            hsl(0,100%,50%), hsl(30,100%,50%), hsl(60,100%,50%), hsl(90,100%,50%),
            hsl(120,100%,50%), hsl(150,100%,50%), hsl(180,100%,50%), hsl(210,100%,50%),
            hsl(240,100%,50%), hsl(270,100%,50%), hsl(300,100%,50%), hsl(330,100%,50%),
            hsl(360,100%,50%)
        );
    }

    .cs-sv:focus-visible, .cs-hue:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }

    .cs-thumb {
        position:       absolute;
        width:          1rem;
        height:         1rem;
        border-radius:  var(--radius-circle);
        border:         2px solid white;
        box-shadow:     0 0 0 1px rgba(0,0,0,0.3);
        transform:      translate(-50%, -50%);
        pointer-events: none;
    }

</style>
