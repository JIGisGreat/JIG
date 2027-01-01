<!-- The Sites editor's dialogs (docs/editors/sites/list-and-sidebar.md#the-list): what asks first,
     Publish a Page… (one of the site's Pages, or one of no site's, and the address it goes to),
     Move… (a row's new address) and Schedule… (when a post is published). -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { toast } from '#lib/state/toast.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { layouts, unsavedLayout } from '../layout/layouts.svelte.ts';
    import { siteOfPage } from './page-template.ts';
    import { schedulePost } from './site-posts.svelte.ts';
    import { placedAt, sameAddress } from './site-rows.ts';
    import { publishPage } from './sites.svelte.ts';
    import type { SitesView } from './sites-view.svelte.ts';
    import WhenField from './WhenField.svelte';

    interface Props {
        sv: SitesView;
    }

    let { sv }: Props = $props();

    /** The Pages it can publish: its own, and those of no site, which join it. */
    const pages = $derived(layouts.list.filter((w) => w.type === 'page' && (siteOfPage(w.key)?.key ?? sv.site?.key) === sv.site?.key).map((w) => ({ value: w.key, label: w.name })));
    /** Where a Page goes: its draft address, or where it's published now. */
    const draftAt = (key: string) => sv.site?.drafts?.find((d) => d.layout === key)?.address ?? sv.site?.pages.find((p) => p.layout === key && !p.post)?.address ?? '/';
    let page = $state('');
    let address = $state('/');
    let to = $state('');
    let when = $state(new Date(Date.now() + 86400000).toISOString());
    let busy = $state(false);
    /** What's at the address typed: another Page, which is replaced and kept as a draft, or a
        post's, a tag's or an index page, which a Page isn't published over. */
    const there = $derived(sv.site?.pages.find((p) => sameAddress(p.address, address)));
    const over = $derived(there && (there.post || there.tag || there.index) ? there : undefined);
    const replaced = $derived(there && !over && there.layout !== page ? there : undefined);

    /** Where Move… will put a translation typed without its language's prefix; '' to say nothing. */
    const moved_to = $derived(sv.moving && sv.site ? placedAt(sv.site, sv.moving.language, to) : '');

    // Each opens with what it acts on.
    $effect(() => {
        if (sv.moving) to = sv.moving.address;
    });
    $effect(() => {
        if (!sv.adding) return;
        // The row selected's Page, else the first.
        const chosen = untrack(() => pages.find((o) => o.value === sv.row?.layout)?.value ?? pages[0]?.value ?? '');
        [page, address] = [chosen, untrack(() => draftAt(chosen))];
    });

    async function publish() {
        if (!sv.site || !page) return;
        busy = true;
        const done = await publishPage(sv.site, page, address);
        busy = false;
        if (!done) return;
        sv.adding = false;
        sv.space.selected = done.address;
        if (done.replaced) toast.info(rpt('“{title}” was replaced, and is a draft of the site again.', { title: done.replaced.title }));
    }

    /** A new Page of the site's, opened in the Layout Editor to build. */
    async function newPage() {
        sv.adding = false;
        await sv.newPage();
    }

    async function schedule() {
        const r = sv.scheduling;
        if (!sv.site || !r?.post || !when) return;
        sv.scheduling = null;
        await schedulePost(sv.site, r.post, when);
    }

</script>

<!-- A `{@const}` follows what it's made of, so it's read before the dialog's state is cleared. -->
{#if sv.asking}
    {@const ask = sv.asking}
    <ConfirmDialog open title={ask.title} description={ask.description} variant="danger" confirm_label={ask.label}
        onconfirm={() => { const go = ask.go; sv.asking = null; void go(); }} oncancel={() => (sv.asking = null)} onclose={() => (sv.asking = null)} />
{/if}

{#if sv.adding}
    <Modal open title={t('Publish a Page')} size="sm" onclose={() => (sv.adding = false)}>
        <div class="sd">
            {#if pages.length}
                <Select label={t('Page')} options={pages} value={page} onchange={(o) => o && ([page, address] = [o.value, draftAt(o.value)])} />
                <TextField label={t('Address')} bind:value={address} helper={tip('/ is the site’s home; /about/ a page of its own.')} />
                {#if over}
                    <div class="sd-warn">{t('{address} is “{title}”’s address: a Page isn’t published over a post’s, a tag’s or an index page. Choose another address, or move that page first.', { address: over.address, title: over.title })}</div>
                {:else if replaced}
                    <div class="sd-warn">{t('“{title}” is published at {address}: publishing replaces it, and it’s kept as a draft of the site.', { title: replaced.title, address: replaced.address })}</div>
                {/if}
                {#if unsavedLayout(page)}
                    <div class="sd-muted">{t('It has changes the Layout Editor hasn’t saved: they’re saved first.')}</div>
                {/if}
            {:else}
                <div>{t('This site has no Page yet. New Page makes one, a draft of the site, and opens it in the Layout Editor; publish it here once it’s built.')}</div>
            {/if}
        </div>
        {#snippet footer()}
            <Button variant="ghost" onclick={() => (sv.adding = false)}>{t('Cancel')}</Button>
            {#if !pages.length}
                <Button variant="solid" icon="lucide:file" onclick={() => void newPage()}>{t('New Page')}</Button>
            {:else}
            <Button variant="solid" icon="lucide:send" disabled={!page || !address.trim() || !!over || busy} onclick={() => void publish()}>{busy ? t('Publishing…') : t('Publish')}</Button>
            {/if}
        {/snippet}
    </Modal>
{/if}

{#if sv.moving}
    {@const r = sv.moving}
    <Modal open title={t('Move “{title}”', { title: r.title || r.address })} size="sm" onclose={() => (sv.moving = null)}>
        <div class="sd">
            <TextField caret label={t('New Address')} bind:value={to} helper={r.page ? tip('A redirect is left at {address}', { address: r.address }) : undefined} />
            {#if moved_to}
                <div class="sd-muted" role="status">{t('It goes to {address}', { address: moved_to })}</div>
            {/if}
        </div>
        {#snippet footer()}
            <Button variant="ghost" onclick={() => (sv.moving = null)}>{t('Cancel')}</Button>
            <Button variant="solid" disabled={!to.trim() || to === r.address} onclick={() => { const row = r; sv.moving = null; void sv.move(row, to); }}>{t('Move')}</Button>
        {/snippet}
    </Modal>
{/if}

{#if sv.scheduling}
    <Modal open title={t('Schedule “{title}”', { title: sv.scheduling.title })} size="sm" onclose={() => (sv.scheduling = null)}>
        <div class="sd">
            <WhenField label={t('Publish On')} value={when} onchange={(iso) => (when = iso)} />
            <div class="sd-muted">{t('JIG publishes it then, if it’s running; or as it starts, if it wasn’t.')}</div>
        </div>
        {#snippet footer()}
            <Button variant="ghost" onclick={() => (sv.scheduling = null)}>{t('Cancel')}</Button>
            <Button variant="solid" icon="lucide:calendar-clock" disabled={!when} onclick={() => void schedule()}>{t('Schedule')}</Button>
        {/snippet}
    </Modal>
{/if}

<style>

    .sd {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .sd-muted { color: var(--colour-text-secondary); }
    .sd-warn {
        padding:       var(--space-xs) var(--space-sm);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-feedback-warning) 14%, transparent);
    }

</style>
