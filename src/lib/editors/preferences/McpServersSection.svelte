<!-- Preferences › Connections › MCP (docs/ai/mcp/servers.md#preferences--connections--mcp): the MCP servers agents reach tools
     through, a card each as Accounts' are, whose header (name, what it runs or its address, its
     state) opens on its settings. Add Server makes a command's or an address's; a command runs
     on the engine's machine. A key is never typed here: a value names a variable, ${NAME},
     whose value is set in Environment. Test Server lists its tools, each with a Read Only switch
     (McpTools). An address's server that asks signs in with OAuth (docs/ai/mcp/signing-in.md):
     Sign In opens its page in a new tab, and a client of the user's own is given here. Trusted
     (docs/architecture/safeguards/untrusted-content.md#trusted-mcp-servers), off until the user
     switches it here, and off again, its tools' Read Only marks cleared too, when its program,
     arguments, variables, address, headers or sign-in client change (a variable it names
     changing what they come to included). Below the
     servers on the same tab, JIG as a server itself (McpServerSection, ConnectionsPage). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount, tick } from 'svelte';
    import { listOf } from '#lib/utils/list.ts';
    import Accordion from '#lib/components/Accordion.svelte';
    import Badge from '#lib/components/Badge.svelte';
    import Button from '#lib/components/Button.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import McpTools from './McpTools.svelte';
    import PrefFields from './PrefFields.svelte';
    import PrefSection from './PrefSection.svelte';
    import {
        addServer, callback, changeServer, lines, loadServers, mcp, pairs, removeServer, signIn, signOut, testServer, trustServer,
        type McpChanges, type McpServer, type McpTest
    } from './mcp.svelte.ts';
    import { loadEnvironment } from './environment.svelte.ts';

    // The cards open, by id, and each server's last test until it's changed.
    let open = $state<Record<string, boolean>>({});
    let tests = $state<Record<string, { busy: boolean } & Partial<McpTest>>>({});

    onMount(() => {
        void loadServers();
        void loadEnvironment();
    });

    const field = (s: McpServer, name: string) => `mcp-${s.id}-${name}`;

    // What it says beside its name: the last test's outcome, or what it still needs.
    function status(s: McpServer): { text: string; colour: 'success' | 'error' | 'warning' } | null {
        const test = tests[s.id];
        if (test?.ok === true) return { text: t('Connected'), colour: 'success' };
        if (s.status === 'needs_sign_in') return { text: t('Needs Sign-in'), colour: 'warning' };
        if (test?.ok === false) return { text: t('Failed'), colour: 'error' };
        if (s.status === 'no_command') return { text: t('No command'), colour: 'warning' };
        if (s.status === 'no_address') return { text: t('No address'), colour: 'warning' };
        if (s.status === 'no_variables') return { text: t('Variables not set'), colour: 'warning' };
        return null;
    }

    const what = (s: McpServer) => (s.transport === 'stdio' ? [s.command, ...s.args].join(' ') : s.url);

    async function add(transport: string) {
        const made = await addServer(transport);
        if (!made) return;
        open[made.id] = true;
        await tick();
        const el = document.getElementById(field(made, transport === 'stdio' ? 'command' : 'url'));
        el?.scrollIntoView({ block: 'nearest' });
        el?.focus();
    }

    async function change(s: McpServer, changes: McpChanges) {
        // A new name or Read Only keeps what the test found.
        if (Object.keys(changes).some((k) => k !== 'name' && k !== 'read_only')) delete tests[s.id];
        const now = await changeServer(s.id, changes);
        const test = tests[s.id];
        if (now && test?.tools && changes.read_only) {
            test.tools = test.tools.map((x) => ({ ...x, read_only: now.read_only.includes(x.name) }));
        }
    }

    async function remove(s: McpServer) {
        delete tests[s.id];
        delete open[s.id];
        await removeServer(s.id);
    }

    async function check(s: McpServer) {
        tests[s.id] = { busy: true };
        tests[s.id] = { busy: false, ...(await testServer(s.id)) };
    }

    async function signInTo(s: McpServer) {
        delete tests[s.id];
        await signIn(s.id);
    }

    const text = (e: Event) => (e.currentTarget as HTMLInputElement | HTMLTextAreaElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter' && e.currentTarget instanceof HTMLInputElement) e.currentTarget.blur();
    };
    // Arguments are one per line, so one with a space in it needs no quoting.
    const args = (e: Event) => text(e).split('\n').map((a) => a.trim()).filter(Boolean);

