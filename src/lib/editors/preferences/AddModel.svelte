<!-- Preferences › AI › Add Model (docs/ai/models/model-store.md), a card of its own beside the
     models': a repository, link or Civitai model listed with whether each of its models or files
     runs on this machine, before anything is downloaded, or a language model in safetensors
     offered to convert (ConvertOffer); one had that has changed there since offered again
     (docs/ai/models/model-store.md#where-a-model-came-from), its licence shown above what it offers
     (LicenceDetails). Each download's progress is on the
     button that started it (DownloadButton). A model's details ask for its source to be listed
     again through `listing`. Then a file from the files folder, or one uploaded. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { engineText } from '#lib/app/errors.ts';
    import { tick, untrack } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Dropzone from '#lib/components/Dropzone.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import ProgressBar from '#lib/components/ProgressBar.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
    import ConvertOffer from './ConvertOffer.svelte';
    import DownloadButton from './DownloadButton.svelte';
    import ImageLine from './ImageLine.svelte';
    import LicenceDetails from './LicenceDetails.svelte';
    import ModelRow from './ModelRow.svelte';
    import PrefFields from './PrefFields.svelte';
    import PrefSection from './PrefSection.svelte';
    import PrefSub from './PrefSub.svelte';
    import { browse, download, importModel, listing, uploadModel, type Browsed } from './store.svelte.ts';
    import { imagePlaceText, PLACES, placeIcon, placeText, placeTip, size, tokens } from './fits.ts';
    import { CAPABILITY, extras } from './model-words.ts';

    /** A repository, as the field's example: a name, not translated. */
    const EXAMPLE = 'hf.co/unsloth/Qwen3-8B-GGUF';
    const UPDATE = () => tip('Its file there has changed since it was downloaded: download it again, in place of the one here');

    let source = $state('');
    let looking = $state(false);
    let found = $state<Browsed | null>(null);
    let notFound = $state('');

    async function look() {
        const text = source.trim();
        if (!text) return;
        looking = true;
        const got = await browse(text);
        looking = false;
        found = typeof got === 'string' ? null : got;
        notFound = typeof got === 'string' ? got : '';
    }

    // Where a model came from, listed again from its details: a newer file, or the projector it
    // was added without. Scrolled to once the page has gone where the details sent it.
    let el = $state<HTMLDivElement>();
    $effect(() => {
        const asked = listing.source;
        if (!asked) return;
        untrack(() => {
            listing.source = null;
            source = asked;
            void look();
            void tick().then(() => requestAnimationFrame(() => el?.scrollIntoView({ block: 'start' })));
        });
    });

    const take = (o: { name: string }) => download(source.trim(), o.name);

    // ── From a file ────────────────────────────────────────────────────────
    function addFromFiles() {
        chooseFile({ title: t('Add Model'), action: t('Add Model'), action_icon: 'lucide:plus', mode: 'open', extensions: ['.gguf', '.safetensors', '.pth', '.onnx'], onpick: (path) => void importModel(path) });
    }

    let uploading = $state<{ name: string; fraction: number } | null>(null);

    async function upload(file: File) {
        uploading = { name: file.name, fraction: 0 };
        await uploadModel(file, (fraction) => uploading && (uploading.fraction = fraction));
        uploading = null;
    }

</script>

<PrefSection id="add-model" title={t('Add Model')} description={tip("Download a model, or add a file of your own. It's listed under Models once it's here, and kept when a runtime is removed or updated.")}>
<div class="am" bind:this={el}>
<PrefSub title={t('From a Repository or Link')} description={tip("From a repository on Hugging Face, or on a hub that answers its API, a Git repository with LFS (GitHub's, GitLab's, Codeberg's), a link to a GGUF or safetensors file, or a model's page on Civitai. Nothing is downloaded until one is picked.")}>
    <PrefFields wide>
        <TextField
            label={t('Repository or Link')}
            placeholder={EXAMPLE}
            bind:value={source}
            onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter') void look(); }}
        />
        <div class="am-buttons">
            <Button size="sm" variant="outline" icon="lucide:list" loading={looking} disabled={!source.trim()} onclick={look}>{t('List Models')}</Button>
        </div>
        <FieldHint>{t("A gated repository uses the access token in HF_TOKEN, another hub's address goes in HF_ENDPOINT, and Civitai's files for members use the API key in CIVITAI_API_TOKEN, all under Preferences › Environment.")}</FieldHint>
        {#if notFound}
            <div role="alert"><FieldHint variant="error">{notFound}</FieldHint></div>
        {/if}

        {#if found}
            {#if found.terms}
                <!-- Its licence, before a file is chosen
                     (docs/architecture/safeguards/generated-media.md#licences). -->
                <LicenceDetails terms={found.terms} />
            {/if}
            <div class="am-found" role="list" aria-label={t('Models in {source}', { source: found.source })}>
                {#if found.convert}
                    {#key found}<ConvertOffer source={source.trim()} offer={found.convert} />{/key}
                {/if}
                {#if found.model}
                    {@const fm = found.model}
                    <div class="am-about">
                        {[fm.family, fm.parameters, fm.kind === 'embedding' ? t('embedding model') : ''].filter(Boolean).join(' · ')}
                        {#if fm.context_length}· {t('{n} context', { n: tokens(fm.context_length) })}{/if}
                        {#if fm.kv_per_token}· {t('{size} per 1,000 tokens of context', { size: size(fm.kv_per_token * 1000) })}{/if}
                        {#each extras(fm.capabilities) as c (c)}<span class="am-cap" data-tooltip={CAPABILITY[c].tooltip}>{CAPABILITY[c].label}</span>{/each}
                    </div>
                    {#if fm.image}
                        <FieldHint variant="warning">{t("These are an image model's files ({family}), which JIG's llama.cpp doesn't load, so they can be downloaded but not used.", { family: fm.family })}</FieldHint>
                    {:else if !fm.loads}
                        <FieldHint variant="warning">{t("JIG's llama.cpp can't load {family} models yet, so these can be downloaded but not used until a newer JIG runs them.", { family: fm.family })}</FieldHint>
                    {/if}
                {:else if found.header_error}
                    <FieldHint>{t("Whether each fits can't be told: {error}", { error: engineText(found.header_error, found.header_error_said) })}</FieldHint>
                {/if}
                {#each found.models as o (o.name)}
                    <ModelRow label={o.name}>
                        {#if o.place}
                            {@const p = placeIcon(o.place)}
                            <span class="ms-icon ms-{p.tone}" role="img" aria-label={placeText(o.place)} data-tooltip={placeTip(o.place)}>
                                <Icon icon={p.icon} size="1em" colour="currentColor" />
                            </span>
                        {/if}
                        <span class="ms-name">{o.quantization || o.name}</span>
                        <span class="ms-part">{o.files.length > 1 ? t(['{size}, {n} part', '{size}, {n} parts'], { size: size(o.size), n: o.files.length }) : size(o.size)}</span>
                        {#if o.place}<span class="ms-part" data-tooltip={placeTip(o.place)}>{placeText(o.place)}</span>{/if}
                        <span class="ms-actions">
                            {#if o.vision_missing}
                                <DownloadButton name={o.name} downloading={o.downloading} icon="lucide:eye" label={t('Add Vision')} tooltip={tip('Download its projector, which lets it see pictures: it was added before JIG downloaded them')} onstart={() => take(o)} />
                            {:else if o.changed}
                                <DownloadButton name={o.name} downloading={o.downloading} icon="lucide:refresh-cw" label={t('Update')} tooltip={UPDATE()} onstart={() => take(o)} />
                            {:else}
                                <DownloadButton name={o.name} downloading={o.downloading} added={o.have} icon="lucide:download" label={t('Download')} onstart={() => take(o)} />
                            {/if}
                        </span>
                    </ModelRow>
                {/each}
                {#each found.images as o (o.name)}
                    <ModelRow label={o.name}>
                        <ImageLine file={o} />
                        {#if o.place}
                            {@const p = PLACES[o.place.where]}
                            <span class="ms-part ms-{p.tone}">{imagePlaceText(o.place)}</span>
                        {/if}
                        <span class="ms-actions">
                            {#if o.changed}
                                <DownloadButton name={o.name} downloading={o.downloading} icon="lucide:refresh-cw" label={t('Update')} tooltip={UPDATE()} onstart={() => take(o)} />
                            {:else if !o.error || o.have}
                                <DownloadButton name={o.name} downloading={o.downloading} added={o.have} icon="lucide:download" label={t('Download')} tooltip={tip('Into {folder}/', { folder: o.kind })} onstart={() => take(o)} />
                            {/if}
                        </span>
                    </ModelRow>
                {/each}
            </div>
        {/if}
    </PrefFields>
</PrefSub>

<PrefSub title={t('From a File')} description={tip("A GGUF file, or an image or speech model's safetensors file (or an upscale, face, depth, background or segment model's .pth file, SAM 2's .pt, or YuNet's .onnx), which goes in its kind's folder: one in JIG's files folder is linked in where it's on the same drive, taking no more room; one from this computer is uploaded.")}>
    <PrefFields wide>
        <div class="am-buttons">
            <Button size="sm" variant="outline" icon="lucide:folder-open" onclick={addFromFiles}>{t('Add from Files…')}</Button>
        </div>
        <Dropzone accept=".gguf,.safetensors,.pth,.onnx" title={t('Drop a GGUF, safetensors, .pth or .onnx file here to upload it, or browse')} description={tip('Written into the models folder as it comes')} loading={!!uploading} onfile={upload} />
        {#if uploading}
            <ProgressBar value={Math.round(uploading.fraction * 100)} label={t('Uploading {name}', { name: uploading.name })} />
        {/if}
    </PrefFields>
</PrefSub>
</div>
</PrefSection>

<style>

    .am { display: flex; flex-direction: column; gap: var(--space-xs); scroll-margin-top: var(--space-md); }


    .am-found {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .am-buttons { display: flex; gap: var(--space-xs); }

    .am-about { color: var(--colour-text-secondary); font-size: var(--font-size-sm); }

    .am-cap {
        margin-inline-start:   var(--space-2xs);
        padding:       0 var(--space-xs);
        border-radius: calc(0.5lh * var(--tag-roundness));
        background:    var(--colour-tag-inner);
        color:         var(--colour-tag-text);
        font-size:     var(--font-size-xs);
    }

</style>
