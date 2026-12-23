<!-- Preferences › Interface › Pictures from the Web (docs/editors/preferences/interface.md):
     whether a picture from the web asks first, and the sites Ask Once per Site has allowed, each
     removed on its own. The setting is the design system's (`web-pictures.svelte.ts`), saved with
     the layout. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import Select from '#lib/components/Select.svelte';
    import type { TableColumn } from '#lib/components/Table.svelte';
    import { webPictures, type WebPicturesAsk } from '#lib/components/web-pictures.svelte.ts';
    import { WEB_PICTURES } from '#lib/app/interface.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import PrefFields from './PrefFields.svelte';
    import PrefTable from './PrefTable.svelte';

    const described = $derived(WEB_PICTURES.find((o) => o.value === webPictures.ask)?.description ?? '');

    const columns: TableColumn[] = $derived([
        { key: 'site', label: t('Site') },
        { key: 'actions', label: '', width: '3rem', align: 'right' }
    ]);

    function remove(site: string): void {
        webPictures.sites = webPictures.sites.filter((s) => s !== site);
    }

</script>

<PrefFields>
    <Select
        label={t('Ask before showing a picture')}
        options={WEB_PICTURES}
        value={webPictures.ask}
        helper="{described}."
        onchange={(o) => { if (o) webPictures.ask = o.value as WebPicturesAsk; }}
    />
    {#if webPictures.ask === 'site'}
        <FieldHint>{webPictures.sites.length ? t('The sites allowed:') : t('No sites allowed yet: showing a picture allows its site.')}</FieldHint>
    {/if}
</PrefFields>
{#if webPictures.ask === 'site' && webPictures.sites.length}
    <PrefTable {columns} rows={webPictures.sites.map((site) => ({ site }))} row_key="site" hoverable={false}>
        {#snippet cell(col, r)}
            {@const site = String(r.site)}
            {#if col.key === 'site'}
                <div class="wp-site" translate="no">{site}</div>
            {:else}
                <Button
                    size="xs"
                    variant="ghost"
                    icon="lucide:x"
                    aria_label={t('Remove {site}', { site })}
                    tooltip={tip('Ask again before showing its pictures')}
                    onclick={() => remove(site)}
                />
            {/if}
        {/snippet}
    </PrefTable>
{/if}

<style>

    .wp-site { font-family: var(--font-family-mono); }

</style>
