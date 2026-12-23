<!-- The Database editor's Query mode (docs/editors/database.md#layout): a SurrealQL box with Run
     (Ctrl+Enter), and each statement's result below it, as a table when it's records and as JSON
     otherwise, with the time taken. Read Only (the default) runs it as Query, which the database
     won't let change anything; turned off, it runs as Execute, which can change anything in the user
     database and isn't an undo step. Recent queries are kept in the area. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { milliseconds, seconds } from '#lib/app/when.ts';
    import { engineText } from '#lib/app/errors.ts';

    import Button from '#lib/components/Button.svelte';
    import CodeEditor from '#lib/components/CodeEditor.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import Table from '#lib/components/Table.svelte';
    import { columnsOf, runSurrealQL, short, type DbRecord, type Statement } from './database.svelte.ts';
    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import type { DatabaseView } from './database-view.svelte.ts';

    interface Props {
        /** The editor's state, whose area state holds the query, Read Only and Recent: given
            whole, as the area's, so changing them isn't mutating a prop that isn't bound. */
        dv:     DatabaseView;
        /** Show a record from the results in the Records view. */
        onopen: (id: string) => void;
    }

    let { dv, onopen }: Props = $props();

    const RECENT = 15;
    // A wall display's queries only read
    // (docs/editors/dashboard/wall-display.md#editors-on-a-wall).
    const wall = onWall();

    let running = $state(false);
    let ran = $state<{ statements: Statement[]; error?: undefined } | { error: string; statements?: undefined } | null>(null);
    let ms = $state(0);

    export async function run() {
        const text = dv.space.query.trim();
        if (!text || running) return;
        running = true;
        const started = performance.now();
        ran = await runSurrealQL(text, dv.space.readonly || wall);
        ms = performance.now() - started;
        running = false;
        dv.space.recent = [text, ...dv.space.recent.filter((q) => q !== text)].slice(0, RECENT);
    }

    function keys(e: KeyboardEvent) {
        if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
            e.preventDefault();
            e.stopPropagation();
            void run();
        }
    }

    /** Results that are records (objects), shown as a table. */
    const isRows = (v: unknown): v is DbRecord[] =>
        Array.isArray(v) && v.length > 0 && v.every((x) => x && typeof x === 'object' && !Array.isArray(x));

    const recent_items = () =>
        dv.space.recent.length
            ? dv.space.recent.map((q, i) => ({ id: String(i), label: q.replace(/\s+/g, ' ').slice(0, 70), onclick: () => (dv.space.query = q) }))
            : [{ id: 'none', label: t('No queries yet'), disabled: true }];

</script>

<div class="qv">
    <div class="qv-input" onkeydowncapture={keys}>
        <CodeEditor compact language="surql" bind:value={dv.space.query} aria_label={t('SurrealQL')} placeholder={t('SELECT * FROM notes WHERE …')} />
    </div>
    <div class="qv-bar">
        <Button size="xs" compact variant="solid" icon="lucide:play" loading={running} disabled={!dv.space.query.trim()} tooltip={tip('Run ({key})', { key: t('Ctrl+Enter', null, 'key') })} onclick={() => void run()}>{t('Run')}</Button>
        <div class="qv-switch" data-tooltip={dv.space.readonly ? tip('Runs as Query: the database refuses anything that would change it') : tip("Runs as Execute: can change anything in the user database, and isn't an undo step")}>
            <Switch compact label={t('Read Only')} checked={dv.space.readonly || wall} disabled={wall} onchange={(c) => (dv.space.readonly = c)} />
        </div>
        {#if !dv.space.readonly && !wall}
            <div class="qv-warn">{t("Execute can change anything, and can't be undone.")}</div>
        {/if}
        <div class="qv-grow"></div>
        <MenuButton size="xs" compact icon="lucide:history" label={t('Recent')} heading={t('Recent Queries')} items={recent_items} />
    </div>

    <div class="qv-results">
        {#if ran?.error}
            <div class="qv-error" role="alert">{ran.error}</div>
        {:else if ran?.statements}
            <div class="qv-summary">
                {t(['{n} statement · {time}', '{n} statements · {time}'], { n: ran.statements.length, time: ms < 1000 ? milliseconds(Math.round(ms)) : seconds(ms / 1000, 1) })}
            </div>
            {#each ran.statements as s, i (i)}
                <div class="qv-statement">
                    {#if ran.statements.length > 1}
                        <div class="qv-head">{t('Statement {n}', { n: i + 1 })}{#if s.time}<span class="qv-time"> · {s.time}</span>{/if}</div>
                    {/if}
                    {#if !s.ok}
                        <div class="qv-error">{engineText(s.error ?? '', s.error_said)}</div>
                    {:else if isRows(s.result)}
                        {@const rows = s.result}
                        {@const cols = columnsOf(rows)}
                        <div class="qv-table">
                            <Table
                                compact
                                columns={cols.map((c) => ({ key: c, label: c, format: (v: unknown) => short(v) }))}
                                rows={rows}
                                onrow_dblclick={(row) => typeof row.id === 'string' && row.id.includes(':') && onopen(row.id)}
                            />
                        </div>
                        <div class="qv-time">{t(['{n} row', '{n} rows'], { n: rows.length })}</div>
                    {:else if Array.isArray(s.result) && !s.result.length}
                        <div class="qv-muted">{t('No results')}</div>
                    {:else if s.result === null || s.result === undefined}
                        <div class="qv-muted">{t('Done')}</div>
                    {:else}
                        <div class="qv-json">{JSON.stringify(s.result, null, 2)}</div>
                    {/if}
                </div>
            {/each}
        {:else}
            <div class="qv-muted qv-hint">
                {t('Write SurrealQL and press Ctrl+Enter. Read Only runs it so that nothing can change; turn it off to define fields and indexes, relate records or change many at once.')}
            </div>
        {/if}
    </div>
</div>

<style>

    .qv {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-height:     0;
        font-size:      var(--font-size-xs);
    }

    .qv-input {
        position:      relative;
        display:       flex;
        height:        min(12rem, 35%);
        flex-shrink:   0;
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
    }

    .qv-bar {
        display:     flex;
        align-items: center;
        gap:         var(--space-sm);
        padding:     var(--space-2xs) var(--space-sm);
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
    }

    .qv-grow { flex: 1; }

    .qv-warn { color: var(--colour-feedback-warning-text); }

    .qv-results {
        flex:       1;
        min-height: 0;
        overflow:   auto;
        contain:    inline-size;
        padding:    var(--space-xs) var(--space-sm);
        display:    flex;
        flex-direction: column;
        gap:        var(--space-sm);
    }

    .qv-summary, .qv-time, .qv-muted { color: var(--colour-text-tertiary); }
    .qv-hint { max-width: 32rem; }

    .qv-statement {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .qv-head {
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .qv-error {
        color:       var(--colour-feedback-error-text);
        white-space: pre-wrap;
        font-family: var(--font-family-mono);
    }

    .qv-table {
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-sm);
        overflow:      auto;
        max-height:    24rem;
    }

    .qv-json {
        margin:      0;
        padding:     var(--space-xs);
        border:      var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-sm);
        background:  var(--colour-bg-surface);
        font-family: var(--font-family-mono);
        font-size:   var(--font-size-xs);
        white-space: pre-wrap;
        overflow:    auto;
        max-height:  24rem;
    }

</style>
