<!-- The toolbar (T panel), at the left of the node editor: Blender's annotate tools and the pen
     they draw with (docs/editors/annotations.md#in-the-node-editor), then the Add menu as sections
     (the window's Add list, #lib/app/AddList.svelte), every node type, the workflow's groups, and
     assets by catalogue (docs/library/assets.md), so nodes are easy to find. Click one to add it
     in the middle of the view, or drag it onto the canvas. -->
<script lang="ts">

    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import AddList from '#lib/app/AddList.svelte';
    import { useEditor } from './context.ts';
    import { NODE_DRAG_TYPE } from './editor.svelte.ts';
    import { addItems, menuSections } from './add-items.ts';
    import { nodeSpace } from './NodeEditor.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import AnnotateTools from '#lib/app/annotate/AnnotateTools.svelte';
    import type { Annotating } from '#lib/app/annotate/annotating.svelte.ts';
    import { putPen } from '#lib/app/annotate/strokes.ts';

    interface Props {
        area:  AreaLeaf;
        /** Add a node type id, or `group:<definition id>`, in the middle of the view. */
        onadd: (type: string) => void;
        /** The canvas's Annotate tool, once the canvas is drawn. */
        annotating?: Annotating;
    }

    let { area, onadd, annotating }: Props = $props();

    const editor = useEditor();

    // Kept with the area, so closing and reopening the toolbar keeps collapsed categories (2979).
    // svelte-ignore state_referenced_locally
    const space = nodeSpace(area);

    // The Add menu's layout, a section per menu with nodes of its own ("Agents › Skills").
    const sections = $derived(menuSections(addItems(editor)));

</script>

{#snippet tools()}
    <AnnotateTools annotating={annotating!} pen={space.pen ?? {}} onpen={(p) => putPen(space, p)} disabled={editor.readonly} />
{/snippet}

<AddList
    {sections}
    closed={space.closed}
    onfold={(key, closed) => { space.closed = { ...space.closed, [key]: closed }; }}
    onadd={(_, entry) => onadd(entry.id)}
    drag_type={NODE_DRAG_TYPE}
    drag_data={(_, entry) => entry.id}
    tooltip={(entry) => entry.description ? tip('{description}\nClick to add, or drag onto the canvas.', { description: entry.description }) : tip('Click to add, or drag onto the canvas.')}
    search_label={t('Search nodes')}
    empty={t('No matching nodes')}
    tools={annotating ? tools : undefined}
/>
