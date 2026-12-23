<!-- Preferences' left side: the search over the categories, and the categories, a tab each,
     faded while searching when nothing on them matches (docs/editors/preferences/layout.md#search).
     On a phone it's the whole page, a list that opens each into its page, and while searching only
     the search shows over the results (docs/editors/preferences/layout.md#on-a-phone). -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { account, signOut } from '#lib/app/account/account.svelte.ts';
    import { message } from '#lib/app/errors.ts';
    import { report } from '#lib/app/engine.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import type { Category } from './pages.ts';

    interface Props {
        categories: { id: Category; icon: string; label: string }[];
        active:     Category;
        /** Whether a category has nothing that matches the search. */
        dim:        (id: Category) => boolean;
        query:      string;
        onfind:     (query: string) => void;
        onpick:     (id: Category) => void;
        /** The search field's element, for Ctrl+F. */
        field?:     HTMLDivElement;
        /** On a phone: the whole page, its categories shown only while `list`. */
        phone?:     boolean;
        list?:      boolean;
    }

    let { categories, active, dim, query, onfind, onpick, field = $bindable(), phone = false, list = true }: Props = $props();

    /** Sign Out, under the categories, where Account is the last of them. */
    async function sign_out() {
        try {
            await signOut(false);
        } catch (err) {
            report('error', rpt("Couldn't sign out: {error}", { error: message(err) }));
        }
    }

    /** Alt+F clears the search from inside its field too, which keeps every other key. */
    function clearKey(e: KeyboardEvent) {
        if (e.altKey && !e.ctrlKey && !e.shiftKey && !e.metaKey && e.key.toLowerCase() === 'f') {
            e.preventDefault();
            onfind('');
        }
    }

</script>

<div class="pn-nav" class:is-phone={phone} class:is-listing={list}>
    <div class="pn-search" bind:this={field} onkeydowncapture={clearKey} role="none">
        <SearchInput compact fill caret aria_label={t('Search Preferences')} placeholder={t('Search')} value={query} onsearch={onfind} />
    </div>
    {#if list}
    <div class="pn-cats" role="tablist" aria-label={t('Preferences')} aria-orientation="vertical">
        {#each categories as c (c.id)}
            <button
                type="button"
                role="tab"
                class="pn-cat"
                class:is-active={active === c.id}
                class:is-dim={dim(c.id)}
                aria-selected={active === c.id}
                onclick={() => onpick(c.id)}
            >
                <Icon icon={c.icon} size="1em" colour="currentColor" />
                {c.label}
            </button>
        {/each}
    </div>
    {#if account.authentication && !account.setup}
        <button type="button" class="pn-cat pn-out" data-tooltip={tip('Sign out of JIG in this browser')} onclick={sign_out}>
            <Icon icon="lucide:log-out" size="1em" colour="currentColor" />
            {t('Sign Out')}
        </button>
    {/if}
    {/if}
</div>

<style>

    .pn-nav {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        width:          11rem;
        flex-shrink:    0;
        padding:        var(--space-xs);
        background:     var(--colour-bg-surface);
        border-inline-end:   var(--border-width-sm) solid var(--colour-border-default);
        overflow-y:     auto;
    }

    .pn-cats {
        display:        flex;
        flex-direction: column;
        gap:            1px;
    }

    .pn-cat {
        all:           unset;
        box-sizing:    border-box;
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        height:        1.75rem;
        padding:       0 var(--space-sm);
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
        color:         var(--colour-list-item-text);
        cursor:        pointer;
    }

    /* Under Account, the last of them, set apart a little. */
    .pn-out { margin-block-start: var(--space-sm); }

    .pn-cat:hover         { background: var(--colour-state-hover); }
    .pn-cat.is-active     { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }
    .pn-cat:focus-visible { box-shadow: var(--shadow-focus-ring); }
    /* On a phone: the page's width, rows big enough to tap; while searching, only the field. */
    .pn-nav.is-phone {
        width:        auto;
        padding:      var(--space-sm);
        gap:          var(--space-sm);
        border:       none;
    }

    .pn-nav.is-phone.is-listing {
        flex:       1;
        min-height: 0;
    }

    .pn-nav.is-phone .pn-cat { height: 2.75rem; gap: var(--space-sm); }

    /* No match while searching: faded, as Blender's tabs are; a click opens the page, leaving the search. */
    .pn-cat.is-dim        { opacity: var(--opacity-40); }

</style>
