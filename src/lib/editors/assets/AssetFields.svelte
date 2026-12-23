<!-- An asset's metadata (docs/library/assets.md), as Blender's asset sidebar shows it: catalogue,
     description, tags, author, licence and copyright. Used by the Asset Browser's sidebar
     and the node editor's Group tab. Text is committed when the field is left. -->
<script lang="ts">

    import Select from '#lib/components/Select.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import TagInput from '#lib/components/TagInput.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import type { AssetMeta } from '#lib/graph/types.ts';
    import { library } from './library.svelte.ts';
    import { catalogueChoices, pickCatalogue } from './catalogues.svelte.ts';
    import type { Describe } from './asset-target.ts';
    import DescribedField from './DescribedField.svelte';

    interface Props {
        meta:      AssetMeta;
        readonly?: boolean;
        /** Show the catalogue (the Resource Manager shows it above, for every resource). */
        with_catalogue?:   boolean;
        /** Show Description (the Agents and Skills editors show it in their body). */
        with_description?: boolean;
        /** What a description is for, as the description field's placeholder. */
        description_hint?: string;
        /** Draft Description's asset (docs/library/assets.md#drafting-a-description). */
        describe?: Describe;
        onchange:  (change: Partial<AssetMeta>) => void;
        /** Its changes are the window's undo steps, so Tags leaves Ctrl+Z to the window
            (`TagInput`'s); not in a dialog's form. */
        window_undo?: boolean;
    }

    let { meta, readonly = false, with_catalogue = true, with_description = true, description_hint, describe, onchange, window_undo = false }: Props = $props();

    const UNASSIGNED = '';

    const catalogues = $derived(catalogueChoices());

    /** A catalogue picked, or New Catalogue… made and picked. */
    async function file(value: string): Promise<void> {
        await pickCatalogue(value, (id) => { if (id !== (catalogue || null)) onchange({ catalogue: id }); });
    }

    const catalogue = $derived(library.catalogues.some((c) => c.id === meta.catalogue) ? meta.catalogue! : UNASSIGNED);

    const text = (key: 'description' | 'author' | 'licence' | 'copyright') => (e: Event) => {
        const value = (e.currentTarget as HTMLInputElement | HTMLTextAreaElement).value;
        if (value !== (meta[key] ?? '')) onchange({ [key]: value });
    };

    const stop = (e: KeyboardEvent) => e.stopPropagation();

</script>

<div class="af">
    {#if with_catalogue}
    <Select
        compact
        label={t('Catalogue')}
        options={catalogues}
        value={catalogue}
        disabled={readonly}
        onchange={(o) => o && o.value !== catalogue && void file(o.value)}
    />
    {/if}
    {#if with_description}
    <DescribedField {describe} disabled={readonly} onresult={(description) => onchange({ description })}>
    <TextArea
        compact
        label={t('Description')}
        placeholder={description_hint ?? tip('What it does. Models will read this when it’s used as a tool.')}
        rows={3}
        value={meta.description ?? ''}
        disabled={readonly}
        onchange={text('description')}
        onkeydown={stop}
    />
    </DescribedField>
    {/if}
    <TagInput
        compact
        {window_undo}
        label={t('Tags')}
        value={meta.tags ?? []}
        disabled={readonly}
        onchange={(tags) => onchange({ tags })}
    />
    <TextField compact label={t('Author')} value={meta.author ?? ''} disabled={readonly} onchange={text('author')} onkeydown={stop} />
    <TextField compact label={t('Licence')} value={meta.licence ?? ''} disabled={readonly} onchange={text('licence')} onkeydown={stop} />
    <TextField compact label={t('Copyright')} value={meta.copyright ?? ''} disabled={readonly} onchange={text('copyright')} onkeydown={stop} />
</div>

<style>

    .af {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

</style>
