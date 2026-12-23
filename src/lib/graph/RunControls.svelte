<!-- The node editor header's run controls (docs/editors/node-editor/header-and-sidebar.md#header):
     Cancel and Cancel All while a run is under way, how many runs Run queues, Run, Live, the Cache
     menu, and clearing the skipped routes' dimming. The header's View menu shows the same Cache
     menu (`cacheItems`). -->
<script lang="ts" module>

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    // The routes the shown run skipped stay dimmed until the next run, or until this clears them.
    export const skippedTip = () => tip('Routes a switch didn’t take are dimmed: click to show them as usual until the next run');

</script>

<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import MenuButton, { type MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import { engine } from '#lib/app/engine.svelte.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { toast } from '#lib/state/toast.svelte.ts';
    import { locale, rpt } from '#lib/i18n/i18n.svelte.ts';
    import { bytes } from '#lib/utils/bytes.ts';
    import type { GraphEditor } from './editor.svelte.ts';
    import type { Workflow } from './workflow.svelte.ts';
    import { nodeSpace } from './NodeEditor.svelte';

    interface Props {
        area:   AreaLeaf;
        wf:     Workflow;
        editor: GraphEditor | undefined;
    }

    let { area, wf, editor }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = nodeSpace(area);

    const run = $derived(wf.run);
    // A workflow with parameters says where they're set, as its Input node does (Q-19).
    const takes = $derived(!!editor && editor.path.length === 1 && editor.iface.inputs.length > 0);

    // ── The cache (docs/graph/execution/caching-and-live-runs.md#caching)
    // ──────────────────────────

    /** How many results this workflow's nodes have in the cache, and the cache's size. */
    let cache_info = $state<{ workflow_entries: number; entries: number; bytes: number } | null>(null);

    async function refresh_cache_info() {
        const id = wf.id;
        try {
            const r = await fetch(`/api/cache?${new URLSearchParams({ workflow: id })}`);
            if (r.ok && wf.id === id) cache_info = await r.json();
        } catch { /* shown as unknown */ }
    }

    // After each run of the workflow ends (it may have stored results), and for another workflow.
    $effect(() => {
        void wf.id;
        const status = run.status;
        if (status !== 'starting' && status !== 'running' && status !== 'queued') void refresh_cache_info();
    });



    async function clear_cache(all: boolean) {
        const n = await run.clearCache(undefined, all);
        void refresh_cache_info();
        toast.info(n ? rpt(['Forgot {n} cached result', 'Forgot {n} cached results'], { n }) : rpt('Nothing was cached'), 2500);
    }

    /** The Cache menu, here and in the header's View menu. */
    export function cacheItems(): MenuButtonItem[] {
        const n = cache_info?.workflow_entries ?? 0;
        const total = cache_info?.entries ?? 0;
        return [
            {
                id: 'reuse',
                label: t('Reuse Cached Results'),
                description: tip('Runs from this area reuse the results of nodes whose inputs haven\'t changed since an earlier run. Runs started anywhere else never do.'),
                checked: space.cache !== false,
                onclick: () => (space.cache = space.cache === false)
            },
            { id: 'fresh', label: t('Run Fresh'), keys: t('Ctrl+Shift+Enter', null, 'key'), icon: 'lucide:refresh-cw', description: tip('Run every node again, and cache the new results'), onclick: () => void run.start({ cache: 'refresh', count: editor?.runCount() }) },
            {
                id: 'clear',
                label: t('Clear This Workflow\'s Results'),
                hint: n ? n.toLocaleString(locale()) : undefined,
                icon: 'lucide:eraser',
                separator: true,
                disabled: !n,
                onclick: () => void clear_cache(false)
            },
            { id: 'clear-all', label: t('Clear All Results'), hint: total ? bytes(cache_info?.bytes ?? 0) : undefined, disabled: !total, onclick: () => void clear_cache(true) }
        ];
    }

</script>

{#if run.running}
    <Button size="xs" compact variant="danger" icon="lucide:square" tooltip={tip('Cancel the run ({key})', { key: t('Esc', null, 'key') })} onclick={() => run.cancel()}>{t('Cancel')}</Button>
    <!-- Cancel stops one and the next starts, as ComfyUI's does: this stops the rest too. -->
    {#if run.together > 1}
        <Button size="xs" compact variant="danger" icon="lucide:list-x" tooltip={tip(['Cancel this run and the {n} queued with it', 'Cancel this run and the {n} queued with it'], { n: run.together - 1 })} onclick={() => run.cancel(true)}>{t('Cancel All')}</Button>
    {/if}
{/if}
<!-- How many runs Run queues, each its own (ComfyUI's batch count). -->
<div class="rc-count" data-tooltip={tip('How many runs Run queues, each its own, Seed nodes moving for each')}>
    <NumberField compact integer label={t('Runs')} min={1} max={engine.max_count} aria_label={t('Runs to queue')} value={space.count ?? 1} onchange={(v) => (space.count = Math.round(v))} />
</div>
<Button
    size="xs" compact
    icon="lucide:play"
    tooltip={run.running
        ? tip('Run again when this run is done ({key})', { key: t('Ctrl+Enter', null, 'key') })
        : takes ? tip('Run ({key}). Its parameters are set in the sidebar (N) › Workflow', { key: t('Ctrl+Enter', null, 'key') }) : tip('Run ({key})', { key: t('Ctrl+Enter', null, 'key') })}
    onclick={() => run.start({ cache: editor?.cacheMode() ?? 'off', count: editor?.runCount() })}
>{run.running ? t('Queue') : t('Run')}</Button>
<!-- Live: the Viewer, else the Group Output, runs again as the workflow changes
     (docs/graph/execution/caching-and-live-runs.md#live-runs). -->
<Button
    size="xs" compact
    variant={space.live ? 'solid' : 'ghost'}
    icon="lucide:zap"
    tooltip={space.live
        ? tip('Live: the Viewer, else the Group Output, runs again as you change the workflow, reusing slow nodes\' cached results. Click to stop')
        : tip('Live: run the Viewer, else the Group Output, again as you change the workflow. Slow nodes and those with side effects run only with Run')}
    onclick={() => (space.live = !space.live)}
>{t('Live')}</Button>
<!-- The cache: reuse on or off, Run Fresh, and clearing. Faded while reuse is off. -->
<div class="rc-cache" class:is-off={space.cache === false} onpointerenter={() => void refresh_cache_info()} role="presentation">
    <MenuButton
        size="xs" compact
        icon="lucide:database"
        heading={t('Cache')}
        aria_label={t('Cache')}
        tooltip={space.cache === false
            ? tip('Cache: off. Every run from this area runs every node')
            : cache_info?.workflow_entries
                ? tip(['Cache: runs from this area reuse results while inputs stay the same ({n} cached for this workflow)', 'Cache: runs from this area reuse results while inputs stay the same ({n} cached for this workflow)'], { n: cache_info.workflow_entries })
                : tip('Cache: runs from this area reuse results while inputs stay the same')}
        items={cacheItems}
    />
</div>
<!-- Lit while the shown run's skipped routes are dimmed; clicking takes the dimming off. -->
<Button
    size="xs" compact
    variant={run.skipped.size ? 'solid' : 'ghost'}
    icon="lucide:route-off"
    aria_label={t('Clear skipped dimming')}
    tooltip={run.skipped.size ? skippedTip() : tip('Nothing is dimmed: routes a run skips are dimmed until the next run')}
    disabled={!run.skipped.size}
    onclick={() => run.clearSkipped()}
/>

<style>

    .rc-cache { display: inline-flex; }

    .rc-count { width: 7.5rem; }

    .rc-cache.is-off { opacity: 0.5; }

</style>
