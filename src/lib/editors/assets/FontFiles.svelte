<!-- A font's files in the Resource Manager's sidebar (docs/library/fonts.md#in-the-resource-manager):
     each weight and style drawn in its own face, with its file's name and a button that removes
     it, and Add File… for another. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
    import { addFontFile, FONT_EXTENSIONS, removeFontFile, type FontInfo } from '#lib/editors/theme/fonts.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        font: FontInfo;
    }

    let { font }: Props = $props();

    function add() {
        chooseFile({
            title: t('Add Font File'),
            action: t('Add'),
            action_icon: 'lucide:type',
            mode: 'open',
            extensions: FONT_EXTENSIONS,
            onpick: (path) => void addFontFile(path, null, font.key)
        });
    }

</script>

<div class="ff">
    <div class="ff-head">
        <div class="ff-title">{t('Files')}</div>
        <Button size="xs" compact variant="ghost" icon="lucide:file-plus" tooltip={tip('Another of its weights or styles: a file of one it has replaces it')} onclick={add}>{t('Add File…')}</Button>
    </div>
    {#each font.files as x (x.file)}
        <div class="ff-file" data-file={x.file}>
            <div class="ff-sample" translate="no" style:font-family={`"${font.name}"`} style:font-weight={x.weight.split(' ')[0]} style:font-style={x.style}>{x.style_name || font.name}</div>
            <div class="ff-name" translate="no">{x.file}</div>
            <Button size="xs" compact variant="ghost" icon="lucide:x" tooltip={tip('Remove this file')} aria_label={t('Remove {name}', { name: x.file })} onclick={() => void removeFontFile(font, x.file)} />
        </div>
    {:else}
        <div class="ff-none">{t('No files: add one for themes to draw with it.')}</div>
    {/each}
</div>

<style>

    .ff {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .ff-head {
        display:        flex;
        align-items:    center;
        padding-bottom: var(--space-2xs);
        border-bottom:  var(--border-width-sm) solid var(--colour-border-default);
    }

    .ff-title {
        flex:        1;
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .ff-file {
        display:               grid;
        grid-template-columns: 1fr auto;
        align-items:           center;
        column-gap:            var(--space-2xs);
    }

    .ff-sample {
        min-width:     0;
        overflow:      hidden;
        font-size:     var(--font-size-md);
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .ff-name {
        grid-column: 1;
        min-width:   0;
        overflow:    hidden;
        color:       var(--colour-text-tertiary);
        font-size:   var(--font-size-xs);
        text-overflow: ellipsis;
        white-space: nowrap;
    }

    .ff-file :global(button) { grid-row: 1 / span 2; grid-column: 2; }

    .ff-none { color: var(--colour-text-tertiary); }

</style>
