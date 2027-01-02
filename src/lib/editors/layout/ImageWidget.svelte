<!-- An Image (docs/editors/layout-editor/components/pictures.md#pictures): its picture framed by its Max Size
     and Aspect Ratio (./layout-style.ts), with its Opacity and Blur, or a placeholder its size. One
     from the web loads only when asked. With a Link (#links) the picture is a link, as a
     Thumbnail's is: a web address in a new tab anywhere, a page of the site on a published page
     (./site-links.ts); in Edit mode what holds it is inert, so a click selects it. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import { pictureAllowed, pictureHost, pictureShown, PRINTED, printing } from '#lib/components/web-pictures.svelte.ts';
    import { pictureLook } from '#lib/app/picture-look.ts';
    import DisplayPlaceholder from './DisplayPlaceholder.svelte';
    import type { LayoutComponent, WidgetInstance } from './layouts.svelte.ts';
    import { ratioOf } from './layout.ts';
    import { imageFrame } from './layout-style.ts';
    import { placeOf, siteLink } from './site-links.ts';
    import { pictureUrl } from './values.ts';

    interface Props {
        inst: WidgetInstance;
        c:    LayoutComponent;
        edit: boolean;
    }

    let { inst, c, edit }: Props = $props();

    const p = (id: string) => inst.prop(c, id);
    const str = (id: string) => String(p(id) ?? '');
    const src = $derived(str('src').trim());

    /** The picture's own width to height, once it's loaded. */
    let natural = $state(0);
    const frame = () => imageFrame(p, natural);

    function loaded(e: Event) {
        const img = e.currentTarget as HTMLImageElement;
        natural = img.naturalWidth && img.naturalHeight ? img.naturalWidth / img.naturalHeight : 0;
    }

    /** The remote picture clicked to load: one loads only when asked, as Markdown's does, so a
        widget, an imported one too, can't send what it shows to a server by its address, unless
        Preferences › Interface › Pictures from the Web allows its site or every site. */
    let shown = $state('');
    const remote = $derived(/^https?:\/\//i.test(src));

    function showPicture() {
        shown = src;
        pictureShown(shown);
    }

    /** Where its Link goes: the web's anywhere, the site's pages only on a published page. */
    const linked = $derived(siteLink(p('link'), placeOf(inst.scope)));

</script>

{#snippet picture()}
    <img class="wn-image" src={pictureUrl(src)} alt={str('alt')} referrerpolicy="no-referrer" style="{frame()}; {pictureLook(Number(p('opacity') ?? 100), Number(p('blur')) || 0)}" onload={loaded} />
{/snippet}

{#if remote && shown !== src && !pictureAllowed(src) && printing.on}
    <DisplayPlaceholder icon="lucide:image" style={PRINTED} />
{:else if remote && shown !== src && !pictureAllowed(src)}
    <div><Button size="xs" compact variant="ghost" icon="lucide:image" onclick={showPicture}>{t('Show picture from {host}', { host: pictureHost(src) })}</Button></div>
{:else if src && linked.href && !edit}
    <a class="wn-picture-link" href={linked.href} target={linked.external ? '_blank' : undefined} rel={linked.external ? 'noopener noreferrer' : undefined}>{@render picture()}</a>
{:else if src}
    {@render picture()}
{:else}
    <!-- A placeholder its size, at its Aspect Ratio, or 4:3 until there's a picture. -->
    <DisplayPlaceholder icon="lucide:image" label={edit ? t('No picture') : undefined} style="{frame()}; aspect-ratio: {ratioOf(str('ratio'), str('custom_ratio')) || 4 / 3}" />
{/if}

<style>

    /* Its box hugs it at Auto with a Max Size (layout-style.ts), so it sits where it's placed. */
    .wn-image {
        display:    block;
        align-self: flex-start;
        max-height: 100%;
        border-radius: var(--radius-sm);
    }

    .wn-picture-link {
        display:       flex;
        flex-direction: column;
        border-radius: var(--radius-sm);
    }

    .wn-picture-link:focus-visible {
        outline:    none;
        box-shadow: var(--shadow-focus-ring);
    }

</style>
