<!-- The Resource Manager's List display: a row per resource with its columns, sorted by its
     headings, as Blender's File Browser has them. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import ListCell from '#lib/components/ListCell.svelte';
    import ListRow from '#lib/components/ListRow.svelte';
    import ListView from '#lib/components/ListView.svelte';
    import { columnsMenu, sortBy, sortedBy } from '#lib/app/list-view.ts';
    import { previewUrl } from '#lib/app/picture-urls.ts';
    import { pictureUrl } from '#lib/editors/chat/agents.svelte.ts';
    import { fmtDate } from '#lib/editors/files/files.svelte.ts';
    import { columnItems } from './resource-menus.ts';
    import { users, type ResourceView } from './resource-view.svelte.ts';
    import { usage } from './resources.svelte.ts';

    interface Props {
        rv: ResourceView;
    }

    let { rv }: Props = $props();

</script>

<ListView
    bind:this={rv.list}
    label={t('Resources')}
    name_width="minmax(6rem, 1fr)"
    multiselectable
    columns={rv.columns}
    sorted={(by) => sortedBy(rv.area, rv.sort, by)}
    onsort={(by) => sortBy(rv.area, rv.sort, by)}
    inset="var(--space-sm)"
    onhead_contextmenu={(e) => columnsMenu(e, columnItems(rv))}
    onresize={(key, width) => rv.resize({ [key]: width })}
>
    {#each rv.shown as r (r.key)}
        <ListRow selected={rv.picked.has(r.key)} grab {...rv.item(r)}>
            {#if r.preview}
                <img class="rm-row-picture is-preview" src={previewUrl(r.preview, r.library?.id)} alt="" />
            {:else if r.agent?.avatar}
                <img class="rm-row-picture" src={pictureUrl(r.agent, 'avatar')} alt="" />
            {:else}
                <Icon icon={r.icon} size="1rem" colour="currentColor" />
            {/if}
            <ListCell text={r.name} primary>
                {#if r.asset && r.kind !== 'skill' && r.kind !== 'prompt'}
                    <div class="rm-row-asset" role="img" aria-label={t('An asset: offered for reuse')} data-tooltip={tip('An asset: offered for reuse')}><Icon icon="lucide:bookmark" size="0.75rem" colour="currentColor" /></div>
                {/if}
                {#if r.unsaved}
                    <div class="rm-row-dot" data-tooltip={r.workflow?.saved ? tip('Unsaved changes') : tip('Not saved yet')}>●</div>
                {/if}
            </ListCell>
            {#each rv.columns as c (c.key)}
                {#if c.key === 'type'}
                    <ListCell text={r.sub} />
                {:else if c.key === 'catalogue'}
                    <ListCell text={rv.cataloguePath(r).replaceAll('/', ' › ')} />
                {:else if c.key === 'users'}
                    <ListCell text={usage.read ? String(users(r)) : ''} align="right" data-column="users" />
                {:else}
                    <ListCell text={fmtDate(r.updated)} align="right" />
                {/if}
            {/each}
        </ListRow>
    {/each}
</ListView>

<style>

    .rm-row-picture {
        width:         1rem;
        height:        1rem;
        border-radius: var(--radius-circle);
        object-fit:    cover;
    }

    .rm-row-picture.is-preview { border-radius: var(--radius-sm); }

    .rm-row-asset { display: flex; flex-shrink: 0; color: var(--colour-primary); }
    .rm-row-dot   { flex-shrink: 0; color: var(--colour-feedback-warning); }

</style>
