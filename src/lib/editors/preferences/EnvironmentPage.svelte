<!-- Environment variables (docs/architecture/deployment/settings.md#settings): the engine's
     environment, with JIG's own additions, changes and removals, which are what it lists unless
     Show All is on. Edits are saved in JIG's settings and apply to the engine (its nodes, and
     programs they start) right away, except those only read at start, which say so; nothing outside
     JIG changes. With a project chosen (ProjectScope), the project's own values, which its runs use
     over Preferences' (docs/library/projects.md#settings). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { listOf } from '#lib/utils/list.ts';
    import { onMount } from 'svelte';
    import Badge from '#lib/components/Badge.svelte';
    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import type { TableColumn } from '#lib/components/Table.svelte';
    import PrefSection, { usePanels } from './PrefSection.svelte';
    import PrefTable from './PrefTable.svelte';
    import {
        environment, isSecret, loadEnvironment, removeVariable, resetVariable, scope, setVariable, validName, type Variable
    } from './environment.svelte.ts';
    import { matches } from '#lib/utils/search.ts';
    import { account } from '#lib/app/account/account.svelte.ts';

    let query = $state('');
    // JIG's own first: the system's are a switch away.
    let show_all = $state(false);
    let new_name = $state('');
    let new_value = $state('');
    const panels = usePanels();
    let new_secret = $state(false);
    let add_error = $state('');

    onMount(loadEnvironment);

    /** JIG's change, or one put back that the engine hasn't restarted for yet; with a project
        chosen, the project's own. */
    const own = (v: Variable) => (scope.project ? v.source === 'project' : v.source !== 'system' || v.restart);

    // With a project chosen, the engine's own variables aren't the project's to set.
    const listed = $derived(scope.project ? environment.variables.filter((v) => !v.engine) : environment.variables);

    const shown = $derived(
        listed.filter((v) => (show_all || own(v)) && matches(query, v.name, v.secret ? null : v.value))
    );

    const waiting = $derived(environment.variables.filter((v) => v.restart).map((v) => v.name));

    const SOURCES: Record<Variable['source'], { text: string; colour: 'neutral' | 'success' | 'info' | 'warning'; title: string }> = {
        system: { get text() { return t('System'); }, colour: 'neutral', get title() { return tip('Set by the system when the engine started'); } },
        added: { get text() { return t('Added'); }, colour: 'success', get title() { return tip('Added in JIG'); } },
        changed: { get text() { return t('Changed'); }, colour: 'info', get title() { return tip('The system sets another value; JIG uses this one'); } },
        removed: { get text() { return t('Removed'); }, colour: 'warning', get title() { return tip('The system sets it; JIG removes it'); } },
        project: { get text() { return t('Project'); }, colour: 'success', get title() { return tip("This project's own: its runs use it over Preferences'"); } }
    };

    const columns: TableColumn[] = $derived([
        { key: 'name', label: t('Name'), width: '14rem' },
        { key: 'value', label: t('Value') },
        { key: 'secret', label: t('Secret'), width: '4rem', align: 'center' },
        { key: 'source', label: t('Source'), width: '9rem' },
        { key: 'actions', label: '', width: '4rem', align: 'right' }
    ]);
    const row = (v: Variable) => ({ ...v }) as unknown as Record<string, unknown>;

    async function add() {
        const name = new_name.trim();
        if (!validName(name)) {
            add_error = t('Use letters, digits and underscores, not starting with a digit.');
            return;
        }
        add_error = '';
        if (await setVariable(name, new_value, new_secret || undefined)) {
            new_name = '';
            new_value = '';
            new_secret = false;
        }
    }

    /** What a variable's name says, for the ones that read as other than they are (H91). */
    function meaning(name: string): string {
        if (name === 'JIG_PUBLIC_HOST') return tip("The address the public server listens on: 0.0.0.0 for every interface, or one interface's address. Never the site's name; that's the site's Address, set in its Settings.");
        if (name === 'JIG_PUBLIC_PORT') return tip("The port the public server listens on, which turns it on. The address it listens on is JIG_PUBLIC_HOST.");
        return name;
    }

    /** Why a variable's Secret box can't change, if it can't
     * (docs/architecture/sign-in/secrets.md#secrets). */
    function fixed(v: Variable): string | null {
        if (v.startup) return tip("Read at start-up, before anyone signs in: it can't be secret");
        if (v.system_only) return tip("Set only in the system's environment");
        if (v.secret && !v.marked) return tip('Secret by its name');
        if (v.locked) return tip('Locked until the secrets are unlocked');
        if (v.value === null) return tip('Not set in JIG');
        return null;
    }

    function commit(v: Variable, value: string) {
        if (value !== v.value) setVariable(v.name, value);
    }

    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

