<!-- The Page tab's part for a page that lists posts
     (docs/editors/sites/list-and-sidebar.md#the-sidebar): a post type's index page, which says what
     it lists and where its template is chosen. A tag page's is the Tags view's (./TagFields.svelte).
     -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import type { SiteRow } from './site-rows.ts';
    import type { SitesView } from './sites-view.svelte.ts';

    interface Props {
        sv:   SitesView;
        row:  SiteRow;
    }

    let { sv, row }: Props = $props();

</script>

{#if row.kind === 'index'}
    <div class="lp-muted">{t('The index of {type}, drawn in its Index Template and listing its posts. It follows them: there’s nothing to publish by hand.', { type: sv.typeName(row.type) })}</div>
    <div><Button size="xs" compact variant="ghost" icon="lucide:settings" onclick={() => sv.go('settings')}>{t('Choose in Settings')}</Button></div>
{/if}

<style>

    .lp-muted { color: var(--colour-text-secondary); }

</style>