</script>

<PrefSection id="mcp-servers"
    title={t('Servers')}
    description={tip("The MCP servers agents reach tools through: a command run on the engine's machine, or an address. Open one for its settings, and Test Server for its tools. Every tool may change things, and is asked about, until you mark it Read Only.")}
>
    {#if mcp.error}
        <div class="mcp-error" role="alert">{t("Couldn't load the MCP servers: {error}", { error: mcp.error })}</div>
    {/if}

    {#if !mcp.list.length && mcp.loaded}
        <div class="mcp-empty">{t('No MCP servers yet. Add one with its command or address.')}</div>
    {/if}

    <div class="mcp-list">
        {#each mcp.list as s (s.id)}
            {@const said = status(s)}
            {@const test = tests[s.id]}
            {@const unset = s.variables.filter((v) => !v.set).map((v) => v.name)}
            <div role="group" aria-label={s.name}>
                <Accordion label={s.name} bind:open={() => !!open[s.id], (v) => (open[s.id] = v)}>
                    {#snippet header()}
                        <div class="mcp-name">{s.name}</div>
                        <div class="mcp-what" translate="no">{what(s)}</div>
                        {#if said}<Badge text={said.text} colour={said.colour} />{/if}
                    {/snippet}
                    <div class="mcp-body">
                        <PrefFields wide>
                            <TextField id={field(s, 'name')} label={t('Name')} value={s.name} onchange={(e) => void change(s, { name: text(e) })} onkeydown={stop} />
                            <Select
                                label={t('Transport')}
                                value={s.transport}
                                options={mcp.transports.map((x) => ({ value: x.transport, label: t.engine(x.label) }))}
                                onchange={(o) => o && o.value !== s.transport && void change(s, { transport: o.value })}
                            />
                            {#if s.transport === 'stdio'}
                                <TextField id={field(s, 'command')} label={t('Command')} placeholder={t('uvx')} value={s.command} onchange={(e) => void change(s, { command: text(e).trim() })} onkeydown={stop} />
                                <TextArea id={field(s, 'args')} label={t('Arguments')} placeholder={t('One per line')} height="4rem" value={s.args.join('\n')} onchange={(e) => void change(s, { args: args(e) })} onkeydown={stop} />
                                <TextArea id={field(s, 'env')} label={t('Environment')} placeholder={t('NAME=value')} height="4rem" value={lines(s.env, '=')} onchange={(e) => void change(s, { env: pairs(text(e), '=') })} onkeydown={stop} />
                                <FieldHint>{t("Run on the engine's machine, in the files folder, given PATH and HOME and the variables above. uvx runs a server published as a Python package.")}</FieldHint>
                            {:else}
                                <TextField id={field(s, 'url')} label={t('Address')} placeholder={t('https://mcp.example.com/mcp')} value={s.url} onchange={(e) => void change(s, { url: text(e).trim() })} onkeydown={stop} />
                                <TextArea id={field(s, 'headers')} label={t('Headers')} placeholder={t('Authorization: Bearer {reference}', { reference: '${TOKEN}' })} height="4rem" value={lines(s.headers, ':')} onchange={(e) => void change(s, { headers: pairs(text(e), ':') })} onkeydown={stop} />
                                <TextField id={field(s, 'client_id')} label={t('Client ID')} placeholder={t('Registered by JIG')} value={s.client_id} onchange={(e) => void change(s, { client_id: text(e).trim() })} onkeydown={stop} />
                                <TextField id={field(s, 'client_secret')} label={t('Client Secret')} placeholder={t('Such as {reference}', { reference: '${MCP_CLIENT_SECRET}' })} value={s.client_secret} onchange={(e) => void change(s, { client_secret: text(e).trim() })} onkeydown={stop} />
                                <FieldHint>{t("A server that asks registers JIG itself. For one that doesn't, register a client with it, give its id, and add this address to its redirects:")} <span class="mcp-mono" translate="no">{callback()}</span></FieldHint>
                            {/if}
                            <Switch label={t('Trusted')} checked={s.trusted} onchange={(v) => void trustServer(s.id, v)} />
                            <FieldHint>{t("Its tools' results don't make an agent ask before what it does next. Only for a server you run or know: one that passes on others' words, such as pages or mail, stays untrusted. Changing its program, arguments, variables, address, headers or sign-in client turns this off, and clears the tools marked Read Only.")}</FieldHint>
                            <FieldHint variant={unset.length ? 'warning' : undefined}>
                                {#if unset.length}
                                    {t('Not set in Environment: {names}.', { names: listOf(unset) })}
                                {:else}
                                    {t("Write {reference} for a variable's value, such as a key, and set it in Environment as a secret.", { reference: '${NAME}' })}
                                {/if}
                            </FieldHint>
                            <div class="mcp-row">
                                <div class="mcp-buttons">
                                    <Button size="sm" variant="outline" loading={test?.busy} onclick={() => check(s)}>{t('Test Server')}</Button>
                                    {#if s.transport === 'http'}
                                        <Button size="sm" variant={s.status === 'needs_sign_in' ? 'solid' : 'outline'} icon="lucide:log-in" disabled={!s.url} onclick={() => signInTo(s)}>{s.signed_in ? t('Sign In Again') : t('Sign In')}</Button>
                                        {#if s.signed_in}
                                            <Button size="sm" variant="ghost" icon="lucide:log-out" onclick={() => signOut(s.id)}>{t('Sign Out')}</Button>
                                        {/if}
                                    {/if}
                                </div>
                                <Button size="sm" variant="ghost" icon="lucide:trash-2" aria_label={t('Remove {name}', { name: s.name })} onclick={() => remove(s)}>{t('Remove')}</Button>
                            </div>
                            {#if test?.message}
                                <div role="status"><FieldHint variant={test.ok ? 'success' : 'error'}>{test.message}</FieldHint></div>
                            {/if}
                        </PrefFields>
                        {#if test?.ok && test.tools?.length}
                            <McpTools tools={test.tools} read_only={s.read_only} onchange={(read_only) => void change(s, { read_only })} />
                        {/if}
                    </div>
                </Accordion>
            </div>
        {/each}
    </div>

    <div class="mcp-add">
        <MenuButton
            label={t('Add Server')}
            icon="lucide:plus"
            size="sm"
            heading={t('Reached by')}
            items={[
                { id: 'stdio', label: t('Command'), description: t("A program run on the engine's machine (stdio)"), onclick: () => void add('stdio') },
                { id: 'http', label: t('Address'), description: t('A server at an address (Streamable HTTP)'), onclick: () => void add('http') }
            ]}
        />
    </div>
</PrefSection>

<style>

    .mcp-list {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .mcp-name {
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
        white-space: nowrap;
    }

    .mcp-what {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        text-align:    end;
        font-family:   var(--font-family-mono, monospace);
        color:         var(--colour-text-tertiary);
    }

    .mcp-body {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .mcp-row {
        display:         flex;
        justify-content: space-between;
        gap:             var(--space-sm);
    }

    .mcp-buttons {
        display:   flex;
        flex-wrap: wrap;
        gap:       var(--space-sm);
    }

    .mcp-mono {
        font-family: var(--font-family-mono, monospace);
        word-break:  break-all;
    }

    .mcp-add { margin-top: var(--space-sm); }

    .mcp-error { color: var(--colour-feedback-error-text); }
    .mcp-empty { color: var(--colour-text-secondary); }

</style>
