<!-- A canvas's toolbar (T panel, docs/editors/window/canvases.md#the-canvass-toolbar-and-sidebar),
     the Node Editor's Add list (../AddList.svelte): Blender's annotate tools and their pen, then
     the Add menu as sections, a note or a text, a window of an editor, a workspace's layout or a
     widget, each added in the middle of the view when clicked, or where it's let go when dragged
     onto the plane (`addDrop`). -->
<script lang="ts">

    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import AddList from '../AddList.svelte';
    import AnnotateTools from '../annotate/AnnotateTools.svelte';
    import type { Annotating } from '../annotate/annotating.svelte.ts';
    import { putPen } from '../annotate/strokes.ts';
    import type { AreaLeaf, Canvas } from '../layout.svelte.ts';
    import { canvasSpace } from './canvas.svelte.ts';
    import { CANVAS_ADD_DRAG_TYPE, addSections } from './add-menu.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area:       AreaLeaf;
        canvas:     Canvas;
        annotating: Annotating;
        /** The Add menu, placing what it adds in the middle of the view. */
        items:      () => MenuButtonItem[];
    }

    let { area, canvas, annotating, items }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = canvasSpace(area);

    const sections = $derived(addSections(items()));

</script>

{#snippet tools()}
    <AnnotateTools {annotating} pen={canvas.pen ?? {}} onpen={(p) => putPen(canvas, p)} />
{/snippet}

<AddList
    {sections}
    closed={space.closed}
    onfold={(key, closed) => { space.closed = { ...space.closed, [key]: closed }; }}
    {tools}
    icon="lucide:plus"
    onadd={(_, entry) => (entry as MenuButtonItem).onclick?.()}
    drag_type={CANVAS_ADD_DRAG_TYPE}
    drag_data={(section, entry) => JSON.stringify([section, entry.id])}
    tooltip={(entry) => entry.description ? tip('{description}\nClick to add in the middle of the view, or drag onto the plane.', { description: entry.description }) : tip('Click to add in the middle of the view, or drag onto the plane.')}
    search_label={t('Search')}
    empty={t('Nothing matches')}
/>
