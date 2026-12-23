<!-- The Mail editor (docs/editors/mail.md): the user's mail, as Thunderbird's vertical view shows
     it. The folders on the left (T), the messages, then the one open beside them, and what's
     known of it in the sidebar (N). Its state is a MailView (`mail-view.svelte.ts`), and its
     menus and keys are in `mail-menus.ts`. -->
<script lang="ts">

    import { onDestroy, untrack } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import { onSave } from '#lib/app/saving.svelte.ts';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import { filtersInHeader } from '#lib/app/interface.svelte.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import FilterButton from '#lib/components/FilterButton.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import FoldersPanel from './FoldersPanel.svelte';
    import MessageRows from './MessageRows.svelte';
    import MessageSidebar from './MessageSidebar.svelte';
    import MessageView from './MessageView.svelte';
    import WritingView from './WritingView.svelte';
    import { folders, loadFolders, syncMail } from './mail.svelte.ts';
    import { keydown, messageMenu, viewMenu } from './mail-menus.ts';
    import { MailView } from './mail-view.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const mv = new MailView(area);
    const { space } = mv;

    void loadFolders();

    // Opened, or showing another folder, it's synced quietly: what goes wrong is on its row.
    const where = $derived(mv.folder ? `${mv.folder.account}\n${mv.folder.id}` : '');
    $effect(() => {
        void where;
        if (!folders.loaded) return;
        const f = untrack(() => mv.folder);
        if (f) void syncMail(f.account, f.id, true);
        else for (const a of new Set(untrack(() => folders.list).map((x) => x.account))) void syncMail(a, 'inbox', true);
    });

    // The messages shown, asked for again from the top when the folder, search or filter change.
    $effect(() => {
        void mv.key;
        const tk = setTimeout(() => untrack(() => mv.reset()), space.query.trim() ? 300 : 0);
        return () => clearTimeout(tk);
    });
    $effect(() => mv.follow());
    $effect(() => {
        void space.selected;
        untrack(() => void mv.loadDetail());
    });

    // New Message to someone, asked for from elsewhere (Write Email, `writeTo`), once the folders
    // are read: before then, no account would look to have mail (QA-106).
    $effect(() => {
        const to = space.write_to;
        if (to == null || !folders.loaded) return;
        untrack(() => {
            space.write_to = null;
            mv.compose(to);
        });
    });

    // A message to show, asked for from elsewhere (a contact's Activity, `showMessage`).
    $effect(() => {
        const m = space.open_message;
        if (m == null) return;
        untrack(() => {
            space.open_message = null;
            void mv.reveal(m);
        });
    });

    // While writing, Ctrl+S saves the draft now; closing the area saves what the pause hadn't.
    $effect(() => (mv.writing ? onSave(area.id, () => void mv.writing?.save()) : undefined));
    onDestroy(() => void mv.writing?.save());

    let search_box: HTMLDivElement | undefined = $state();
    const focusSearch = () => search_box?.querySelector('input')?.focus();

    const filter_label = $derived(
        [space.from && t('From'), space.to && t('To'), space.subject && t('Subject'), space.unread && t('Unread'), space.flagged && t('Flagged'), space.attachments && t('With attachments')]
            .filter(Boolean).join(' · ')
    );
    function resetFilter() {
        Object.assign(space, { from: '', to: '', subject: '', unread: false, flagged: false, attachments: false });
    }
    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

</script>

<svelte:window onkeydown={(e) => keydown(mv, e, focusSearch)} />

<AreaHeader {area} menus={() => [
    { id: 'message', label: t('Message'), items: () => messageMenu(mv) },
    { id: 'view', label: t('View'), items: () => viewMenu(mv) }
]}>
    {#snippet centre()}
        <div class="ml-tools">
            <div class="ml-search" bind:this={search_box}>
                <SearchInput compact aria_label={t('Search mail')} bind:value={space.query} />
            </div>
            <FilterButton inline={filtersInHeader(area)} active={!!filter_label} label={filter_label} onreset={resetFilter}>
                <TextField compact label={t('From')} value={space.from} onchange={(e) => (space.from = text(e).trim())} onkeydown={stop} />
                <TextField compact label={t('To')} value={space.to} onchange={(e) => (space.to = text(e).trim())} onkeydown={stop} />
                <TextField compact label={t('Subject')} value={space.subject} onchange={(e) => (space.subject = text(e).trim())} onkeydown={stop} />
                <Checkbox compact label={t('Unread')} checked={space.unread} onchange={(c) => (space.unread = c)} />
                <Checkbox compact label={t('Flagged')} checked={space.flagged} onchange={(c) => (space.flagged = c)} />
                <Checkbox compact label={t('With attachments')} checked={space.attachments} onchange={(c) => (space.attachments = c)} />
            </FilterButton>
        </div>
    {/snippet}
    {#snippet right()}
        <HeaderToggles
            toolbar={{ shown: space.folders, onclick: () => (space.folders = !space.folders), label: t('Folders'), tooltip: tip('Folders ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="ml">
    {#if space.folders}
        <EditorToolbar {area} width="14rem" label={t('Folders')}>
            <FoldersPanel {mv} />
        </EditorToolbar>
    {/if}
    <div class="ml-list" role="region" aria-label={t('Messages')}>
        <MessageRows {mv} />
    </div>
    {#if mv.writing}
        <WritingView {mv} w={mv.writing} />
    {:else}
        <MessageView {mv} />
    {/if}
    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'message', label: t('Message'), icon: 'lucide:mail' }]} onclose={() => (space.sidebar = false)}>
            <MessageSidebar {mv} />
        </EditorSidebar>
    {/if}
</div>

{#if mv.asking}
    {@const ask = mv.asking}
    <ConfirmDialog
        open
        title={ask.title}
        description={ask.description}
        variant="danger"
        confirm_label={ask.label}
        onconfirm={() => {
            mv.asking = null;
            void ask.go();
        }}
        oncancel={() => (mv.asking = null)}
        onclose={() => (mv.asking = null)}
    />
{/if}

<style>

    .ml {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .ml-list {
        display:        flex;
        flex-direction: column;
        flex:           0 1 22rem;
        min-width:      12rem;
        border-inline-end:   var(--border-width-sm) solid var(--colour-border-default);
    }

    .ml-tools {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

    .ml-search { min-width: 10rem; }

</style>
