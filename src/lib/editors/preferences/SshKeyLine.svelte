<!-- One SSH key on Preferences › Connections › SSH Keys (docs/architecture/ssh-keys/README.md): a
     status line, locked, lent or not lent, Replaced and Due badges, its type, fingerprint, age and
     hosts, and Copy Public Key, Install on Host, Rotate, Edit and Delete. Edit opens its name,
     comment, hosts and Rotate After under the line, Install on Host its form (SshInstallForm). -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Badge from '#lib/components/Badge.svelte';
    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import FormActions from '#lib/components/FormActions.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import StatusLine, { type LineDetail, type LineStatus } from '#lib/components/StatusLine.svelte';
    import TagInput from '#lib/components/TagInput.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { report } from '#lib/app/engine.svelte.ts';
    import { message } from '#lib/app/errors.ts';
    import { exact, relative } from '#lib/app/when.ts';
    import { toast } from '#lib/state/toast.svelte.ts';
    import { copyText } from '#lib/utils/clipboard.ts';
    import PrefFields from './PrefFields.svelte';
    import SshInstallForm from './SshInstallForm.svelte';
    import { deleteKey, editKey, keyType, rotateKey, shortFingerprint, ssh, type SshKey } from './ssh.svelte.ts';

    interface Props {
        key:  SshKey;
        /** JIG's agent lends it. */
        lent: boolean;
    }

    let { key, lent }: Props = $props();

    // What's open under the line: its fields, or Install on Host.
    let open = $state<'edit' | 'install' | null>(null);
    const editing = $derived(open === 'edit');
    let deleting = $state(false);
    let rotating = $state(false);
    let busy = $state(false);
    let error = $state('');
    let draft = $state({ name: '', comment: '', hosts: [] as string[], rotate: 0 });

    const look = $derived.by((): { status: LineStatus; icon: string; said: string } => {
        if (key.locked) return { status: 'warning', icon: 'lucide:lock', said: t('Locked until someone signs in') };
        if (lent) return { status: 'success', icon: 'lucide:key-round', said: t('Lent to the programs JIG starts') };
        return { status: 'none', icon: 'lucide:key-round', said: t('Not lent') };
    });

    const made = $derived(Date.parse(key.created) / 1000);
    const details = $derived<LineDetail[]>([
        keyType(key),
        { text: shortFingerprint(key.fingerprint), tooltip: key.fingerprint, mono: true },
        { text: t('Made {when}', { when: relative(made) }), tooltip: exact(made) },
        key.hosts.length ? { text: key.hosts.join(', '), tooltip: key.hosts.join(', ') } : t('Any host')
    ]);

    function edit(): void {
        draft = { name: key.name, comment: key.comment, hosts: [...key.hosts], rotate: key.rotate_after ?? 0 };
        error = '';
        open = 'edit';
    }

    async function save(): Promise<void> {
        busy = true;
        error = '';
        try {
            await editKey(key.id, { name: draft.name.trim(), comment: draft.comment.trim(), hosts: draft.hosts, rotate_after: draft.rotate > 0 ? draft.rotate : null });
            open = null;
        } catch (err) {
            error = message(err);
        } finally {
            busy = false;
        }
    }

    async function copy(): Promise<void> {
        try {
            await copyText(key.public_key);
            toast.success(rpt('Copied the public key of “{name}”', { name: key.name }));
        } catch (err) {
            toast.error(rpt("Couldn't copy the public key: {error}", { error: message(err) }));
        }
    }

    const replaced = $derived(key.state === 'replaced');
    const replacement = $derived(replaced ? ssh.keys.find((k) => k.id === key.replaced_by) : undefined);
    const due_at = $derived(key.due_at ? Date.parse(key.due_at) / 1000 : 0);

    async function rotate(): Promise<void> {
        try {
            await rotateKey(key.id);
            toast.success(rpt('Rotated “{name}”: install the new key wherever the old one is trusted, then delete the old one', { name: key.name }));
        } catch (err) {
            report('error', rpt("Couldn't rotate the SSH key “{name}”: {error}", { name: key.name, error: message(err) }));
        }
    }

    async function remove(): Promise<void> {
        try {
            await deleteKey(key.id);
        } catch (err) {
            report('error', rpt("Couldn't delete the SSH key “{name}”: {error}", { name: key.name, error: message(err) }));
        }
    }

</script>

<!-- Its fields under the line only while it's edited: an empty body would still take room. -->
<StatusLine role="group" aria-label={key.name} title={key.name} status={look.status} icon={look.icon} said={look.said} {details} badges={replaced || key.due ? badges : undefined} {actions} children={open === 'edit' ? fields : open === 'install' ? install : undefined} />

