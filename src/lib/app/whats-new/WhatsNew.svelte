<!-- Help › What's New (docs/editors/window/commands.md#whats-new), and by itself after an update: a
     section for each version, newest first, its releases each an accordion holding the test
     builds that led to it, the newest open with any marked New (since the last seen), the rest
     closed. A release's items are grouped by domain, each with an Open button for its editor.
     Done marks them all seen. -->
<script lang="ts">

    import Accordion from '#lib/components/Accordion.svelte';
    import Badge from '#lib/components/Badge.svelte';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import { EDITORS } from '../editors.ts';
    import type { EditorType } from '../layout.svelte.ts';
    import { editorArea } from '../open-editor.svelte.ts';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { DOMAINS, domainTitle, notes } from './notes.ts';
    import { byDomain, byVersion, named, opened, unseenIn } from './order.ts';
    import { closeWhatsNew, whatsNew } from './whats-new.svelte.ts';

    // Made again each time it opens (nothing while it's closed), so each opening starts from
    // which releases open by themselves.
    const versions = $derived(byVersion(whatsNew.open ? notes() : []));
    const first = $derived(opened(versions.flatMap((v) => v.releases), whatsNew.shown));

    function title(id: string): string {
        const { version, test } = named(id);
        return test === null ? t('JIG {version}', { version }) : t('{version} test build {n}', { version, n: test });
    }

    const day = (date: string) =>
        new Date(`${date}T12:00:00`).toLocaleDateString(locale(), { day: 'numeric', month: 'long', year: 'numeric' });

    function open(type: EditorType): void {
        closeWhatsNew();
        void editorArea(type);
    }

</script>

<Modal open={whatsNew.open} title={t('What’s New')} size="lg" onclose={closeWhatsNew}>
    <div class="wn win-chrome">
        {#each versions as v (v.version)}
            {@const heading = t('Version {version}', { version: v.version })}
            <div class="wn-version" role="group" aria-label={heading}>
                <h3 class="wn-version-title">{heading}</h3>
                {#each v.releases as r (r.id)}
                    {@const date = r.builds[0].date}
                    {#snippet head()}
                        <span class="wn-title">{title(r.id)}</span>
                        {#if unseenIn(r.builds, whatsNew.shown)}<Badge text={t('New')} colour="primary" />{/if}
                        <span class="wn-date">{date ? day(date) : t('This build')}</span>
                    {/snippet}
                    <div role="group" aria-label={title(r.id)}>
                        <Accordion label={title(r.id)} header={head} open={first.has(r.id)}>
                            <div class="wn-build">
                                {#if r.release?.summary}<div class="wn-summary">{r.release.summary}</div>{/if}
                                {#each byDomain(r.items, DOMAINS) as group (group.domain)}
                                    <div class="wn-domain" role="group" aria-label={domainTitle(group.domain)}>
                                        <h4 class="wn-domain-title">{domainTitle(group.domain)}</h4>
                                        {#each group.items as item, i (i)}
                                            <div class="wn-item">
                                                <Icon icon={item.icon} size="1.1rem" colour="var(--colour-text-secondary)" />
                                                <div class="wn-text">
                                                    <div class="wn-item-title">{item.title}</div>
                                                    <div class="wn-item-text">{item.text}</div>
                                                </div>
                                                {#if item.editor}
                                                    {@const label = EDITORS[item.editor].label}
                                                    <Button size="sm" compact variant="ghost" tooltip={tip('Open the {editor}', { editor: label })} aria_label={t('Open the {editor}', { editor: label })} onclick={() => open(item.editor!)}>{t('Open')}</Button>
                                                {/if}
                                            </div>
                                        {/each}
                                    </div>
                                {/each}
                            </div>
                        </Accordion>
                    </div>
                {/each}
            </div>
        {/each}
    </div>
    {#snippet footer()}
        <div class="wn-foot win-chrome">
            <Button size="sm" compact variant="solid" onclick={closeWhatsNew}>{t('Done')}</Button>
        </div>
    {/snippet}
</Modal>

<style>

    .wn {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xl);
    }

    .wn-version {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .wn-version-title {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-lg);
        font-weight: var(--font-weight-semibold);
    }

    .wn-title {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .wn-date {
        margin-inline-start: auto;
        flex-shrink: 0;
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-normal);
    }

    .wn-build {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
    }

    .wn-summary { color: var(--colour-text-secondary); }

    .wn-domain {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .wn-domain-title {
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-xs);
        font-weight:    var(--font-weight-semibold);
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color:          var(--colour-text-secondary);
    }

    .wn-item {
        display:               grid;
        grid-template-columns: auto 1fr auto;
        align-items:           start;
        gap:                   var(--space-sm);
    }

    .wn-text {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        min-width:      0;
    }

    .wn-item-title { font-weight: var(--font-weight-medium); }

    .wn-item-text {
        color:     var(--colour-text-secondary);
        font-size: var(--font-size-sm);
    }

    .wn-foot {
        display:         flex;
        justify-content: flex-end;
    }

</style>
