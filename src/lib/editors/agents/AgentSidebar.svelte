<!-- The Agents editor's sidebar (N, docs/editors/agents.md#sidebar-n): what the agent costs to run,
     from its connection and, when that runs on this machine, its GPU. The model's details, whether it's
     loaded and where, where one of JIG's came from, what every call sends before the conversation, what context takes and how
     much of it fits beside the model. Read again every few seconds while shown. Then whether
     it's an asset, as every sidebar shows it. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import StatusLine from '#lib/components/StatusLine.svelte';
    import { when, relative } from '#lib/app/when.ts';
    import AssetSection from '#lib/editors/assets/AssetSection.svelte';
    import { resourceTarget } from '#lib/editors/assets/asset-target.ts';
    import { agentResource } from '#lib/editors/assets/resources.svelte.ts';
    import type { AgentInfo } from '#lib/editors/chat/agents.svelte.ts';
    import OriginDetails from '#lib/editors/preferences/OriginDetails.svelte';
    import ModelFit from './ModelFit.svelte';
    import { knownDefaults } from '#lib/graph/models.svelte.ts';
    import { modelInfo, tokens, type ModelInfo } from './models.svelte.ts';
    import { bytes } from '#lib/utils/bytes.ts';

    interface Props {
        agent: AgentInfo;
        /** Start a chat with it. */
        onchat: () => void;
    }

    let { agent, onchat }: Props = $props();

    interface Size {
        model: string;
        chars: { system: number; tools: number; skills: number };
        tools: number;
        skills: number;
        tokens: number;
    }

    // Empty, the default chat model (docs/ai/models/connections.md#the-model-value).
    const model = $derived(String(agent.values.agent_model ?? '').trim() || (knownDefaults().chat ?? ''));

    let info = $state<ModelInfo | { error: string } | null>(null);
    let size = $state<Size | null>(null);

    // The model's figures: when it changes, and every few seconds (loading and unloading).
    $effect(() => {
        const m = model;
        info = null;
        if (!m) return;
        let stop = false;
        const read = async () => {
            const got = await modelInfo(m);
            if (!stop) info = got;
        };
        void read();
        const timer = setInterval(read, 10_000);
        return () => {
            stop = true;
            clearInterval(timer);
        };
    });

    // What each call sends: when the agent changes.
    $effect(() => {
        void agent.updated;
        const id = agent.id;
        void fetch(`/api/agents/${encodeURIComponent(id)}/size`)
            .then((r) => (r.ok ? r.json() : null))
            .then((s: Size | null) => {
                if (id === agent.id) size = s;
            })
            .catch(() => (size = null));
    });

    const ok = $derived(info && !('error' in info) ? info : null);
    const per_call = (n: number) => t('{tokens} tokens', { tokens: tokens(n / 4) });
    const until = (iso: string | null) => (iso ? Date.parse(iso) / 1000 : null);

</script>

