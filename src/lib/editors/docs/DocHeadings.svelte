<!-- The Docs editor's sidebar tab (N), the Blender Manual's "On this page": the page's headings
     as the design system's `Outline`, each under the one it's in, the one being read marked and
     kept in sight; clicking one goes there. -->
<script lang="ts">

    import Outline from '#lib/components/Outline.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { docsSpace, go, type DocText } from './docs.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area:  AreaLeaf;
        shown: DocText | null;
    }

    let { area, shown }: Props = $props();

    // svelte-ignore state_referenced_locally
    const s = docsSpace(area);

    // The title is the page's own first line; its headings come under it.
    const headings = $derived(shown && shown.page === s.page ? shown.headings.filter((h) => h.depth > 1 && h.depth < 5) : []);
    const entries = $derived(headings.map((h) => ({ label: h.text, depth: h.depth })));
    const at = $derived(headings.findIndex((h) => h.anchor === s.at));

</script>

<Outline
    {entries}
    {at}
    ongo={(i) => go(s, { page: s.page, at: headings[i].anchor })}
    empty={shown ? t('No headings on this page.') : t('Loading…')}
    aria_label={t('On This Page')}
/>
