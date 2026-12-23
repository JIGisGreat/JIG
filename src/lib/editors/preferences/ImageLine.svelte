<!-- An image model's file in one line, inside a ModelRow: its kind, name, and what its header
     says it is (docs/ai/models/image-runtime.md#image-model-files). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { engineText } from '#lib/app/errors.ts';
    import Icon from '#lib/components/Icon.svelte';
    import { imageKind, imageWhat } from './model-words.ts';
    import type { ImageShape } from './store.svelte.ts';

    interface Props {
        file: ImageShape;
    }

    let { file }: Props = $props();

    const k = $derived(imageKind(file.kind));

</script>

<span class="ms-icon" role="img" aria-label={k.label} data-tooltip={k.label}>
    <Icon icon={k.icon} size="1em" colour="currentColor" />
</span>
<span class="ms-name">{file.name}</span>
{#if file.error}
    <span class="ms-part ms-warn">{engineText(file.error, file.error_said)}</span>
{:else}
    <span class="ms-part">{imageWhat(file)}</span>
    {#if file.kind && !file.family}
        <span class="ms-part ms-warn" data-tooltip={tip("Listed, but JIG can't load it")}>{t("A family JIG doesn't know")}</span>
    {/if}
{/if}
