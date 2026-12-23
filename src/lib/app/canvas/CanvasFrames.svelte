<!-- The canvas sidebar's View tab, as the Node Editor's
     (docs/editors/window/canvas-items.md#frames-on-a-canvas): its frames as bookmarks, a tree by
     which frame each is in. Picking one selects it and fits the view to it. -->
<script lang="ts">

    import TreeView, { type TreeNode } from '#lib/components/TreeView.svelte';
    import type { Canvas } from '../layout.svelte.ts';
    import { canvasFrames } from './frames.svelte.ts';
    import type { FrameEntry } from './frames.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        canvas:   Canvas;
        /** What's selected on the plane, to mark the frame among it. */
        selected: string[];
        /** Select a frame and fit the view to it. */
        ongoto:   (id: string) => void;
    }

    let { canvas, selected, ongoto }: Props = $props();

    const frames = $derived(canvasFrames(canvas));
    const tree = (f: FrameEntry): TreeNode => ({ id: f.id, label: f.label, icon: 'lucide:frame', children: f.children.length ? f.children.map(tree) : undefined });
    const nodes = $derived(frames.map(tree));
    // Frames with frames in them start open.
    const open = $derived.by(() => {
        const out: string[] = [];
        const stack = [...frames];
        while (stack.length) {
            const f = stack.pop()!;
            if (f.children.length) out.push(f.id);
            stack.push(...f.children);
        }
        return out;
    });
    const chosen = $derived(selected.findLast((id) => canvas.notes?.some((n) => n.id === id && n.kind === 'frame')) ?? '');

</script>

<div class="sb-section">
    <div class="sb-section-head">{t('Frames')}</div>
    {#if nodes.length}
        <div aria-label={t('Frames')}>
            <TreeView {nodes} expanded={open} selected={chosen} onselect={(n) => ongoto(n.id)} />
        </div>
    {:else}
        <div class="sb-muted">{t('No frames. {key} puts the selected in a new frame.', { key: t('Ctrl+J', null, 'key') })}</div>
    {/if}
</div>
