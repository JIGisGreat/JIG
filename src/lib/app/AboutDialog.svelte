<!-- JIG › About JIG (652f), as Blender's About under its logo: the word mark, what JIG is, its
     version and licence, where its source code is (the engine's `source`, as AGPLv3 §13 asks),
     its notices, the engine this window talks to, and the acknowledgements, everything it ships
     and runs with its licence (`acknowledgements.ts`,
     docs/editors/window/commands.md#top-bar-menus), drawn only while open, each group's compact
     list of what its entries use folded until opened. -->
<script lang="ts">

    import Modal from '#lib/components/Modal.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import JigMark from './JigMark.svelte';
    import { ACKNOWLEDGEMENTS, type AcknowledgementGroup } from './acknowledgements.ts';
    import { engine } from './engine.svelte.ts';
    import { topBar } from './top-menus.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Row {
        label:  string;
        value?: string;
        /** Links in place of a value, each opened in a new tab; `as_is` text isn't translated. */
        links?: { text: string; href: string; as_is?: boolean }[];
    }

    let info = $state<{ version: string; build: string; source: string; python: string; platform: string; paths: { config: string; data: string } } | null>(null);
    let thanks = $state(false);
    /** Which groups' compact lists are open. */
    let uses_open = $state(Object.fromEntries(ACKNOWLEDGEMENTS.map((g) => [g.id, false])) as Record<AcknowledgementGroup['id'], boolean>);
    let thanks_el: HTMLDivElement | undefined = $state();

    /** Opened, the list is brought up to the top of the dialog, which scrolls as one. */
    function toggled(open: boolean) {
        if (open) requestAnimationFrame(() => thanks_el?.scrollIntoView({ block: 'start' }));
    }

    $effect(() => {
        if (!topBar.about) return;
        fetch('/api/system')
            .then((r) => r.json())
            .then((v) => (info = v))
            .catch(() => (info = null));
    });

    /** The engine's source address, linked only when it's a web address. */
    const source = $derived(info?.source && /^https?:\/\//.test(info.source) ? info.source : '');

    // The licence and notices are files beside the built editor
    // (docs/architecture/deployment/releases.md#licence).
    const rows: Row[] = $derived([
        { label: t('Version'), value: info?.version ?? engine.version ?? '…' },
        { label: t('Build', null, 'version'), value: info ? info.build || t('Not known') : engine.build || '…' },
        { label: t('Licence'), links: [{ text: t('GNU AGPLv3 or later'), href: '/LICENSE' }] },
        source ? { label: t('Source Code'), links: [{ text: source, href: source, as_is: true }] } : { label: t('Source Code'), value: info ? t('Not known') : '…' },
        { label: t('Notices'), links: [{ text: t('Notice'), href: '/NOTICE' }, { text: t('Third-party licences'), href: '/licences.txt' }] },
        { label: t('Engine'), value: engine.connected ? location.host : t('Not connected') },
        { label: t('Python'), value: info?.python ?? '…' },
        { label: t('Platform'), value: info?.platform ?? '…' },
        { label: t('Settings'), value: info?.paths.config ?? '…' },
        { label: t('Data'), value: info?.paths.data ?? '…' }
    ]);

    // As GROUP_TITLES has them, which the README's list uses (acknowledgements.test.ts).
    function groupTitle(id: AcknowledgementGroup['id']): string {
        switch (id) {
            case 'editor':    return t('The editor');
            case 'engine':    return t('The engine');
            case 'libraries': return t('Inside the engine’s packages');
            case 'database':  return t('Its database');
            case 'runtimes':  return t('Runtimes it installs');
            case 'programs':  return t('Programs its nodes run');
            case 'image':     return t('The Docker image');
            case 'assets':    return t('What it ships');
        }
    }

    function usesTitle(id: AcknowledgementGroup['id'], n: number): string {
        switch (id) {
            case 'libraries': return t('And the other libraries in them ({n})', { n });
            case 'runtimes':  return t('And the packages the PyTorch runtime uses ({n})', { n });
            case 'image':     return t('And the libraries Chrome Headless Shell needs ({n})', { n });
            default:          return t('And the packages they use ({n})', { n });
        }
    }

</script>

<Modal bind:open={topBar.about} label={t('About JIG')} size="sm">
    <div class="ab">
        <div class="ab-head">
            <div class="ab-eyebrow">{t('About')}</div>
            <JigMark height="4rem" aria_label="JIG" />
        </div>
        <div class="ab-what">{t("A local workbench for you and your agents: workflows built from nodes, run by hand, on a schedule or by an agent as tools. Self-hosted on hardware you control.")}</div>
        <div class="ab-rows">
            {#each rows as row (row.label)}
                <div class="ab-label">{row.label}</div>
                {#if row.links}
                    <div class="ab-value ab-links">
                        {#each row.links as link (link.href)}
                            <a href={link.href} target="_blank" rel="noopener noreferrer" translate={link.as_is ? 'no' : undefined}>{link.text}</a>
                        {/each}
                    </div>
                {:else}
                    <div class="ab-value">{row.value}</div>
                {/if}
            {/each}
        </div>
        <div class="ab-thanks-section" bind:this={thanks_el}>
            <CollapsibleSection title={t('Acknowledgements')} compact divider={false} bind:open={thanks} ontoggle={toggled}>
                {#if thanks}
                    <div class="ab-thanks">
                        <div class="ab-intro">{t('JIG is built on, and runs, the work of others, each under its own licence.')}</div>
                        {#each ACKNOWLEDGEMENTS as group (group.id)}
                            <div class="ab-group">{groupTitle(group.id)}</div>
                            {#each group.entries as entry (entry.name)}
                                <div class="ab-entry" translate="no">
                                    <a href={entry.url} target="_blank" rel="noopener noreferrer">{entry.name}</a>
                                    <div class="ab-licence">{entry.licence}</div>
                                </div>
                            {/each}
                            {#if group.uses}
                                <CollapsibleSection title={usesTitle(group.id, group.uses.length)} compact divider={false} bind:open={uses_open[group.id]}>
                                    {#if uses_open[group.id]}
                                        <div class="ab-uses" translate="no">
                                            {#each group.uses as entry (entry.name)}
                                                <div class="ab-use"><a href={entry.url} target="_blank" rel="noopener noreferrer">{entry.name}</a> <div class="ab-use-licence">{entry.licence}</div></div>
                                            {/each}
                                        </div>
                                    {/if}
                                </CollapsibleSection>
                            {/if}
                        {/each}
                        <div class="ab-intro">{t('Product names are trademarks of their owners; JIG isn’t affiliated with or endorsed by them.')}</div>
                    </div>
                {/if}
            </CollapsibleSection>
        </div>
    </div>
</Modal>

<style>

    .ab {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
    }

    .ab-head {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        padding-block:  var(--space-sm) var(--space-2xs);
    }

    .ab-eyebrow {
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-xs);
        letter-spacing: 0.12em;
        text-transform: uppercase;
    }

    .ab-what {
        color:      var(--colour-text-secondary);
        text-align: center;
    }

    .ab-rows {
        display:               grid;
        grid-template-columns: auto 1fr;
        gap:                   var(--space-2xs) var(--space-md);
        font-size:             var(--font-size-sm);
    }

    .ab-label { color: var(--colour-text-secondary); }

    .ab-value {
        min-width:  0;
        overflow-wrap: anywhere;
        user-select: text;
    }

    .ab-links {
        display:   flex;
        flex-wrap: wrap;
        gap:       0 var(--space-sm);
    }

    .ab-thanks {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        font-size:      var(--font-size-sm);
    }

    .ab-intro { color: var(--colour-text-secondary); }

    .ab-group {
        margin-block-start: var(--space-sm);
        font-weight:        var(--font-weight-semibold);
    }

    .ab-entry {
        display:         flex;
        justify-content: space-between;
        align-items:     baseline;
        gap:             var(--space-md);
    }

    .ab-uses {
        display:   flex;
        flex-wrap: wrap;
        gap:       var(--space-3xs) var(--space-md);
        padding-block-end: var(--space-xs);
    }

    .ab-use-licence {
        display: inline;
        color:   var(--colour-text-secondary);
    }

    .ab-licence {
        color:      var(--colour-text-secondary);
        text-align: end;
        overflow-wrap: anywhere;
    }

</style>