{#snippet badges()}
    {#if replaced}
        <div data-tooltip={replacement ? tip('Replaced by the key made {when}: kept and lent until it is deleted', { when: relative(Date.parse(replacement.created) / 1000) }) : tip('Replaced: kept and lent until it is deleted')}><Badge text={t('Replaced')} colour="neutral" /></div>
    {:else if key.due}
        <div data-tooltip={tip('Due to be rotated since {when}', { when: exact(due_at) })}><Badge text={t('Due', null, 'rotation')} colour="warning" /></div>
    {/if}
{/snippet}

{#snippet install()}
    <SshInstallForm {key} onclose={() => (open = null)} />
{/snippet}

{#snippet actions()}
    <Button size="sm" variant="ghost" icon="lucide:copy" tooltip={tip('Copy Public Key')} aria_label={t('Copy Public Key of {name}', { name: key.name })} onclick={copy} />
    <Button size="sm" variant="ghost" icon="lucide:server" tooltip={tip('Install on Host or Remove from Host')} aria_label={t('Install {name} on Host', { name: key.name })} onclick={() => (open = open === 'install' ? null : 'install')} />
    <Button size="sm" variant="ghost" icon="lucide:refresh-cw" disabled={replaced || key.locked} tooltip={replaced ? tip('Replaced already: rotate its replacement') : key.locked ? tip('Locked until someone signs in') : tip('Rotate')} aria_label={t('Rotate {name}', { name: key.name })} onclick={() => (rotating = true)} />
    <Button size="sm" variant="ghost" icon="lucide:pencil" tooltip={tip('Edit')} aria_label={t('Edit {name}', { name: key.name })} onclick={() => (editing ? (open = null) : edit())} />
    <Button size="sm" variant="ghost" icon="lucide:trash-2" tooltip={tip('Delete')} aria_label={t('Delete {name}', { name: key.name })} onclick={() => (deleting = true)} />
{/snippet}

{#snippet fields()}
    <div class="kl-edit">
        <PrefFields>
            <TextField label={t('Name')} bind:value={draft.name} onkeydown={(e) => e.stopPropagation()} />
            <TextField label={t('Comment')} placeholder={t('me@laptop')} bind:value={draft.comment} onkeydown={(e) => e.stopPropagation()} />
            <FieldHint>{tip('The end of its public line, which servers show beside it.')}</FieldHint>
            <TagInput label={t('Hosts')} placeholder={t('github.com, *.example.org')} bind:value={draft.hosts} />
            <FieldHint>{tip('Git to one of these hosts uses only this key; none is any host, and ! leaves one out.')}</FieldHint>
            <NumberField label={t('Rotate after (days)')} integer min={0} value={draft.rotate} onchange={(v) => (draft.rotate = v)} />
            <FieldHint>{tip('Days after it was made that it should be replaced; 0 for never.')}</FieldHint>
            {#if error}<FieldHint variant="error">{error}</FieldHint>{/if}
        </PrefFields>
        <FormActions>
            <Button variant="ghost" onclick={() => (open = null)}>{t('Cancel')}</Button>
            <Button icon="lucide:check" loading={busy} disabled={!draft.name.trim()} onclick={save}>{t('Save')}</Button>
        </FormActions>
    </div>
{/snippet}

{#if rotating}
    <ConfirmDialog
        open
        title={t('Rotate “{name}”?', { name: key.name })}
        description={key.type === 'ecdsa'
            ? tip("A new Ed25519 key takes its name, hosts and Rotate After, since JIG doesn't make ECDSA keys. This one stays, marked Replaced and still lent, until you delete it: install the new key wherever this one is trusted first, then remove this one there.")
            : tip('A new {type} key takes its name, hosts and Rotate After. This one stays, marked Replaced and still lent, until you delete it: install the new key wherever this one is trusted first, then remove this one there.', { type: keyType(key) })}
        confirm_label={t('Rotate')}
        onconfirm={() => { rotating = false; void rotate(); }}
        oncancel={() => (rotating = false)}
        onclose={() => (rotating = false)}
    />
{/if}

{#if deleting}
    <ConfirmDialog
        open
        variant="danger"
        title={t('Delete “{name}”?', { name: key.name })}
        description={tip("Servers and Git hosts that trust it stop accepting it from JIG. Its private half is kept nowhere else, so this can't be undone: a new key would have to be made and given to them.")}
        confirm_label={t('Delete')}
        onconfirm={() => { deleting = false; void remove(); }}
        oncancel={() => (deleting = false)}
        onclose={() => (deleting = false)}
    />
{/if}

<style>

    .kl-edit {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        color:          var(--colour-text-primary);
    }

</style>
