<!-- Preferences › Connections › Accounts (docs/communication/accounts.md#preferences--connections--accounts): the user's
     accounts on other services, a card each as Connections' are (ConnectionsSection), whose header
     (name, kind, what it's for, its state) opens on its settings. Add Account takes the email
     address and the kind, finds the servers, and opens on what it couldn't fill. A password or
     client secret is set as its environment variable, never saved here; Sign In opens the
     service's consent page in a new tab. Mail's servers are URLs whose scheme says how TLS starts
     (docs/communication/mail/servers-and-syncing.md#accounts-and-servers). Its calendars found on
     the server are switched on or off in JIG (AccountCalendars). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount, tick } from 'svelte';
    import { listOf } from '#lib/utils/list.ts';
    import Accordion from '#lib/components/Accordion.svelte';
    import Badge from '#lib/components/Badge.svelte';
    import Button from '#lib/components/Button.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import AccountCalendars from './AccountCalendars.svelte';
    import PrefFields from './PrefFields.svelte';
    import PrefSection from './PrefSection.svelte';
    import {
        accounts, addAccount, callback, changeAccount, loadAccounts, removeAccount, signIn, testAccount,
        type Account, type AccountChanges, type AccountTest
    } from './accounts.svelte.ts';
    import { loadEnvironment, setVariable } from './environment.svelte.ts';

    // The cards open, by id.
    let open = $state<Record<string, boolean>>({});
    // The last test of each account, until it's changed.
    let tests = $state<Record<string, { busy: boolean } & Partial<AccountTest>>>({});
    // The email address a new account is added with.
    let email = $state('');

    onMount(() => {
        void loadAccounts();
        void loadEnvironment();
    });

    const field = (a: Account, name: string) => `ac-${a.id}-${name}`;
    const kindOf = (a: Account) => accounts.kinds.find((k) => k.kind === a.kind);

    const USES: Record<string, () => string> = {
        calendars: () => t('Calendars'),
        contacts: () => t('Contacts'),
        mail: () => t('Mail')
    };

    // What it says beside its name: the last test's outcome, or what it still needs.
    function status(a: Account): { text: string; colour: 'success' | 'error' | 'warning' } | null {
        const test = tests[a.id];
        if (test?.ok === true) return { text: t('Connected'), colour: 'success' };
        if (test?.ok === false) return { text: t('Failed'), colour: 'error' };
        if (a.status === 'needs_sign_in') return { text: t('Needs Sign-in'), colour: 'warning' };
        if (a.status === 'no_password') return { text: t('No password'), colour: 'warning' };
        return null;
    }

    // The field a new account still needs: its client id, its password, or a server's address.
    function needed(a: Account): string {
        if (a.oauth) return a.client_id ? 'name' : 'client-id';
        if (a.uses.includes('calendars') && !a.caldav) return 'caldav';
        if (a.uses.includes('contacts') && !a.carddav) return 'carddav';
        if (a.uses.includes('mail') && !a.jmap && !a.imap) return 'imap';
        if (a.uses.includes('mail') && !a.jmap && !a.smtp) return 'smtp';
        return 'password';
    }

    async function add(kind: string) {
        const made = await addAccount(kind, email.trim());
        if (!made) return;
        email = '';
        open[made.id] = true;
        await tick();
        const el = document.getElementById(field(made, needed(made)));
        el?.scrollIntoView({ block: 'nearest' });
        el?.focus();
    }

    async function change(a: Account, changes: AccountChanges) {
        delete tests[a.id];
        await changeAccount(a.id, changes);
    }

    function toggleUse(a: Account, use: string, on: boolean) {
        void change(a, { uses: on ? [...a.uses, use] : a.uses.filter((u) => u !== use) });
    }

    async function remove(a: Account) {
        delete tests[a.id];
        delete open[a.id];
        await removeAccount(a.id);
    }

    async function check(a: Account) {
        tests[a.id] = { busy: true };
        tests[a.id] = { busy: false, ...(await testAccount(a.id)) };
    }

    // A secret goes to its variable and leaves the field.
    async function setSecret(a: Account, variable: string, el: HTMLInputElement) {
        const value = el.value;
        if (!variable || !value) return;
        el.value = '';
        delete tests[a.id];
        await setVariable(variable, value);
    }

    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

</script>

{#snippet secret(a: Account, id: string, label: string, variable: string, set: boolean)}
    <TextField
        id={field(a, id)}
        {label}
        type="password"
        placeholder={set ? t('Set: type to replace it') : t('Not set')}
        value=""
        onchange={(e) => void setSecret(a, variable, e.currentTarget as HTMLInputElement)}
        onkeydown={stop}
    />
    <FieldHint variant={set ? undefined : 'warning'}>{t('Saved as the environment variable {name}.', { name: variable })}</FieldHint>
{/snippet}

<PrefSection id="accounts"
    title={t('Accounts')}
    description={tip("Your accounts on other services, which JIG reaches calendars, contacts and mail through. Open one for its settings. A password is kept as an environment variable (see Environment), never in a workflow or the log.")}
>
    {#if accounts.error}
        <div class="ac-error" role="alert">{t("Couldn't load the accounts: {error}", { error: accounts.error })}</div>
    {/if}

    {#if !accounts.list.length && accounts.loaded}
        <div class="ac-empty">{t('No accounts yet. Add one with its email address.')}</div>
    {/if}

    <div class="ac-list">
        {#each accounts.list as a (a.id)}
            {@const kind = kindOf(a)}
            {@const said = status(a)}
            {@const test = tests[a.id]}
            <div role="group" aria-label={a.name}>
                <Accordion label={a.name} bind:open={() => !!open[a.id], (v) => (open[a.id] = v)}>
                    {#snippet header()}
                        <div class="ac-name">{a.name}</div>
                        <div class="ac-kind">{t.engine(a.label)}</div>
                        <div class="ac-uses">{a.uses.length ? listOf(a.uses.map((u) => USES[u]?.() ?? u)) : ''}</div>
                        {#if said}<Badge text={said.text} colour={said.colour} />{/if}
                    {/snippet}
                    <div class="ac-body">
                        {#if kind?.hint}<div class="ac-hint">{tip.engine(kind.hint)}</div>{/if}
                        <PrefFields wide>
                            <TextField id={field(a, 'name')} label={t('Name')} value={a.name} onchange={(e) => void change(a, { name: text(e) })} onkeydown={stop} />
                            <TextField id={field(a, 'email')} label={t('Email Address')} value={a.email} onchange={(e) => void change(a, { email: text(e).trim() })} onkeydown={stop} />
                            {#each kind?.uses ?? [] as use (use)}
                                <Switch label={USES[use]?.() ?? use} checked={a.uses.includes(use)} onchange={(v) => toggleUse(a, use, v)} />
                            {/each}
                            {#if a.uses.includes('calendars') && !kind?.graph}
                                <TextField id={field(a, 'caldav')} label={t('CalDAV Address')} placeholder={t('None')} value={a.caldav} onchange={(e) => void change(a, { caldav: text(e).trim() })} onkeydown={stop} />
                            {/if}
                            {#if a.uses.includes('contacts') && !kind?.graph}
                                <TextField id={field(a, 'carddav')} label={t('CardDAV Address')} placeholder={t('None')} value={a.carddav} onchange={(e) => void change(a, { carddav: text(e).trim() })} onkeydown={stop} />
                            {/if}
                            {#if a.uses.includes('mail')}
                                <TextField id={field(a, 'imap')} label={t('IMAP Address')} placeholder={t('imaps://imap.example.com')} value={a.imap} onchange={(e) => void change(a, { imap: text(e).trim() })} onkeydown={stop} />
                                <TextField id={field(a, 'smtp')} label={t('SMTP Address')} placeholder={t('smtps://smtp.example.com')} value={a.smtp} onchange={(e) => void change(a, { smtp: text(e).trim() })} onkeydown={stop} />
                                <FieldHint>{t("imaps:// and smtps:// use TLS from the start; imap:// and smtp:// start it after connecting (STARTTLS), on ports 143 and 587 unless one is given. A server that won't use TLS is refused, unless it's on this machine.")}</FieldHint>
                                {#if !a.oauth}
                                    <TextField id={field(a, 'jmap')} label={t('JMAP Address')} placeholder={t('None')} value={a.jmap} onchange={(e) => void change(a, { jmap: text(e).trim() })} onkeydown={stop} />
                                    <FieldHint>{t("With a JMAP address (https://, the server's or its session's), mail goes over JMAP, not IMAP and SMTP: Fastmail, Stalwart.")}</FieldHint>
                                {/if}
                            {/if}
                            {#if a.uses.length && !a.oauth}
                                <FieldHint>{t("Found from the email address where the service publishes it; otherwise the address its own help gives for CalDAV, CardDAV, IMAP, SMTP or JMAP.")}</FieldHint>
                            {/if}
                            {#if a.oauth}
                                <TextField id={field(a, 'client-id')} label={t('Client ID')} placeholder={t('Not set')} value={a.client_id} onchange={(e) => void change(a, { client_id: text(e).trim() })} onkeydown={stop} />
                                {#if a.client_secret}
                                    {@render secret(a, 'client-secret', t('Client Secret'), a.client_secret, a.client_secret_set)}
                                {/if}
                                <FieldHint>{t("{service} trusts only programs registered with it, so register your own client and give its id here. Add this address to its redirects:", { service: t.engine(a.label) })} <span class="ac-mono" translate="no">{callback()}</span></FieldHint>
                            {:else}
                                <TextField id={field(a, 'username')} label={t('Username')} placeholder={a.email || t('The email address')} value={a.username} onchange={(e) => void change(a, { username: text(e).trim() })} onkeydown={stop} />
                                <TextField id={field(a, 'password-variable')} label={t('Password Variable')} placeholder={t('None')} value={a.password} onchange={(e) => void change(a, { password: text(e).trim() })} onkeydown={stop} />
                                {#if a.password}
                                    {@render secret(a, 'password', t('Password'), a.password, a.password_set)}
                                {/if}
                            {/if}
                            <div class="ac-row">
                                <div class="ac-actions">
                                    {#if a.oauth}
                                        <Button size="sm" variant={a.signed_in ? 'outline' : 'solid'} icon="lucide:log-in" disabled={!a.client_id} onclick={() => signIn(a.id)}>{a.signed_in ? t('Sign In Again') : t('Sign In')}</Button>
                                    {/if}
                                    <Button size="sm" variant="outline" loading={test?.busy} onclick={() => check(a)}>{t('Test Account')}</Button>
                                </div>
                                <Button size="sm" variant="ghost" icon="lucide:trash-2" aria_label={t('Remove {name}', { name: a.name })} onclick={() => remove(a)}>{t('Remove')}</Button>
                            </div>
                            {#if test?.message}
                                <div role="status"><FieldHint variant={test.ok ? 'success' : 'error'}>{test.message}</FieldHint></div>
                            {/if}
                            {#if a.uses.includes('calendars') && (a.caldav || kind?.graph)}<AccountCalendars account={a} />{/if}
                        </PrefFields>
                    </div>
                </Accordion>
            </div>
        {/each}
    </div>

    <div class="ac-add">
        <TextField id="ac-new-email" label={t('Email Address')} type="email" placeholder={t('you@example.com')} bind:value={email} onkeydown={stop} />
        <MenuButton
            label={t('Add Account')}
            icon="lucide:plus"
            size="sm"
            heading={t('Kind of account')}
            items={accounts.kinds.map((k) => ({ id: k.kind, label: t.engine(k.label), onclick: () => void add(k.kind) }))}
        />
    </div>
</PrefSection>

<style>

    .ac-list {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .ac-name {
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
        white-space: nowrap;
    }

    .ac-kind { color: var(--colour-text-secondary); white-space: nowrap; }

    .ac-uses {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        text-align:    end;
        color:         var(--colour-text-tertiary);
    }

    .ac-body {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .ac-hint { color: var(--colour-text-secondary); font-size: var(--font-size-sm); }

    .ac-mono {
        font-family: var(--font-family-mono, monospace);
        word-break:  break-all;
    }

    .ac-row {
        display:         flex;
        justify-content: space-between;
        gap:             var(--space-sm);
    }

    .ac-actions { display: flex; gap: var(--space-sm); }

    .ac-add {
        display:     flex;
        align-items: flex-end;
        gap:         var(--space-sm);
        margin-top:  var(--space-sm);
    }

    .ac-error { color: var(--colour-feedback-error-text); }
    .ac-empty { color: var(--colour-text-secondary); }

</style>
