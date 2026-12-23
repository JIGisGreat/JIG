<!-- Preferences › AI › Models (docs/ai/models/model-store.md): JIG's own models and image model
     files as cards in a grid, a panel for each type (model-groups.ts), so a search shows the
     types that match, after a panel saying what's here and the downloads not finished; a type's
     cards are a ModelGrid, a long one drawn a page at a time. A card's click shows its details
     (ModelDetails), in the sidebar or in place of the page, as the Preferences around it says
     (`showModel`). Add Model is a tab of its own (AddModel). -->
<script lang="ts">

    import { errorText } from '#lib/app/errors.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import ProgressBar from '#lib/components/ProgressBar.svelte';
    import ModelGrid from './ModelGrid.svelte';
    import PrefSection, { usePanels } from './PrefSection.svelte';
    import { runtimes } from './runtimes.svelte.ts';
    import { discardDownload, loadStore, resumeDownload, stopDownload, store } from './store.svelte.ts';
    import { size } from './fits.ts';
    import { groupModels } from './model-groups.ts';
    import { going } from './model-words.ts';
    import { matches } from '#lib/utils/search.ts';

    onMount(loadStore);

    const panels = usePanels();
    const installed = $derived(runtimes.list.some((r) => r.id === 'llama.cpp' && r.installed));
    const drawing = $derived(runtimes.list.some((r) => r.id === 'pytorch' && r.installed));
    // While Preferences is searched, a type's panel shows only its cards that match, or all of
    // them when the match is the type itself.
    const query = $derived(panels?.search.query.trim() ?? '');
    const groups = $derived(groupModels(store.models, store.images).map((g) => {
        if (!query) return g;
        const hits = g.entries.filter((e) => matches(query, e.key, ...e.about, e.kind, e.warn?.text ?? ''));
        return hits.length ? { ...g, entries: hits } : g;
    }));
    const count = $derived(store.models.length + store.images.length);
    const bytes = $derived([...store.models, ...store.images].reduce((n, m) => n + m.size, 0));

</script>

<div class="mg-all" role="group" aria-label={t("JIG's models")}>
<PrefSection id="models"
    title={t('Models')}
    description={tip("The models JIG runs itself, in its data folder: GGUF files for llama.cpp, and image and speech models' safetensors files in a folder for each kind. Click one for its details, notes and settings.")}
>
    {#if store.error}
        <div class="ms-error" role="alert">{t("Couldn't read the models: {error}", { error: store.error })}</div>
    {/if}
    {#if !installed && runtimes.loaded}
        <FieldHint>{t('Install llama.cpp under System › Runtimes to run them. Models can be added before.')}</FieldHint>
    {/if}
    {#if store.images.length && !drawing && runtimes.loaded}
        <FieldHint>{t('Install PyTorch under System › Runtimes to make pictures with the image models.')}</FieldHint>
    {/if}
    {#if store.loaded && !groups.length && !store.downloads.length}
        <FieldHint>{t('No models yet. Add one under Add Model.')}</FieldHint>
    {:else if groups.length}
        <FieldHint>{t(['{n} model, {size} on disk.', '{n} models, {size} on disk.'], { n: count, size: size(bytes) })}</FieldHint>
    {/if}
</PrefSection>

{#if store.downloads.length}
    <PrefSection id="downloads" title={t('Downloading')} description={tip('Downloads not finished: stopped ones go on from where they stopped.')}>
                <div class="mg-grid" role="list" aria-label={t('Downloading')}>
                    {#each store.downloads as d (d.name)}
                        {@const g = going(d)}
                        <div class="mg-dl" role="listitem" aria-label={t('{name}, downloading', { name: d.name })}>
                            <div class="mg-dl-head">
                                <span class="mg-dl-icon" class:is-warn={!d.running}>
                                    <Icon icon={d.running ? 'lucide:download' : d.error ? 'lucide:circle-x' : 'lucide:circle-pause'} size="1.1em" colour="currentColor" />
                                </span>
                                <span class="mg-dl-name" data-tooltip={d.name}>{d.name}</span>
                            </div>
                            {#if d.running}
                                <ProgressBar value={g.value} aria_label={g.label} />
                                <div class="mg-dl-foot">
                                    <span class="mg-dl-said" data-tooltip={g.label}>{g.amount ?? g.short}</span>
                                    <Button size="sm" variant="ghost" icon="lucide:pause" tooltip={tip('Stop (it can go on later)')} onclick={() => stopDownload(d.name)} />
                                </div>
                            {:else}
                                <ProgressBar value={g.value} aria_label={g.label} colour="var(--colour-feedback-warning)" />
                                <div class="mg-dl-foot">
                                    <span class="mg-dl-said is-warn" data-tooltip={d.error ? errorText(d) : undefined}>{d.error ? errorText(d) : t('Stopped at {done} of {total}', { done: size(d.done), total: size(d.total) })}</span>
                                    <Button size="sm" variant="ghost" icon="lucide:play" tooltip={tip('Go On')} onclick={() => resumeDownload(d.name)} />
                                    <Button size="sm" variant="ghost" icon="lucide:x" tooltip={tip('Discard')} onclick={() => discardDownload(d.name)} />
                                </div>
                            {/if}
                        </div>
                    {/each}
                </div>
    </PrefSection>
{/if}

{#each groups as group (group.id)}
    <PrefSection id="models-{group.id}" title={group.label} description={tip(['{n} model', '{n} models'], { n: group.entries.length })}>
        <ModelGrid label={group.label} entries={group.entries} selected={panels?.state.model} searching={!!query} onopen={(key) => panels?.showModel?.(key)} />
    </PrefSection>
{/each}
</div>

<style>

    /* The panels apart as a page's are (PrefPage). */
    .mg-all {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    /* As ModelGrid's. */
    .mg-grid {
        display:               grid;
        grid-template-columns: repeat(auto-fill, minmax(min(100%, 15rem), 1fr));
        gap:                   var(--space-sm);
        padding-block-end:     var(--space-sm);
    }

    .mg-dl {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        min-width:      0;
        padding:        var(--space-md);
        border:         var(--border-width-sm) solid var(--colour-box-outline);
        border-radius:  calc(var(--radius-lg) * var(--box-roundness));
        background:     var(--colour-box-inner);
    }

    .mg-dl-head { display: flex; align-items: center; gap: var(--space-sm); min-width: 0; }

    .mg-dl-icon { display: flex; color: var(--colour-text-secondary); }
    .is-warn    { color: var(--colour-feedback-warning-text); }

    .mg-dl-name, .mg-dl-said {
        flex:          1;
        min-width:     0;
        white-space:   nowrap;
        overflow:      hidden;
        text-overflow: ellipsis;
    }

    .mg-dl-name { font-size: var(--font-size-sm); font-weight: var(--font-weight-semibold); }
    .mg-dl-said { color: var(--colour-text-secondary); }
    .mg-dl-said.is-warn { color: var(--colour-feedback-warning-text); }

    .mg-dl-foot { display: flex; align-items: center; gap: var(--space-2xs); min-height: var(--size-xl); }

    .ms-error { color: var(--colour-feedback-error-text); }

</style>
