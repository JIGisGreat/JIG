<!-- One terminal session in an area: xterm.js connected to the engine's pseudo-terminal over
     `/api/terminals/<id>` (docs/editors/terminal.md). It takes the session's recent output when it
     connects, reconnects if the engine restarts, and is coloured from the theme's tokens. -->
<script lang="ts">

    import { onMount } from 'svelte';
    import { socketProtocols } from '#lib/app/account/session-key.ts';
    import { Terminal, type ITheme } from '@xterm/xterm';
    import { FitAddon } from '@xterm/addon-fit';
    import '@xterm/xterm/css/xterm.css';
    import { lookKey } from '#lib/components/chart-look.svelte.ts';
    import { report } from '#lib/app/engine.svelte.ts';
    import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
    import { askFirst } from '#lib/app/asking.svelte.ts';
    import { ANSI_COLOURS } from '#lib/utils/ansi.ts';
    import { canReadClipboard, copyText } from '#lib/utils/clipboard.ts';
    import { loadTerminals, updateSession, type TerminalControls } from './terminals.svelte.ts';
    import { canvasZoom, counterScale } from '#lib/app/canvas/zoom.svelte.ts';

    interface Props {
        id: string;
        /** Called with the view's controls once it's ready, for the header and menus. */
        onready?: (view: TerminalControls) => void;
        oncontextmenu?: (e: MouseEvent) => void;
    }

    let { id, onready, oncontextmenu }: Props = $props();

    let host = $state<HTMLDivElement>();
    let term: Terminal | null = null;

    /** The text's size in pixels; on a zoomed canvas, the terminal draws itself at the zoom, as
        xterm.js measures the pointer against what it drew (app/canvas/zoom.svelte.ts). */
    const FONT_SIZE = 13;
    const zoom = canvasZoom();
    $effect(() => {
        const size = FONT_SIZE * zoom.settled;
        if (term && term.options.fontSize !== size) term.options.fontSize = size;
    });
    let socket: WebSocket | null = null;
    let closed = false;
    /** While the session's backlog is drawn after connecting: what xterm.js answers to the queries
        in it (where the cursor is, the colours) goes nowhere, or each reconnect would type the
        answers into the shell again. */
    let replaying = false;
    let retry: ReturnType<typeof setTimeout> | null = null;

    function send(message: Record<string, unknown>) {
        if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message));
    }

    // ── Colours ──────────────────────────────────────────────────────────────

    /** A CSS colour (a token, color-mix, oklch…) as #rrggbb, which xterm understands. */
    function rgb(probe: HTMLElement, ctx: CanvasRenderingContext2D, value: string): string {
        probe.style.color = value;
        ctx.clearRect(0, 0, 1, 1);
        ctx.fillStyle = getComputedStyle(probe).color;
        ctx.fillRect(0, 0, 1, 1);
        const [r, g, b] = ctx.getImageData(0, 0, 1, 1).data;
        return `#${[r, g, b].map((n) => n.toString(16).padStart(2, '0')).join('')}`;
    }

    /** The theme's colours for the terminal: its text and selection, and the sixteen ANSI colours
        from the feedback and palette tokens (`ANSI_COLOURS`), so they read on light and dark
        themes alike. */
    function theme(): ITheme {
        if (!host) return {};
        const probe = document.createElement('div');
        probe.style.display = 'none';
        host.append(probe);
        const ctx = document.createElement('canvas').getContext('2d', { willReadFrequently: true })!;
        const c = (v: string) => rgb(probe, ctx, v);
        const mix = (a: string, pct: number) => c(`color-mix(in srgb, var(${a}) ${pct}%, var(--colour-bg-base))`);
        // The sixteen as Info shows a container's output (`utils/ansi.ts`).
        const [black, red, green, yellow, blue, magenta, cyan, white, brightBlack, brightRed, brightGreen, brightYellow, brightBlue, brightMagenta, brightCyan, brightWhite] = ANSI_COLOURS.map(c);
        const out: ITheme = {
            background: '#00000000',
            foreground: c('var(--colour-text-primary)'),
            cursor: c('var(--colour-text-primary)'),
            cursorAccent: c('var(--colour-bg-base)'),
            selectionBackground: mix('--colour-primary', 35),
            black, red, green, yellow, blue, magenta, cyan, white,
            brightBlack, brightRed, brightGreen, brightYellow, brightBlue, brightMagenta, brightCyan, brightWhite
        };
        probe.remove();
        return out;
    }

    function recolour() {
        if (term) term.options.theme = theme();
    }

    // The side or the theme changed: after the page has the new tokens.
    $effect(() => {
        void lookKey();
        requestAnimationFrame(recolour);
    });

    // ── The connection ───────────────────────────────────────────────────────

    function connect() {
        if (closed) return;
        const ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/api/terminals/${encodeURIComponent(id)}`, socketProtocols());
        ws.binaryType = 'arraybuffer';
        socket = ws;
        ws.onmessage = (e) => {
            if (!term) return;
            if (typeof e.data !== 'string') {
                term.write(new Uint8Array(e.data));
                return;
            }
            const m = JSON.parse(e.data);
            if (m.type === 'hello') {
                // The backlog follows: start from a clean screen, so a reconnect doesn't repeat it.
                replaying = true;
                term.reset();
                updateSession(id, { cwd: m.cwd, running: m.running, exit_code: m.exit_code });
                send({ type: 'resize', cols: term.cols, rows: term.rows });
            } else if (m.type === 'replayed') {
                // Written in order, so this runs once the backlog before it has been drawn.
                term.write('', () => (replaying = false));
            } else if (m.type === 'cwd') {
                updateSession(id, { cwd: m.cwd });
            } else if (m.type === 'exit') {
                updateSession(id, { running: false, exit_code: m.code });
            } else if (m.type === 'clear') {
                term.clear();
            }
        };
        ws.onclose = (e) => {
            if (socket === ws) socket = null;
            if (closed) return;
            if (e.code === 4404 || e.code === 4403) {
                // Gone (the engine restarted) or refused: the list says what's left.
                if (e.code === 4403) report('error', rpt('The terminal refused the connection: {reason}', { reason: e.reason }));
                void loadTerminals();
                return;
            }
            // The engine is restarting, or the session closed: try again while it's listed.
            retry = setTimeout(connect, 1000);
        };
    }

    // ── Clipboard and the controls ───────────────────────────────────────────

    function copy() {
        const text = term?.getSelection();
        if (text) copyText(text).catch(() => report('warning', rpt("The browser didn't allow copying.")));
    }

    function paste() {
        if (!canReadClipboard()) {
            report('info', rpt('The browser only lets this page read the clipboard over HTTPS or on localhost. Use Ctrl+Shift+V.'), {}, 4000);
            return;
        }
        void navigator.clipboard
            .readText()
            .then((text) => {
                term?.paste(text);
                term?.focus();
            })
            .catch(() => report('warning', rpt("The browser didn't allow reading the clipboard. Use Ctrl+Shift+V.")));
    }

    // Keys the terminal leaves to the window or handles as copy and paste.
    function keys(e: KeyboardEvent): boolean {
        if (e.type !== 'keydown') return true;
        const ctrl = e.ctrlKey || e.metaKey;
        const key = e.key.toLowerCase();
        if (ctrl && e.shiftKey && key === 'c') {
            e.preventDefault();
            copy();
            return false;
        }
        // The browser pastes into the terminal (its paste event), as with Shift+Insert.
        if (ctrl && e.shiftKey && key === 'v') return false;
        // With text selected, Ctrl+C copies it, as most terminals do; otherwise it interrupts.
        if (ctrl && !e.shiftKey && !e.altKey && key === 'c' && term?.hasSelection()) {
            e.preventDefault();
            copy();
            term.clearSelection();
            return false;
        }
        // Window shortcuts: maximize the area, change workspace.
        if (ctrl && !e.altKey && !e.shiftKey && (e.key === ' ' || e.key === 'PageUp' || e.key === 'PageDown')) return false;
        return true;
    }

    /** A link a program printed, opened in a new tab once the user says so. */
    async function openLink(uri: string) {
        let url: URL;
        try {
            url = new URL(uri);
        } catch {
            return;
        }
        if (url.protocol !== 'http:' && url.protocol !== 'https:') return;
        const go = await askFirst({
            title: t('Open Link?'),
            description: rpt('A program in the Terminal printed this link: {url}', { url: url.href }),
            label: t('Open Link')
        });
        if (go) window.open(url.href, '_blank', 'noopener,noreferrer');
    }

    onMount(() => {
        const t = new Terminal({
            allowTransparency: true,
            cursorBlink: true,
            fontFamily: getComputedStyle(host!).getPropertyValue('--font-family-mono').trim() || 'monospace',
            fontSize: FONT_SIZE * zoom.settled,
            lineHeight: 1.15,
            scrollback: 5000,
            macOptionIsMeta: true,
            theme: theme(),
            // A program's link (OSC 8) is asked about in JIG's own dialog, never the browser's
            // `confirm()`, and only a web address opens (docs/editors/terminal.md#layout).
            linkHandler: { activate: (_e, uri) => void openLink(uri), allowNonHttpProtocols: false }
        });
        const fit = new FitAddon();
        t.loadAddon(fit);
        t.open(host!);
        term = t;
        t.attachCustomKeyEventHandler(keys);
        t.onData((data) => {
            if (!replaying) send({ type: 'input', data });
        });
        t.onBinary((data) => {
            if (!replaying) send({ type: 'binary', data });
        });
        t.onResize(({ cols, rows }) => send({ type: 'resize', cols, rows }));

        let frame = 0;
        const refit = () => {
            cancelAnimationFrame(frame);
            frame = requestAnimationFrame(() => {
                if (host && host.clientWidth > 0 && host.clientHeight > 0) fit.fit();
            });
        };
        const observer = new ResizeObserver(refit);
        observer.observe(host!);
        refit();
        const scheme = matchMedia('(prefers-color-scheme: dark)');
        scheme.addEventListener('change', recolour);

        connect();
        onready?.({
            copy,
            paste,
            selectAll: () => {
                t.selectAll();
                t.focus();
            },
            clear: () => {
                send({ type: 'clear' });
                t.focus();
            },
            focus: () => t.focus(),
            hasSelection: () => t.hasSelection()
        });

        return () => {
            closed = true;
            if (retry) clearTimeout(retry);
            cancelAnimationFrame(frame);
            observer.disconnect();
            scheme.removeEventListener('change', recolour);
            socket?.close();
            t.dispose();
            term = null;
        };
    });

</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="tv" dir="ltr" style={counterScale(zoom.settled)} bind:this={host} oncontextmenu={oncontextmenu}></div>

<style>

    .tv {
        position: absolute;
        inset-block:    var(--space-2xs) 0;
        inset-inline:    var(--space-xs) 0;
    }

    .tv :global(.xterm) {
        height: 100%;
    }

    /* The base layer gives bare spans the body font, and xterm draws each character in one. */
    .tv :global(.xterm span) {
        font-family: inherit;
        font-size:   inherit;
        line-height: inherit;
    }

    .tv :global(.xterm-viewport) {
        background-color: transparent !important;
    }

</style>
