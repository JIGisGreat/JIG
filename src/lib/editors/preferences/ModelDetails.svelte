<!-- One of JIG's models in full (docs/ai/models/model-store.md), off its card: in the sidebar of a
     Preferences area, or in place of the page with Back when Preferences is opened on its own
     (docs/editors/preferences/models.md#models). Its name and what it is, its page, List in Add
     Model and Delete; then where it came from, the user's notes, how much of it fits on this
     machine (as the Agents editor's sidebar says it, ModelFit), and a chat model's settings. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import ModelFit from '#lib/editors/agents/ModelFit.svelte';
    import { modelInfo, type ModelInfo } from '#lib/editors/agents/models.svelte.ts';
    import ModelNotes from './ModelNotes.svelte';
    import ModelSettings from './ModelSettings.svelte';
    import LicenceDetails from './LicenceDetails.svelte';
    import OriginDetails from './OriginDetails.svelte';
    import { usePanels } from './PrefSection.svelte';
    import { size, tokens } from './fits.ts';
    import { imageWarning, modelWarning } from './model-groups.ts';
    import { CAPABILITY, extras, imageKind, KIND_ICON, KIND_LABEL } from './model-words.ts';
    import { listable, originText } from './origin.ts';
    import { deleteModel, listing, store } from './store.svelte.ts';
    import { listOf } from '#lib/utils/list.ts';

    interface Props {
        /** Its name in the store: a model's, or an image model file's folder and file. */
        name:    string;
        /** Given up: closed, or deleted. */
        onclose: () => void;
        /** In place of the page, which goes back for Add Model; in the sidebar it stays. */
        inline?: boolean;
    }

    let { name, onclose, inline = false }: Props = $props();

    const panels = usePanels();
    const m = $derived(store.models.find((x) => x.name === name));
    const f = $derived(m ? undefined : store.images.find((x) => x.name === name));
    const origin = $derived(m?.origin ?? f?.origin ?? null);
    const kind = $derived(m ? { icon: KIND_ICON[m.kind] ?? 'lucide:box', label: KIND_LABEL[m.kind] ?? m.kind } : imageKind(f?.kind ?? null));
    const warn = $derived(m ? modelWarning(m) : f ? imageWarning(f) : null);

    /** What it is, a row each, leaving out what isn't known. */
    const facts = $derived.by(() => {
        const rows: [string, string][] = [];
        const put = (label: string, value: string | null | undefined) => value && rows.push([label, value]);
        if (m) {
            put(t('File'), m.file);
            put(t('Family'), m.family);
            put(t('Parameters'), m.parameters);
            put(t('Quantization'), m.quantization);
            put(t('Size'), size(m.size));
            if (m.context_length) put(t('Context'), tokens(m.context_length));
            put(t('Capabilities'), listOf(extras(m.capabilities).map((c) => CAPABILITY[c].label)));
        } else if (f) {
            put(t('File'), f.name);
            put(t('Family'), f.family);
            put(t('Parameters'), f.parameters);
            put(t('Precision'), f.precision);
            put(t('Size'), size(f.size));
        }
        return rows;
    });

    // What fits on this machine, from its connection's figures as the Agents sidebar's, read
    // again every few seconds (loading and unloading). Image model files have none.
    let fit = $state<ModelInfo | null>(null);
    const fit_value = $derived(m ? `jig:${m.name}` : null);
    $effect(() => {
        const value = fit_value;
        fit = null;
        if (!value) return;
        let stop = false;
        const read = async () => {
            const got = await modelInfo(value);
            if (!stop) fit = 'error' in got ? null : got;
        };
        void read();
        const timer = setInterval(read, 10_000);
        return () => {
            stop = true;
            clearInterval(timer);
        };
    });

    let asking = $state(false);

    function listAgain() {
        if (!origin) return;
        listing.source = origin.source;
        if (inline) onclose();
        panels?.go('ai/add-model');
    }

</script>

<div class="md">
    {#if !m && !f}
        <FieldHint>{store.loaded ? t('{name} is no longer one of JIG’s models.', { name }) : t('Reading the models…')}</FieldHint>
    {:else}
        <div class="md-head">
            <span class="md-icon" role="img" aria-label={kind.label}><Icon icon={kind.icon} size="1.25em" colour="currentColor" /></span>
            <div class="md-title">
                <div class="md-name">{name}</div>
                <div class="md-kind">{kind.label}{#if (m ?? f)?.loaded}{' · '}<span class="md-loaded">{t('Loaded')}</span>{/if}</div>
            </div>
        </div>
        {#if warn}<FieldHint variant="warning">{warn.text}</FieldHint>{/if}

        <div class="md-actions">
            {#if origin?.link}
                <Button size="sm" variant="outline" icon="lucide:external-link" href={origin.link} tooltip={tip('Open its page: {origin}', { origin: originText(origin) })}>{t('Open Page')}</Button>
            {/if}
            {#if origin && listable(origin)}
                <Button size="sm" variant="outline" icon="lucide:refresh-cw" tooltip={tip('List {source} in Add Model: a newer file, or its projector', { source: origin.source })} onclick={listAgain}>{t('List in Add Model')}</Button>
            {/if}
            <Button size="sm" variant="outline" icon="lucide:trash-2" tooltip={tip('Delete {name}', { name })} onclick={() => (asking = true)}>{t('Delete')}</Button>
        </div>

        <div class="md-facts">
            {#each facts as [label, value] (label)}
                <div class="md-k">{label}</div><div class="md-v">{value}</div>
            {/each}
        </div>

        {#if origin}
            <div class="md-sub">{t('Where It Came From')}</div>
            <OriginDetails {origin} />
        {:else}
            <!-- Added by hand or before records were kept: nothing says what its licence is. -->
            <div class="md-sub">{t('Licence')}</div>
            {#if (m ?? f)?.terms}<LicenceDetails terms={(m ?? f)!.terms} />{/if}
        {/if}

        {#key name}<ModelNotes {name} notes={(m ?? f)?.notes ?? ''} />{/key}

        {#if fit}
            <div class="md-sub">{t('Fits on This Machine')}</div>
            <ModelFit ok={fit} />
        {/if}

        {#if m?.kind === 'chat'}
            <div class="md-sub">{t('Settings')}</div>
            {#key name}<ModelSettings model={m} />{/key}
        {/if}
    {/if}
</div>

{#if m || f}
    {@const bytes = (m ?? f)!.size}
    <ConfirmDialog
        open={asking}
        title={t('Delete “{name}”?', { name })}
        description={m?.file.includes('-of-')
            ? tip("Its files go from the models folder ({size}), with where it came from and your notes, and it's unloaded if it's loaded. Downloading it again takes as long as it did.", { size: size(bytes) })
            : tip("Its file goes from the models folder ({size}), with where it came from and your notes, and it's unloaded if it's loaded. Downloading it again takes as long as it did.", { size: size(bytes) })}
        variant="danger"
        confirm_label={t('Delete')}
        onconfirm={async () => { asking = false; if (await deleteModel(name)) onclose(); }}
        oncancel={() => (asking = false)}
        onclose={() => (asking = false)}
    />
{/if}

<style>

    .md {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
        min-width:      0;
        font-size:      var(--font-size-xs);
        color:          var(--colour-text-primary);
    }

    .md-head { display: flex; align-items: flex-start; gap: var(--space-sm); }

    .md-icon {
        display:         flex;
        align-items:     center;
        justify-content: center;
        flex-shrink:     0;
        width:           var(--size-3xl);
        height:          var(--size-3xl);
        border:          var(--border-width-sm) solid var(--colour-border-default);
        border-radius:   calc(var(--radius-md) * var(--box-roundness));
        background:      var(--colour-box-inner);
        color:           var(--colour-text-secondary);
    }

    .md-title { min-width: 0; }

    /* The whole name, broken anywhere: the cards cut it short. */
    .md-name {
        font-size:     var(--font-size-md);
        font-weight:   var(--font-weight-semibold);
        overflow-wrap: anywhere;
    }

    .md-kind   { color: var(--colour-text-secondary); }
    .md-loaded { color: var(--colour-feedback-success-text); }

    .md-actions { display: flex; flex-wrap: wrap; gap: var(--space-xs); }

    .md-facts {
        display:               grid;
        grid-template-columns: auto minmax(0, 1fr);
        gap:                   var(--space-2xs) var(--space-md);
    }

    .md-k { color: var(--colour-text-secondary); }

    /* Where it came from in the details' own size. */
    .md :global(.od) { font-size: inherit; }
    .md-v { overflow-wrap: anywhere; }

    .md-sub {
        margin-bottom: calc(-1 * var(--space-xs));
        padding-top:   var(--space-xs);
        border-top:    var(--border-width-sm) solid var(--colour-border-default);
        font-weight:   var(--font-weight-semibold);
    }

</style>
