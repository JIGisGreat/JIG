<!-- Add Host and Paste Lines on Preferences › Connections › SSH Keys' known hosts
     (docs/architecture/ssh-keys/hosts.md#known-hosts), a card each. Add Host scans a host and shows
     each key it offers, its type, fingerprint and whether it's new, kept or changed; the new ones
     are ticked to trust once checked with the host's owner, and a changed one is warned of, never
     trusted over the kept one. Paste Lines trusts known_hosts lines as given. -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Badge from '#lib/components/Badge.svelte';
    import Button from '#lib/components/Button.svelte';
    import Callout from '#lib/components/Callout.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import FormActions from '#lib/components/FormActions.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import StatusLine from '#lib/components/StatusLine.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { ApiError, message } from '#lib/app/errors.ts';
    import { toast } from '#lib/state/toast.svelte.ts';
    import PrefFields from './PrefFields.svelte';
    import { addHost, hostKeyType, importHosts, scanHost, type Scan } from './ssh.svelte.ts';

    interface Props {
        mode:    'scan' | 'paste';
        onclose: () => void;
    }

    let { mode, onclose }: Props = $props();

    let host = $state('');
    let port = $state(22);
    let lines = $state('');
    let scan = $state<Scan | null>(null);
    let ticked = $state<Record<string, boolean>>({});
    let busy = $state(false);
    let error = $state('');
    // The engine's refusal of a changed key, said as the warning it is.
    let changed = $state('');

    const chosen = $derived(scan ? scan.keys.filter((k) => k.status === 'new' && ticked[k.fingerprint]).map((k) => k.fingerprint) : []);

    const STATUS = {
        new:     { label: () => t('New'), colour: 'info' },
        kept:    { label: () => t('Trusted'), colour: 'success' },
        changed: { label: () => t('Changed'), colour: 'warning' }
    } as const;

    const keep = (e: KeyboardEvent) => e.stopPropagation();

    function failed(err: unknown): void {
        if (err instanceof ApiError && err.code === 'host_key_changed') changed = err.message;
        else error = message(err);
    }

    async function run(work: () => Promise<void>): Promise<void> {
        busy = true;
        error = '';
        changed = '';
        try {
            await work();
        } catch (err) {
            failed(err);
        } finally {
            busy = false;
        }
    }

    const doScan = () => run(async () => {
        scan = null;
        scan = await scanHost(host.trim(), port);
        ticked = {};
    });

    const add = () => run(async () => {
        if (!scan) return;
        const n = await addHost(scan.host, scan.port, chosen);
        toast.success(rpt(['Trusted {n} key of {host}', 'Trusted {n} keys of {host}'], { n, host: scan.name }));
        onclose();
    });

    const paste = () => run(async () => {
        const n = await importHosts(lines);
        toast.success(rpt(['Trusted {n} host key', 'Trusted {n} host keys'], { n }));
        onclose();
    });

</script>

<StatusLine role="group" aria-label={mode === 'scan' ? t('Add host') : t('Paste lines')} title={mode === 'scan' ? t('Add host') : t('Paste lines')} icon={mode === 'scan' ? 'lucide:server' : 'lucide:clipboard-paste'}>
    <div class="ah">
        {#if mode === 'scan'}
            <div>{t("Scan asks the host for its keys; nothing is trusted until you tick a key whose fingerprint you've checked with the host's owner and press Add.")}</div>
            <div class="ah-target">
                <TextField label={t('Host')} placeholder={t('github.com')} bind:value={host} onkeydown={(e) => { keep(e); if (e.key === 'Enter' && host.trim()) void doScan(); }} />
                <div class="ah-port"><NumberField label={t('Port')} integer min={1} max={65535} value={port} onchange={(v) => (port = v)} /></div>
                <Button variant="outline" icon="lucide:radar" loading={busy && !scan} disabled={!host.trim()} onclick={doScan}>{t('Scan')}</Button>
            </div>
            {#if scan}
                {#if scan.changed}
                    <Callout variant="warning" title={t('{host} has changed its key', { host: scan.name })} description={tip("It may have been set up again, or someone may be in the way. Check with the host's owner before trusting it; to trust the new key, remove the kept one first.")} />
                {/if}
                <div class="ah-keys" role="list" aria-label={t('Keys offered')}>
                    {#each scan.keys as k (k.fingerprint)}
                        <div class="ah-key" role="listitem">
                            <Checkbox aria_label={t('Trust {fingerprint}', { fingerprint: k.fingerprint })} checked={k.status === 'kept' || !!ticked[k.fingerprint]} disabled={k.status !== 'new'} onchange={(on) => (ticked[k.fingerprint] = on)} />
                            <div class="ah-type">{hostKeyType(k.type)}</div>
                            <div class="ah-fp" translate="no" data-tooltip={k.status === 'changed' ? tip('Trusted now: {fingerprint}', { fingerprint: k.kept_fingerprint }) : undefined}>{k.fingerprint}</div>
                            <Badge text={STATUS[k.status].label()} colour={STATUS[k.status].colour} />
                        </div>
                    {/each}
                </div>
            {/if}
        {:else}
            <div>{t('Lines as ssh-keyscan writes them, or from a known_hosts file: a host (several with commas, [host]:port for another port), a key type and the key. Every line is checked before any is trusted.')}</div>
            <PrefFields wide>
                <TextArea label={t('known_hosts lines')} placeholder={t('github.com ssh-ed25519 AAAAC3Nza…')} rows={5} bind:value={lines} onkeydown={keep} />
            </PrefFields>
        {/if}
        {#if changed}<Callout variant="warning" title={t('The host key has changed')} description={changed} />{/if}
        {#if error}<FieldHint variant="error">{error}</FieldHint>{/if}
        <FormActions>
            <Button variant="ghost" onclick={onclose}>{t('Cancel')}</Button>
            {#if mode === 'scan'}
                <Button icon="lucide:shield-check" loading={busy && !!scan} disabled={!chosen.length} onclick={add}>{t('Add')}</Button>
            {:else}
                <Button icon="lucide:shield-check" loading={busy} disabled={!lines.trim()} onclick={paste}>{t('Import')}</Button>
            {/if}
        </FormActions>
    </div>
</StatusLine>

<style>

    .ah {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        color:          var(--colour-text-primary);
    }

    .ah-target {
        display:     flex;
        align-items: flex-end;
        flex-wrap:   wrap;
        gap:         var(--space-sm);
    }

    .ah-target > :global(:first-child) { flex: 0 1 20rem; }
    .ah-port { width: 6rem; }

    .ah-keys {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .ah-key {
        display:     flex;
        align-items: center;
        flex-wrap:   wrap;
        gap:         var(--space-sm);
    }

    .ah-type { min-width: 7rem; }

    .ah-fp {
        font-family: var(--font-family-mono);
        word-break:  break-all;
        color:       var(--colour-text-secondary);
    }

</style>
