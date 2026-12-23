<!-- New Host Nickname on Preferences › Connections › SSH Keys' host nicknames
     (docs/architecture/ssh-keys/hosts.md#host-nicknames), a card: one of the known hosts, the
     nickname to type after ssh and the user to sign in as. -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import FormActions from '#lib/components/FormActions.svelte';
    import Select from '#lib/components/Select.svelte';
    import StatusLine from '#lib/components/StatusLine.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { message } from '#lib/app/errors.ts';
    import { toast } from '#lib/state/toast.svelte.ts';
    import { addNickname, ssh } from './ssh.svelte.ts';

    interface Props {
        onclose: () => void;
    }

    let { onclose }: Props = $props();

    // Each known host once, by the name known_hosts gives it.
    const HOSTS = $derived.by(() => {
        const seen = new Map<string, { value: string; label: string }>();
        for (const h of ssh.hosts) if (!seen.has(h.name)) seen.set(h.name, { value: h.name, label: h.name });
        return [...seen.values()].sort((a, b) => a.label.localeCompare(b.label));
    });

    let chosen = $state('');
    let nickname = $state('');
    let user = $state('');
    let busy = $state(false);
    let error = $state('');

    const host = $derived(ssh.hosts.find((h) => h.name === chosen));
    const ready = $derived(!!host && !!nickname.trim() && !busy);

    const keep = (e: KeyboardEvent) => e.stopPropagation();

    async function add(): Promise<void> {
        if (!host) return;
        busy = true;
        error = '';
        try {
            const done = await addNickname(nickname.trim(), host.host, host.port, user.trim());
            toast.success(done.new ? rpt('ssh {nickname} now reaches {target}', { nickname: done.nickname, target: done.target }) : rpt('{nickname} was a nickname for {target} already', { nickname: done.nickname, target: done.target }));
            onclose();
        } catch (err) {
            error = message(err);
        } finally {
            busy = false;
        }
    }

</script>

<StatusLine role="group" aria-label={t('New host nickname')} title={t('New host nickname')} icon="lucide:tag">
    <div class="nf">
        <div>{t('A short name for a known host, so ssh nickname works as ssh user@host does in the Terminal, Run Command, Python Script and Git.')}</div>
        {#if HOSTS.length}
            <div class="nf-fields">
                <div class="nf-host"><Select label={t('Known host')} placeholder={t('Choose a host')} options={HOSTS} bind:value={chosen} /></div>
                <div class="nf-name"><TextField label={t('Nickname')} placeholder={t('work')} bind:value={nickname} onkeydown={(e) => { keep(e); if (e.key === 'Enter' && ready) void add(); }} /></div>
                <div class="nf-name"><TextField label={t('User')} placeholder={t('deploy')} bind:value={user} onkeydown={keep} /></div>
            </div>
            <FieldHint>{tip("Letters, digits, dots, _ and -. Leave User empty for ssh's own.")}</FieldHint>
        {:else}
            <FieldHint>{t('Add the host to the known hosts above first.')}</FieldHint>
        {/if}
        {#if error}<FieldHint variant="error">{error}</FieldHint>{/if}
        <FormActions>
            <Button variant="ghost" onclick={onclose}>{t('Cancel')}</Button>
            <Button icon="lucide:tag" loading={busy} disabled={!ready} onclick={add}>{t('Add')}</Button>
        </FormActions>
    </div>
</StatusLine>

<style>

    .nf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        color:          var(--colour-text-primary);
    }

    .nf-fields {
        display:     flex;
        align-items: flex-end;
        flex-wrap:   wrap;
        gap:         var(--space-sm);
    }

    .nf-host { flex: 0 1 20rem; min-width: 12rem; }
    .nf-name { width: 12rem; }

</style>
