<!-- An asset's preview picture in its sidebar (docs/library/assets.md#previews), as Blender's
     asset sidebar shows it: the picture, or its kind's icon, with Set Preview…, Generate Preview
     (where there's a group to draw) and Clear Preview, each a change of the metadata. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { previewUrl } from '#lib/app/picture-urls.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { generatePreview, pickPreview } from './previews.ts';

    interface Props {
        preview?:  string;
        /** What it's called, for the file dialog's title. */
        name:      string;
        /** Its kind's icon, shown while it has none. */
        icon?:     string;
        /** The asset library it's in, whose previews it shows. */
        library?:  string;
        readonly?: boolean;
        /** Draws the picture Generate Preview keeps; none leaves the button out. */
        generate?: () => Promise<Blob | null>;
        /** Generate Preview's tooltip, where it draws something other than nodes and links. */
        generate_tip?: string;
        onchange:  (preview: string) => void;
    }

    let { preview, name, icon = 'lucide:image', library, readonly = false, generate, generate_tip, onchange }: Props = $props();

    let drawing = $state(false);
    let failed = $state<string | undefined>();

    async function draw() {
        if (!generate) return;
        drawing = true;
        try {
            const made = await generatePreview(name, generate);
            if (made && made !== preview) onchange(made);
        } finally {
            drawing = false;
        }
    }

</script>

<div class="ap" role="group" aria-label={t('Preview')}>
    <div class="ap-picture">
        {#if preview && failed !== preview}
            <img src={previewUrl(preview, library)} alt={t('Preview')} draggable="false" onerror={() => (failed = preview)} />
        {:else}
            <Icon {icon} size="1.5rem" colour="currentColor" />
        {/if}
    </div>
    <div class="ap-actions">
        <Button
            size="sm" compact variant="ghost" icon="lucide:image-plus" disabled={readonly}
            tooltip={tip('Set Preview: a picture from your files or your images, shown on its tile')}
            onclick={() => pickPreview(name, (made) => made !== preview && onchange(made))}
        />
        {#if generate}
            <Button
                size="sm" compact variant="ghost" icon="lucide:camera" disabled={readonly || drawing} loading={drawing}
                tooltip={generate_tip ?? tip('Generate Preview: draw its nodes and links as its picture')}
                onclick={draw}
            />
        {/if}
        <Button
            size="sm" compact variant="ghost" icon="lucide:image-off" disabled={readonly || !preview}
            tooltip={tip('Clear Preview: show its kind’s icon again')}
            onclick={() => onchange('')}
        />
    </div>
</div>

<style>

    .ap {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .ap-picture {
        display:         flex;
        flex-shrink:     0;
        align-items:     center;
        justify-content: center;
        width:           4rem;
        height:          4rem;
        overflow:        hidden;
        border:          var(--border-width-sm) solid var(--colour-border-default);
        border-radius:   var(--radius-md);
        background:      var(--colour-bg-base);
        color:           var(--colour-text-tertiary);
    }

    .ap-picture img {
        width:      100%;
        height:     100%;
        object-fit: contain;
    }

    .ap-actions {
        display:   flex;
        flex-wrap: wrap;
        gap:       var(--space-3xs);
    }

</style>
