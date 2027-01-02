<!-- A Language Switcher (docs/library/sites/languages.md#the-language-switcher): on a published page,
     links to its versions in the site's languages, each named in its own language, drawn from what
     the engine gave the page (./site-links.ts' `versionLinks`), so it needs no script; its own
     language marked, not linked, or left out. On the canvas, the languages of the site its layout
     is a Page or Web Template of, the Page's own marked, linking nowhere; a layout of no site's shows
     JIG's language and a sample beside it. -->
<script lang="ts">

    import { nativeName, textLanguage } from '#lib/i18n/i18n.svelte.ts';
    import { pageLanguage, siteOf } from '../sites/post-lists.svelte.ts';
    import { loadSites, sites } from '../sites/sites.svelte.ts';
    import type { LayoutComponent, WidgetInstance } from './layouts.svelte.ts';
    import { languagesWord, placeOf, versionLinks } from './site-links.ts';

    interface Props {
        inst: WidgetInstance;
        c:    LayoutComponent;
    }

    let { inst, c }: Props = $props();

    const p = (id: string) => inst.prop(c, id);
    const place = $derived(placeOf(inst.scope));
    // On the canvas, the sites, to find its layout's.
    $effect(() => {
        if (!place && !sites.loaded) void loadSites();
    });

    /** The languages on the canvas: the site's, main first, or a sample. */
    function canvas(): { tag: string; href: string; current: boolean }[] {
        const w = inst.outer();
        const s = siteOf(w);
        if (!s?.language) {
            const mine = textLanguage();
            const other = mine.startsWith('fr') ? 'en' : 'fr';
            return [{ tag: mine, href: '', current: true }, { tag: other, href: '', current: false }];
        }
        const own = pageLanguage(s, w) || s.language;
        return [s.language, ...(s.languages ?? [])].map((tag) => ({ tag, href: '', current: tag === own }));
    }

    const all = $derived(place ? versionLinks(place) : canvas());
    const items = $derived(all.filter((v) => p('current') !== false || !v.current));
    // Read out in the page's language, not JIG's.
    const read_out = $derived(
        String(p('label') ?? '') || languagesWord(all.find((v) => v.current)?.tag ?? '') || all.map((v) => nativeName(v.tag)).join(', ')
    );
    const named = (tag: string) => (p('show') === 'tags' ? tag.toUpperCase() : nativeName(tag));

</script>

<nav class="ls" aria-label={read_out}>
    {#each items as v (v.tag)}
        {#if v.current}
            <span class="ls-item is-current" lang={v.tag} aria-current="page">{named(v.tag)}</span>
        {:else if v.href}
            <a class="ls-item" href={v.href} lang={v.tag} hreflang={v.tag}>{named(v.tag)}</a>
        {:else}
            <span class="ls-item" lang={v.tag}>{named(v.tag)}</span>
        {/if}
    {/each}
</nav>

<style>

    .ls {
        display:   flex;
        flex-wrap: wrap;
        gap:       var(--space-2xs) var(--space-sm);
        font-size: var(--font-size-sm);
    }

    .ls-item {
        padding:         var(--space-3xs) var(--space-2xs);
        border-radius:   var(--radius-sm);
        color:           var(--colour-text-secondary);
        text-decoration: none;
    }

    a.ls-item:hover,
    a.ls-item:focus-visible {
        color:      var(--colour-accent);
        background: var(--colour-state-hover);
    }

    a.ls-item:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }

    .is-current {
        color:       var(--colour-text-primary);
        font-weight: var(--font-weight-semibold);
    }

</style>
