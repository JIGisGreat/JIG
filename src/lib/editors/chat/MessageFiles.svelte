<!-- The files attached to a message, under its pictures (docs/editors/chat/composer.md#files): a
     click opens one as the File Browser would, and right-clicking it offers Open, Show in File
     Browser and Copy Path. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { openFileAt } from '#lib/app/openers.ts';
    import { baseName, canShowInFileBrowser, showInFileBrowser, wholePath } from '#lib/editors/files/files.svelte.ts';
    import { attachedIcon } from './pictures.ts';

    interface Props {
        /** Paths, from the files folder or whole. */
        files: string[];
    }

    let { files }: Props = $props();

    function menu(e: MouseEvent, path: string) {
        e.preventDefault();
        e.stopPropagation();
        openContextMenu(e.clientX, e.clientY, [
            { id: 'open', label: t('Open'), icon: 'lucide:external-link', onclick: () => void openFileAt(path) },
            ...(canShowInFileBrowser() ? [{ id: 'show', label: t('Show in File Browser'), icon: 'lucide:folder-open', onclick: async () => showInFileBrowser(await wholePath(path), false) }] : []),
            { id: 'copy', label: t('Copy Path'), icon: 'lucide:link', separator: true, onclick: async () => navigator.clipboard.writeText(await wholePath(path)) }
        ], baseName(path));
    }

</script>

<div class="mf">
    {#each files as path (path)}
        <button type="button" class="mf-file" data-tooltip={path} onclick={() => void openFileAt(path)} oncontextmenu={(e) => menu(e, path)}>
            <Icon icon={attachedIcon(path)} size="1rem" colour="currentColor" />
            <span class="mf-name" translate="no">{baseName(path)}</span>
        </button>
    {/each}
</div>

<style>

    /* At the right, as the message is. */
    .mf {
        display:         flex;
        flex-wrap:       wrap;
        justify-content: flex-end;
        gap:             var(--space-xs);
        max-width:       80%;
    }

    .mf-file {
        display:        inline-flex;
        align-items:    center;
        gap:            var(--space-2xs);
        max-width:      18rem;
        padding-block:  var(--space-2xs);
        padding-inline: var(--space-sm);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-lg);
        background:     var(--colour-bg-subtle);
        color:          var(--colour-text-secondary);
        font:           inherit;
        cursor:         pointer;
    }

    .mf-file:hover          { color: var(--colour-text-primary); }
    .mf-file:focus-visible  { outline: none; box-shadow: var(--shadow-focus-ring); }

    .mf-name {
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        color:         var(--colour-text-primary);
        font-size:     var(--font-size-xs);
    }

</style>