</script>

<PrefSection id="environment-variables"
    title={t('Environment variables')}
    description={scope.project
        ? tip("The project's own variables, which its runs, their nodes and the programs they start use over Preferences': its own keys, a model provider's address, its tools' approval. They're never put in the engine's environment, so runs in other projects don't see them.")
        : tip("JIG's own changes to the environment the engine runs with. They reach this engine, its nodes, settings such as JIG_KEEP_LOADED and the programs nodes start, right away; they never change your system's environment, and other programs don't see them.")}
>
    <div class="ev-add">
        <div class="ev-add-name">
            <TextField compact label={t('Name')} bind:value={new_name} error={add_error || undefined} onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter') add(); }} />
        </div>
        <div class="ev-add-value">
            <TextField compact label={t('Value')} type={isSecret(new_name) ? 'password' : 'text'} bind:value={new_value} onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter') add(); }} />
        </div>
        <Checkbox
            compact
            label={t('Secret')}
            checked={new_secret || isSecret(new_name)}
            disabled={isSecret(new_name)}
            tooltip={tip("Sealed in JIG's settings and hidden, whatever its name")}
            onchange={(c) => (new_secret = c)}
        />
        <Button size="sm" icon="lucide:plus" disabled={!new_name.trim()} onclick={add}>{t('Add')}</Button>
    </div>
    {#if add_error}<div class="ev-error" role="alert">{add_error}</div>{/if}

    <div class="ev-tools">
        <div class="ev-search">
            <SearchInput compact fill aria_label={t('Search variables')} bind:value={query} />
        </div>
        <Switch compact label={t('Show All ({n})', { n: listed.length })} checked={show_all} onchange={(c) => (show_all = c)} />
    </div>

    {#if !environment.sealing}
        <div class="ev-restart" role="status">
            <Icon icon="lucide:triangle-alert" size="1em" colour="currentColor" />
            <span>{t("Secrets are kept plain: sign-in has been off since JIG first started, so there's no account to seal them with.")}</span>
        </div>
    {:else if account.locked}
        <div class="ev-restart" role="status">
            <Icon icon="lucide:lock" size="1em" colour="currentColor" />
            <span>{#each t.parts("The secrets are locked since JIG started: their values are hidden, and a secret can't be saved until they're unlocked in {where} or by signing in.", { where: t('Account › Secrets') }) as part, i (i)}{#if typeof part === 'string'}{part}{:else}<button type="button" class="ev-link" onclick={() => panels?.go('account/secrets')}>{part.value}</button>{/if}{/each}</span>
        </div>
    {/if}

    {#if waiting.length}
        <div class="ev-restart" role="status">
            <Icon icon="lucide:triangle-alert" size="1em" colour="currentColor" />
            <span>{t(["{names} takes effect when the engine restarts. JIG can't restart it yet: restart it however you started it.", "{names} take effect when the engine restarts. JIG can't restart it yet: restart it however you started it."], { n: waiting.length, names: listOf(waiting) })}</span>
        </div>
    {/if}

    {#if environment.error}
        <div class="ev-error" role="alert">{t("Couldn't load the variables: {error}", { error: environment.error })}</div>
    {/if}

    {#if shown.length}
        <PrefTable {columns} rows={shown.map(row)} row_key="name" hoverable={false}>
            {#snippet cell(col, r)}
                {@const v = r as unknown as Variable}
                {#if col.key === 'name'}
                    <div class="ev-name" data-tooltip={meaning(v.name)}>{v.name}</div>
                {:else if col.key === 'value'}
                    {#if v.locked}
                        <div class="ev-removed" data-tooltip={tip('Sealed until the password is given after JIG starts')}>{t('Locked')}</div>
                    {:else if v.value === null && v.source === 'project'}
                        <div class="ev-removed" data-tooltip={v.preferences ?? undefined}>{t('Unset in this project')}</div>
                    {:else if v.value === null}
                        <div class="ev-removed" data-tooltip={v.system ?? undefined}>{t('Not set in JIG')}</div>
                    {:else}
                        <TextField
                            compact
                            aria_label={t('Value of {name}', { name: v.name })}
                            type={v.secret ? 'password' : 'text'}
                            value={v.value}
                            readonly={v.system_only}
                            onchange={(e) => commit(v, (e.currentTarget as HTMLInputElement).value)}
                            onkeydown={stop}
                        />
                    {/if}
                {:else if col.key === 'secret'}
                    {@const why = fixed(v)}
                    <div class="ev-secret">
                        <Checkbox
                            compact
                            aria_label={t('{name} is secret', { name: v.name })}
                            checked={v.secret}
                            disabled={!!why}
                            tooltip={why ?? (v.secret ? tip('Marked secret: sealed and hidden') : tip('Mark it secret: sealed and hidden'))}
                            onchange={(c) => v.value !== null && setVariable(v.name, v.value, c)}
                        />
                    </div>
                {:else if col.key === 'source'}
                    <div class="ev-badges">
                        <span data-tooltip={SOURCES[v.source].title}><Badge text={SOURCES[v.source].text} colour={SOURCES[v.source].colour} /></span>
                        {#if v.restart}
                            <span data-tooltip={tip('Changed since the engine started: takes effect when it restarts')}><Badge text={t('Restart')} colour="warning" /></span>
                        {:else if v.startup}
                            <span data-tooltip={tip('Only read when the engine starts: a change takes effect when it restarts')}><Badge text={t('start-up')} colour="neutral" variant="outline" /></span>
                        {/if}
                        {#if v.system_only}
                            <span data-tooltip={tip("Set only in the system's environment (compose, or the OS), never in Preferences")}><Badge text={t('system only')} colour="neutral" variant="outline" /></span>
                        {/if}
                    </div>
                {:else}
                    <div class="ev-actions">
                        {#if v.source === 'project'}
                            <Button size="xs" variant="ghost" icon="lucide:undo-2" aria_label={t("Use Preferences' {name}", { name: v.name })} tooltip={v.preferences != null ? tip("Use Preferences' value: {value}", { value: v.secret ? '••••' : v.preferences }) : tip("Use Preferences', which doesn't set it")} onclick={() => resetVariable(v.name)} />
                        {:else if scope.project}
                            <!-- Preferences' value: the project changes it only by setting its own. -->
                        {:else if v.source === 'changed' || v.source === 'removed'}
                            <Button size="xs" variant="ghost" icon="lucide:undo-2" aria_label={t("Use the system's value for {name}", { name: v.name })} tooltip={tip("Use the system's value")} onclick={() => resetVariable(v.name)} />
                        {/if}
                        {#if (v.value !== null || v.locked) && !(v.system_only && v.source === 'system')}
                            <Button size="xs" variant="ghost" icon="lucide:trash-2" aria_label={t('Remove {name}', { name: v.name })} tooltip={tip('Remove')} onclick={() => removeVariable(v.name)} />
                        {/if}
                    </div>
                {/if}
            {/snippet}
        </PrefTable>
    {:else if environment.loaded}
        <div class="ev-empty">
            {query.trim() ? t('No matching variables.') : show_all ? t('No variables.') : scope.project ? t("The project sets none of its own: its runs use Preferences'. Show All lists them.") : t("JIG hasn't changed any: the engine runs with the system's. Show All lists them.")}
        </div>
    {/if}
</PrefSection>

<style>

    .ev-add,
    .ev-tools {
        display:     flex;
        align-items: center;
        gap:         var(--space-sm);
    }

    .ev-add-name  { width: 14rem; }
    .ev-add-value { flex: 1; }
    .ev-search    { width: 14rem; }

    .ev-tools { margin-top: var(--space-xs); }

    .ev-error { color: var(--colour-feedback-error-text); }

    .ev-restart {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        color:       var(--colour-feedback-warning-text);
    }

    .ev-name {
        max-width:     14rem;
        font-family:   var(--font-family-mono, monospace);
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .ev-removed { color: var(--colour-text-tertiary); font-style: italic; }

    .ev-badges,
    .ev-actions {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
    }

    .ev-actions { justify-content: flex-end; }

    .ev-link {
        all:             unset;
        color:           var(--colour-text-link);
        text-decoration: underline;
        cursor:          pointer;
    }

    .ev-link:hover         { color: var(--colour-text-link-hover); }
    .ev-link:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .ev-secret {
        display:         flex;
        justify-content: center;
    }

    .ev-empty { color: var(--colour-text-secondary); }

</style>
