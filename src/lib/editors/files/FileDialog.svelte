<!-- Blender's file dialog (file-dialog.svelte.ts, docs/editors/file-browser/file-dialog.md): the
     File Browser over everything, for the request that's open. Mounted once in the window. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Modal from '#lib/components/Modal.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import ImagePicker from '#lib/editors/assets/ImagePicker.svelte';
    import { layout } from '#lib/app/layout.svelte.ts';
    import FileBrowser from './FileBrowser.svelte';
    import { dialogArea, fileDialog } from './file-dialog.svelte.ts';

    // Bound, so the dialog closing itself and the next request both reach it.
    let open = $state(false);
    $effect(() => { if (fileDialog.open) open = true; });

    // Keys go to the area under the pointer (layout.hovered). While the dialog is up, that's
    // the dialog's File Browser, and the area that had them gets them back after.
    let before: string | null = null;
    $effect(() => {
        if (!fileDialog.open) return;
        untrack(() => {
            before = layout.hovered === dialogArea.id ? before : layout.hovered;
            layout.hovered = dialogArea.id;
        });
        return () => untrack(() => {
            if (layout.hovered === dialogArea.id) layout.hovered = before;
        });
    });

    // A picture's two places (file-dialog.svelte.ts `images`).
    const SOURCES = $derived([
        { value: 'files', label: t('Files'), icon: 'lucide:folder' },
        { value: 'images', label: t('Resources'), icon: 'lucide:image' }
    ]);

    function done() {
        open = false;
        fileDialog.open = null;
    }

    // Closed with Escape or the close button.
    function closed() {
        fileDialog.open?.oncancel?.();
        fileDialog.open = null;
    }

</script>

<Modal bind:open title={fileDialog.open?.title ?? ''} size="xl" onclose={closed}>
    {#if fileDialog.open}
        {#key fileDialog.open}
            <div class="fd win-chrome" data-area={dialogArea.id} role="presentation" onpointerenter={() => (layout.hovered = dialogArea.id)}>
                {#if fileDialog.open.images}
                    <div class="fd-source">
                        <SegmentedControl compact options={SOURCES} bind:value={fileDialog.source} />
                    </div>
                {/if}
                {#if fileDialog.open.images && fileDialog.source === 'images'}
                    <ImagePicker dialog={fileDialog.open} ondone={done} />
                {:else}
                    <FileBrowser area={dialogArea} dialog={fileDialog.open} ondone={done} />
                {/if}
            </div>
        {/key}
    {/if}
</Modal>

<style>

    .fd {
        display:        flex;
        flex-direction: column;
        height:         min(70dvh, 42rem);
        font-size:      var(--font-size-xs);
        color:          var(--colour-text-primary);
        background:     var(--colour-bg-base);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-md);
        overflow:       hidden;
    }

    .fd-source {
        padding:       var(--space-xs);
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
    }

</style>
