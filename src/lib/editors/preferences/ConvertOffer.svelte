<!-- Add Model's offer of a language model in safetensors (docs/ai/models/converting.md),
     with its projector when it sees, or a LoRA adapter
     (docs/ai/models/converting.md#lora-adapters): its quantization chosen, downloaded and converted
     by llama.cpp's converter, the download then deleted; its own code allowed only after the
     warning (docs/ai/models/converting.md#its-own-code). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { errorText } from '#lib/app/errors.ts';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import Select from '#lib/components/Select.svelte';
    import DownloadButton from './DownloadButton.svelte';
    import ModelRow from './ModelRow.svelte';
    import { download, type ConvertOffer, type OfferedQuantization } from './store.svelte.ts';
    import { size } from './fits.ts';

    interface Props {
        source: string;
        offer:  ConvertOffer;
    }

    let { source, offer }: Props = $props();

    let chosen = $state('');
    let ownCode = $state(false);

    const quantization = $derived(chosen || offer.default);
    const picked = $derived(offer.quantizations.find((q) => q.name === quantization));
    const made = $derived(`${offer.name}-${quantization}`);
    const options = $derived(offer.quantizations.map((q) => ({
        value:       q.name,
        label:       q.have ? t('{name} (added)', { name: q.name }) : q.name,
        description: q.imatrix ? t("Needs an importance matrix, which JIG doesn't make yet") : meantFor(q.meant) ?? q.about,
        disabled:    q.imatrix
    })));

    function meantFor(meant: OfferedQuantization['meant']): string | null {
        if (meant === 'low-bit') return t("Only for a model trained ternary or binary (BitNet's, Bonsai's): it makes any other unusable");
        if (meant === 'mxfp4') return t('Only for a mixture of experts trained in MXFP4 (gpt-oss): its experts in MXFP4, the rest Q8_0');
        return null;
    }

    const take = () => download(source, quantization, ownCode && offer.own_code);

</script>

<div class="co-about">
    {#if offer.adapter}
        {t("A LoRA adapter for {base}, {size} in safetensors: downloaded, made an adapter by llama.cpp's converter, then deleted. Add it to a model of its base under Adapters.", { base: offer.adapter.base, size: size(offer.size) })}
    {:else if offer.sees}
        {t("{architecture} in safetensors, {size} in {n} files: downloaded, made a GGUF file by llama.cpp's converter with its projector, so it sees, then deleted.", { architecture: offer.architecture, size: size(offer.size), n: offer.files })}
    {:else}
        {t('{architecture} in safetensors, {size} in {n} files: downloaded, made a GGUF file by llama.cpp\'s converter, then deleted.', { architecture: offer.architecture, size: size(offer.size), n: offer.files })}
    {/if}
</div>
{#if offer.error}
    <FieldHint variant="error">{errorText(offer)}</FieldHint>
{:else}
    <Select label={offer.adapter ? t('Precision') : t('Quantization')} {options} value={quantization} onchange={(o) => { if (o) chosen = o.value; }} />
    {#if offer.own_code}
        <FieldHint variant="warning">{t("Its tokenizer names code of its own ({files}). JIG converts it without that code where transformers has the class itself; where it hasn't, the code must run, in the image runtime's Python with your permissions. Allow it only for a repository you trust.", { files: offer.code.join(', ') })}</FieldHint>
        <Checkbox label={t('Download and run its code')} bind:checked={ownCode} />
    {/if}
    <ModelRow label={made}>
        <span class="ms-name" translate="no">{made}</span>
        <span class="ms-part">{size(offer.size)}</span>
        <span class="ms-actions">
            {#key made}
                <DownloadButton name={made} downloading={picked?.downloading} added={picked?.have} icon="lucide:download" label={t('Download and Convert')} tooltip={tip('Download its files, convert them as {quantization}, then delete them', { quantization })} onstart={take} />
            {/key}
        </span>
    </ModelRow>
{/if}

<style>

    .co-about { color: var(--colour-text-secondary); font-size: var(--font-size-sm); }

</style>
