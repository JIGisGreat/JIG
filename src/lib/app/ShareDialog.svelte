<!-- Share Assets (docs/library/sharing/exporting.md#backups-and-shared-packages): the assets to put
     in a shared package for someone else, each needing its description, author and licence, and
     automations, which aren't assets and need none (#automations-in-a-shared-package), with the
     package's name and readme. Opened by `sharing.share`, from SharingDialogs.svelte. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
    import { matches } from '#lib/utils/search.ts';
    import { api } from '#lib/graph/workflow.svelte.ts';
    import { report } from './engine.svelte.ts';
    import { exportName, exportShare } from './exports.svelte.ts';
    import ReleaseFields from './ReleaseFields.svelte';
    import SignWith from './SignWith.svelte';
    import { sharing } from './sharing.svelte.ts';
    import { kindOf } from './kinds.ts';
    import { message } from './errors.ts';
    import { newName, rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { allResources, changeAssetMeta, detailsTaken } from '#lib/editors/assets/resources.svelte.ts';
    import { listOf } from '#lib/utils/list.ts';

    interface Props {
        /** Background pictures go with it; the export dialogs' switch too. */
        backgrounds: boolean;
        /** The workflows in the catalogues tool entries name go too
         * (docs/library/sharing/exporting.md#what-exports-leave-out). */
        tool_catalogues: boolean;
        /** The SSH key it's signed with, kept for the session
         * (docs/library/sharing/signing.md#sign-with). */
        sign_with:       string;
    }

    let { backgrounds = $bindable(), tool_catalogues = $bindable(), sign_with = $bindable() }: Props = $props();

    interface ShareAsset {
        key: string;
        type: string;
        name: string;
        description?: string;
        author?: string;
        licence?: string;
        icon?: string | null;
        /** A theme JIG has built in, which no package carries. */
        built_in?: boolean;
        /** An automation: not an asset, so it needs no details. */
        automation?: boolean;
    }

    let open = $state(false);
    let assets = $state<ShareAsset[] | null>(null);
    const share = $state({ first: [] as string[], chosen: [] as string[], name: '', description: '', query: '', version: '', package_id: '' });

    $effect(() => {
        const s = sharing.share;
        if (!s) return;
        open = true;
        untrack(() => {
            share.chosen = [...s.keys];
            share.first = [...s.keys];
            share.name = '';
            share.description = '';
            share.query = '';
            share.version = '';
            share.package_id = '';
            assets = null;
            void Promise.all([api<{ assets: ShareAsset[] }>('/api/assets'), api<{ automations: { id: string; name: string; description?: string }[] }>('/api/automations')]).then(
                // A package never carries a built-in theme (docs/library/themes.md). Automations
                // follow the assets, chosen by `automation:<id>`.
                ([b, a]) => (assets = [...b.assets.filter((x) => !x.built_in), ...a.automations.map((x) => ({ key: `automation:${x.id}`, type: 'automation', name: x.name, description: x.description, automation: true }))]),
                (e) => report('error', rpt("Couldn't list the assets: {error}", { error: message(e) }))
            );
        });
    });

    const FIELDS = { description: () => t('description'), author: () => t('author'), licence: () => t('licence') };

    type Detail = keyof typeof FIELDS;

    /** The details an asset still needs. */
    function gapsOf(a: ShareAsset): Detail[] {
        if (a.automation) return [];
        return (['description', 'author', 'licence'] as const).filter((k) => !(a[k] ?? '').trim());
    }

    /** The details an asset still needs, in words. */
    function missing(a: ShareAsset): string[] {
        return gapsOf(a).map((k) => FIELDS[k]());
    }

    /** The details an asset still needs that can be filled in here: those its kind keeps. */
    function fillable(a: ShareAsset): Detail[] {
        const r = allResources().find((x) => x.key === a.key);
        const taken = r ? detailsTaken(r) : [];
        return gapsOf(a).filter((k) => taken.includes(k));
    }

    /** A detail filled in here, saved as the Resource Manager's sidebar saves it (an undo step),
        and counted as filled only once the engine has it: the asset is read again from it, so one
        held as an open workflow's or a draft's unsaved change still needs it until that's saved. */
    async function fill(a: ShareAsset, key: Detail, e: Event): Promise<void> {
        const value = (e.currentTarget as HTMLInputElement).value.trim();
        if (!value) return;
        const r = allResources().find((x) => x.key === a.key);
        if (!r) return void report('error', rpt("Couldn't find “{name}” to change it", { name: a.name }));
        await changeAssetMeta(r, { [key]: value });
        try {
            const now = (await api<{ assets: ShareAsset[] }>('/api/assets')).assets.find((x) => x.key === a.key);
            const saved = (now?.[key] ?? '').trim();
            if (saved) a[key] = saved;
            else report('warning', rpt("“{name}”'s {detail} isn't saved yet: save where it's open, then share it", { name: a.name, detail: FIELDS[key]() }));
        } catch (err) {
            report('error', rpt("Couldn't list the assets: {error}", { error: message(err) }));
        }
    }

    const LABELS = { description: () => t('Description'), author: () => t('Author'), licence: () => t('Licence') };

    // What it opened with is listed first, in sight, and stays there if unticked.
    const shown = $derived((assets ?? []).filter((a) => matches(share.query, a.name, a.description)).sort((a, b) => Number(share.first.includes(b.key)) - Number(share.first.includes(a.key))));
    const chosen = $derived((assets ?? []).filter((a) => share.chosen.includes(a.key)));
    const not_ready = $derived(chosen.filter((a) => missing(a).length));

    function toggle(key: string, on: boolean) {
        share.chosen = on ? [...share.chosen, key] : share.chosen.filter((k) => k !== key);
    }

    function close() {
        open = false;
        sharing.share = null;
    }

    function do_share() {
        const keys = [...share.chosen];
        const name = share.name.trim() || (chosen.length === 1 ? chosen[0].name : newName('Shared assets'));
        const description = share.description;
        const signed = { sign_package_with: sign_with, version: share.version.trim(), package_id: share.package_id.trim() };
        chooseFile({
            title: t('Share “{name}”', { name }),
            action: t('Export'),
            action_icon: 'lucide:package',
            mode: 'save',
            name: exportName(name),
            extensions: ['.jig'],
            extension: '.jig',
            onpick: async (path) => {
                if (await exportShare(path, keys, name, description, { backgrounds, tool_catalogues, ...signed })) close();
            }
        });
    }

</script>

<Modal bind:open title={t('Share Assets')} size="lg" onclose={close}>
    <div class="sd win-chrome">
        <div class="sd-muted">{t('A shared package is for someone else: the assets you choose, each with its description, author and licence, any automations that run them, and what they use. Importing it shows those details first.')}</div>
        <SearchInput compact fill aria_label={t('Search assets')} bind:value={share.query} />
        <div class="sd-pick">
            {#if !assets}
                <div class="sd-muted">{t('Loading…')}</div>
            {:else}
                {#each shown as a (a.key)}
                    {@const gaps = missing(a)}
                    {@const open_gaps = fillable(a)}
                    <div class="sd-row">
                        <Checkbox compact label={a.name} checked={share.chosen.includes(a.key)} onchange={(v) => toggle(a.key, v)} />
                        <span class="sd-kind">{kindOf(a.type).name}</span>
                        {#if gaps.length}<span class="sd-gap" data-tooltip={open_gaps.length ? tip('Fill these in below once it’s chosen') : tip("Fill these in the Resource Manager's sidebar")}>{t('needs {details}', { details: listOf(gaps) })}</span>{/if}
                    </div>
                    {#if open_gaps.length && share.chosen.includes(a.key)}
                        <div class="sd-fill">
                            {#each open_gaps as key (key)}
                                <TextField compact label={LABELS[key]()} value="" onchange={(e) => fill(a, key, e)} onkeydown={(e) => e.stopPropagation()} />
                            {/each}
                        </div>
                    {/if}
                {:else}
                    <div class="sd-muted">{share.query ? t('No assets match.') : t('No assets. Mark something as an asset to share it.')}</div>
                {/each}
            {/if}
        </div>
        <Checkbox compact label={t("Include tools' catalogues")} checked={tool_catalogues} onchange={(v) => (tool_catalogues = v)} tooltip={tip("A tool entry naming a catalogue finds what's filed there where it's imported. Ticked, the workflows filed there go too.")} />
        <Checkbox compact label={t('Background pictures')} checked={backgrounds} onchange={(v) => (backgrounds = v)} />
        <TextField compact label={t('Name')} placeholder={chosen.length === 1 ? chosen[0].name : newName('Shared assets')} value={share.name} oninput={(e) => { share.name = (e.currentTarget as HTMLInputElement).value; }} />
        <div class="sd-release">
            <SignWith bind:value={sign_with} />
            <ReleaseFields bind:version={share.version} bind:package_id={share.package_id} />
        </div>
        <TextArea compact aria_label={t('Description')} placeholder={t("What it's for and how to use it (Markdown)")} rows={3} value={share.description} oninput={(e) => { share.description = (e.currentTarget as HTMLTextAreaElement).value; }} />
        {#if not_ready.length}
            {@const needs = not_ready.map((a) => t('“{name}” needs {details}', { name: a.name, details: listOf(missing(a)) }))}
            <div class="sd-note">{t('Not ready to share: {assets}. Fill them in above.', { assets: needs.join('; ') })}</div>
        {/if}
    </div>
    {#snippet footer()}
        <div class="sd-actions">
            <div class="sd-muted sd-count">{t(['{n} chosen', '{n} chosen'], { n: share.chosen.length })}</div>
            <Button variant="outline" onclick={close}>{t('Cancel')}</Button>
            <Button icon="lucide:package" disabled={!share.chosen.length || !!not_ready.length} onclick={do_share}>{t('Export…')}</Button>

        </div>
    {/snippet}
</Modal>

<style>

    .sd {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        font-size:      var(--font-size-sm);
    }

    /* Rows of compact check boxes: their words at the compact controls' size. */
    .sd-pick {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        max-height:     16rem;
        overflow-y:     auto;
        font-size:      var(--control-compact-font-size);
    }

    .sd-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

    /* A chosen asset's missing details, filled in here. */
    .sd-fill {
        display:               grid;
        grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr));
        gap:                   var(--space-xs);
        padding-inline-start:  var(--space-lg);
    }

    .sd-kind,
    .sd-muted { color: var(--colour-text-secondary); font-size: inherit; }

    .sd-gap {
        margin-inline-start: auto;
        color:       var(--colour-feedback-warning-text, var(--colour-feedback-warning));
        font-size:   inherit;
        white-space: nowrap;
    }

    .sd-release {
        display:               grid;
        grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr));
        gap:                   var(--space-xs);
    }

    .sd-note { color: var(--colour-feedback-warning-text, var(--colour-feedback-warning)); }

    .sd-actions {
        display:         flex;
        width:           100%;
        align-items:     center;
        justify-content: flex-end;
        gap:             var(--space-xs);
    }

    .sd-count {
        margin-inline-end: auto;
        font-family:  var(--font-family-body);
        font-size:    var(--font-size-sm);
    }

</style>
