<!-- Preferences › AI › Model Providers (docs/ai/models/connections.md): the services models are
     reached through, each an Accordion whose header (name, kind, address, status) opens on its
     settings, so they read as its own (d0dc). One added opens with the field it still needs
     focused. A key is set as its environment variable, so it's never saved here. JIG's own is
     always first, with nothing to set: its runtime is under System › Runtimes (RuntimesSection).
     -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount, tick } from 'svelte';
    import Accordion from '#lib/components/Accordion.svelte';
    import Badge from '#lib/components/Badge.svelte';
    import Button from '#lib/components/Button.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import PrefFields from './PrefFields.svelte';
    import PrefSection from './PrefSection.svelte';
    import {
        addConnection, changeConnection, connections, loadConnections, removeConnection, testConnection, type Connection
    } from './connections.svelte.ts';
    import { environment, loadEnvironment, setVariable } from './environment.svelte.ts';

    // The cards open, by id.
    let open = $state<Record<string, boolean>>({});
    // The last test of each connection, until it's changed.
    let tests = $state<Record<string, { busy: boolean; ok?: boolean; message?: string }>>({});

    onMount(() => {
        void loadConnections();
        void loadEnvironment();
    });

    const kindOf = (c: Connection) => connections.kinds.find((k) => k.kind === c.kind);
    const needsKey = (c: Connection) => !!c.key && !c.key_set;
    const field = (c: Connection, name: string) => `cn-${c.id}-${name}`;

    // What it says beside its name: the last test's outcome, or that its key is still to set.
    function status(c: Connection): { text: string; colour: 'success' | 'error' | 'warning' } | null {
        const test = tests[c.id];
        if (test?.ok === true) return { text: t('Connected'), colour: 'success' };
        if (test?.ok === false) return { text: t('Failed'), colour: 'error' };
        if (needsKey(c)) return { text: t('No key'), colour: 'warning' };
        return null;
    }

    // Added, it opens with the field it still needs focused: its key, or else its address.
    async function add(kind: string) {
        const made = await addConnection(kind);
        if (!made) return;
        open[made.id] = true;
        await tick();
        const el = document.getElementById(field(made, needsKey(made) ? 'key' : 'address'));
        el?.scrollIntoView({ block: 'nearest' });
        el?.focus();
    }

    async function change(c: Connection, changes: Partial<Pick<Connection, 'name' | 'url' | 'key' | 'local'>>) {
        delete tests[c.id];
        await changeConnection(c.id, changes);
    }

    async function remove(c: Connection) {
        delete tests[c.id];
        delete open[c.id];
        await removeConnection(c.id);
    }

    async function check(c: Connection) {
        tests[c.id] = { busy: true };
        tests[c.id] = { busy: false, ...(await testConnection(c.id)) };
    }

    // The key goes to its variable and leaves the field.
    async function setKey(c: Connection, el: HTMLInputElement) {
        const value = el.value;
        if (!c.key || !value) return;
        el.value = '';
        delete tests[c.id];
        await setVariable(c.key, value);
    }

    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

</script>

<PrefSection id="model-providers"
    title={t('Model Providers')}
    description={tip("Where models come from: JIG's own, run here, and the services you add beside it (Ollama, OpenAI-compatible servers, Anthropic and Google). Open one for its settings. A key is kept as an environment variable (see Environment), never in a workflow or the log.")}
