<!-- An area widget's body (docs/editors/dashboard/placements.md#area-widgets): an area with an
     editor in it, as in a workspace, but fixed in place: no corner zones, splits or joins. Its
     editor is the placement's, shared by every area showing the dashboard and saved as it changes,
     unless the dashboard keeps its author's state (author-state.svelte.ts). On a phone it's the
     phone's own copy, never saved, and its toolbar and sidebar stay docked in it
     (docs/editors/window/phone.md). In Edit mode
     it's inert under a cover, so the widget can be moved and resized. -->
<script lang="ts">

    import Area from '#lib/app/Area.svelte';
    import { embedded, isApart, layout } from '#lib/app/layout.svelte.ts';
    import { dockRegions } from '#lib/app/phone/phone.svelte.ts';
    import { stable, nestDashboard, WidgetArea, widgetEditor, widgetOnPhone } from './area-widgets.svelte.ts';
    import { saveWidgetArea, type DashboardInfo, type Placement } from './dashboards.svelte.ts';

    interface Props {
        dashboard: DashboardInfo;
        placement: Placement;
        /** The area showing the dashboard. */
        host:      string;
        depth:     number;
        edit:      boolean;
    }

    let { dashboard, placement, host, depth, edit }: Props = $props();

    // svelte-ignore state_referenced_locally
    const phone = widgetOnPhone(isApart(host));
    // svelte-ignore state_referenced_locally
    const editor = widgetEditor(dashboard.id, placement, phone);
    dockRegions();
    // svelte-ignore state_referenced_locally
    const leaf = new WidgetArea(`${host}~${dashboard.id}~${placement.id}`, editor);

    // A dashboard shown in it is one deeper.
    // svelte-ignore state_referenced_locally
    nestDashboard(depth + 1);

    $effect(() => {
        embedded[leaf.id] = { leaf, host };
        return () => {
            delete embedded[leaf.id];
            if (layout.hovered === leaf.id) layout.hovered = host;
        };
    });

    // Saved as it changes, once it settles; at once if the widget goes away first.
    let pending: (() => void) | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;

    $effect(() => {
        const now = $state.snapshot(editor);
        if (phone || dashboard.keep_author || stable(now) === stable(placement.area ?? null)) {
            clearTimeout(timer);
            pending = null;
            return;
        }
        const d = dashboard;
        const id = placement.id;
        pending = () => void saveWidgetArea(d, id, now);
        clearTimeout(timer);
        timer = setTimeout(flush, 1500);
    });

    function flush() {
        clearTimeout(timer);
        const save = pending;
        pending = null;
        save?.();
    }

    $effect(() => flush);

</script>

<div class="aw" inert={edit}>
    <Area area={leaf} />
</div>

<style>

    .aw {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-height:     0;
    }

    .aw :global(> .area) { border-radius: 0; }

</style>
