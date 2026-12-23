<!-- Preferences › Connections › MCP › MCP Server (docs/ai/mcp/jig-as-a-server.md): JIG offering its own tools to
     other MCP clients, such as Claude Code. A switch turns it on, the tool picker chooses what's
     offered, and the address and a client's settings are given to copy, with a token made here
     filled in. Each call is asked about as an agent's is, in Notifications. -->
<script lang="ts">

    import { onMount } from 'svelte';
    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { account } from '#lib/app/account/account.svelte.ts';
    import AccountChange from '#lib/app/account/AccountChange.svelte';
    import { message } from '#lib/app/errors.ts';
    import ToolPicker from '#lib/editors/chat/ToolPicker.svelte';
    import { toast } from '#lib/state/toast.svelte.ts';
    import { copyText } from '#lib/utils/clipboard.ts';
    import PrefFields from './PrefFields.svelte';
    import PrefSection from './PrefSection.svelte';
    import PrefSub from './PrefSub.svelte';
    import { address, changeOffer, clientSettings, loadOffer, offer } from './mcp-server.svelte.ts';
    import { makeToken } from './sign-ins.svelte.ts';

    onMount(() => void loadOffer());

    let name = $state('Claude Code');
    let made = $state<string | null>(null);
    // While the password and a code are asked for, as making a token asks.
    let asking = $state(false);

    // Until one's made here, a placeholder the user puts theirs in place of.
    const settings = $derived(clientSettings(made ?? (account.authentication ? 'YOUR_TOKEN' : 'NOT_NEEDED')));

    function make(): void {
        asking = true;
    }

    /** Given the password and a code: its errors are the dialog's, to try again. */
    async function confirmed(password: string, code: string): Promise<void> {
        made = await makeToken(name.trim(), password, code);
    }

    async function copy(text: string): Promise<void> {
        try {
            await copyText(text);
            toast.success(rpt('Copied'));
        } catch (err) {
            toast.error(rpt("Couldn't copy it: {error}", { error: message(err) }));
        }
    }

</script>

<PrefSection id="mcp-server"
    title={t('MCP Server')}
    description={tip("JIG's own tools, offered to other MCP clients such as Claude Code. Off until turned on, and only what's picked here. A call that changes things waits for you to allow it in Notifications.")}
>
    <PrefFields wide>
        <Switch label={t('Offer Tools over MCP')} checked={offer.on} disabled={!offer.loaded} onchange={(on) => void changeOffer({ on })} />
    </PrefFields>

    <PrefSub title={t('Tools Offered')}>
        <ToolPicker value={offer.tools} onchange={(tools) => void changeOffer({ tools })} />
    </PrefSub>

    <PrefSub title={t('Connecting a Client')}>
        <PrefFields wide>
            <div class="ms-line">
                <div class="ms-label">{t('Address')}</div>
                <code class="ms-mono" translate="no">{address()}</code>
                <Button size="xs" variant="ghost" icon="lucide:copy" aria_label={t('Copy the address')} tooltip={tip('Copy')} onclick={() => copy(address())} />
            </div>
            {#if account.authentication}
                <div class="ms-token">
                    <div class="ms-name">
                        <TextField label={t('Token for')} bind:value={name} onkeydown={(e) => e.stopPropagation()} />
                    </div>
                    <Button size="sm" icon="lucide:key-round" disabled={!name.trim()} onclick={make}>{t('Make Token')}</Button>
                </div>
                <FieldHint>{made ? t("Filled in below. Copy it now: it isn't shown again.") : t('A client signs in with an API token, sent as Authorization: Bearer. Make one here, or in Account › API tokens, where it can be revoked.')}</FieldHint>
            {:else}
                <FieldHint variant="warning">{t('Sign-in is off, so a client needs no token: anyone who reaches JIG can use what it offers.')}</FieldHint>
            {/if}
            <div class="ms-snippet">
                <div class="ms-label">{t('Claude Code')}</div>
                <pre class="ms-code" translate="no">{settings.command}</pre>
                <Button size="xs" variant="outline" icon="lucide:copy" onclick={() => copy(settings.command)}>{t('Copy')}</Button>
            </div>
            <div class="ms-snippet">
                <div class="ms-label">{t('Other clients (JSON)')}</div>
                <pre class="ms-code" translate="no">{settings.json}</pre>
                <Button size="xs" variant="outline" icon="lucide:copy" onclick={() => copy(settings.json)}>{t('Copy')}</Button>
            </div>
        </PrefFields>
    </PrefSub>
</PrefSection>

<AccountChange change={asking ? 'token' : null} confirm={confirmed} onclose={() => (asking = false)} />

<style>

    .ms-line {
        display:     flex;
        align-items: center;
        gap:         var(--space-sm);
    }

    .ms-label {
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
    }

    .ms-mono {
        font-family: var(--font-family-mono, monospace);
        word-break:  break-all;
        user-select: all;
    }

    .ms-token {
        display:     flex;
        align-items: flex-end;
        gap:         var(--space-sm);
    }

    .ms-name { width: 20rem; }

    .ms-snippet {
        display:        flex;
        flex-direction: column;
        align-items:    flex-start;
        gap:            var(--space-xs);
    }

    .ms-code {
        width:         100%;
        margin:        0;
        padding:       var(--space-sm);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-sm);
        background:    var(--colour-bg-subtle);
        font-family:   var(--font-family-mono, monospace);
        font-size:     var(--font-size-sm);
        white-space:   pre-wrap;
        word-break:    break-all;
        user-select:   all;
    }

</style>
