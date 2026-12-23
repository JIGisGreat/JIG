<!-- How much of a model's context fits on this machine (docs/editors/agents.md#sidebar-n): the
     context that fits beside it, or why it doesn't, the GPU's memory as a bar of segments with a
     legend, the GPU and system memory, and how it's estimated. From `modelInfo`; in the Agents
     editor's sidebar and a model's details in Preferences (ModelDetails). -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { listOf } from '#lib/utils/list.ts';
    import { bytes } from '#lib/utils/bytes.ts';
    import Icon from '#lib/components/Icon.svelte';
    import { memoryBar, tokens, type ModelInfo } from './models.svelte.ts';

    interface Props {
        ok: ModelInfo;
    }

    let { ok }: Props = $props();

    // The GPU's memory, as a bar of segments (`memoryBar`), each one's size written in it where it
    // fits, and the legend under the bar saying them all with the total; past the GPU's end, in a
    // colour of its own, what of the model is in system memory. In Apple's one pool, nothing is.
    const labels: Record<string, string> = $derived({ others: t('Other Programs'), models: t('Other Models'), own: t('This Model'), free: t('Free') });
    const gpu = $derived.by(() => {
        const bar = memoryBar(ok);
        return bar && { ...bar, segments: bar.parts.map((p) => ({ ...p, label: labels[p.key] })) };
    });

    const pct = (n: number, of: number) => `${Math.max(0, Math.min(100, (n / of) * 100))}%`;

</script>

