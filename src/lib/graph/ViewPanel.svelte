<!-- The sidebar's View tab, as Blender's node sidebar has: the group's frames as bookmarks
     (docs/editors/node-editor/nodes-and-links.md#frames-as-bookmarks). Picking one selects it and
     fits the view to it. -->
<script lang="ts">

    import TreeView, { type TreeNode } from '#lib/components/TreeView.svelte';
    import { useEditor } from './context.ts';
    import type { FrameEntry } from './editor.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** Select a frame and fit the view to it. */
        ongoto: (id: string) => void;
    }

    let { ongoto }: Props = $props();

    const editor = useEditor();

    const frames = $derived(editor.frameTree());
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
    const selected = $derived(editor.nodes.findLast((n) => n.selected && n.type === 'frame')?.id ?? '');

</script>

<div class="sb-section">
    <div class="sb-section-head">{t('Frames')}</div>
    {#if nodes.length}
        <div class="vp-frames" aria-label={t('Frames')}>
            <TreeView {nodes} expanded={open} {selected} onselect={(n) => ongoto(n.id)} />
        </div>
    {:else}
        <div class="sb-muted">{t('No frames. {key} joins the selected nodes in a new frame.', { key: t('Ctrl+J', null, 'key') })}</div>
    {/if}
</div>
