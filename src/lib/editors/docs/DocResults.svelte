<!-- The Docs editor's search results (docs/editors/docs.md#search-in-the-window), in the body
     while the header's search has words: the sections found by words, then those found by
     meaning once the embedding model answers, as the Chats editor lists chats. Each is its page's
     title and its heading, with a few of its words; clicking one goes there. -->
<script lang="ts">

    import Icon from '#lib/components/Icon.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { docs, docsSpace, go } from './docs.svelte.ts';
    import { docsByMeaning, docsByWords, snippet, type DocFound } from './doc-search.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const s = docsSpace(area);

    let found = $state<DocFound[] | null>(null);
    let failed = $state(false);
    let asked = 0;

    // Asked again as the search changes, or the docs are read again; an older answer is dropped.
    $effect(() => {
        const query = s.query.trim();
        void docs.read;
        const n = ++asked;
        found = null;
        failed = false;
        const meant = docsByMeaning(query);
        void docsByWords(query).then(async (got) => {
            if (n !== asked) return;
            failed = !got;
            found = got ?? [];
            const more = await meant;
            if (!more.length || n !== asked) return;
            const listed = new Set(found.map((f) => f.id));
            found = [...found, ...more.filter((f) => !listed.has(f.id))];
        });
    });

    function pick(f: DocFound) {
        go(s, { page: f.page, at: f.heading });
        s.query = '';
    }

</script>

<div class="dr nowheel">
    {#if found === null}
        <div class="dr-empty">{t('Searching…')}</div>
    {:else if failed}
        <div class="dr-empty">{t('Couldn’t search the docs.')}</div>
    {:else if !found.length}
        <div class="dr-empty">
            <Icon icon="lucide:search-x" size="2rem" colour="var(--colour-text-tertiary)" />
            <div>{t('Nothing in the docs matches.')}</div>
        </div>
    {:else}
        <div class="dr-list" role="group" aria-label={t('Sections found')}>
            {#each found as f (f.id)}
                <button type="button" class="dr-row" data-tooltip={f.id} onclick={() => pick(f)}>
                    <div class="dr-where" translate="no">
                        {f.title}{#if f.heading}<span class="dr-sep">›</span>{f.name}{/if}
                    </div>
                    <div class="dr-text" translate="no">{snippet(f.text, s.query)}</div>
                </button>
            {/each}
        </div>
    {/if}
</div>

<style>

    .dr {
        flex:       1;
        min-width:  0;
        overflow-y: auto;
        padding:    var(--space-lg) var(--space-xl);
    }

    /* As wide as a page reads, as the page's own. */
    .dr-list {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        max-width:      48rem;
        margin-inline:  auto;
    }

    .dr-row {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        padding:        var(--space-xs) var(--space-sm);
        border:         none;
        border-radius:  calc(var(--radius-sm) * var(--list-item-roundness));
        background:     none;
        color:          var(--colour-text-primary);
        text-align:     start;
        font:           inherit;
        cursor:         default;
    }

    .dr-row:hover { background: var(--colour-state-hover); }
    .dr-row:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }

    .dr-where {
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
    }

    .dr-sep {
        margin-inline: var(--space-2xs);
        color:         var(--colour-text-tertiary);
    }

    .dr-text {
        color:     var(--colour-text-secondary);
        font-size: var(--font-size-xs);
        line-height: 1.5;
    }

    .dr-empty {
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        height:          100%;
        color:           var(--colour-text-secondary);
        font-size:       var(--font-size-xs);
    }

</style>
