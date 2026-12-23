<!-- Preferences › Connections › SSH Keys' host nicknames
     (docs/architecture/ssh-keys/hosts.md#host-nicknames): a short name for a known host, so `ssh
     nickname` reaches `user@host` in the programs JIG starts. A row for each (nickname, what it
     stands for, when it was added), each removed alone; one whose host is no longer a known host
     says so. New Host Nickname… opens a card (SshNicknameForm). -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import Badge from '#lib/components/Badge.svelte';
    import Button from '#lib/components/Button.svelte';
    import type { TableColumn } from '#lib/components/Table.svelte';
    import { report } from '#lib/app/engine.svelte.ts';
    import { message } from '#lib/app/errors.ts';
    import { exact, relative } from '#lib/app/when.ts';
    import PrefSection from './PrefSection.svelte';
    import PrefTable from './PrefTable.svelte';
    import SshNicknameForm from './SshNicknameForm.svelte';
    import { loadKnownHosts, loadNicknames, removeNickname, ssh, type HostNickname } from './ssh.svelte.ts';

    let adding = $state(false);

    // Followed by the engine's announcements once read, so read only the first time.
    onMount(() => {
        if (!ssh.nicknames_loaded) void loadNicknames();
        if (!ssh.hosts_loaded) void loadKnownHosts();
    });

    const columns: TableColumn[] = $derived([
        { key: 'nickname', label: t('Nickname'), width: '10rem' },
        { key: 'target', label: t('Stands for') },
        { key: 'added', label: t('Added'), width: '8rem' },
        { key: 'actions', label: '', width: '3rem', align: 'right' }
    ]);

    const rows = $derived(ssh.nicknames.toSorted((a, b) => a.nickname.localeCompare(b.nickname)));

    async function remove(n: HostNickname): Promise<void> {
        try {
            await removeNickname(n.nickname);
        } catch (err) {
            report('error', rpt("Couldn't remove the nickname {nickname}: {error}", { nickname: n.nickname, error: message(err) }));
        }
    }

</script>

<PrefSection id="host-nicknames" title={t('Host nicknames')} description={tip('Short names for known hosts: ssh work reaches deploy@build.example.org in the Terminal, Run Command, Python Script and Git. JIG keeps them in an SSH config of its own; your ~/.ssh/config is left as it is. A Terminal opened before your first nickname needs opening again.')}>
    {#snippet actions()}
        <Button size="sm" variant="ghost" icon="lucide:tag" onclick={() => (adding = true)}>{t('New Host Nickname…')}</Button>
    {/snippet}

    {#if adding}
        <SshNicknameForm onclose={() => (adding = false)} />
    {/if}

    {#if rows.length}
        <PrefTable {columns} rows={rows as unknown as Record<string, unknown>[]} row_key="nickname" hoverable={false}>
            {#snippet cell(col, r)}
                {@const n = r as unknown as HostNickname}
                {#if col.key === 'nickname'}
                    <div class="hn-name" translate="no">{n.nickname}</div>
                {:else if col.key === 'target'}
                    <div class="hn-target">
                        <span translate="no">{n.target}</span>
                        {#if !n.known}<Badge text={t('Not a known host')} colour="warning" />{/if}
                    </div>
                {:else if col.key === 'added'}
                    {@const at = Date.parse(n.added) / 1000}
                    <div data-tooltip={n.added ? exact(at) : undefined}>{n.added ? relative(at) : '—'}</div>
                {:else}
                    <div class="hn-actions">
                        <Button size="xs" variant="ghost" icon="lucide:trash-2" tooltip={tip('Remove Nickname')} aria_label={t('Remove the nickname {nickname}', { nickname: n.nickname })} onclick={() => void remove(n)} />
                    </div>
                {/if}
            {/snippet}
        </PrefTable>
    {:else}
        <div class="hn-empty">{t('No host nicknames yet.')}</div>
    {/if}
</PrefSection>

<style>

    .hn-name {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        font-family:   var(--font-family-mono);
    }

    .hn-target {
        display:     flex;
        align-items: center;
        flex-wrap:   wrap;
        gap:         var(--space-xs);
    }

    .hn-actions {
        display:         flex;
        justify-content: flex-end;
    }

    .hn-empty { color: var(--colour-text-secondary); }

</style>
