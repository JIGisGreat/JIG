<!-- A resource's tile: its picture (an image or an asset's preview whole, an agent's in a circle) or its kind's icon,
     its name and a line under it, and its marks. The Resource Manager's Thumbnails
     (ResourceGrid.svelte) and the file dialog's images (ImagePicker.svelte); `small` is a row,
     the picture beside the name. What it does when clicked or dragged is the owner's, in
     `attrs`. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';

    interface Props {
        name:       string;
        sub?:       string;
        /** A picture's address, shown in place of the icon. */
        picture?:   string;
        /** The picture whole, as large as the tile (an image), rather than in a circle. */
        whole?:     boolean;
        icon?:      string;
        icon_size?: string;
        selected?:  boolean;
        small?:     boolean;
        /** Drawn in the thumbnail's corners, or after the name in a row. */
        marks?:     Snippet;
        /** The tile's role, key, tooltip and handlers. */
        attrs?:     Record<string, unknown>;
    }

    let { name, sub, picture, whole = false, icon = 'lucide:file', icon_size = '2rem', selected = false, small = false, marks, attrs = {} }: Props = $props();

    // A picture that didn't load (a preview whose file is gone) shows the icon instead.
    let failed = $state<string | undefined>();

</script>

<div class="rt" class:is-selected={selected} class:is-small={small} class:has-sub={sub !== undefined} {...attrs}>
    <div class="rt-thumb" role="group" aria-label={t('Thumbnail')}>
        {#if picture && failed !== picture}
            <img class="rt-picture" class:is-whole={whole} src={picture} alt="" loading="lazy" draggable="false" onerror={() => (failed = picture)} />
        {:else}
            <Icon {icon} size={icon_size} colour="currentColor" />
        {/if}
        {#if !small}{@render marks?.()}{/if}
    </div>
    <div class="rt-text">
        <!-- Its own direction, so a long name is cut at its end right to left too (QA-11). -->
        <div class="rt-name" dir="auto">{name}</div>
        {#if sub !== undefined}<div class="rt-sub">{sub}</div>{/if}
    </div>
    {#if small}{@render marks?.()}{/if}
</div>

<style>

    .rt {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-3xs);
        padding:        var(--space-xs);
        border-radius:  calc(var(--radius-md) * var(--list-item-roundness));
        cursor:         pointer;
        user-select:    none;
        font-size:      var(--font-size-xs);
        text-align:     center;
        min-width:      0;
        /* Drawn only near the view: a long grid's tiles out of it skip style and layout, so a
           change of tile size restyles only what's seen (H187). Skipped, a tile is as tall as
           a drawn one, its content box worked out from its parts (the text's line height set
           for it), so the scrollbar and the last tile stay put. */
        --rt-lines:                    1;
        content-visibility:            auto;
        contain-intrinsic-inline-size: var(--thumb);
        contain-intrinsic-block-size:  calc(0.75 * var(--thumb) + var(--space-3xs) + var(--rt-lines) * var(--font-leading-tight) * 1em);
    }

    .rt.has-sub { --rt-lines: 2; }

    .rt[draggable='true']        { cursor: grab; }
    .rt[draggable='true']:active { cursor: grabbing; }
    .rt:hover                    { background: var(--colour-state-hover); }
    .rt:focus-visible            { box-shadow: var(--shadow-focus-ring); outline: none; }
    .rt.is-selected,
    .rt.is-selected:hover        { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }

    /* Two-thirds of the 4:3 tile's height, set by its width: a percentage height off the tile's
       aspect-ratio can go unresolved, and the picture is then drawn at its own size. */
    .rt-picture {
        width:         50%;
        height:        auto;
        max-height:    100%;
        aspect-ratio:  1;
        border-radius: var(--radius-circle);
        object-fit:    cover;
    }

    /* An image whole, contained in the thumbnail's box and centred there: placed in it rather
       than sized by a percentage height, which the box's aspect-ratio leaves unresolved, so a
       square picture would draw taller than a wide one and the names wouldn't line up. */
    .rt-picture.is-whole {
        position:      absolute;
        inset:         0;
        width:         100%;
        height:        100%;
        aspect-ratio:  auto;
        border-radius: var(--radius-sm);
        object-fit:    contain;
    }

    .rt-thumb {
        position:        relative;
        display:         flex;
        align-items:     center;
        justify-content: center;
        flex-shrink:     0;
        width:           var(--thumb);
        aspect-ratio:    4 / 3;
        border-radius:   var(--radius-md);
        background:      var(--colour-bg-surface);
        border:          var(--border-width-sm) solid var(--colour-border-default);
        color:           var(--colour-text-secondary);
    }

    .is-selected .rt-thumb { border-color: var(--colour-primary); color: var(--colour-primary); }

    .rt-text {
        display:        flex;
        flex-direction: column;
        width:          100%;
        min-width:      0;
        line-height:    var(--font-leading-tight);
    }

    .rt-name,
    .rt-sub {
        width:         100%;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .rt-sub { color: var(--colour-text-tertiary); }

    /* In a row right to left, a name read left to right still starts at the row's start. */
    .rt.is-small:dir(rtl) .rt-name { text-align: right; } /* physical: the name is left to right in a row right to left */

    /* A row: the picture beside the name, its marks after. */
    .rt.is-small {
        flex-direction: row;
        gap:            var(--space-xs);
        padding:        var(--space-3xs) var(--space-xs);
        text-align:     start;
        contain-intrinsic-block-size: max(var(--thumb), var(--rt-lines) * var(--font-leading-tight) * 1em);
    }

    .is-small .rt-thumb {
        aspect-ratio: 1;
        border:       none;
        background:   none;
    }

    .is-small .rt-picture { width: 100%; }
    .is-small .rt-text    { flex: 1; width: auto; }

</style>
