<!-- The Contacts editor's toolbar (T, docs/editors/contacts.md#layout): All Contacts, the address
     books of your own, then each account's under its name, and the groups of the address books
     shown, each with how many contacts it has. Click one to show it; double-click to rename it;
     drop contacts on an address book to move them there, on a group to add them to it;
     right-click for the rest. New Group names a group for the contacts selected, as a group is
     kept only by the contacts in it. -->
<script lang="ts">
    import { errorText } from '#lib/app/errors.ts';

    import { tick } from 'svelte';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import ProjectFilter from '#lib/app/ProjectFilter.svelte';
    import { bookColour, books, CONTACT_DRAG_TYPE, renameGroup, updateBook, type AddressBookInfo } from './contacts.svelte.ts';
    import { bookContext, groupContext, newBook, newGroup } from './contacts-menus.ts';
    import type { ContactsView } from './contacts-view.svelte.ts';

    interface Props {
        cv: ContactsView;
    }

    let { cv }: Props = $props();

    const mine = $derived(cv.scoped.filter((b) => b.kind === 'local'));
    // Accounts' address books, under each account's name.
    const by_account = $derived.by(() => {
        const out = new Map<string, AddressBookInfo[]>();
        for (const b of cv.scoped) if (b.kind === 'account') out.set(b.account ?? '', [...(out.get(b.account ?? '') ?? []), b]);
        return [...out.entries()].map(([id, list]) => ({ id, name: list[0].account_name ?? id, list }));
    });
    const total = $derived(cv.scoped.reduce((n, b) => n + b.contacts, 0));
    let closed = $state<string[]>([]);
    const toggle = (s: string) => (closed = closed.includes(s) ? closed.filter((x) => x !== s) : [...closed, s]);

    let panel: HTMLDivElement | undefined = $state();

    // A name being typed (renaming, or a new group's) has the field's focus at once.
    $effect(() => {
        if (!cv.renaming && !cv.naming) return;
        void tick().then(() => {
            const input = panel?.querySelector<HTMLInputElement>('.ab-rename input');
            input?.focus();
            input?.select();
        });
    });

    async function finish(e: Event) {
        const what = cv.renaming;
        cv.renaming = null;
        const name = (e.currentTarget as HTMLInputElement).value.trim();
        if (!what || !name) return;
        if (what.startsWith('book:')) return void updateBook(what.slice(5), { name }, t('Rename Address Book'));
        const old = what.slice(6);
        if (name === old || !(await renameGroup(old, name, cv.ids))) return;
        if (cv.space.group === old) cv.space.group = name;
        await cv.load();
    }

    async function named(e: Event) {
        const ids = cv.naming;
        cv.naming = null;
        const name = (e.currentTarget as HTMLInputElement).value.trim();
        if (!ids?.length || !name) return;
        await cv.addTo(ids, name);
        cv.show(cv.space.book, name);
    }

    function name_keys(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
        if (e.key === 'Escape') {
            cv.renaming = null;
            cv.naming = null;
        }
    }

    // ── Dropping contacts ────────────────────────────────────────────────────

    let over = $state<string | null>(null);

    function dragover(e: DragEvent, target: string) {
        if (!e.dataTransfer?.types.includes(CONTACT_DRAG_TYPE)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = target.startsWith('book:') ? 'move' : 'copy';
        over = target;
    }

    function drop(e: DragEvent, target: string) {
        over = null;
        const ids = (e.dataTransfer?.getData(CONTACT_DRAG_TYPE) ?? '').split('\n').filter(Boolean);
        if (!ids.length) return;
        e.preventDefault();
        if (target.startsWith('book:')) void cv.moveTo(ids, target.slice(5));
        else void cv.addTo(ids, target.slice(6));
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

{#snippet section(id: string, label: string)}
    <div class="ab-row ab-section" role="button" tabindex="0" aria-expanded={!closed.includes(id)}
        onclick={() => toggle(id)}
        onkeydown={(e) => keys(e, () => toggle(id))}>
        <TreeArrow open={!closed.includes(id)} />
        <div class="ab-name">{label}</div>
    </div>
{/snippet}

{#snippet rename_field(value: string, label: string, onblur: (e: Event) => void)}
    <div class="ab-rename">
        <TextField compact aria_label={label} {value} {onblur} onkeydown={name_keys} />
    </div>
{/snippet}

{#snippet book_row(b: AddressBookInfo)}
    {@const target = `book:${b.id}`}
    <!-- A big address book's deletion takes seconds: it's shown going, and left alone, until it's done. -->
    {@const going = books.deleting.includes(b.id)}
    <div class="ab-row" class:is-selected={cv.space.book === b.id && !cv.space.group} class:is-over={over === target} class:is-deleting={going} aria-busy={going} role="button" tabindex="0" data-book={b.id}
        onclick={() => !going && cv.show(b.id)}
        ondblclick={() => !going && (cv.renaming = target)}
        onkeydown={(e) => !going && keys(e, () => cv.show(b.id), () => (cv.renaming = target))}
        oncontextmenu={(e) => (going ? e.preventDefault() : bookContext(cv, b, e))}
        ondragover={(e) => !going && !b.read_only && dragover(e, target)}
        ondragleave={() => (over = over === target ? null : over)}
        ondrop={(e) => drop(e, target)}
        data-tooltip={going ? tip('Deleting…') : b.error ? tip('Couldn’t sync it last time: {error}', { error: errorText(b) }) : b.unsent ? tip('Deletions not yet sent to its server') : undefined}>
        <Icon icon={b.icon || 'lucide:book-user'} size="0.9rem" colour={bookColour(b)} />
        {#if cv.renaming === target}
            {@render rename_field(b.name, t('Address book name'), finish)}
        {:else}
            <div class="ab-name" translate="no">{b.name}</div>
        {/if}
        {#if going}<Spinner size="0.7rem" />{/if}
        {#if b.error}<Icon icon="lucide:triangle-alert" size="0.8rem" colour="var(--colour-feedback-warning)" />
        {:else if b.read_only}<span class="ab-mark" role="img" aria-label={t('Only read')} data-tooltip={tip('Its server lets this address book only be read')}><Icon icon="lucide:lock" size="0.75rem" colour="currentColor" /></span>{/if}
        <div class="ab-count">{b.contacts ? b.contacts.toLocaleString(locale()) : ''}</div>
    </div>
{/snippet}

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="ab nowheel" bind:this={panel}>
    <ProjectFilter checked={!!cv.space.all_projects} onchange={(c) => (cv.space.all_projects = c)} />
    <div class="ab-row" class:is-selected={!cv.space.book && !cv.space.group} role="button" tabindex="0"
        onclick={() => cv.show('')} onkeydown={(e) => keys(e, () => cv.show(''))}>
        <Icon icon="lucide:contact" size="0.9rem" colour="currentColor" />
        <div class="ab-name">{t('All Contacts')}</div>
        <div class="ab-count">{total ? total.toLocaleString(locale()) : ''}</div>
    </div>

    {#if mine.length}
        {@render section('mine', t('My Address Books'))}
        {#if !closed.includes('mine')}
            {#each mine as b (b.id)}{@render book_row(b)}{/each}
        {/if}
    {/if}

    {#each by_account as a (a.id)}
        {@render section(`account:${a.id}`, a.name)}
        {#if !closed.includes(`account:${a.id}`)}
            {#each a.list as b (b.id)}{@render book_row(b)}{/each}
        {/if}
    {/each}

    {@render section('groups', t('Groups'))}
    {#if !closed.includes('groups')}
        {#each cv.groups as g (g.name)}
            {@const target = `group:${g.name}`}
            <div class="ab-row" class:is-selected={cv.space.group === g.name} class:is-over={over === target} role="button" tabindex="0"
                onclick={() => cv.show(cv.space.book, g.name)}
                ondblclick={() => (cv.renaming = target)}
                onkeydown={(e) => keys(e, () => cv.show(cv.space.book, g.name), () => (cv.renaming = target))}
                oncontextmenu={(e) => groupContext(cv, g.name, e)}
                ondragover={(e) => dragover(e, target)}
                ondragleave={() => (over = over === target ? null : over)}
                ondrop={(e) => drop(e, target)}>
                <Icon icon="lucide:tag" size="0.9rem" colour="currentColor" />
                {#if cv.renaming === target}
                    {@render rename_field(g.name, t('Group name'), finish)}
                {:else}
                    <div class="ab-name" translate="no">{g.name}</div>
                {/if}
                <div class="ab-count">{g.contacts.toLocaleString(locale())}</div>
            </div>
        {/each}
        {#if cv.naming}
            <div class="ab-row">
                <Icon icon="lucide:tag" size="0.9rem" colour="currentColor" />
                {@render rename_field('', t('New group name'), named)}
            </div>
        {:else if !cv.groups.length}
            <div class="ab-hint">{t('Select contacts, then New Group to put them in one.')}</div>
        {/if}
    {/if}

    <div class="ab-add">
        <Button size="xs" compact variant="ghost" icon="lucide:plus" disabled={!cv.chosen.length}
            tooltip={cv.chosen.length ? tip('A group of the contacts selected') : tip('Select the contacts to put in it first')}
            onclick={() => newGroup(cv, cv.chosen.map((c) => c.id))}>{t('New Group')}</Button>
        <Button size="xs" compact variant="ghost" icon="lucide:book-plus" onclick={() => void newBook(cv)}>{t('New Address Book')}</Button>
    </div>
</div>

<style>

    .ab {
        display:        flex;
        flex-direction: column;
        gap:            1px;
        overflow-y:     auto;
        padding:        var(--space-xs);
    }

    .ab-row {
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

    .ab-row:hover { background: var(--colour-state-hover); }
    .ab-row.is-deleting { opacity: 0.6; }
    .ab-row:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .ab-row.is-selected {
        background: var(--colour-state-highlight);
        color:      var(--colour-text-primary);
    }

    .ab-row.is-over { box-shadow: inset 0 0 0 1px var(--colour-primary); }
    .ab-section { margin-top: var(--space-xs); color: var(--colour-text-primary); }

    .ab-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .ab-rename { flex: 1; min-width: 0; }

    .ab-count {
        color:                var(--colour-text-tertiary);
        font-variant-numeric: tabular-nums;
    }

    .ab-mark { display: inline-flex; color: var(--colour-text-tertiary); }

    .ab-hint {
        padding-block:   0 var(--space-xs);
        padding-inline:   var(--space-lg) var(--space-xs);
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
    }

    .ab-add {
        display:        flex;
        flex-direction: column;
        align-items:    flex-start;
        margin-top:     var(--space-xs);
    }

</style>
