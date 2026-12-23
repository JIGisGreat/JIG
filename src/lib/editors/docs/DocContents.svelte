<!-- The Docs editor's contents (T), the Blender Manual's left column: every page in the map's
     groups, as the design system's `Outline`, each group folded by its heading (the area's
     `folded`, by name), the page shown marked. A split page's pages are under its overview, which
     folds the same way, by its path (docs/editors/docs.md#the-docs-editor). -->
<script lang="ts">

    import Outline from '#lib/components/Outline.svelte';
    import type { OutlineEntry } from '#lib/components/outline.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { docs, docsSpace, go, overviewsOf, type DocPage } from './docs.svelte.ts';
    import { groupName } from './doc-words.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const s = docsSpace(area);

    /** Each group, keyed by its name, then its pages; `paths` the page of each entry, '' for a group. */
    const contents = $derived.by(() => {
        const entries: OutlineEntry[] = [];
        const paths: string[] = [];
        const pages = new Map<string, DocPage>(docs.groups.flatMap((g) => g.pages.map((p) => [p.path, p])));
        for (const g of docs.groups) {
            entries.push({ label: groupName(g.name), depth: 1, key: g.name });
            paths.push('');
            for (const p of g.pages) {
                const depth = 2 + overviewsOf(p, pages).length;
                entries.push({ label: p.title, depth, key: p.path, tooltip: p.covers || p.path });
                paths.push(p.path);
            }
        }
        return { entries, paths };
    });

    const at = $derived(contents.paths.indexOf(s.page));

    function fold(name: string) {
        s.folded = s.folded.includes(name) ? s.folded.filter((n) => n !== name) : [...s.folded, name];
    }

    // A group's heading folds it; a page is shown.
    function open(i: number) {
        const path = contents.paths[i];
        if (path) go(s, { page: path, at: '' });
        else fold(contents.entries[i].key ?? '');
    }

</script>

<Outline entries={contents.entries} {at} ongo={open} folded={s.folded} onfold={fold} empty={t('Loading…')} aria_label={t('Contents')} />
