<!-- Edit mode's Wiring view (docs/editors/dashboard/wiring.md#the-wiring-view), in a Svelte Flow of
     its own. -->
<script lang="ts">

    import { SvelteFlowProvider } from '@xyflow/svelte';
    import type { DashboardView } from './dashboard-view.svelte.ts';
    import type { DashboardInfo } from './dashboards.svelte.ts';
    import WiringCanvas from './WiringCanvas.svelte';

    interface Props {
        dv:        DashboardView;
        dashboard: DashboardInfo;
    }

    let { dv, dashboard }: Props = $props();

</script>

<SvelteFlowProvider>
    <WiringCanvas {dv} {dashboard} />
</SvelteFlowProvider>
