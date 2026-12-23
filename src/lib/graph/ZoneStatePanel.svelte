<!-- A State Output's saved state in the sidebar's Node tab: each key's values, Last Run and Run
     Count, as List Zone State gives them, the first SHOWN and how many more, with Reset for a
     key or all of them (docs/graph/zones/inspecting-and-editing.md#in-the-node-editor). Fetched as
     the node is selected, and again as the engine announces `zone_state` for its workflow. -->
<script lang="ts">

    import { onMount } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import { onDataChange, report } from '#lib/app/engine.svelte.ts';
    import { message } from '#lib/app/errors.ts';
    import { exact, relative } from '#lib/app/when.ts';
    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { useEditor, useWorkflow } from './context.ts';
    import { api } from './workflow/open-workflow.svelte.ts';
    import type { Item } from './types.ts';

    interface Props {
        /** The State Output's node id on this canvas. */
        node: string;
        /** Its state items, whose values are kept by id. */
        items: Item[];
    }

    let { node, items }: Props = $props();

    interface Kept { zone: string; key: string; values: Record<string, unknown>; last_run: string; run_count: number }

    /** Keys shown at most: past them, how many more. */
    const SHOWN = 50;
    /** A value's text at most, its whole in the tooltip up to TIP. */
    const SHORT = 60;
    const TIP = 600;

    const editor = useEditor();
    const wf = useWorkflow();

    // The zone's path in the workflow: a group instance's inside it is `instance/node`.
    const zone = $derived(editor.prefix + node);
    const base = $derived(`/api/workflows/${encodeURIComponent(wf.id)}/zone-state`);

    let states = $state<Kept[] | null>(null);
    /** How many keys there are, shown or not. */
    let total = $state(0);
    let failed = $state('');
    let confirming = $state(false);
    let asked = 0;

    async function load() {
        const ask = ++asked;
        try {
            const got = await api<{ states: Kept[]; total: number }>(`${base}?zone=${encodeURIComponent(zone)}&limit=${SHOWN}`);
            if (ask === asked) [states, total, failed] = [got.states, got.total, ''];
        } catch (e) {
            if (ask === asked) [states, failed] = [null, message(e)];
        }
    }

    $effect(() => {
        void zone;
        void base;
        void load();
    });

    onMount(() =>
        onDataChange((c) => {
            if (c.what === '*' || (c.what === 'zone_state' && c.workflow === wf.id)) void load();
        })
    );

    async function reset(key: string | null) {
        confirming = false;
        try {
            await api(`${base}/reset`, { method: 'POST', body: JSON.stringify({ zone, key }) });
        } catch (e) {
            report('error', rpt('Couldn’t reset the zone state: {error}', { error: message(e) }));
        }
        await load();
    }

    /** A value as short text, and its whole for the tooltip. */
    function text(v: unknown): { short: string; whole: string } {
        const whole = typeof v === 'string' ? v : (JSON.stringify(v) ?? '');
        const cut = (s: string, n: number) => (s.length > n ? `${s.slice(0, n)}…` : s);
        return { short: cut(whole, SHORT), whole: cut(whole, TIP) };
    }

    const seconds = (iso: string) => (iso ? Date.parse(iso) / 1000 : null);

</script>

<div class="sb-section">
    <div class="sb-section-head">
        <span data-tooltip={tip('What the last run that finished kept, by Key, which the next run starts from')}>{t('Saved State')}</span>
        <Button
            variant="ghost"
            size="sm"
            icon="lucide:rotate-ccw"
            aria_label={t('Reset every key')}
            tooltip={tip('Reset every key, so the next run starts from the starting values')}
            disabled={!states?.length}
            onclick={() => (total > 1 ? (confirming = true) : void reset(null))}
        />
    </div>

    {#if failed}
        <div class="sb-muted">{t('Couldn’t load the saved state: {error}', { error: failed })}</div>
    {:else if states && !states.length}
        <div class="sb-muted">{t('None yet. A run that finishes keeps it.')}</div>
    {:else if states}
        {#each states as s (s.key)}
            {@const at = seconds(s.last_run)}
            <div class="sb-entry zs-state">
                <div class="sb-row">
                    <div class="sb-grow zs-key">
                        {#if s.key}<span translate="no">{s.key}</span>{:else}<span class="sb-muted">{t('No key')}</span>{/if}
                    </div>
                    <Button
                        variant="ghost"
                        size="sm"
                        icon="lucide:rotate-ccw"
                        aria_label={s.key ? t('Reset “{key}”', { key: s.key }) : t('Reset the state with no key')}
                        tooltip={tip('Reset it, so its next run starts from the starting values')}
                        onclick={() => void reset(s.key)}
                    />
                </div>
                <div class="sb-row sb-row--indent zs-meta" data-tooltip={exact(at)}>
                    {t(['{n} run', '{n} runs'], { n: s.run_count })} · {relative(at)}
                </div>
                {#each items as it (it.id)}
                    {@const v = it.id in s.values ? text(s.values[it.id]) : null}
                    <div class="sb-row sb-row--indent zs-value" data-tooltip={v?.whole || undefined}>
                        <span class="zs-name">{it.name}</span>
                        {#if v}<span class="zs-text" translate="no">{v.short}</span>{:else}<span class="sb-muted">{t('Starting value')}</span>{/if}
                    </div>
                {/each}
            </div>
        {/each}
        {#if total > states.length}
            <div class="sb-muted">{t(['And {n} more key: List Zone State gives them all.', 'And {n} more keys: List Zone State gives them all.'], { n: total - states.length })}</div>
        {/if}
    {/if}
</div>

{#if confirming}
    <ConfirmDialog
        open
        title={t('Reset every key’s state?')}
        description={t(['Its {n} key starts again from the starting values. This can’t be undone.', 'Its {n} keys start again from the starting values. This can’t be undone.'], { n: total })}
        variant="danger"
        confirm_label={t('Reset')}
        onconfirm={() => void reset(null)}
        oncancel={() => (confirming = false)}
        onclose={() => (confirming = false)}
    />
{/if}

<style>

    .zs-key,
    .zs-text {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .zs-meta { color: var(--colour-text-secondary); }

    .zs-value { gap: var(--space-xs); min-inline-size: 0; }
    .zs-name  { color: var(--colour-text-secondary); flex: none; }
    .zs-text  { flex: 1; min-inline-size: 0; font-family: var(--font-family-mono); }

</style>
