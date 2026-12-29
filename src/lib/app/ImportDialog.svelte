<!-- Import (docs/library/sharing/importing.md): what a file holds, shown before anything is added.
     A shared package's details like a readme, what it shares and what they use, its fingerprint
     with a sender's to compare (`FingerprintCheck.svelte`), who signed it (`SignatureLine.svelte`),
     whether it updates an earlier import (`ImportUpdate.svelte`), what can act with the Keep
     ticks (`ImportTrust.svelte`), and what to do about what's here already, as Update or Import
     would meet it; a backup's layout and pictures can be left out. Opened by
     `sharing.importing`, from SharingDialogs.svelte. Its long lists are drawn only where
     they're in view. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Markdown from '#lib/components/Markdown.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import VirtualList from '#lib/components/VirtualList.svelte';
    import FingerprintCheck from './FingerprintCheck.svelte';
    import ImportTrust from './ImportTrust.svelte';
    import ImportUpdate from './ImportUpdate.svelte';
    import SignatureLine from './SignatureLine.svelte';
    import { kindOf } from './kinds.ts';
    import { forgetImport, importFrom, refreshImport, sharing, type Clash, type Conflict, type Keep, type PackageItem } from './sharing.svelte.ts';
    import { locale, t } from '#lib/i18n/i18n.svelte.ts';
    import { bytes } from '#lib/utils/bytes.ts';
    import { listOf } from '#lib/utils/list.ts';

    const kindIcon = (k: string) => kindOf(k).icon;


    // Bound, so the dialog closing itself and the next request both reach it.
    let open = $state(false);
    let rule = $state<Conflict>('keep_both');
    let restore_layout = $state(false);
    let take_backgrounds = $state(true);
    let keep = $state<Keep>({ automations: false, approvals: false });
    // A newer version of a package imported before updates it unless the user imports it apart.
    let mode = $state<'update' | 'import'>('import');

    $effect(() => {
        if (!sharing.importing) return;
        open = true;
        untrack(() => {
            rule = 'keep_both';
            restore_layout = false;
            take_backgrounds = true;
            keep = { automations: false, approvals: false };
            mode = sharing.importing?.info.update?.allowed ? 'update' : 'import';
        });
    });

    const info = $derived(sharing.importing?.info);
    const picked = $derived(info?.kind === 'share' ? info.items.filter((i) => i.picked) : []);
    const others = $derived(info ? (info.kind === 'share' ? info.items.filter((i) => !i.picked) : info.items) : []);
    const updating = $derived(mode === 'update' && !!info?.update?.allowed);
    // What's here already, as the import chosen meets it: on Update, not what it replaces unasked.
    const clashes = $derived<Clash[]>((updating ? info?.update?.conflicts : info?.conflicts) ?? []);

    const WHAT: Record<string, () => string> = { share: () => t('A shared package'), backup: () => t('A backup'), '': () => t('A package') };
    const SINGLE: Record<string, () => string> = {
        'jig.workflow': () => t('A workflow'),
        'jig.workspace': () => t('A workspace'),
        'jig.agent': () => t('An agent'),
        'jig.prompt': () => t('A prompt'),
        'jig.layout': () => t('A layout'),
        'jig.widget': () => t('A widget'),
        'jig.dashboard': () => t('A dashboard')
    };

    /** “A backup made by JIG 0.1, 6 Oct 2026”. */
    function made(): string {
        if (!info) return '';
        const what = (info.format === 'jig.package' ? WHAT[info.kind] : SINGLE[info.format])?.() ?? t('A file');
        const date = info.updated ? new Date(info.updated).toLocaleDateString(locale(), { dateStyle: 'medium' }) : '';
        if (info.jig && date) return t('{what} made by JIG {version}, {date}', { what, version: info.jig, date });
        if (info.jig) return t('{what} made by JIG {version}', { what, version: info.jig });
        return date ? t('{what}, {date}', { what, date }) : what;
    }

    function close() {
        open = false;
        sharing.importing = null;
    }

    function cancel() {
        if (sharing.importing) forgetImport(sharing.importing.source);
        close();
    }

    function do_import() {
        const i = sharing.importing;
        const update = updating;
        close();
        if (!i) return;
        const conflict = clashes.length ? rule : 'keep_both';
        void importFrom(i.source, i.file, conflict, { layout: restore_layout && i.info.layout, backgrounds: take_backgrounds, keep: { ...keep }, fingerprint: i.info.fingerprint ?? '', update });
    }

    /** A clash's kind, and on an update whether the earlier import brought it (changed since)
        or it's the user's own. */
    function clashKind(c: Clash): string {
        const kind = kindOf(c.kind).name;
        if (c.locked) return t('{kind}, locked', { kind });
        if (!updating) return kind;
        return c.earlier ? t('{kind}, changed since it arrived', { kind }) : t('{kind}, yours', { kind });
    }

    const RULES: Record<Conflict, () => string> = {
        keep_both: () => t('The imported ones get new ids and “.001” names, and what uses them follows. Chats are copied; a database adds only records that aren’t here.'),
        replace: () => t('The imported ones overwrite yours (locked workflows are left alone). A database’s tables are emptied first.'),
        skip: () => t('Only what isn’t here is imported.')
    };

