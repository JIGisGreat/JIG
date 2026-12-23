<!-- The Mail editor's toolbar (T, docs/editors/mail.md#layout): All Inboxes, then each account's
     folders under its name, the Inbox first and the other roles after it, then the rest by name,
     nested as the server nests them; each with its unread count, and a warning when it couldn't
     sync. Click one to show it; double-click to rename it; drop messages on one to move them
     there; right-click for the rest. -->
<script lang="ts">
    import { errorText } from '#lib/app/errors.ts';

    import { tick } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { openPreferences } from '#lib/app/top-menus.svelte.ts';
    import TextField from '#lib/components/TextField.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import { accounts, loadAccounts } from '#lib/editors/preferences/accounts.svelte.ts';
    import { createFolder, findFolder, folderKey, folders, MAIL_DRAG_TYPE, renameFolder, ROLES, type MailFolder } from './mail.svelte.ts';
    import { folderContext, folderIcon } from './mail-menus.ts';
    import type { MailView } from './mail-view.svelte.ts';

    interface Props {
        mv: MailView;
    }

    let { mv }: Props = $props();

    $effect(() => {
        if (!accounts.loaded) void loadAccounts();
    });

    let closed = $state<string[]>([]);
    const toggle = (s: string) => (closed = closed.includes(s) ? closed.filter((x) => x !== s) : [...closed, s]);

    const rank = (f: MailFolder) => {
        const at = ROLES.indexOf(f.role as (typeof ROLES)[number]);
        return at < 0 ? ROLES.length : at;
    };
    const parentOf = (f: MailFolder) => (f.delimiter && f.id.includes(f.delimiter) ? f.id.slice(0, f.id.lastIndexOf(f.delimiter)) : '');

    // Each account's folders as rows of a tree, with their depth and whether they hold others.
    const by_account = $derived.by(() => {
        const out = new Map<string, MailFolder[]>();
        for (const f of folders.list) out.set(f.account, [...(out.get(f.account) ?? []), f]);
        return [...out].map(([id, list]) => {
            const ids = new Set(list.map((f) => f.id));
            const kids = new Map<string, MailFolder[]>();
            for (const f of list) {
                const p = ids.has(parentOf(f)) ? parentOf(f) : '';
                kids.set(p, [...(kids.get(p) ?? []), f]);
            }
            for (const k of kids.values()) k.sort((a, b) => rank(a) - rank(b) || a.name.localeCompare(b.name));
            const rows: { f: MailFolder; depth: number; parent: boolean }[] = [];
            const stack = [...(kids.get('') ?? [])].reverse().map((f) => ({ f, depth: 0 }));
            while (stack.length) {
                const { f, depth } = stack.pop()!;
                const inside = kids.get(f.id) ?? [];
                rows.push({ f, depth, parent: inside.length > 0 });
                if (!closed.includes(folderKey(f))) stack.push(...[...inside].reverse().map((x) => ({ f: x, depth: depth + 1 })));
            }
            return { id, name: accounts.list.find((a) => a.id === id)?.name ?? id, rows };
        });
    });
    const inbox_unread = $derived(folders.list.reduce((n, f) => n + (f.role === 'inbox' ? f.unread : 0), 0));

    let panel: HTMLDivElement | undefined = $state();

    // A name being typed (renaming, or a new folder's) has the field's focus at once.
    $effect(() => {
        if (!mv.renaming && !mv.naming) return;
        void tick().then(() => {
            const input = panel?.querySelector<HTMLInputElement>('.mf-rename input');
            input?.focus();
            input?.select();
        });
    });

    async function renamed(e: Event) {
        const f = findFolder(mv.renaming);
        mv.renaming = null;
        const name = (e.currentTarget as HTMLInputElement).value.trim();
        if (!f || !name) return;
        const done = await renameFolder(f, name);
        if (done && mv.space.folder === folderKey(f)) mv.space.folder = folderKey(done);
    }

    async function named(e: Event) {
        const where = mv.naming;
        mv.naming = null;
        const name = (e.currentTarget as HTMLInputElement).value.trim();
        if (!where || !name) return;
        const inside = where.startsWith('account:') ? undefined : findFolder(where);
        const account = inside?.account ?? where.slice(8);
        const made = await createFolder(account, name, inside?.id ?? '');
        if (made) mv.show(folderKey(made));
    }

    function name_keys(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
        if (e.key === 'Escape') {
            mv.renaming = null;
            mv.naming = null;
        }
    }

    // ── Dropping messages ────────────────────────────────────────────────────

    let over = $state<string | null>(null);

    function dragover(e: DragEvent, f: MailFolder) {
        if (!f.selectable || !e.dataTransfer?.types.includes(MAIL_DRAG_TYPE)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';
        over = folderKey(f);
    }

    function drop(e: DragEvent, f: MailFolder) {
        over = null;
        const ids = (e.dataTransfer?.getData(MAIL_DRAG_TYPE) ?? '').split('\n').filter(Boolean);
        if (!ids.length) return;
        e.preventDefault();
        void mv.moveTo(ids.flatMap((id) => mv.by_id.get(id) ?? []), f.account, f.id);
    }

    function keys(e: KeyboardEvent, go: () => void, rename?: () => void) {
        if (e.key === 'F2' && rename) {
            e.preventDefault();
            e.stopPropagation();
            rename();
        } else if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            go();
        }
    }

