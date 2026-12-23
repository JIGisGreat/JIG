<!-- A picture on a canvas (docs/editors/window/canvas-items.md#pictures-on-a-canvas), Miro's image:
     an image resource in the stack with the windows, moved by a press anywhere on it and scaled by
     its corners while it's selected, keeping its shape (./pictures.svelte.ts). One whose image is
     gone says so. Its outline and corners keep their size on screen through the plane's `--k`. -->
<script lang="ts">

    import Icon from '#lib/components/Icon.svelte';
    import ResizeEdges, { type Edge } from './ResizeEdges.svelte';
    import type { CanvasNote } from '../layout.svelte.ts';
    import { PICTURE_EDGES } from './pictures.svelte.ts';
    import { imageUrl, isImage } from '#lib/graph/images.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        note:     CanvasNote;
        u:        number;
        /** Its `z-index`, from the stack. */
        z:        number;
        selected: boolean;
        onpress:  (e: PointerEvent) => void;
        onedge:   (e: PointerEvent, edge: Edge) => void;
        /** Pressed, but for a right-click, which leaves the stack for Order (4ab0). */
        onused:   () => void;
        onmenu:   (e: MouseEvent) => void;
    }

    let { note, u, z, selected, onpress, onedge, onused, onmenu }: Props = $props();

    let gone = $state(false);
    const src = $derived(isImage(note.image) ? imageUrl(note.image) : null);

    $effect(() => {
        void src;
        gone = false;
    });

</script>

<div
    class="cp"
    class:is-selected={selected}
    data-canvas-note={note.id}
    role="img"
    aria-label={t('Picture')}
    style:z-index={z}
    style:translate="{note.x * u}px {note.y * u}px"
    style:width="{note.w * u}px"
    style:height="{note.h * u}px"
    onpointerdowncapture={(e) => e.button !== 2 && onused()}
    onpointerdown={(e) => e.button === 0 && onpress(e)}
    oncontextmenu={onmenu}
>
    {#if src && !gone}
        <img {src} alt="" draggable="false" decoding="async" onerror={() => (gone = true)} />
    {:else}
        <div class="cp-gone">
            <Icon icon="lucide:image-off" />
            <div>{t('The picture is gone')}</div>
        </div>
    {/if}
    {#if selected}
        <ResizeEdges {onedge} edges={PICTURE_EDGES} />
    {/if}
</div>

<style>

    .cp {
        position:      absolute;
        box-sizing:    border-box;
        cursor:        grab;
    }

    .cp img {
        display:        block;
        inline-size:    100%;
        block-size:     100%;
        object-fit:     fill;
        pointer-events: none;
        user-select:    none;
    }

    .cp-gone {
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-xs);
        block-size:      100%;
        border:          calc(1px * var(--k)) dashed var(--colour-border-default);
        color:           var(--colour-text-secondary);
        font-size:       calc(var(--font-size-sm) * var(--k));
        text-align:      center;
        overflow:        hidden;
    }

    .cp:hover:not(.is-selected)::after,
    .cp.is-selected::after {
        content:        '';
        position:       absolute;
        inset:          0;
        pointer-events: none;
    }

    .cp:hover:not(.is-selected)::after { outline: calc(1px * var(--k)) solid var(--colour-border-default); }

    .cp.is-selected::after {
        outline:        calc(2px * var(--k)) solid var(--colour-primary);
        outline-offset: calc(1px * var(--k));
    }

</style>