>
    {#if connections.error}
        <div class="cn-error" role="alert">{t("Couldn't load the connections: {error}", { error: connections.error })}</div>
    {/if}

    {#if !connections.list.length && connections.loaded}
        <div class="cn-empty">{t("No connections: models can't be reached until one is added.")}</div>
    {/if}

    <div class="cn-list">
        {#each connections.list as c (c.id)}
            {@const kind = kindOf(c)}
            {@const said = status(c)}
            {@const test = tests[c.id]}
            <div role="group" aria-label={c.name}>
                <Accordion label={c.name} bind:open={() => !!open[c.id], (v) => (open[c.id] = v)}>
                    {#snippet header()}
                        <div class="cn-name">{c.name}</div>
                        {#if c.label !== c.name}<div class="cn-kind">{c.label}</div>{/if}
                        {#if c.kind === 'jig'}
                            <div class="cn-address">{t('This machine')}</div>
                        {:else}
                            <div class="cn-address" data-tooltip={c.address}>{c.address}</div>
                        {/if}
                        {#if said}<Badge text={said.text} colour={said.colour} />{/if}
                    {/snippet}
                    {#if c.kind === 'jig'}
                        <div class="cn-body">
                            <div class="cn-id">{t('A model value names it as jig, such as jig:qwen3-8b.')}</div>
                            <PrefFields wide>
                                <FieldHint>{t('The models JIG runs itself, each in a worker process it starts and stops, with the runtime installed under System › Runtimes.')}</FieldHint>
                                <div class="cn-row">
                                    <Button size="sm" variant="outline" loading={test?.busy} onclick={() => check(c)}>{t('Test Connection')}</Button>
                                </div>
                                {#if test?.message}
                                    <div role="status"><FieldHint variant={test.ok ? 'success' : 'error'}>{test.message}</FieldHint></div>
                                {/if}
                            </PrefFields>
                        </div>
                    {:else}
                        <div class="cn-body">
                            <div class="cn-id">{t('A model value names it as {id}, such as {example}.', { id: c.id, example: `${c.id}:${c.kind === 'ollama' ? 'qwen3:8b' : 'model-name'}` })}</div>
                            <PrefFields wide>
                                <TextField id={field(c, 'name')} label={t('Name')} value={c.name} onchange={(e) => void change(c, { name: text(e) })} onkeydown={stop} />
                                <TextField
                                    id={field(c, 'address')}
                                    label={t('Address')}
                                    placeholder={kind?.address}
                                    value={c.url}
                                    onchange={(e) => void change(c, { url: text(e).trim() })}
                                    onkeydown={stop}
                                />
                                <FieldHint>
                                    {#if c.kind === 'ollama'}
                                        {kind?.address
                                            ? t('Host, host:port or a URL, as Ollama reads them. Empty uses the OLLAMA_HOST environment variable, now {address}.', { address: kind.address })
                                            : t('Host, host:port or a URL, as Ollama reads them. Empty uses the OLLAMA_HOST environment variable.')}
                                    {:else}
                                        {kind?.hint} {t('Empty uses {address}.', { address: kind?.address ?? '' })}
                                    {/if}
                                </FieldHint>
                                <TextField
                                    id={field(c, 'key-variable')}
                                    label={t('Key Variable')}
                                    placeholder={t('None')}
                                    value={c.key}
                                    onchange={(e) => void change(c, { key: text(e).trim() })}
                                    onkeydown={stop}
                                />
                                {#if c.key}
                                    <TextField
                                        id={field(c, 'key')}
                                        label={t('Key')}
                                        type="password"
                                        placeholder={c.key_set ? t('Set: type to replace it') : t('Not set')}
                                        value=""
                                        onchange={(e) => void setKey(c, e.currentTarget as HTMLInputElement)}
                                        onkeydown={stop}
                                    />
                                    {#if needsKey(c)}
                                        <FieldHint variant="warning">{t("Set its key to finish setting it up: it's saved as the environment variable {name}.", { name: c.key })}</FieldHint>
                                    {:else}
                                        <FieldHint>{environment.variables.find((v) => v.name === c.key)?.source === 'system' ? t('Saved as the environment variable {name}, which the system sets.', { name: c.key }) : t('Saved as the environment variable {name}.', { name: c.key })}</FieldHint>
                                    {/if}
                                {:else}
                                    <FieldHint>{t("The environment variable holding its key, such as a proxy's token. Empty for none.")}</FieldHint>
                                {/if}
                                {#if kind?.manages}
                                    <Switch label={t('Runs on this machine')} checked={c.on_this_machine} onchange={(v) => void change(c, { local: v })} />
                                    <FieldHint>{c.kind === 'ollama' && !c.url
                                        ? t("The Agents editor then reads this machine's GPU memory to estimate how much context fits beside a model. On when the address is this machine (or JIG_OLLAMA_LOCAL says so); turn it on if it runs here under another name, as from Docker.")
                                        : t("The Agents editor then reads this machine's GPU memory to estimate how much context fits beside a model. On when the address is this machine; turn it on if it runs here under another name, as from Docker.")}</FieldHint>
                                {/if}
                                <div class="cn-row">
                                    <Button size="sm" variant="outline" loading={test?.busy} onclick={() => check(c)}>{t('Test Connection')}</Button>
                                    <Button size="sm" variant="ghost" icon="lucide:trash-2" aria_label={t('Remove {name}', { name: c.name })} onclick={() => remove(c)}>{t('Remove')}</Button>
                                </div>
                                {#if test?.message}
                                    <div role="status"><FieldHint variant={test.ok ? 'success' : 'error'}>{test.message}</FieldHint></div>
                                {/if}
                            </PrefFields>
                        </div>
                    {/if}
                </Accordion>
            </div>
        {/each}
    </div>

    <div class="cn-add">
        <MenuButton
            label={t('Add Connection')}
            icon="lucide:plus"
            size="sm"
            heading={t('Kind of connection')}
            items={connections.kinds.filter((k) => k.addable).map((k) => ({ id: k.kind, label: k.label, onclick: () => void add(k.kind) }))}
        />
    </div>
</PrefSection>

<style>

    .cn-list {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .cn-name {
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
        white-space: nowrap;
    }

    .cn-kind { color: var(--colour-text-secondary); white-space: nowrap; }

    .cn-address {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        text-align:    end;
        color:         var(--colour-text-tertiary);
        font-family:   var(--font-family-mono, monospace);
    }

    .cn-body {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .cn-id { color: var(--colour-text-secondary); font-size: var(--font-size-sm); }

    .cn-row {
        display:         flex;
        justify-content: space-between;
    }

    .cn-add { display: flex; margin-top: var(--space-sm); }

    .cn-error { color: var(--colour-feedback-error-text); }
    .cn-empty { color: var(--colour-text-secondary); }

</style>
