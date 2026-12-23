<!-- Preferences › Connections › SSH Keys' keys (docs/architecture/ssh-keys/README.md): JIG's agent
     as a status line (lending, not running, or why it can't), then each key as one (SshKeyLine).
     New Key… and Import Key… in the panel's header open a card for it (SshKeyForm), and a key kept
     shows its public half, ready to copy. While the secrets are locked none is made or imported. -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Callout from '#lib/components/Callout.svelte';
    import FormActions from '#lib/components/FormActions.svelte';
    import StatusLine, { type LineStatus } from '#lib/components/StatusLine.svelte';
    import { account } from '#lib/app/account/account.svelte.ts';
    import { message } from '#lib/app/errors.ts';
    import { toast } from '#lib/state/toast.svelte.ts';
    import { copyText } from '#lib/utils/clipboard.ts';
    import PrefSection, { usePanels } from './PrefSection.svelte';
    import SshKeyForm from './SshKeyForm.svelte';
    import SshKeyLine from './SshKeyLine.svelte';
    import { agentWhy, loadSshKeys, ssh, type SshKey } from './ssh.svelte.ts';

    const panels = usePanels();

    let adding = $state<'new' | 'import' | null>(null);
    let made = $state<SshKey | null>(null);

    onMount(() => void loadSshKeys());

    // Unlocked by signing in here or elsewhere: the keys and the agent are read again.
    let was_locked: boolean | null = null;
    $effect(() => {
        const locked = account.locked;
        if (was_locked !== null && was_locked !== locked) void loadSshKeys();
        was_locked = locked;
    });

    const lent = $derived(new Set(ssh.agent?.lent ?? []));

    const agent = $derived.by((): { status: LineStatus; icon: string; said: string; detail: string; why: string } => {
        const why = agentWhy(ssh.agent);
        if (account.locked) return { status: 'warning', icon: 'lucide:lock', said: t('Locked'), detail: t('Locked until someone signs in'), why: '' };
        if (why) return { status: 'warning', icon: 'lucide:key-round', said: t('Not lending keys'), detail: t('Not lending keys'), why };
        if (ssh.agent?.running) {
            const n = ssh.agent.lent.length;
            return { status: 'success', icon: 'lucide:key-round', said: t('Running'), detail: t(['Lending {n} key', 'Lending {n} keys'], { n }), why: '' };
        }
        return { status: 'none', icon: 'lucide:key-round', said: t('Not running'), detail: t("Not running: it starts once there's a key to lend"), why: '' };
    });

    function kept(key: SshKey): void {
        made = key;
        adding = null;
    }

    async function copy(): Promise<void> {
        if (!made) return;
        try {
            await copyText(made.public_key);
            toast.success(rpt('Copied the public key of “{name}”', { name: made.name }));
        } catch (err) {
            toast.error(rpt("Couldn't copy the public key: {error}", { error: message(err) }));
        }
    }

</script>

<PrefSection id="ssh-keys" title={t('SSH keys')} description={tip("Kept sealed with the secrets and lent to the programs JIG starts, so Git over SSH works without a key folder. A key's private half never leaves JIG: one wanted elsewhere too is made there and imported here.")}>
    {#snippet actions()}
        <Button size="sm" variant="ghost" icon="lucide:plus" disabled={account.locked} onclick={() => { adding = 'new'; made = null; }}>{t('New Key…')}</Button>
        <Button size="sm" variant="ghost" icon="lucide:file-down" disabled={account.locked} onclick={() => { adding = 'import'; made = null; }}>{t('Import Key…')}</Button>
    {/snippet}

    <div class="sk-lines">
        <StatusLine role="group" aria-label={t('SSH agent')} title={t('SSH agent')} status={agent.status} icon={agent.icon} said={agent.said} details={[agent.detail]}>
            {#if account.locked}
                <div>
                    {#each t.parts("Keys can't be made, imported or lent until the secrets are unlocked, in {where}.", { where: t('Account › Secrets') }) as part, i (i)}{#if typeof part === 'string'}{part}{:else}<button type="button" class="sk-link" onclick={() => panels?.go('account/secrets')}>{part.value}</button>{/if}{/each}
                </div>
            {:else if agent.why}
                <div class="sk-why">{agent.why}</div>
            {/if}
            <div>{t('Git, Run Command, Python Script and the Terminal sign with the keys through it, without reading them. A Terminal opened before sign-in gets them when it is opened again.')}</div>
        </StatusLine>

        {#if adding}
            <SshKeyForm mode={adding} onmade={kept} oncancel={() => (adding = null)} />
        {/if}

        {#if made}
            <Callout variant="success" title={t('Kept “{name}”', { name: made.name })} description={tip("Add its public key to the server's ~/.ssh/authorized_keys, or to your account's SSH keys on the Git host.")} />
            <div class="sk-made">
                <code class="sk-public" translate="no">{made.public_key}</code>
                <FormActions align="start">
                    <Button size="xs" variant="outline" icon="lucide:copy" onclick={copy}>{t('Copy')}</Button>
                    <Button size="xs" variant="ghost" onclick={() => (made = null)}>{t('Done')}</Button>
                </FormActions>
            </div>
        {/if}

        {#each ssh.keys as key (key.id)}
            <SshKeyLine {key} lent={lent.has(key.id)} />
        {:else}
            {#if ssh.loaded}<div class="sk-empty">{ssh.error ?? t('No SSH keys yet.')}</div>{/if}
        {/each}
    </div>
</PrefSection>

<style>

    .sk-lines {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .sk-why { color: var(--colour-feedback-warning-text); }

    .sk-link {
        all:             unset;
        color:           var(--colour-text-link);
        text-decoration: underline;
        cursor:          pointer;
    }

    .sk-link:hover         { color: var(--colour-text-link-hover); }
    .sk-link:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .sk-made {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .sk-public {
        font-family: var(--font-family-mono);
        word-break:  break-all;
        user-select: all;
    }

    .sk-empty { color: var(--colour-text-secondary); }

</style>