<div class="as nowheel" role="complementary" aria-label={t('What it costs to run')}>
    <div class="as-head">
        <div class="as-title">{agent.name}</div>
        <Button size="xs" compact variant="outline" icon="lucide:message-square" onclick={onchat}>{t('Chat')}</Button>
    </div>

    <div class="as-section">
        <div class="as-label">{t('Model')}</div>
        {#if !model}
            <StatusLine compact title={t('No model')} status="warning" said={t('No model')} details={[t('None chosen, and no default chat model (Preferences › AI)')]} />
        {:else if info && 'error' in info}
            <StatusLine compact title={model} status="error" said={t("Can't reach it")} details={[info.error]} />
        {:else if !ok}
            <StatusLine compact title={model} status="busy" said={t('Asking')} details={[t('Asking its connection…')]} />
        {:else}
            {@const tools = !ok.capabilities || ok.capabilities.includes('tools')}
            <StatusLine
                compact
                title={ok.model}
                status={tools ? 'success' : 'warning'}
                said={tools ? t('Ready') : t('Can’t use tools')}
                details={[
                    agent.values.agent_model ? t('On {connection}', { connection: ok.connection }) : t('On {connection}, the default chat model', { connection: ok.connection }),
                    ...(tools ? [] : [t('This model can’t use tools: the agent can only talk.')])
                ]}
            />
            <div class="as-grid">
                <div class="as-k">{t('Parameters')}</div><div>{ok.parameters || '—'}{ok.quantization ? ` · ${ok.quantization}` : ''}</div>
                <div class="as-k">{t('Family')}</div><div>{ok.family || '—'}</div>
                <div class="as-k">{t('On disk')}</div><div>{bytes(ok.size)}</div>
                <div class="as-k">{t('Trained context')}</div><div>{ok.context_length ? t('{tokens} tokens', { tokens: tokens(ok.context_length) }) : '—'}</div>
            </div>
            {#if ok.capabilities?.length}
                <div class="as-caps">
                    {#each ok.capabilities as c (c)}<div class="as-cap" class:is-key={c === 'tools'}>{c}</div>{/each}
                </div>
            {/if}
            {#if ok.origin}<OriginDetails origin={ok.origin} />{/if}
            {#if ok.notes}<div class="as-notes" data-tooltip={tip('Your notes, from its details in Preferences › AI › Models')}>{ok.notes}</div>{/if}
        {/if}
    </div>

    {#if ok}
        <div class="as-section">
            <div class="as-label">
                {#if ok.loaded}<div class="as-dot" aria-hidden="true"></div>{/if}
                {ok.loaded ? t('Loaded') : t('Not loaded')}
            </div>
            {#if ok.loaded}
                {@const one = !!ok.gpus?.some((g) => g.unified)}
                <div class="as-grid">
                    {#if one}
                        <div class="as-k">{t('In memory')}</div><div>{bytes(ok.loaded.vram + ok.loaded.ram)}</div>
                    {:else}
                        <div class="as-k">{t('In VRAM')}</div><div>{bytes(ok.loaded.vram)}</div>
                        <div class="as-k">{t('In system memory')}</div><div class:as-warn={ok.loaded.ram > 0}>{bytes(ok.loaded.ram)}</div>
                    {/if}
                    {#if ok.loaded.context}<div class="as-k">{t('Context')}</div><div>{t('{tokens} tokens', { tokens: tokens(ok.loaded.context) })}</div>{/if}
                    {#if ok.loaded.until}<div class="as-k">{t('Unloads')}</div><div data-tooltip={ok.loaded.until}>{when(until(ok.loaded.until))} · {relative(until(ok.loaded.until))}</div>{/if}
                </div>
                {#if ok.loaded.ram > 0 && !one}
                    <div class="as-hint">{t('Part of it runs on the CPU, which is much slower. A smaller context or model would fit in VRAM.')}</div>
                {/if}
            {:else}
                <div class="as-hint">{t('{program} loads it for the first message, which takes a moment.', { program: ok.kind === 'jig' ? 'JIG' : 'Ollama' })}</div>
            {/if}
        </div>
    {/if}

    <div class="as-section">
        <div class="as-label">{t('Every call')}</div>
        {#if size}
            <div class="as-big">{t('≈ {tokens} tokens', { tokens: tokens(size.tokens) })}</div>
            <div class="as-grid">
                <div class="as-k">{t('System prompt')}</div><div>{per_call(size.chars.system)}</div>
                <div class="as-k">{t('Tools ({n})', { n: size.tools })}</div><div>{per_call(size.chars.tools)}</div>
                <div class="as-k">{t('Skills ({n})', { n: size.skills })}</div><div>{per_call(size.chars.skills)}</div>
            </div>
            <div class="as-hint">{t('Sent before the conversation each time it’s called, and counted in its context.')}</div>
        {:else}
            <div class="as-dim">—</div>
        {/if}
    </div>

    {#if ok?.kv_per_token}
        <div class="as-section">
            <div class="as-label">{t('Context memory')}</div>
            <div class="as-grid">
                {#if ok.kv_type}<div class="as-k">{t('Type')}</div><div>{ok.kv_type}</div>{/if}
                <div class="as-k">{t('Per {n} tokens', { n: 1000 })}</div><div>{bytes(ok.kv_per_token * 1000)}</div>
                {#if ok.kv_fixed}<div class="as-k">{t('Sliding window')}</div><div>{bytes(ok.kv_fixed)}</div>{/if}
                {#if ok.context_length}<div class="as-k">{t('All {tokens}', { tokens: tokens(ok.context_length) })}</div><div>{bytes(ok.kv_per_token * ok.context_length + (ok.kv_fixed ?? 0))}</div>{/if}
            </div>
        </div>
    {/if}

    {#if ok}
        <div class="as-section">
            <div class="as-label">{t('Fits on this machine')}</div>
            <ModelFit {ok} />
        </div>
    {/if}

    {#key agent.key}
        <AssetSection target={resourceTarget(agentResource(agent))} with_description={false} />
    {/key}
</div>

<style>

    .as {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .as-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .as-title {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        font-weight:   var(--font-weight-semibold);
        font-size:     var(--font-size-sm);
    }

    .as-section {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .as-label {
        display:        flex;
        align-items:    center;
        gap:            var(--space-2xs);
        color:          var(--colour-text-secondary);
        font-weight:    var(--font-weight-semibold);
    }

    .as-dot {
        width:         0.55rem;
        height:        0.55rem;
        border-radius: var(--radius-circle);
        background:    var(--colour-feedback-success);
    }

    .as-grid {
        display:               grid;
        grid-template-columns: auto 1fr;
        gap:                   var(--space-3xs) var(--space-sm);
    }

    .as-grid > div { min-width: 0; overflow-wrap: anywhere; }
    .as-k          { color: var(--colour-text-tertiary); }

    .as-big  { font-size: var(--font-size-sm); font-weight: var(--font-weight-semibold); }

    .as-caps {
        display:   flex;
        flex-wrap: wrap;
        gap:       var(--space-2xs);
    }

    .as-cap {
        padding:       0 var(--space-xs);
        border-radius: var(--radius-pill);
        background:    var(--control-compact-bg-hover);
        color:         var(--colour-text-secondary);
    }

    .as-cap.is-key { color: var(--colour-feedback-success-text); }

    .as-dim  { color: var(--colour-text-tertiary); }
    .as-notes { white-space: pre-wrap; overflow-wrap: anywhere; }
    .as-hint { color: var(--colour-text-tertiary); }
    .as-warn { color: var(--colour-feedback-warning); }

</style>
