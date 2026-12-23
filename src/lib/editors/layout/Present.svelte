<!-- Presenting a Layout (docs/editors/layout-editor/pages.md#presenting), as PowerPoint's and
     Google Slides' slide shows: its pages over the whole window, full screen, a page at a time,
     fitted, as Render Layout draws them, with the editor's live instance so its data sources and
     controls work. The arrow keys, Page Up and Down, Space and a click (not on a control) turn the
     pages, Home and End go to the first and last, F turns full screen on and off, N opens the
     presenter window, and Esc stops; leaving full screen by the browser's own Esc stops too. A bar
     at the bottom, shown under the pointer, does the same. The presenter window
     (./PresenterView.svelte) is a second window this one draws into, sharing its state: the notes,
     the next page and the time. Nothing else acts on keys meanwhile. -->
<script lang="ts">

    import { mount, onMount, unmount, untrack } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { typing } from '#lib/app/undo.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import { portal } from '#lib/utils/portal.ts';
    import FittedPage from './FittedPage.svelte';
    import PresenterView from './PresenterView.svelte';
    import type { LayoutInfo, PageSize, WidgetInstance } from './layouts.svelte.ts';

    interface Props {
        /** The Layout, as it's drawn in the editor. */
        w:         LayoutInfo;
        size:      PageSize;
        inst:      WidgetInstance;
        templates: Record<string, WidgetInstance>;
        /** The page to start on, from 0. */
        start:     number;
        /** Open the presenter window as it starts. */
        notes?:    boolean;
        /** Stopped, on the page with this id. */
        onstop:    (page: string | undefined) => void;
    }

    let { w, size, inst, templates, start, notes = false, onstop }: Props = $props();

    let at = $state(untrack(() => start));
    const last = $derived(Math.max(0, w.pages.length - 1));
    const page = $derived(w.pages[Math.min(at, last)]);
    const started = Date.now();

    let el = $state<HTMLDivElement>();
    let roomW = $state(0);
    let roomH = $state(0);

    const go = (to: number) => (at = Math.max(0, Math.min(last, to)));
    const turn = (by: number) => go(at + by);

    function stop() {
        onstop(page?.id);
    }

    // ── Full screen ──────────────────────────────────────────────────────────

    let full = $state(false);
    // Full screen left by this, or as the presenter window opens (a browser may leave it then),
    // rather than by the browser's Esc, which stops.
    let leaving = false;
    let leavingTimer = 0;

    function quietly() {
        leaving = true;
        clearTimeout(leavingTimer);
        leavingTimer = window.setTimeout(() => (leaving = false), 1000);
    }

    async function fullScreen(on: boolean) {
        try {
            if (on && el && !document.fullscreenElement) await el.requestFullscreen();
            else if (!on && document.fullscreenElement) {
                quietly();
                await document.exitFullscreen();
            }
        } catch {
            // Refused without a click or a key to ask it: the bar and F ask again.
        }
    }

    function fullChanged() {
        full = document.fullscreenElement === el;
        if (!full && !leaving) stop();
    }

    // ── The presenter window ─────────────────────────────────────────────────

    let notesWin: Window | null = null;
    let notesApp: ReturnType<typeof mount> | null = null;

    function openNotes() {
        if (notesWin && !notesWin.closed) {
            notesWin.focus();
            return;
        }
        quietly();
        const win = window.open('', 'jig-presenter', 'popup,width=1024,height=700');
        if (!win) return;
        const doc = win.document;
        doc.title = t('Presenter View · {name}', { name: w.name });
        // It's drawn with this window's styles, and its look (the theme, the palettes, the scale).
        for (const a of [...document.documentElement.attributes]) doc.documentElement.setAttribute(a.name, a.value);
        doc.head.replaceChildren(...[...document.head.querySelectorAll('style, link[rel="stylesheet"]')].map((n) => doc.importNode(n, true)));
        doc.body.replaceChildren();
        doc.body.style.margin = '0';
        const target = doc.createElement('div');
        doc.body.append(target);
        notesApp = mount(PresenterView, {
            target,
            props: {
                win,
                get w() { return w; },
                size,
                inst,
                templates,
                get at() { return at; },
                started,
                onturn: turn,
                onstop: stop
            }
        });
        win.addEventListener('keydown', key, true);
        win.addEventListener('pagehide', () => closeNotes(false));
        notesWin = win;
    }

    function closeNotes(close = true) {
        if (notesApp) void unmount(notesApp);
        notesApp = null;
        if (close && notesWin && !notesWin.closed) notesWin.close();
        notesWin = null;
    }

    // ── Keys and clicks ──────────────────────────────────────────────────────

    function key(e: KeyboardEvent) {
        if (typing(e)) return;
        // Nothing else acts on keys while presenting.
        e.stopImmediatePropagation();
        if (e.ctrlKey || e.metaKey || e.altKey) return;
        const k = e.key;
        if (['ArrowRight', 'ArrowDown', 'PageDown', ' ', 'Enter'].includes(k)) turn(1);
        else if (['ArrowLeft', 'ArrowUp', 'PageUp', 'Backspace'].includes(k)) turn(-1);
        else if (k === 'Home') go(0);
        else if (k === 'End') go(last);
        else if (k === 'Escape') stop();
        else if (k === 'f' || k === 'F') void fullScreen(!full);
        else if (k === 'n' || k === 'N') openNotes();
        else return;
        e.preventDefault();
    }

    const CONTROLS = 'a, button, input, select, textarea, label, [contenteditable], [role="button"], [role="slider"], [role="combobox"], [role="checkbox"], [role="switch"], [role="tab"], [role="option"], [role="menuitem"], [role="radio"]';

    function click(e: MouseEvent) {
        if ((e.target as Element | null)?.closest(CONTROLS)) return;
        turn(1);
    }

    onMount(() => {
        window.addEventListener('keydown', key, true);
        document.addEventListener('fullscreenchange', fullChanged);
        const gone = () => closeNotes();
        window.addEventListener('pagehide', gone);
        if (notes) openNotes();
        void fullScreen(true);
        return () => {
            window.removeEventListener('keydown', key, true);
            document.removeEventListener('fullscreenchange', fullChanged);
            window.removeEventListener('pagehide', gone);
            clearTimeout(leavingTimer);
            closeNotes();
            if (document.fullscreenElement === el) {
                leaving = true;
                void document.exitFullscreen().catch(() => {});
            }
        };
    });

</script>

<!-- svelte-ignore a11y_click_events_have_key_events -->
<div class="pr" role="presentation" bind:this={el} bind:clientWidth={roomW} bind:clientHeight={roomH} onclick={click} use:portal data-testid="presenting">
    {#if page}
        <FittedPage {inst} {size} {page} template={page.template ? templates[page.template] : undefined} number={at + 1} count={w.pages.length} room={{ w: roomW, h: roomH }} />
    {/if}
    <div class="pr-bar win-chrome">
        <Button size="xs" compact variant="ghost" icon="lucide:chevron-left" aria_label={t('Page Before')} tooltip={tip('The page before (←)')} disabled={at <= 0} onclick={() => turn(-1)} />
        <span class="pr-where">{t('{n} / {count}', { n: at + 1, count: w.pages.length })}</span>
        <Button size="xs" compact variant="ghost" icon="lucide:chevron-right" aria_label={t('Page After')} tooltip={tip('The page after (→, Space or a click)')} disabled={at >= last} onclick={() => turn(1)} />
        <Button size="xs" compact variant="ghost" icon="lucide:notebook-text" aria_label={t('Present with Notes')} tooltip={tip('The notes and the next page in a second window (N)')} onclick={openNotes} />
        <Button size="xs" compact variant="ghost" icon={full ? 'lucide:minimize' : 'lucide:maximize'} aria_label={full ? t('Exit Full Screen') : t('Full Screen')} tooltip={tip('Full screen on and off (F)')} onclick={() => void fullScreen(!full)} />
        <Button size="xs" compact variant="ghost" icon="lucide:x" aria_label={t('Stop Presenting')} tooltip={tip('Stop presenting (Esc)')} onclick={stop} />
    </div>
</div>

<style>

    .pr {
        position:        fixed;
        inset:           0;
        z-index:         var(--z-modal);
        display:         flex;
        align-items:     center;
        justify-content: center;
        background:      #000; /* a slide show's black, whatever the theme */
        cursor:          default;
    }

    /* Shown while the pointer is over it, as a slide show's controls are. */
    .pr-bar {
        position:         absolute;
        inset-block-end:  var(--space-md);
        inset-inline-start: var(--space-md);
        display:          flex;
        align-items:      center;
        gap:              var(--space-2xs);
        padding:          var(--space-3xs) var(--space-xs);
        border-radius:    var(--radius-md);
        background:       var(--colour-bg-surface);
        opacity:          0;
        transition:       opacity 0.2s;
    }

    .pr-bar:hover, .pr-bar:focus-within { opacity: 1; }

    .pr-where {
        padding-inline: var(--space-xs);
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-xs);
        font-variant-numeric: tabular-nums;
    }

</style>
