<!-- An image shown full size over the window (docs/graph/images/image-values.md#preview), closed
     with Escape or a click, and Save As's file dialog, with Format, Quality, and an EXR's Depth and
     Compression in its sidebar as Save Image has them. Mounted once in the window. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { fade } from 'svelte/transition';
    import NumberField from '#lib/components/NumberField.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { layout } from '#lib/app/layout.svelte.ts';
    import { chooseFile, fileDialog, type FileDialogRequest } from '#lib/editors/files/file-dialog.svelte.ts';
    import { portal } from '#lib/utils/portal.ts';
    import { imageItems, imageUrl, imageView, saveImage } from './images.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    // ── Full size ────────────────────────────────────────────────────────────

    function close() {
        imageView.shown = null;
    }

    // Keys go to the area under the pointer (layout.hovered). While the image is up, that's the
    // image, so no area's shortcuts act behind it, and the area that had them gets them back after.
    const AREA = 'image-view';
    let before: string | null = null;
    $effect(() => {
        if (!imageView.shown) return;
        untrack(() => {
            before = layout.hovered === AREA ? before : layout.hovered;
            layout.hovered = AREA;
        });
        return () => untrack(() => {
            if (layout.hovered === AREA) layout.hovered = before;
        });
    });

    function keydown(e: KeyboardEvent) {
        if (imageView.shown && e.key === 'Escape') {
            e.preventDefault();
            e.stopPropagation();
            close();
        }
    }

    function menu(e: MouseEvent, ref: string) {
        e.preventDefault();
        e.stopPropagation();
        openContextMenu(e.clientX, e.clientY, imageItems(ref).filter((i) => i.id !== 'view'), t('Image'));
    }

    // ── Save As… ─────────────────────────────────────────────────────────────

    const FORMATS = [
        { value: 'png', label: 'PNG' },
        { value: 'jpg', label: 'JPEG' },
        { value: 'webp', label: 'WebP' },
        { value: 'exr', label: 'EXR' }
    ];
    // Save Image's own, Blender's labels.
    const DEPTHS = $derived([
        { value: 'half', label: t('Float (Half)') },
        { value: 'float', label: t('Float (Full)') }
    ]);
    const COMPRESSIONS = $derived([
        { value: 'zip', label: 'ZIP' },
        { value: 'piz', label: 'PIZ' },
        { value: 'dwaa', label: 'DWAA' },
        { value: 'none', label: t('None') }
    ]);
    // Kept for the next save, as Blender keeps an exporter's settings.
    let format = $state('png');
    let quality = $state(90);
    let depth = $state('half');
    let compression = $state('zip');
    let request: FileDialogRequest | null = null;

    $effect(() => {
        const ref = imageView.saving;
        if (!ref) return;
        untrack(() => {
            // A name the image came with (the Image Viewer's file), its extension Format's.
            const stem = (imageView.name ?? 'image').replace(/\.[^./\\]+$/, '') || 'image';
            imageView.name = undefined;
            chooseFile({
                title: t('Save Image As'),
                action: t('Save'),
                action_icon: 'lucide:save',
                mode: 'save',
                name: `${stem}.${format}`,
                extensions: ['.png', '.jpg', '.jpeg', '.webp', '.exr'],
                extension: `.${format}`,
                options: save_options,
                onpick: (path) => {
                    imageView.saving = null;
                    return saveImage(ref, path, { format, quality, depth, compression });
                },
                oncancel: () => (imageView.saving = null)
            });
            // The dialog's own, so Format changing the name's extension reaches it.
            request = fileDialog.open;
        });
    });

    function pick_format(to: string) {
        format = to;
        if (request && fileDialog.open === request) request.extension = `.${to}`;
    }

</script>

<svelte:window onkeydown={keydown} />

{#if imageView.shown}
    {@const ref = imageView.shown}
    <div class="io" use:portal role="presentation" transition:fade={{ duration: 120 }} onclick={close}>
        <img src={imageUrl(ref)} alt="" draggable="false" oncontextmenu={(e) => menu(e, ref)} />
    </div>
{/if}

{#snippet save_options()}
    <div class="io-options">
        <div class="io-heading">{t('Image')}</div>
        <div>{t('Format')}</div>
        <SegmentedControl compact options={FORMATS} value={format} onchange={pick_format} />
        {#if format === 'exr'}
            <div>{t('Depth')}</div>
            <SegmentedControl compact options={DEPTHS} value={depth} onchange={(v) => (depth = v)} />
            <div>{t('Compression')}</div>
            <SegmentedControl compact options={COMPRESSIONS} value={compression} onchange={(v) => (compression = v)} />
            <div class="io-muted">{t("An EXR keeps an EXR's values; a picture's colour is made linear. DWAA is smallest, and loses a little.")}</div>
        {:else}
            {#if format !== 'png'}
                <NumberField compact integer slider label={t('Quality')} min={1} max={100} value={quality} onchange={(v) => (quality = v)} />
            {/if}
            <div class="io-muted">{t("Turned as a photo's EXIF says, its other metadata left out. A JPEG has transparent parts white. An EXR is shown through Standard.")}</div>
        {/if}
    </div>
{/snippet}

<style>

    .io {
        position:        fixed;
        inset:           0;
        z-index:         var(--z-modal);
        display:         flex;
        align-items:     center;
        justify-content: center;
        padding:         var(--space-xl);
        background:      var(--colour-bg-overlay);
        cursor:          zoom-out;
    }

    /* Its own size, or smaller to fit the window. */
    .io img {
        max-width:  100%;
        max-height: 100%;
        object-fit: contain;
        box-shadow: var(--shadow-md);
    }

    .io-options {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .io-heading { font-weight: var(--font-weight-semibold); }

    .io-muted { color: var(--colour-text-secondary); }

</style>
