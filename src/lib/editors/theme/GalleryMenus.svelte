<!-- The Theme Editor's gallery's menus and lists (docs/editors/theme-editor.md#the-gallery): a menu
     and its items, a tooltip, a scroll bar, a list's rows, tabs, and badges and tags, each in its
     kind's colours (docs/library/themes.md#controls). The menu, tooltip and rows are drawn as
     the components draw theirs, here rather than in a pop-up, so they stay on the page. -->
<script lang="ts">

    import Badge from '#lib/components/Badge.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import PieRing from '#lib/components/PieRing.svelte';
    import Tabs from '#lib/components/Tabs.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import type { Snippet } from 'svelte';

    interface Props {
        /** The gallery's mark for a kind's components, clicked to pick it. */
        kind: Snippet<[string, Snippet]>;
    }

    let { kind }: Props = $props();

    let tab = $state('first');

    const slices = $derived([
        { id: 'left', label: t('Left'), icon: 'lucide:type' },
        { id: 'right', label: t('Pointed at'), icon: 'lucide:image' },
        { id: 'bottom', label: t('Bottom'), icon: 'lucide:calculator' },
        { id: 'top', label: t('Top'), icon: 'lucide:bot' }
    ]);

</script>

<section class="tg-card">
    <h3 class="tg-title">{t('Menus and lists')}</h3>
    <div class="gm-pair">
        {#snippet menu()}
            <div class="gm-menu">
                {#snippet items()}
                    <div class="gm-item">{t('An item')}</div>
                    <div class="gm-item is-pointed">{t('Pointed at')}</div>
                    <div class="gm-item">{t('Checked')}<Icon icon="lucide:check" size="1em" colour="var(--colour-menu-item-item)" /></div>
                {/snippet}
                {@render kind('menu-item', items)}
            </div>
        {/snippet}
        {@render kind('menu', menu)}
        {#snippet rows()}
            <div class="gm-list">
                <div class="gm-row">{t('A row')}</div>
                <div class="gm-row is-selected">{t('Selected')}</div>
                <div class="gm-row">{t('Another row')}</div>
            </div>
        {/snippet}
        {@render kind('list-item', rows)}
    </div>
    <div class="gm-pair">
        {#snippet tip()}<span class="gm-tip">{t('A tooltip')}</span>{/snippet}
        {@render kind('tooltip', tip)}
        {#snippet scroll()}
            <div class="gm-scroll">
                {#each [1, 2, 3, 4, 5, 6] as n (n)}<div>{t('Line {n}', { n })}</div>{/each}
            </div>
        {/snippet}
        {@render kind('scrollbar', scroll)}
    </div>
    <div class="gm-pair gm-centred">
        {#snippet pie()}<PieRing items={slices} active={1} radius={5.5} />{/snippet}
        {@render kind('pie', pie)}
    </div>
    {#snippet tabs()}
        <Tabs items={[{ value: 'first', label: t('First') }, { value: 'second', label: t('Second') }, { value: 'third', label: t('Third') }]} value={tab} onchange={(v) => (tab = v)} />
    {/snippet}
    {@render kind('tab', tabs)}
    <div class="gm-pair">
        {#snippet tags()}<Badge text={t('A tag')} /><Badge text={t('Outlined')} variant="outline" />{/snippet}
        {@render kind('tag', tags)}
    </div>
</section>

<style>

    .tg-card {
        min-width:      0;
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        padding:        var(--space-md);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-md);
        background:     var(--colour-bg-surface);
        box-shadow:     var(--shadow-sm);
    }

    .tg-title {
        margin:      0;
        font-family: var(--font-family-display);
        font-size:   var(--font-size-lg);
    }

    .gm-pair {
        display:     flex;
        flex-wrap:   wrap;
        align-items: start;
        gap:         var(--space-sm);
    }

    .gm-centred { justify-content: center; }

    /* As PopupMenu draws its panel and items. */
    .gm-menu {
        flex:          1;
        min-width:     8rem;
        padding:       var(--space-2xs);
        border:        var(--border-width-sm) solid var(--colour-menu-outline);
        border-radius: calc(var(--radius-xl) * var(--menu-roundness));
        background:    var(--colour-menu-inner);
        color:         var(--colour-menu-text);
        box-shadow:    var(--shadow-lg);
        font-size:     var(--font-size-sm);
    }

    .gm-item {
        display:         flex;
        justify-content: space-between;
        align-items:     center;
        padding:         var(--space-xs) var(--space-sm);
        border-radius:   calc(var(--radius-lg) * var(--menu-item-roundness));
        background:      var(--colour-menu-item-inner);
        color:           var(--colour-menu-item-text);
    }

    .gm-item.is-pointed {
        background: var(--colour-menu-item-inner-selected);
        color:      var(--colour-menu-item-text-selected);
    }

    /* As ListRow draws its rows. */
    .gm-list {
        flex:      1;
        min-width: 8rem;
        font-size: var(--font-size-sm);
    }

    .gm-row {
        padding:       var(--space-3xs) var(--space-xs);
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
        background:    var(--colour-list-item-inner);
        color:         var(--colour-list-item-text);
    }

    .gm-row:hover { background: var(--colour-state-hover); }

    .gm-row.is-selected {
        background: var(--colour-list-item-inner-selected);
        color:      var(--colour-list-item-text-selected);
    }

    /* As TooltipLayer draws its bubble. */
    .gm-tip {
        padding:       var(--space-3xs) var(--space-xs);
        border-radius: calc(var(--radius-lg) * var(--tooltip-roundness));
        background:    var(--colour-tooltip-inner);
        color:         var(--colour-tooltip-text);
        font-size:     var(--font-size-xs);
    }

    .gm-scroll {
        flex:          1;
        min-width:     6rem;
        block-size:    4rem;
        overflow-y:    scroll;
        padding:       var(--space-3xs) var(--space-xs);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-sm);
        font-size:     var(--font-size-xs);
    }

</style>
