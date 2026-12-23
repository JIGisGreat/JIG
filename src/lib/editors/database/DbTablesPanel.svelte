<!-- The Database editor's tables (T, docs/editors/database.md#layout), like the data sets on the left
     of Blender's Spreadsheet: the user database's tables with their record counts, then System,
     JIG's own tables, which can only be read. New Table at the bottom; right-click a table for
     New Record, Copy Name and Delete. Tables can't be renamed: SurrealDB has no way to. -->
<script lang="ts">

    import { locale, rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { report } from '#lib/app/engine.svelte.ts';
    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import { tick } from 'svelte';
    import { createTable, database, tablesOf, type DatabaseName } from './database.svelte.ts';

    interface Props {
        database_name: DatabaseName;
        table:         string | null;
        onselect:      (db: DatabaseName, table: string) => void;
        onnewrecord:   (table: string) => void;
        ondelete:      (table: string) => void;
    }

    let { database_name, table, onselect, onnewrecord, ondelete }: Props = $props();

    let adding = $state(false);
    let panel: HTMLDivElement | undefined = $state();

    export async function add() {
        // A wall display's tables are only read
        // (docs/editors/dashboard/wall-display.md#editors-on-a-wall).
        if (onWall()) return;
        adding = true;
        await tick();
        panel?.querySelector<HTMLInputElement>('.dt-new input')?.focus();
    }

    async function finish(e: Event) {
        const name = (e.currentTarget as HTMLInputElement).value.trim();
        adding = false;
        if (!name) return;
        const made = await createTable(name);
        if (made) onselect('user', made);
    }

    function new_keys(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
        if (e.key === 'Escape') {
            (e.currentTarget as HTMLInputElement).value = '';
            adding = false;
        }
    }

    function keydown(e: KeyboardEvent, db: DatabaseName, name: string) {
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            onselect(db, name);
        }
    }

    function menu(e: MouseEvent, db: DatabaseName, name: string) {
        e.preventDefault();
        e.stopPropagation();
        onselect(db, name);
        const mine = db === 'user' && !onWall();
        const count = tablesOf(db).find((x) => x.name === name)?.count ?? 0;
        openContextMenu(e.clientX, e.clientY, [
            { id: 'record', label: t('New Record'), icon: 'lucide:plus', disabled: !mine, onclick: () => onnewrecord(name) },
            {
                id: 'copy', label: t('Copy Name'), icon: 'lucide:copy', description: tip('For SurrealQL'),
                onclick: () => void navigator.clipboard.writeText(name).catch(() => report('error', rpt("Couldn't copy the name")))
            },
            {
                id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', separator: true, disabled: !mine,
                description: count ? tip(['Deletes its {n} record too', 'Deletes its {n} records too'], { n: count }) : undefined,
                onclick: () => ondelete(name)
            }
        ], name);
    }

</script>

{#snippet row(db: DatabaseName, tb: { name: string; count: number; relation: boolean })}
    <div
        class="dt-row"
        class:is-selected={database_name === db && table === tb.name}
        role="button"
        tabindex="0"
        data-tooltip={tb.relation ? tip('Links between records (RELATE)') : undefined}
        onclick={() => onselect(db, tb.name)}
        onkeydown={(e) => keydown(e, db, tb.name)}
        oncontextmenu={(e) => menu(e, db, tb.name)}
    >
        <Icon icon={tb.relation ? 'lucide:git-commit-horizontal' : 'lucide:table-2'} size="0.9rem" colour="currentColor" />
        <div class="dt-name" translate="no">{tb.name}</div>
        <div class="dt-count">{tb.count.toLocaleString(locale())}</div>
    </div>
{/snippet}

<div class="dt" bind:this={panel}>
    <div class="dt-heading">{t('User')}</div>
    {#each tablesOf('user') as tb (tb.name)}
        {@render row('user', tb)}
    {:else}
        {#if database.info?.status === 'ready' && !adding}
            <div class="dt-empty">{t('No tables yet')}</div>
        {/if}
    {/each}
    {#if adding}
        <div class="dt-new">
            <TextField compact aria_label={t('New table name')} placeholder={t('Table name')} onblur={finish} onkeydown={new_keys} />
        </div>
    {/if}

    <div class="dt-heading dt-system" data-tooltip={tip("JIG's own tables, such as chats. They can be read here, and are changed by JIG.")}>
        {t('System')}
        <Icon icon="lucide:lock" size="0.75rem" colour="currentColor" />
    </div>
    {#each tablesOf('system') as tb (tb.name)}
        {@render row('system', tb)}
    {:else}
        <div class="dt-empty">{t('Empty until there are chats')}</div>
    {/each}

    {#if !onWall()}
        <div class="dt-add">
            <Button size="xs" compact variant="ghost" icon="lucide:plus" disabled={database.info?.status !== 'ready'} onclick={() => void add()}>{t('New Table')}</Button>
        </div>
    {/if}
</div>

<style>

    .dt {
        display:        flex;
        flex-direction: column;
        gap:            1px;
        overflow-y:     auto;
        padding:        var(--space-xs);
    }

    .dt-heading {
        display:        flex;
        align-items:    center;
        gap:            var(--space-3xs);
        padding:        var(--space-2xs) var(--space-xs);
        color:          var(--colour-text-tertiary);
        font-weight:    var(--font-weight-semibold);
        text-transform: uppercase;
        letter-spacing: 0.04em;
        font-size:      var(--font-size-xs);
    }

    .dt-system { margin-top: var(--space-sm); }

    .dt-row {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        min-height:    var(--control-compact-height);
        padding:       0 var(--space-xs);
        border-radius: var(--radius-sm);
        color:         var(--colour-text-secondary);
        cursor:        pointer;
        outline:       none;
    }

    .dt-row:hover { background: var(--colour-state-hover); }
    .dt-row:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .dt-row.is-selected {
        background: var(--colour-state-highlight);
        color:      var(--colour-text-primary);
    }

    .dt-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .dt-count {
        color:                var(--colour-text-tertiary);
        font-variant-numeric: tabular-nums;
    }

    .dt-empty {
        padding: var(--space-2xs) var(--space-xs);
        color:   var(--colour-text-tertiary);
    }

    .dt-add { margin-top: var(--space-xs); }

</style>
