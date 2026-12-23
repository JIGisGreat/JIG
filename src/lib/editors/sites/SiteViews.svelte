<!-- The Sites editor's views (T, docs/editors/sites/the-editor.md#views): Pages, Posts (and under
     it each of the site's other post types), Tags, Templates and Settings, as the admin menu of a
     site's own program lists them, each with how many it holds; the view shown is the area's. 1 to
     5 choose one from the keyboard. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import { onPhone } from '#lib/app/phone/phone.svelte.ts';
    import { POSTS, type SiteView } from './site-rows.ts';
    import { VIEWS } from './sites-menus.ts';
    import type { SitesView } from './sites-view.svelte.ts';

    interface Props {
        sv: SitesView;
    }

    let { sv }: Props = $props();

    /** Each entry: a view, or under Posts another post type's posts. */
    interface Entry { key: string; view: SiteView; type: string; label: string; icon: string; count?: number; sub: boolean }

    const entries = $derived(VIEWS.flatMap((v): Entry[] => {
        const one: Entry = { key: v.id, view: v.id, type: POSTS, label: v.label(), icon: v.icon, sub: false,
            count: v.id === 'templates' ? sv.templates.length : v.id === 'tags' ? sv.allTags.length : v.id === 'settings' ? undefined : (sv.counts[v.id] ?? 0) };
        if (v.id !== 'posts') return [one];
        const more = sv.types.slice(1).map((k): Entry => ({ key: `type:${k.id}`, view: 'posts', type: k.id, label: k.name, icon: 'lucide:folder-open', count: sv.counts[k.id] ?? 0, sub: true }));
        return [one, ...more];
    }));
    const active = (e: Entry) => sv.view === e.view && (e.view !== 'posts' || sv.kind?.id === e.type);

    function pick(e: Entry) {
        sv.go(e.view, e.type);
        if (onPhone()) sv.space.toolbar = false;
    }

    function keydown(e: KeyboardEvent, i: number) {
        const to = e.key === 'ArrowDown' ? i + 1 : e.key === 'ArrowUp' ? i - 1 : -1;
        if (to < 0 || to >= entries.length) return;
        e.preventDefault();
        pick(entries[to]);
        ((e.currentTarget as HTMLElement).parentElement?.children[to] as HTMLElement | undefined)?.focus();
    }

</script>

<div class="sv" role="tablist" aria-orientation="vertical" aria-label={t('Views')}>
    {#each entries as v, i (v.key)}
        <button type="button" role="tab" class="sv-view" class:is-active={active(v)} class:is-sub={v.sub} aria-selected={active(v)}
            tabindex={active(v) ? 0 : -1} onclick={() => pick(v)} onkeydown={(e) => keydown(e, i)}>
            <Icon icon={v.icon} size="1em" colour="currentColor" />
            <span class="sv-label" translate={v.sub ? 'no' : undefined}>{v.label}</span>
            {#if v.count !== undefined}<span class="sv-count">{v.count}</span>{/if}
        </button>
    {/each}
</div>

<style>

    .sv {
        display:        flex;
        flex-direction: column;
        gap:            1px;
        padding:        var(--space-xs);
    }

    .sv-view {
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

    .sv-label {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .sv-count {
        color:     var(--colour-text-secondary);
        font-size: var(--font-size-2xs);
    }

    .sv-view.is-sub        { padding-inline-start: var(--space-lg); }
    .sv-view:hover         { background: var(--colour-state-hover); }
    .sv-view.is-active     { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }
    .sv-view.is-active .sv-count { color: inherit; }
    .sv-view:focus-visible { box-shadow: var(--shadow-focus-ring); }

</style>
