<!-- Where JIG keeps its files (docs/architecture/deployment/running.md#files-and-storage), the
     result cache (docs/graph/execution/caching-and-live-runs.md#caching), and the log files
     (docs/architecture/logging.md#log-files). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import { bytes } from '#lib/utils/bytes.ts';
    import Button from '#lib/components/Button.svelte';
    import type { TableColumn } from '#lib/components/Table.svelte';
    import PrefSection from './PrefSection.svelte';
    import PrefTab from './PrefTab.svelte';
    import PrefTable from './PrefTable.svelte';

    const LOCATIONS: { id: string; label: string; detail: string }[] = $derived([
        { id: 'config', label: t('Config'), detail: tip('Settings (including environment variables changed here) and the window layout. Back it up.') },
        { id: 'data', label: t('Data'), detail: tip('Your work. Back it up.') },
        { id: 'workflows', label: t('Workflows'), detail: tip('One JSON file per saved workflow.') },
        { id: 'cache', label: t('Cache'), detail: tip('Scratch space and anything else that can be rebuilt.') },
        { id: 'files', label: t('Files'), detail: tip('Where relative paths in file nodes point. Nodes can still use any folder.') },
        { id: 'logs', label: t('Logs'), detail: tip('Everything that happened: runs, each node’s inputs and outputs, and changes to your data. Rotated as it grows.') },
        { id: 'models', label: t('Models'), detail: tip('The models JIG runs itself, a folder for each kind. Large, and in Data.') },
        { id: 'runtimes', label: t('Runtimes'), detail: tip('The programs JIG installs to run models and its database. In Data.') },
        { id: 'database', label: t('Database'), detail: tip('JIG’s own database server’s folder. Your work too, in Data.') }
    ]);

    let paths = $state<Record<string, string>>({});
    let cache = $state<{ entries: number; bytes: number; max_bytes: number } | null>(null);
    type Limits = { max_mb: number; keep: number; days: number };
    let logs = $state<{ folder: string; bytes: number; files: string[]; limits: Record<string, Limits> } | null>(null);

    // Each log's limits and the variables that set them (docs/architecture/logging.md#log-files).
    const LOGS = $derived([
        { file: 'activity.jsonl', what: tip('Every run, node and change, with its cause.'), prefix: 'JIG_ACTIVITY' },
        { file: 'jig.log', what: tip('The readable engine log.'), prefix: 'JIG_LOG' }
    ]);

    const limits = (l: Limits | undefined, prefix: string) =>
        l
            ? tip('A new file at {size} ({prefix}_MAX_MB); {keep} old ones kept ({prefix}_KEEP), for up to {days} days ({prefix}_DAYS).', { size: bytes(l.max_mb * 2 ** 20), prefix, keep: l.keep, days: l.days })
            : '';
    let clearing = $state(false);

    async function load() {
        try {
            paths = (await (await fetch('/api/system')).json()).paths;
            cache = await (await fetch('/api/cache')).json();
            logs = await (await fetch('/api/logs')).json();
        } catch {
            /* the engine is away: leave the page empty */
        }
    }

    onMount(load);

    async function clear() {
        clearing = true;
        await fetch('/api/cache', { method: 'DELETE' }).catch(() => undefined);
        clearing = false;
        load();
    }

    const mb = (b: number) => bytes(b);

    // Each location a row: its name, the path, what it's for (E82a).
    const columns: TableColumn[] = $derived([
        { key: 'label', label: t('Location'), width: '7rem' },
        { key: 'path', label: t('Path') },
        { key: 'detail', label: t('What It Holds'), width: '16rem' }
    ]);
    const log_columns: TableColumn[] = $derived([
        { key: 'file', label: t('File'), width: '9rem' },
        { key: 'what', label: t('What It Holds') }
    ]);

</script>

<PrefTab id="locations">
<PrefSection id="locations"
    title={t('Locations')}
    description={tip('Set with environment variables before the engine starts: JIG_HOME for all of them, or JIG_CONFIG_DIR, JIG_DATA_DIR, JIG_CACHE_DIR, JIG_FILES_DIR and JIG_LOGS_DIR one at a time.')}
>
    <PrefTable {columns} rows={LOCATIONS.map((l) => ({ ...l }))} row_key="id" hoverable={false}>
        {#snippet cell(col, r)}
            {#if col.key === 'label'}
                <div class="pp-label">{r.label}</div>
            {:else if col.key === 'path'}
                <code class="pp-path" translate="no">{paths[r.id as string] ?? '…'}</code>
            {:else}
                <div class="pp-detail">{r.detail}</div>
            {/if}
        {/snippet}
    </PrefTable>
</PrefSection>
</PrefTab>

<PrefTab id="cache-logs">

<PrefSection id="result-cache"
    title={t('Result cache')}
    description={tip("Node results reused when a node runs again with the same inputs, so changing one node doesn't rerun the slow ones before it. Kept in the engine's memory and emptied when it restarts.")}
>
    {#snippet actions()}
        <Button size="sm" variant="ghost" icon="lucide:trash-2" loading={clearing} disabled={!cache?.entries} onclick={clear}>{t('Clear Cache')}</Button>
    {/snippet}
    {#if cache}
        <div class="pp-stat">
            {t(['{n} result, {size} of {max}.', '{n} results, {size} of {max}.'], { n: cache.entries, size: mb(cache.bytes), max: mb(cache.max_bytes) })}
        </div>
    {/if}
</PrefSection>

<PrefSection id="log-files"
    title={t('Log files')}
    description={tip("Each file is compressed and a new one started when it reaches its size, and old ones are removed past a count or an age. The activity records are kept longer: they're what you look back on. The limits are environment variables, set before the engine starts.")}
>
    {#if logs}
        <PrefTable columns={log_columns} rows={LOGS.map((l) => ({ ...l }))} row_key="file" hoverable={false}>
            {#snippet cell(col, r)}
                {#if col.key === 'file'}
                    <div class="pp-label" translate="no">{r.file}</div>
                {:else}
                    <div class="pp-detail">{r.what} {limits(logs?.limits?.[r.file as string], r.prefix as string)}</div>
                {/if}
            {/snippet}
        </PrefTable>
        <div class="pp-stat">
            {t(['{n} file, {size}.', '{n} files, {size}.'], { n: logs.files.length, size: mb(logs.bytes) })}
        </div>
    {/if}
</PrefSection>
</PrefTab>

<style>

    /* The path sunk as a value is (the File Browser's). */
    .pp-label { font-weight: var(--font-weight-medium); }

    .pp-path {
        display:       inline-block;
        max-width:     100%;
        padding:       var(--space-2xs) var(--space-xs);
        background:    var(--control-compact-bg);
        border-radius: var(--control-compact-radius);
        font-family:   var(--font-family-mono, monospace);
        font-size:     var(--font-size-xs);
        overflow-wrap: anywhere;
        user-select:   all;
    }

    .pp-detail { color: var(--colour-text-tertiary); line-height: var(--font-leading-relaxed); }

    .pp-stat { color: var(--colour-text-secondary); }

</style>
