<!-- What each node of a run did (docs/architecture/logging.md#in-info): shown under the run's
     entry in Info. Each node with its time, whether it was cached, and its inputs and outputs as
     recorded (long values cut, secrets hidden). Fetched once per run; the engine keeps the last
     50 runs' nodes. -->
<script lang="ts">

    import { onMount } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import ValueView from '#lib/graph/ValueView.svelte';
    import { nodeLabel } from '#lib/graph/registry.svelte.ts';
    import { milliseconds, seconds } from '#lib/app/when.ts';
    import { locale, rpt, t } from '#lib/i18n/i18n.svelte.ts';

    interface NodeRecord {
        node:          string;
        type:          string;
        label:         string;
        inputs:        Record<string, unknown>;
        outputs?:      Record<string, unknown>;
        duration_ms:   number;
        cached?:       boolean;
        side_effects?: string;
        error?:        string;
    }

    interface Props {
        run: string;
        /** Only the nodes inside this path: those of one tool call
         * (docs/editors/chat/chat-editor.md#activity). */
        under?: string;
    }

    let { run, under }: Props = $props();

    let nodes = $state<NodeRecord[] | null>(null);
    let failed = $state<string | null>(null);
    let open = $state<Record<string, boolean>>({});

    onMount(async () => {
        try {
            const res = await fetch(`/api/runs/${encodeURIComponent(run)}/activity`);
            if (!res.ok) throw new Error(res.status === 404 ? rpt('This run is too old: only the last 50 are kept.') : `engine responded ${res.status}`);
            const all: NodeRecord[] = (await res.json()).nodes;
            nodes = under ? all.filter((n) => n.node.startsWith(`${under}/`)) : all;
        } catch (e) {
            failed = e instanceof Error ? e.message : String(e);
        }
    });

    const ms = (n: number) => (n < 1000 ? milliseconds(n) : seconds(n / 1000, 2));

</script>

<div class="ra">
    {#if failed}
        <div class="ra-quiet">{failed}</div>
    {:else if !nodes}
        <div class="ra-quiet">{t('Loading…')}</div>
    {:else if !nodes.length}
        <div class="ra-quiet">{t('No nodes ran.')}</div>
    {:else}
        {#each nodes as n (n.node)}
            <div class="ra-node" class:ra-node--error={n.error}>
                <Button
                    size="xs" compact variant="ghost"
                    icon={open[n.node] ? 'lucide:chevron-down' : 'lucide:chevron-right'}
                    aria_label={open[n.node] ? t('Hide inputs and outputs') : t('Show inputs and outputs')}
                    onclick={() => (open[n.node] = !open[n.node])}
                />
                <div class="ra-label">{nodeLabel(n.type, n.label)}</div>
                <div class="ra-meta">
                    {n.cached ? t('cached') : ms(n.duration_ms)}{n.side_effects ? ` · ${t.node(n.side_effects).toLocaleLowerCase(locale())}` : ''}
                </div>
            </div>
            {#if n.error}<div class="ra-error">{n.error}</div>{/if}
            {#if open[n.node]}
                <div class="ra-values">
                    {#each Object.entries(n.inputs) as [k, v] (k)}
                        <div class="ra-name">{k}</div>
                        <div class="ra-value"><ValueView value={v} /></div>
                    {/each}
                    {#if n.outputs}
                        {#each Object.entries(n.outputs) as [k, v] (k)}
                            <div class="ra-name ra-name--out">→ {k}</div>
                            <div class="ra-value"><ValueView value={v} /></div>
                        {/each}
                    {/if}
                </div>
            {/if}
        {/each}
    {/if}
</div>

<style>

    .ra {
        margin-top:    var(--space-2xs);
        padding:       var(--space-3xs) var(--space-2xs);
        border-inline-start:   2px solid var(--colour-border-default);
        background:    var(--colour-bg-surface);
        border-radius: var(--radius-sm);
    }

    .ra-node {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .ra-label { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

    .ra-meta {
        color:                var(--colour-text-tertiary);
        font-variant-numeric: tabular-nums;
        white-space:          nowrap;
    }

    .ra-node--error .ra-label,
    .ra-error { color: var(--colour-feedback-error-text); }

    .ra-error { padding-inline-start: calc(var(--control-compact-height, 1.5rem) + var(--space-2xs)); }

    .ra-values {
        display:               grid;
        grid-template-columns: auto 1fr;
        gap:                   var(--space-3xs) var(--space-sm);
        margin-block:                var(--space-3xs) var(--space-2xs);
        margin-inline:                calc(var(--control-compact-height, 1.5rem) + var(--space-2xs)) 0;
    }

    .ra-name { color: var(--colour-text-secondary); }
    .ra-name--out { color: var(--colour-feedback-success); }

    .ra-value { min-width: 0; max-height: 12rem; overflow: auto; }

    .ra-quiet { color: var(--colour-text-secondary); padding: var(--space-3xs); }

</style>
