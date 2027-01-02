<!-- A Text, a Heading or a Markdown (docs/editors/layout-editor/components/text.md#text-and-headings): the user's
     text, with its type, colour and alignment (./text.ts). A Heading is a real `<h1>` to `<h6>`, in
     the theme's heading styles but for what it sets; a Markdown's set on its body, its headings
     keeping their sizes relative to it. A Text's or a Markdown's `{page}` and `{pages}` are its
     page's number and count on a Layout's page. -->
<script lang="ts">

    import Markdown from '#lib/components/Markdown.svelte';
    import { getContext } from 'svelte';
    import { textColour } from './colours.ts';
    import type { LayoutComponent, WidgetInstance } from './layouts.svelte.ts';
    import { THEME } from './layout.ts';
    import { markdownLink, placeOf } from './site-links.ts';
    import { levelOf } from './text-components.ts';
    import { numbered, PAGE_NUMBER, textStyle, type PageNumber } from './text.ts';

    interface Props {
        inst: WidgetInstance;
        c:    LayoutComponent;
    }

    let { inst, c }: Props = $props();

    const p = (id: string) => inst.prop(c, id);
    const str = (id: string) => String(p(id) ?? '');
    /** On a Layout's page, its number and count. */
    const onPage = getContext<(() => PageNumber) | undefined>(PAGE_NUMBER);
    const text = () => numbered(str('text'), onPage?.());
    /** Its Colour, none where it's the theme's. */
    const colour = () => (str('tone') === THEME ? undefined : textColour(str('tone')));

</script>

{#if c.type === 'heading'}
    <svelte:element this={`h${levelOf(p('level'))}`} class="wn-heading" translate="no" style={textStyle(p)} style:color={colour()}>{text()}</svelte:element>
{:else if c.type === 'markdown'}
    <!-- The user's text (docs/architecture/i18n/engine.md#what-isnt-translated). -->
    <div class="wn-own" translate="no"><Markdown compact source={text()} site={markdownLink(placeOf(inst.scope))} style="{textStyle(p)}{colour() ? `; color: ${colour()}` : ''}" /></div>
{:else}
    <div class="wn-text" translate="no" style={textStyle(p)} style:color={textColour(str('tone'))}>{text()}</div>
{/if}

<style>

    .wn-own { display: contents; }

    .wn-text,
    .wn-heading {
        white-space:   pre-wrap;
        overflow-wrap: anywhere;
    }

</style>
