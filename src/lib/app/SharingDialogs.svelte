<!-- The dialogs import and export open (docs/library/sharing/README.md): Import
     (`ImportDialog.svelte`), which shows what a file holds before anything is added; the file
     dialog for exporting a workflow or a backup, with their options in its sidebar (as Blender's
     exporters show theirs); Share Assets (`ShareDialog.svelte`); and the fingerprint of a backup or
     a shared package just written. Mounted once in the window. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { newName, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
    import { listOf } from '#lib/utils/list.ts';
    import ImportDialog from './ImportDialog.svelte';
    import ReleaseFields from './ReleaseFields.svelte';
    import ShareDialog from './ShareDialog.svelte';
    import SignWith from './SignWith.svelte';
    import { copyFingerprint, exportBackup, exportName, exportWorkflow, exportWorkspace } from './exports.svelte.ts';
    import { sharing } from './sharing.svelte.ts';

    // ── Export Workflow… ─────────────────────────────────────────────────────

    let links = $state<'include' | 'local'>('include');
    // Background pictures go with an export unless left out
    // (docs/library/sharing/packages.md#background-pictures); the workflows in the catalogues tool
    // entries name only when asked (#what-exports-leave-out). Kept for the session, shared by
    // Export Workflow…, Export Workspace… and Share Assets….
    let export_backgrounds = $state(true);
    let tool_catalogues = $state(false);
    const opts = () => ({ backgrounds: export_backgrounds, tool_catalogues });
    // The key packages are signed with, kept for the session by every export that signs; a
    // workflow's version and id are its own, asked each time, and a workspace, which isn't a
    // release, has none (docs/library/sharing/signing.md#sign-with).
    let sign_with = $state('');
    const release = $state({ version: '', package_id: '' });

    $effect(() => {
        const e = sharing.exporting;
        if (!e) return;
        untrack(() => {
            release.version = '';
            release.package_id = '';
        });
        untrack(() => chooseFile({
            title: t('Export “{name}”', { name: e.name }),
            action: t('Export'),
            action_icon: 'lucide:file-up',
            mode: 'save',
            name: exportName(e.name),
            extensions: ['.jig'],
            extension: '.jig',
            options: export_options,
            onpick: (path) => {
                sharing.exporting = null;
                const signed = { sign_package_with: sign_with, version: release.version.trim(), package_id: release.package_id.trim() };
                return exportWorkflow(path, e.id, e.name, links === 'local', { ...opts(), ...signed });
            },
            oncancel: () => (sharing.exporting = null)
        }));
    });

    // ── Export Backup… ───────────────────────────────────────────────────────

    const backup = $state({ chats: true, database: true, layout: true, backgrounds: true });

    $effect(() => {
        if (!sharing.backup) return;
        const today = new Date().toISOString().slice(0, 10);
        untrack(() => chooseFile({
            title: t('Export Backup'),
            action: t('Export'),
            action_icon: 'lucide:archive',
            mode: 'save',
            name: exportName(newName('JIG backup {date}', { date: today })),
            extensions: ['.jig'],
            extension: '.jig',
            options: backup_options,
            onpick: (path) => {
                sharing.backup = false;
                void exportBackup(path, { ...backup, sign_package_with: sign_with });
            },
            oncancel: () => (sharing.backup = false)
        }));
    });

    // ── Export Workspace… ────────────────────────────────────────────────────

    $effect(() => {
        if (sharing.workspace) untrack(() => exportWorkspace(workspace_options, () => ({ ...opts(), sign_package_with: sign_with })));
    });

    // ── Exported ─────────────────────────────────────────────────────────────
    const BEHIND: Record<string, () => string> = {
        accounts: () => t('its mail accounts'),
        calendars: () => t('its calendars'),
        sites: () => t('its sites'),
        folder: () => t('its folder'),
        project: () => t('its project')
    };

    let exported_open = $state(false);
    $effect(() => { if (sharing.exported) exported_open = true; });

</script>

<ImportDialog />

<ShareDialog bind:backgrounds={export_backgrounds} bind:tool_catalogues bind:sign_with />

<Modal bind:open={exported_open} title={t('Exported')} size="md" onclose={() => (sharing.exported = null)}>
    {#if sharing.exported}
        {@const done = sharing.exported}
        <div class="sd win-chrome">
            <div>{t('“{name}” was written to', { name: done.what })}</div>
            <div class="sd-mono">{done.path}</div>
            <div class="sd-heading">{t('Fingerprint (SHA-256)')}</div>
            <div class="sd-print">
                <div class="sd-mono">{done.fingerprint}</div>
                <Button size="xs" compact variant="ghost" icon="lucide:copy" aria_label={t('Copy the fingerprint')} tooltip={tip('Copy')} onclick={() => copyFingerprint(done.fingerprint)} />
            </div>
            <div class="sd-muted">{t("Publish it beside the file: whoever imports it sees the file's fingerprint and can compare.")}</div>
            {#if done.left_out?.length}
                <div class="sd-heading">{t('Secrets left out')}</div>
                <div class="sd-muted">{t("What was typed in these isn't in the file: whoever imports it types their own.")}</div>
                {#each done.left_out as where, i (i)}<div>{where}</div>{/each}
            {/if}
            {#if done.left_behind?.length}
                <div class="sd-heading">{t('Left out of automations')}</div>
                <div class="sd-muted">{t("These name things of this install's, so they aren't in the file.")}</div>
                {#each done.left_behind as b, i (i)}<div>{t('“{name}”: {things}', { name: b.name, things: listOf(b.what.map((w) => BEHIND[w]?.() ?? w)) })}</div>{/each}
            {/if}
            {#if done.not_carried?.length}
                <div class="sd-heading">{t('Scripts not carried')}</div>
                <div class="sd-muted">{t("These Python Scripts' files aren't in it: their paths come from links, or nothing was there.")}</div>
                {#each done.not_carried as where, i (i)}<div translate="no">{where}</div>{/each}
            {/if}
        </div>
    {/if}
    {#snippet footer()}
        <div class="sd-actions">
            <Button onclick={() => { exported_open = false; sharing.exported = null; }}>{t('Done')}</Button>
        </div>
    {/snippet}
</Modal>

{#snippet export_options()}
    {#if sharing.exporting}
        <div class="sd sd--panel">
            <div class="sd-heading">{t('Export')}</div>
            {#if sharing.exporting.dirty}
                <div class="sd-note">{t('It has unsaved changes: the saved version is exported.')}</div>
            {/if}
            <div>{t('What it uses')}</div>
            <SegmentedControl
                compact
                options={[
                    { value: 'include', label: t('Include It') },
                    { value: 'local', label: t('Make Local') }
                ]}
                bind:value={links}
            />
            <div class="sd-muted">
                {links === 'include'
                    ? t('A package with the workflows and prompts it links, anything else it names (an agent, a widget), and their catalogues, so it still works after importing.')
                    : t('One workflow with linked groups and prompts copied in, so it stands alone.')}
            </div>
            {#if links === 'include'}
                {@render catalogues_tick()}
            {/if}
            <Checkbox compact label={t('Background pictures')} checked={export_backgrounds} onchange={(v) => (export_backgrounds = v)} />
            <div class="sd-muted">{t("Behind what it carries: an agent's chats, a dashboard and its area widgets.")}</div>
            <div class="sd-heading">{t('Signing and version')}</div>
            <SignWith bind:value={sign_with} />
            <ReleaseFields bind:version={release.version} bind:package_id={release.package_id} />
        </div>
    {/if}
{/snippet}

{#snippet catalogues_tick()}
    <Checkbox compact label={t("Include tools' catalogues")} checked={tool_catalogues} onchange={(v) => (tool_catalogues = v)} />
    <div class="sd-muted">{t("A tool entry naming a catalogue finds what's filed there where it's imported. Ticked, the workflows filed there go too, with what they use.")}</div>
{/snippet}

{#snippet workspace_options()}
    <div class="sd sd--panel">
        <div class="sd-heading">{t('Workspace')}</div>
        <div class="sd-muted">{t("The workspace's areas, without what each shows, and the workflows its node editors show, with what they use.")}</div>
        {@render catalogues_tick()}
        <Checkbox compact label={t('Background pictures')} checked={export_backgrounds} onchange={(v) => (export_backgrounds = v)} />
        <div class="sd-muted">{t("The workspace's areas' own, and what the workflows carry.")}</div>
        <SignWith bind:value={sign_with} />
    </div>
{/snippet}

{#snippet backup_options()}
    <div class="sd sd--panel">
        <div class="sd-heading">{t('Backup')}</div>
        <div class="sd-muted">{t("Everything you've made: workflows, agents, skills, prompts, dashboards, widgets, automations, task lists, catalogues and saved workspaces.")}</div>
        <Checkbox compact label={t('Chats')} checked={backup.chats} onchange={(v) => { backup.chats = v; }} />
        <Checkbox compact label={t('The database')} checked={backup.database} onchange={(v) => { backup.database = v; }} />
        <Checkbox compact label={t("The window's layout and Preferences")} checked={backup.layout} onchange={(v) => { backup.layout = v; }} />
        <Checkbox compact label={t('Background pictures')} checked={backup.backgrounds} onchange={(v) => { backup.backgrounds = v; }} />
        <div class="sd-muted">{t('Environment variables (they can hold keys), the files folder and the log are never in a backup.')}</div>
        <SignWith bind:value={sign_with} />
        <div class="sd-muted">{t('Signed with your own key, and that key trusted, a workflow can restore it with Import File.')}</div>

    </div>
{/snippet}

<style>

    .sd {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        font-size:      var(--font-size-sm);
    }

    .sd--panel { font-size: inherit; }

    .sd-heading {
        margin-top:  var(--space-2xs);
        font-weight: var(--font-weight-semibold);
    }

    .sd-muted { color: var(--colour-text-secondary); font-size: inherit; }

    .sd-print {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .sd-mono {
        flex:          1;
        min-width:     0;
        overflow-wrap: anywhere;
        font-family:   var(--font-family-mono);
        font-size:     var(--font-size-xs);
        color:         var(--colour-text-primary);
    }

    .sd-note { color: var(--colour-feedback-warning-text, var(--colour-feedback-warning)); }

    .sd-actions {
        display:         flex;
        width:           100%;
        align-items:     center;
        justify-content: flex-end;
        gap:             var(--space-xs);
    }

</style>