<div class="mf">
    {#if ok.fit}
        {@const fit = ok.fit}
        {#if fit.on_cpu}
            {#if !fit.weights_fit}
                <div class="mf-warn"><Icon icon="lucide:triangle-alert" size="0.9em" colour="currentColor" /> {t('The model is larger than the system memory free now.')}</div>
            {:else if fit.whole}
                <div class="mf-big">{t('Its whole {tokens} context', { tokens: tokens(ok.context_length) })}</div>
            {:else}
                <div class="mf-big">{t('≈ {tokens} tokens of context', { tokens: tokens(fit.context) })}</div>
            {/if}
            <div class="mf-hint">{gpu ? t('Its settings keep it off the GPU: it runs on the CPU, which is much slower, and its context is counted in system memory.') : t('There’s no GPU: it runs on the CPU, which is much slower, and its context is counted in system memory.')}</div>
        {:else if gpu}
            {#if gpu.one && !fit.weights_fit}
                <div class="mf-warn"><Icon icon="lucide:triangle-alert" size="0.9em" colour="currentColor" /> {fit.alone.weights_fit ? t('Other programs leave too little memory for the model now.') : t('The model is larger than the memory Apple’s GPU can keep.')}</div>
            {:else if !fit.alone.weights_fit && fit.limit !== 'ram'}
                <div class="mf-warn"><Icon icon="lucide:triangle-alert" size="0.9em" colour="currentColor" /> {t('The model alone is larger than the GPU’s memory: part of it will run on the CPU.')}</div>
            {:else if !fit.weights_fit && fit.limit === 'ram'}
                <div class="mf-warn"><Icon icon="lucide:triangle-alert" size="0.9em" colour="currentColor" /> {t('The part its settings keep in system memory is larger than what’s free there now.')}</div>
            {:else if !fit.weights_fit}
                <div class="mf-warn"><Icon icon="lucide:triangle-alert" size="0.9em" colour="currentColor" /> {t('Other programs leave too little of the GPU for the model now: part of it would run on the CPU.')}</div>
            {:else if fit.whole}
                <div class="mf-big">{t('Its whole {tokens} context', { tokens: tokens(ok.context_length) })}</div>
            {:else}
                <div class="mf-big">{t('≈ {tokens} tokens of context', { tokens: tokens(fit.context) })}</div>
            {/if}
            {#if fit.weights_fit && fit.limit === 'ram' && !fit.whole}
                <div class="mf-hint">{t('Limited by system memory, where its settings keep part of its context.')}</div>
            {:else if fit.limited && fit.alone.weights_fit && !ok.loaded}
                <!-- It fits on this machine: other programs, which JIG can't unload, limit it now.
                     Nothing to fix, so not a warning, and not said once it's loaded with its context. -->
                <div class="mf-info">
                    <Icon icon="lucide:info" size="0.9em" colour="currentColor" />
                    {fit.alone.whole ? t('Limited now by other programs. With the GPU to itself, its whole {tokens} context.', { tokens: tokens(ok.context_length) }) : t('Limited now by other programs. With the GPU to itself, ≈ {tokens} tokens of context.', { tokens: tokens(fit.alone.context) })}
                </div>
            {/if}
            {@const scale = gpu.total + gpu.spill}
            <div class="mf-bar" role="img" aria-label={listOf([...gpu.segments.map((g) => t('{part}: {size}', { part: g.label, size: bytes(g.size) })), ...(gpu.spill ? [t('In System Memory: {size}', { size: bytes(gpu.spill) })] : [])])}>
                {#each gpu.segments as g (g.key)}
                    <div class="mf-seg is-{g.key}" class:is-loaded={!!ok.loaded} style:width={pct(g.size, scale)}>
                        <div class="mf-seg-size">{bytes(g.size)}</div>
                    </div>
                {/each}
                {#if gpu.spill}
                    <div class="mf-seg is-spill" style:width={pct(gpu.spill, scale)}>
                        <div class="mf-seg-size">{bytes(gpu.spill)}</div>
                    </div>
                {/if}
            </div>
            <div class="mf-legend">
                {#each gpu.segments as g (g.key)}
                    <div class="mf-swatch is-{g.key}" class:is-loaded={!!ok.loaded}></div><div class="mf-k">{g.label}</div><div class="mf-num">{bytes(g.size)}</div>
                {/each}
                <div></div><div class="mf-k">{t('Total')}</div><div class="mf-num">{bytes(gpu.total)}</div>
                {#if gpu.spill}
                    <div class="mf-swatch is-spill"></div><div class="mf-k">{t('In System Memory')}</div><div class="mf-num">{bytes(gpu.spill)}</div>
                {/if}
            </div>
        {/if}
        {#if gpu?.one}<div class="mf-hint">{t('Apple’s GPU has no memory of its own: it shares the system’s, as much as macOS lets it keep, so the model is counted there whole.')}</div>{/if}
        <div class="mf-grid">
            {#if gpu}<div class="mf-k">{t('GPU')}</div><div>{gpu.names}</div>{/if}
            {#if ok.memory}<div class="mf-k">{t('System memory')}</div><div>{t('{total} · {free} free', { total: bytes(ok.memory.total), free: bytes(ok.memory.available) })}</div>{/if}
        </div>
        <div class="mf-hint">{ok.kind === 'jig' ? t('An estimate: the weights, its context at its type ({type}) and some working memory, beside what other programs use now. Other models not in use count as free, since they’re unloaded to make room.', { type: ok.kv_type ?? '' }) : t('An estimate: the weights, its context at Ollama’s default precision (f16) and some working memory, beside what other programs use now. Other models not in use count as free, since they’re unloaded to make room.')}</div>
    {:else}
        <div class="mf-dim">{ok.why_no_fit ?? t('Can’t be told.')}</div>
    {/if}
</div>

<style>

    .mf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .mf-grid {
        display:               grid;
        grid-template-columns: auto 1fr;
        gap:                   var(--space-3xs) var(--space-sm);
    }

    .mf-grid > div { min-width: 0; overflow-wrap: anywhere; }
    .mf-k          { color: var(--colour-text-tertiary); }

    .mf-big  { font-size: var(--font-size-sm); font-weight: var(--font-weight-semibold); }

    .mf-bar {
        display:       flex;
        height:        1.1rem;
        border-radius: var(--radius-sm);
        overflow:      hidden;
    }

    /* A segment's size is left out when the segment is too narrow to hold it. */
    .mf-seg {
        container-type:  inline-size;
        display:         flex;
        align-items:     center;
        justify-content: center;
        overflow:        hidden;
    }

    .mf-seg-size { white-space: nowrap; font-variant-numeric: tabular-nums; }

    @container (max-width: 3.75rem) {
        .mf-seg-size { display: none; }
    }

    .is-others { background: var(--colour-text-tertiary); color: var(--colour-text-inverse); }
    .is-models { background: color-mix(in srgb, var(--colour-primary) 40%, transparent); color: var(--colour-text-primary); }
    .is-own    { background: var(--colour-primary);       color: var(--colour-text-on-primary); }
    /* This model, loaded: green, as the dot beside Loaded is. */
    .is-own.is-loaded { background: var(--colour-feedback-success); color: var(--colour-text-inverse); }
    .is-free   { background: var(--control-compact-bg-hover); color: var(--colour-text-secondary); }
    /* What of the model is in system memory, past the GPU's end, the gap between them marking it. */
    .is-spill  { background: var(--colour-accent); color: var(--colour-text-inverse); }
    .mf-seg.is-spill { margin-inline-start: 2px; }

    .mf-legend {
        display:               grid;
        grid-template-columns: auto 1fr auto;
        align-items:           center;
        gap:                   var(--space-3xs) var(--space-xs);
    }

    .mf-swatch {
        width:         0.6rem;
        height:        0.6rem;
        border-radius: var(--radius-xs);
    }

    .mf-num { font-variant-numeric: tabular-nums; text-align: end; }

    .mf-dim  { color: var(--colour-text-tertiary); }
    .mf-hint { color: var(--colour-text-tertiary); }
    .mf-warn { color: var(--colour-feedback-warning); }
    .mf-info { color: var(--colour-feedback-info-text); }

</style>