</script>

{#snippet rename_field(value: string, label: string, onblur: (e: Event) => void)}
    <div class="mf-rename">
        <TextField compact aria_label={label} {value} {onblur} onkeydown={name_keys} />
    </div>
{/snippet}

{#snippet new_row(depth: number)}
    <div class="mf-row" style:padding-left="calc({depth} * var(--space-md) + var(--space-xs))">
        <Icon icon="lucide:folder-plus" size="0.9rem" colour="currentColor" />
        {@render rename_field('', t('New folder name'), named)}
    </div>
{/snippet}

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="mf nowheel" bind:this={panel}>
    <div class="mf-row" class:is-selected={!mv.space.folder} role="button" tabindex="0" onclick={() => mv.show('')} onkeydown={(e) => keys(e, () => mv.show(''))}>
        <TreeArrow open={false} leaf />
        <Icon icon="lucide:inbox" size="0.9rem" colour="currentColor" />
        <div class="mf-name">{t('All Inboxes')}</div>
        <div class="mf-count">{inbox_unread || ''}</div>
    </div>

    {#each by_account as a (a.id)}
        {@const section = `account:${a.id}`}
        <div class="mf-row mf-section" role="button" tabindex="0" aria-expanded={!closed.includes(section)} onclick={() => toggle(section)} onkeydown={(e) => keys(e, () => toggle(section))}>
            <TreeArrow open={!closed.includes(section)} />
            <div class="mf-name" translate="no">{a.name}</div>
        </div>
        {#if !closed.includes(section)}
            {#if mv.naming === section}{@render new_row(1)}{/if}
            {#each a.rows as { f, depth, parent } (f.id)}
                {@const key = folderKey(f)}
                <div class="mf-row" class:is-selected={mv.space.folder === key} class:is-over={over === key} class:is-off={!f.selectable} role="button" tabindex="0" data-folder={f.id}
                    style:padding-left="calc({depth} * var(--space-md) + var(--space-xs))"
                    onclick={() => f.selectable && mv.show(key)}
                    ondblclick={() => f.role !== 'inbox' && (mv.renaming = key)}
                    onkeydown={(e) => keys(e, () => f.selectable && mv.show(key), f.role !== 'inbox' ? () => (mv.renaming = key) : undefined)}
                    oncontextmenu={(e) => folderContext(mv, f, e)}
                    ondragover={(e) => dragover(e, f)}
                    ondragleave={() => (over = over === key ? null : over)}
                    ondrop={(e) => drop(e, f)}
                    data-tooltip={f.error ? tip('Couldn’t sync it last time: {error}', { error: errorText(f) }) : undefined}>
                    {#if parent}<TreeArrow open={!closed.includes(key)} ontoggle={() => toggle(key)} />{:else}<TreeArrow open={false} leaf />{/if}
                    <Icon icon={folderIcon(f)} size="0.9rem" colour="currentColor" />
                    {#if mv.renaming === key}
                        {@render rename_field(f.name, t('Folder name'), renamed)}
                    {:else}
                        <div class="mf-name" class:is-unread={f.unread > 0} translate="no">{f.name}</div>
                    {/if}
                    {#if f.error}<Icon icon="lucide:triangle-alert" size="0.8rem" colour="var(--colour-feedback-warning)" />{/if}
                    <div class="mf-count">{f.unread || ''}</div>
                </div>
                {#if mv.naming === key}{@render new_row(depth + 1)}{/if}
            {/each}
        {/if}
    {:else}
        {#if folders.loaded}
            <div class="mf-hint">{t('No mail yet: turn on Mail for an account in Preferences › Connections › Accounts.')}</div>
            <div class="mf-hint"><Button size="xs" compact variant="outline" icon="lucide:settings" onclick={() => openPreferences('connections/accounts')}>{t('Open Accounts')}</Button></div>
        {/if}
    {/each}
</div>

<style>

    .mf {
        display:        flex;
        flex-direction: column;
        gap:            1px;
        overflow-y:     auto;
        padding:        var(--space-xs);
    }

    .mf-row {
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

    .mf-row:hover { background: var(--colour-state-hover); }
    .mf-row:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .mf-row.is-selected {
        background: var(--colour-state-highlight);
        color:      var(--colour-text-primary);
    }

    .mf-row.is-over { box-shadow: inset 0 0 0 1px var(--colour-primary); }
    .mf-row.is-off { cursor: default; color: var(--colour-text-tertiary); }
    .mf-section { margin-top: var(--space-xs); color: var(--colour-text-primary); }

    .mf-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .mf-name.is-unread { color: var(--colour-text-primary); font-weight: var(--font-weight-semibold); }
    .mf-rename { flex: 1; min-width: 0; }

    .mf-count {
        color:                var(--colour-text-tertiary);
        font-variant-numeric: tabular-nums;
    }

    .mf-hint {
        padding:   var(--space-xs);
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
    }

</style>
