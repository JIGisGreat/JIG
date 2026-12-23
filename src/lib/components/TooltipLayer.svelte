<!-- The theme's tooltips for the whole window (docs/editors/window/forms.md#tooltips): one listener
     and one bubble, so nothing runs per element and nothing until something is hovered. Whatever is
     under the pointer with a `data-tooltip` (Button's `tooltip`, `Tooltip`) shows it after
     Blender's half second, below the element at the pointer, until the pointer leaves it or a
     press, a key or a scroll puts it away. A browser `title` (Svelte Flow's, CodeMirror's) is taken
     over when first hovered, so the browser never shows its own. Mounted once, in the root layout. -->
<script lang="ts">

    const DELAY = 500, GAP = 4, EDGE = 8, NEAR = 16;
    const SELECTOR = '[data-tooltip], [title]:not(iframe)';
    const ID = 'jig-tooltip';

    let text = $state('');
    let owner: Element | null = null;
    let described = false;
    let at = { x: 0, y: 0 };
    let timer: ReturnType<typeof setTimeout> | undefined;
    let watch: ReturnType<typeof setInterval> | undefined;

    /** A `title` becomes a `data-tooltip`, and the name of an element with no other. */
    function adopt(el: Element) {
        const t = el.getAttribute('title');
        if (t === null) return;
        el.removeAttribute('title');
        if (!el.hasAttribute('data-tooltip')) el.setAttribute('data-tooltip', t);
        if (!el.hasAttribute('aria-label') && !el.textContent?.trim()) el.setAttribute('aria-label', t);
    }

    function tip(): string {
        return owner?.isConnected ? owner.getAttribute('data-tooltip')?.trim() ?? '' : '';
    }

    function show() {
        timer = undefined;
        text = tip();
        if (!text || !owner) return;
        if (!owner.hasAttribute('aria-describedby')) { owner.setAttribute('aria-describedby', ID); described = true; }
        // The element can go, or its tooltip change, without the pointer moving.
        watch = setInterval(() => {
            if (!owner?.matches(':hover')) return dismiss();
            text = tip();
            if (!text) dismiss();
        }, 250);
    }

    /** Put it away, but keep the owner, so it doesn't come back until the pointer leaves. */
    function dismiss() {
        clearTimeout(timer);
        clearInterval(watch);
        timer = watch = undefined;
        text = '';
        if (described) { owner?.removeAttribute('aria-describedby'); described = false; }
    }

    function over(e: PointerEvent) {
        if (e.pointerType === 'touch') return;
        const el = e.target instanceof Element ? e.target.closest(SELECTOR) : null;
        if (el === owner) return;
        dismiss();
        owner = el;
        if (!el) return;
        adopt(el);
        at = { x: e.clientX, y: e.clientY };
        timer = setTimeout(show, DELAY);
    }

    function out(e: PointerEvent) {
        if (e.relatedTarget) return;
        dismiss();
        owner = null;
    }

    function move(e: PointerEvent) {
        if (timer) at = { x: e.clientX, y: e.clientY };
    }

    /** Below the element where the pointer is (or above, with no room), kept inside the window. */
    function place(el: HTMLElement) {
        void text;
        if (!owner) return;
        const r = owner.getBoundingClientRect();
        const w = el.offsetWidth, h = el.offsetHeight;
        const vw = window.innerWidth, vh = window.innerHeight;
        let y = Math.min(r.bottom, at.y + NEAR) + GAP;
        if (y + h > vh - EDGE) y = Math.max(r.top, at.y - NEAR) - GAP - h;
        el.style.left = `${Math.max(EDGE, Math.min(at.x, vw - EDGE - w))}px`;
        el.style.top = `${Math.max(EDGE, Math.min(y, vh - EDGE - h))}px`;
    }

</script>

<svelte:window
    onpointerover={over}
    onpointerout={out}
    onpointermove={move}
    onpointerdowncapture={dismiss}
    onkeydowncapture={dismiss}
    onwheelcapture={dismiss}
    onblur={dismiss}
/>
<svelte:document onscrollcapture={dismiss} />

{#if text}
    <div id={ID} class="tl" role="tooltip" {@attach place}>{text}</div>
{/if}

<style>

    .tl {
        position:       fixed;
        z-index:        var(--z-tooltip);
        pointer-events: none;
        max-width:      20rem;
        width:          max-content;
        padding:        var(--space-3xs) var(--space-xs);
        border-radius:  calc(var(--radius-lg) * var(--tooltip-roundness));
        background:     var(--colour-tooltip-inner);
        color:          var(--colour-tooltip-text);
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-xs);
        font-weight:    var(--font-weight-normal);
        line-height:    var(--font-leading-normal);
        white-space:    pre-line;
        overflow-wrap:  anywhere;
    }

</style>
