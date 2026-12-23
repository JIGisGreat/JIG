<!-- A message's pictures, above its text (docs/editors/chat/composer.md#pictures): a click shows
     one full size, and right-clicking it offers what a Preview's does. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { imageItems, imageUrl, imageView } from '#lib/graph/images.svelte.ts';

    interface Props {
        /** The chat's id, whose own copies it shows once the cache has let one go. */
        chat:   string;
        images: string[];
    }

    let { chat, images }: Props = $props();

    function menu(e: MouseEvent, ref: string) {
        e.preventDefault();
        e.stopPropagation();
        openContextMenu(e.clientX, e.clientY, imageItems(ref), t('Image'));
    }

</script>

<div class="mp">
    {#each images as ref (ref)}
        <button type="button" class="mp-picture" aria-label={t('View full size')} onclick={() => (imageView.shown = ref)} oncontextmenu={(e) => menu(e, ref)}>
            <img src={imageUrl(ref, chat)} alt="" loading="lazy" decoding="async" />
        </button>
    {/each}
</div>

<style>

    /* At the right, as the message is. */
    .mp {
        display:         flex;
        flex-wrap:       wrap;
        justify-content: flex-end;
        gap:             var(--space-xs);
        max-width:       80%;
    }

    .mp-picture {
        width:         8rem;
        height:        8rem;
        padding:       0;
        overflow:      hidden;
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-lg);
        background:    var(--colour-bg-subtle);
        cursor:        zoom-in;
    }

    .mp-picture:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }

    /* Square: the frame's corners clip it, rather than the base layer's own rounding. */
    .mp-picture img {
        display:       block;
        width:         100%;
        height:        100%;
        border-radius: 0;
        object-fit:    cover;
    }

</style>
