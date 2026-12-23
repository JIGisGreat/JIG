<!-- A canvas's windows in view (docs/editors/window/canvases.md), on its plane in one
     stack with the notes (./stack.ts): each moved, resized and selected (./arrange.svelte.ts), with its title bar's buttons
     and right-click menu. Drawn in a steady order, so bringing one to the front never moves what's
     on the page (a moved frame would load again); the front is the z-order. -->
<script lang="ts">

    import WindowFrame from './WindowFrame.svelte';
    import type { Canvas, CanvasWindow, Workspace } from '../layout.svelte.ts';
    import { openContextMenu } from '../context-menu.svelte.ts';
    import type { Arrange } from './arrange.svelte.ts';
    import { closeWindows, goToWindow, raiseWindow, toggleWindowMaximized } from './windows.svelte.ts';
    import { stacked, windowMenu } from './menus.ts';
    import { orderItem } from './order.svelte.ts';
    import { alignItem } from './align.svelte.ts';
    import { frameItems } from './frames.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        ws:       Workspace;
        canvas:   Canvas;
        arrange:  Arrange;
        /** The windows in view or near it, in a steady order. */
        shown:    CanvasWindow[];
        /** Each one's `z-index`, from the stack (./stack.ts). */
        z:        Map<string, number>;
        /** The one filling the view. */
        max:      CanvasWindow | undefined;
        zoom:     number;
        u:        number;
        /** Zoomed far out: outlines. */
        outlined: boolean;
    }

    let { ws, canvas, arrange, shown, z, max, zoom, u, outlined }: Props = $props();

    let renaming = $state<string | null>(null);

    function close(ids: string[]) {
        closeWindows(ws, ids);
        arrange.selected = arrange.selected.filter((id) => !ids.includes(id));
    }

    function maximize(id: string) {
        arrange.selected = [];
        toggleWindowMaximized(canvas, id);
    }

    /** A right-click acts on every window selected, the one clicked among them; the one
        maximized alone. */
    function menu(e: MouseEvent, win: CanvasWindow) {
        e.preventDefault();
        e.stopPropagation();
        if (!arrange.selected.includes(win.id)) arrange.selected = [win.id];
        const ids = max ? [win.id] : arrange.selected.filter((id) => canvas.windows.some((w) => w.id === id));
        openContextMenu(e.clientX, e.clientY, windowMenu(ids, {
            maximized: !!max, rename: () => (renaming = win.id), maximize: () => maximize(win.id), close: () => close(ids),
            align: max ? undefined : alignItem(ws, stacked(canvas, arrange.selected)),
            order: max ? undefined : orderItem(ws, stacked(canvas, arrange.selected)),
            frames: max ? undefined : frameItems(ws, stacked(canvas, arrange.selected), (f) => (arrange.selected = [f.id]))
        }), t('Window'));
    }

</script>

{#each shown as win (win.id)}
    <WindowFrame
        {win}
        {u}
        zoom={max ? 1 : zoom}
        z={z.get(win.id) ?? 0}
        selected={arrange.selected.includes(win.id)}
        faded={arrange.dock?.moving === win.id}
        maximized={max === win}
        hidden={!!max && max !== win}
        outline={outlined && max !== win}
        renaming={renaming === win.id}
        onrenamed={() => (renaming = null)}
        onbar={(e) => arrange.startMove(e, win)}
        onedge={(e, edge) => arrange.startResize(e, win, edge)}
        onused={() => raiseWindow(canvas, win.id)}
        onmenu={(e) => menu(e, win)}
        onmaximize={() => maximize(win.id)}
        onclose={() => close([win.id])}
        ongo={() => goToWindow(canvas, win.id)}
    />
{/each}