</script>

<Modal bind:open title={t('Import “{file}”', { file: sharing.importing?.file ?? '' })} size="lg" onclose={cancel}>
    {#if info}
        <div class="sd win-chrome">
            <div class="sd-muted">{made()}</div>
            {#if info.name || info.description}
                <div class="sd-readme">
                    {#if info.name}<div class="sd-title">{info.name}</div>{/if}
                    {#if info.description}<Markdown compact source={info.description} />{/if}
                </div>
            {/if}

            {#if picked.length}
                <div class="sd-heading">{t('What it shares')}</div>
                <div class="sd-items">
                    {#each picked as item (item.kind + item.id)}
                        {@render detailed(item)}
                    {/each}
                </div>
            {/if}
            {#if others.length}
                <div class="sd-heading">{picked.length ? t('And what they use') : t('What it holds')}</div>
                <div class="sd-items sd-items--plain">
                    <VirtualList items={others} key={(item) => item.kind + item.id} estimate={20}>
                        {#snippet children(item)}
                            <div class="sd-row">
                                <Icon icon={item.icon || kindIcon(item.kind)} size="0.9rem" colour="var(--colour-text-secondary)" />
                                <span class="sd-name">{item.name}</span>
                                <span class="sd-kind">{kindOf(item.kind).name}</span>
                            </div>
                        {/snippet}
                    </VirtualList>
                </div>
            {/if}
            {#if info.chats || info.database.length || info.layout || info.projects || info.calendars || info.address_books || info.images || info.files}
                <div class="sd-extras">
                    {#if info.chats}
                        {@const chats = t(['{n} chat', '{n} chats'], { n: info.chats })}
                        <div><Icon icon="lucide:messages-square" size="0.9rem" />
                            {info.folders ? t(['{chats} in {n} folder', '{chats} in {n} folders'], { chats, n: info.folders }) : chats}</div>
                    {/if}
                    {#if info.database.length}<div><Icon icon="lucide:database" size="0.9rem" /> {t('The database: {tables}', { tables: listOf(info.database) })}</div>{/if}
                    {#if info.layout}<div><Icon icon="lucide:layout-template" size="0.9rem" /> {t("The window's layout and Preferences")}</div>{/if}
                    {#if info.projects}<div><Icon icon="lucide:folder-kanban" size="0.9rem" /> {t(['{n} project or collection', '{n} projects and collections'], { n: info.projects })}</div>{/if}
                    {#if info.calendars}<div><Icon icon="lucide:calendar" size="0.9rem" /> {t(['{n} calendar with {events}', '{n} calendars with {events}'], { n: info.calendars, events: t(['{n} event', '{n} events'], { n: info.events }) })}</div>{/if}
                    {#if info.address_books}<div><Icon icon="lucide:contact" size="0.9rem" /> {t(['{n} address book with {contacts}', '{n} address books with {contacts}'], { n: info.address_books, contacts: t(['{n} contact', '{n} contacts'], { n: info.contacts }) })}</div>{/if}
                    {#if info.images}<div><Icon icon="lucide:images" size="0.9rem" /> {t(['{n} image resource, kept unless it’s here already', '{n} image resources, each kept unless it’s here already'], { n: info.images })}</div>{/if}
                    {#if info.files}<div><Icon icon="lucide:image" size="0.9rem" /> {t(['{n} file ({size})', '{n} files ({size})'], { n: info.files, size: bytes(info.size) })}</div>{/if}
                </div>
            {/if}

            {#if info.fingerprint}
                {#key info.fingerprint}<FingerprintCheck fingerprint={info.fingerprint} />{/key}
            {/if}
            {#if info.signature}
                <SignatureLine signature={info.signature} ontrusted={() => void refreshImport()} />
            {/if}
            {#if info.update}<ImportUpdate update={info.update} bind:mode />{/if}

            {#if info.left_out?.length}
                <div class="sd-heading">{t('Secrets left out')}</div>
                <div class="sd-muted">{t("Its sender's export left out what was typed in these: type your own once it's imported.")}</div>
                <div class="sd-items sd-items--plain">
                    {#each info.left_out as where, i (i)}<div class="sd-row"><Icon icon="lucide:key-round" size="0.9rem" colour="var(--colour-text-secondary)" /><span class="sd-name">{where}</span></div>{/each}
                </div>
            {/if}

            {#if info.not_carried?.length}
                <div class="sd-heading">{t('Scripts not carried')}</div>
                <div class="sd-muted">{t("Its sender's export couldn't carry these Python Scripts' files: give them a file here once it's imported.")}</div>
                <div class="sd-items sd-items--plain">
                    {#each info.not_carried as where, i (i)}<div class="sd-row"><Icon icon="lucide:file-code" size="0.9rem" colour="var(--colour-text-secondary)" /><span class="sd-name" translate="no">{where}</span></div>{/each}
                </div>
            {/if}

            <ImportTrust acts={info.acts} here={info.here.filter((h) => rule === 'replace' || !h.replace_only)} items={info.items} bind:keep />

            {#if info.unchanged.length}
                {@const n = info.unchanged.length}
                <div class="sd-muted">
                    {n > 6
                        ? t(['{n} thing is here already as it is, so it isn’t written again.', '{n} things are here already as they are, so they aren’t written again.'], { n })
                        : t(['{names} is here already as it is, so it isn’t written again.', '{names} are here already as they are, so they aren’t written again.'],
                            { n, names: listOf(info.unchanged.map((u) => t('“{name}”', { name: u.name }))) })}
                </div>
            {/if}

            {#if clashes.length}
                <div class="sd-heading">{t('Already here')}</div>
                <div class="sd-items sd-items--plain">
                    <VirtualList items={clashes} key={(c) => c.kind + c.id} estimate={20}>
                        {#snippet children(c)}
                            <div class="sd-row">
                                <Icon icon={kindIcon(c.kind)} size="0.9rem" colour="var(--colour-text-secondary)" />
                                <span class="sd-name">{c.name}</span>
                                <span class="sd-kind">{clashKind(c)}</span>
                            </div>
                        {/snippet}
                    </VirtualList>
                </div>
                <SegmentedControl
                    compact
                    options={[
                        { value: 'keep_both', label: t('Keep Both') },
                        { value: 'replace', label: t('Replace') },
                        { value: 'skip', label: t('Skip') }
                    ]}
                    bind:value={rule}
                />
                <div class="sd-muted">{RULES[rule]()}</div>
            {/if}

            {#if info.layout}
                <Checkbox compact label={t("Also put back the window's layout and Preferences (this window loads again)")} checked={restore_layout} onchange={(v) => (restore_layout = v)} />
            {/if}
            {#if info.backgrounds}
                <Checkbox compact label={t('Background pictures ({n})', { n: info.backgrounds })} checked={take_backgrounds} onchange={(v) => (take_backgrounds = v)} />
                {#if !take_backgrounds}
                    <div class="sd-muted">{t('Left out: what shows one shows yours, or none.')}</div>
                {/if}
            {/if}
        </div>
    {/if}
    {#snippet footer()}
        <div class="sd-actions">
            <Button variant="outline" onclick={cancel}>{t('Cancel')}</Button>
            {#if updating}
                <Button icon="lucide:refresh-cw" onclick={do_import} disabled={info?.signature?.state === 'broken'}>{t('Update')}</Button>
            {:else}
                <Button icon="lucide:file-down" onclick={do_import} disabled={info?.signature?.state === 'broken'}>{t('Import')}</Button>
            {/if}
        </div>
    {/snippet}
</Modal>

{#snippet detailed(item: PackageItem)}
    <div class="sd-asset">
        <Icon icon={item.icon || kindIcon(item.kind)} size="1.1rem" colour="var(--colour-primary)" />
        <div class="sd-asset-body">
            <div><span class="sd-name">{item.name}</span> <span class="sd-kind">{kindOf(item.kind).name}</span></div>
            {#if item.description}<div class="sd-desc">{item.description}</div>{/if}
            {#if item.kind !== 'automation'}<div class="sd-muted">{item.author ? t('By {author}', { author: item.author }) : t('No author given')}{item.licence ? ` · ${item.licence}` : ''}</div>{/if}

        </div>
    </div>
{/snippet}

<style>

    .sd {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        font-size:      var(--font-size-sm);
    }

    .sd-heading {
        margin-top:  var(--space-2xs);
        font-weight: var(--font-weight-semibold);
    }

    .sd-title {
        font-size:   var(--font-size-md);
        font-weight: var(--font-weight-semibold);
    }

    .sd-readme {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        padding:        var(--space-sm);
        border-radius:  var(--radius-lg);
        background:     var(--colour-bg-subtle, color-mix(in srgb, var(--colour-text-primary) 4%, transparent));
    }

    .sd-items {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        max-height:     14rem;
        overflow-y:     auto;
    }

    .sd-items--plain { gap: var(--space-3xs, 2px); }

    /* A long list's rows are drawn a page at a time (`VirtualList`), so they're spaced by their
       own padding rather than the list's gap. */
    .sd-items--plain .sd-row { padding-block: 1px; }

    .sd-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

    .sd-asset {
        display:     flex;
        align-items: flex-start;
        gap:         var(--space-sm);
    }

    .sd-asset-body {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs, 2px);
        min-width:      0;
    }

    .sd-name {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        font-size:     inherit;
    }

    .sd-desc { color: var(--colour-text-primary); }

    .sd-kind,
    .sd-muted,
    .sd-extras { color: var(--colour-text-secondary); font-size: inherit; }

    .sd-extras {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs, 2px);
    }

    .sd-actions {
        display:         flex;
        width:           100%;
        align-items:     center;
        justify-content: flex-end;
        gap:             var(--space-xs);
    }

</style>
