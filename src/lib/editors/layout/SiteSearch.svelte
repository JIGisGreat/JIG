<!-- A Search control as a published page draws it (docs/library/sites/posts.md#search): its field,
     and under it a list for what's found, hidden, holding one result and the words for none as
     samples. The site's own script (engine/jig/sites/search.js) clones them for each post it
     finds in the site's index, so the rules they use are kept with the page's stylesheet. It names
     its page's language's index, beside its language's home (`fr/search.json`). -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import { publishing } from './site-links.ts';

    interface Props {
        placeholder?: string;
        compact?:     boolean;
    }

    let { placeholder, compact = false }: Props = $props();

    const index = `${(publishing.place?.home ?? '/').replace(/^\/+/, '')}search.json`;

</script>

<div class="ss" data-jig-search={index}>
    <SearchInput {compact} fill placeholder={placeholder || undefined} aria_label={placeholder || t('Search')} />
    <ul class="ss-results" data-jig-results hidden>
        <li class="ss-result" data-jig-sample>
            <a class="ss-link" href="./">
                <span class="ss-title" data-jig-title>{t('A post')}</span>
                <span class="ss-summary" data-jig-summary></span>
            </a>
        </li>
        <li class="ss-none" data-jig-none>{t('No posts match')}</li>
    </ul>
</div>

<style>

    .ss {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .ss-results {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        margin:         0;
        padding:        0;
        list-style:     none;
    }

    .ss-results[hidden] { display: none; }

    .ss-result,
    .ss-none {
        margin:  0;
        padding: 0;
    }

    .ss-link {
        display:         flex;
        flex-direction:  column;
        gap:             var(--space-3xs);
        padding:         var(--space-xs) var(--space-sm);
        border-radius:   var(--radius-md);
        color:           var(--colour-text-primary);
        text-decoration: none;
    }

    .ss-link:hover,
    .ss-link:focus-visible {
        background: var(--colour-state-hover);
    }

    .ss-link:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }

    .ss-title {
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-accent);
    }

    .ss-summary,
    .ss-none {
        font-size: var(--font-size-xs);
        color:     var(--colour-text-secondary);
    }

    .ss-none { padding: var(--space-xs) var(--space-sm); }

</style>
