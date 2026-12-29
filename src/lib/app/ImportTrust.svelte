<!-- What in a file can act, in the Import dialog
     (docs/library/sharing/importing.md#trust-at-import): each thing's side-effect nodes, commands,
     Python Scripts' code or files, scripts, triggers, what runs when shown (and what a dashboard's
     wires run after it, and a workspace's node editors with Live on) and *Never Ask* approvals, and a backup's database by its tables, as the
     engine lists them (`acts`); what here runs what it writes (`here`); and the Keep ticks for
     automations and approvals, shown when there's something for them. -->
<script lang="ts">

    import Checkbox from '#lib/components/Checkbox.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { listOf } from '#lib/utils/list.ts';
    import { EDITORS } from './editors.ts';
    import { engineText } from './errors.ts';
    import { kindOf } from './kinds.ts';
    import type { EditorType } from './layout.svelte.ts';
    import { seconds } from './when.ts';
    import { summaryText } from '#lib/editors/automations/automations.svelte.ts';
    import type { Acting, HereActing, Keep, PackageItem, Shown } from './sharing.svelte.ts';

    interface Props {
        acts:  Acting[];
        /** What here runs what it writes, for the conflict rule chosen. */
        here:  HereActing[];
        /** What the file holds, to name what an automation runs. */
        items: PackageItem[];
        keep:  Keep;
    }

    let { acts, here, items, keep = $bindable() }: Props = $props();

    // An automation that arrives off already needs no tick.
    const automations = $derived(
        acts.some((a) => (a.kind === 'automations' && a.enabled && !a.arrives_off) || a.live?.length || a.shown?.some((s) => !s.yours || s.after !== undefined)) || here.some((h) => h.off || h.manual?.length)
    );
    const approvals = $derived(acts.some((a) => a.never?.length) || here.some((h) => h.never?.length && !h.locked));

    /** “Save Text ×2, Run Command”. */
    function effects(a: Acting): string {
        return listOf((a.side_effects ?? []).map((e) => (e.count > 1 ? t('{node} ×{n}', { node: e.node, n: e.count }) : e.node)));
    }

    const quoted = (names: string[]) => listOf(names.map((name) => t('“{name}”', { name })));

    /** ““Weather” runs “Fetch” every 5 min while shown”. */
    function shownWords(s: Shown): string {
        if (s.after !== undefined) return wiredWords(s, s.after);
        const every = s.every === null ? null : s.every % 60 ? seconds(s.every) : t('{n} min', { n: s.every / 60 });
        const what = every === null
            ? t('“{name}” runs “{runs}” when shown', { name: s.name, runs: s.runs })
            : t('“{name}” runs “{runs}” every {every} while shown', { name: s.name, runs: s.runs, every });
        if (s.yours) return t('{what} (your widget, left as it is)', { what });
        return keep.automations ? what : t('{what}: only when asked from now on', { what });
    }

    /** ““Results” runs “Save” after “Weather””: what a dashboard's wires run after a run by
        itself. One after a widget here, which runs as it is, loses its wire unless kept. */
    function wiredWords(s: Shown, after: string): string {
        const editor = s.editor ? EDITORS[s.editor as EditorType] : undefined;
        const name = editor && s.name === s.editor ? editor.label : s.name;
        const what = editor
            ? t('“{name}” does {action} after “{after}”', { name, action: editor.sockets?.()[s.does ?? ''] ?? s.does ?? '', after })
            : t('“{name}” runs “{runs}” after “{after}”', { name, runs: s.runs ?? '', after });
        if (keep.automations) return what;
        return s.yours ? t('{what}: its wire from your widget removed', { what }) : t('{what}: only when asked from now on', { what });
    }

    /** What an automation's triggers take any of, of the user's: choose them once it's here. */
    const ANY = {
        calendars: () => t('Takes events in any of your calendars: choose them in the Automations editor'),
        accounts: () => t('Takes mail in any of your accounts: choose them in the Automations editor'),
        sites: () => t('Takes forms on any of your sites: choose them in the Automations editor')
    };

    /** Why an automation arrives off whatever's kept: what of the user's its trigger reads. */
    const READS = {
        mail: () => t('Arrives off: it reads your mail. Turn it on in the Automations editor once you’ve checked it.'),
        calendars: () => t('Arrives off: it reads your calendars. Turn it on in the Automations editor once you’ve checked it.'),
        forms: () => t('Arrives off: it reads your sites’ forms. Turn it on in the Automations editor once you’ve checked it.'),
        files: () => t('Arrives off: it reads your files. Turn it on in the Automations editor once you’ve checked it.')
    };

    function offWords(reads: NonNullable<Acting['reads']>): string {
        return reads.length === 1 ? READS[reads[0]]() : t('Arrives off: its triggers read your data. Turn it on in the Automations editor once you’ve checked it.');
    }

    /** What an automation runs, by its name in the file when it's there. */
    function runs(key: string): string {
        const found = items.find((i) => i.key === key || (i.kind === 'workflow' && key.startsWith(`lib:${i.id}:`)));
        return found?.name ?? key;
    }

</script>

<div class="it">
    <div class="it-heading">{t('What can act')}</div>
    {#if acts.length}
        <div class="it-list">
            {#each acts as a (a.kind + a.id)}
                <div class="it-thing">
                    <Icon icon={kindOf(a.kind).icon} size="0.9rem" colour="var(--colour-text-secondary)" />
                    <div class="it-body">
                        <div class="it-name">{a.name}</div>
                        {#if a.side_effects?.length}<div>{effects(a)}</div>{/if}
                        {#each a.commands ?? [] as command, i (i)}
                            {#if command === null}
                                <div class="it-muted">{t('Runs a command built from links')}</div>
                            {:else}
                                <div class="it-command">{command}</div>
                            {/if}
                        {/each}
                        {#each a.python ?? [] as py, i (i)}
                            {#if py.mode === 'code' && py.code != null}
                                <div>{t('Runs Python code:')}</div>
                                <div class="it-command it-code" translate="no">{py.code}</div>
                            {:else if py.mode === 'file' && py.file}
                                <div>{t('Runs the Python file')} <span class="it-mono" translate="no">{py.file}</span></div>
                                {#if py.carried?.length}<div>{t('With its files:')} <span class="it-mono" translate="no">{py.carried.join(', ')}</span></div>{/if}
                            {:else if py.mode === 'file' && py.file === ''}
                                <div class="it-muted">{t('Runs a Python file not chosen yet')}</div>
                            {:else}
                                <div class="it-muted">{t('Runs Python code or a file given by links')}</div>
                            {/if}
                        {/each}
                        {#if a.scripts?.length}<div>{t('Scripts:')} <span class="it-mono">{a.scripts.join(', ')}</span></div>{/if}
                        {#if a.unreadable}
                            <div class="it-unreadable">{t('It can’t be read, so this file can’t be imported: {why}', { why: engineText(a.unreadable, a.unreadable_said) })}</div>
                        {:else if a.trigger}
                            {@const args = { trigger: summaryText(a.trigger, a.trigger_said), runs: runs(a.runs ?? '') }}
                            <div>{a.enabled ? t('{trigger}, runs “{runs}”', args) : t('{trigger}, runs “{runs}” (off)', args)}</div>
                        {/if}
                        {#each a.takes_any ?? [] as any (any)}<div class="it-muted">{ANY[any]()}</div>{/each}
                        {#if a.arrives_off && a.enabled}<div class="it-muted">{offWords(a.reads ?? [])}</div>{/if}
                        {#each a.shown ?? [] as s, i (i)}<div>{shownWords(s)}</div>{/each}
                        {#each a.live ?? [] as runs, i (i)}
                            <div>{keep.automations ? t('Live on: runs “{runs}” when shown', { runs }) : t('Live on: runs “{runs}” when shown: Live off from now on', { runs })}</div>
                        {/each}
                        {#if a.never?.length}<div>{t('Never Ask: {tools}', { tools: listOf(a.never) })}</div>{/if}
                        {#if a.tables}
                            <div>{t(['Adds records to the table:', 'Adds records to {n} tables:'], { n: a.tables.length })} <span class="it-mono">{a.tables.join(', ')}</span></div>
                        {/if}
                    </div>
                </div>
            {/each}
        </div>
        <div class="it-muted">{t('What JIG marks, not a scan: a workflow without side effects can still send what it reads to a web address. Import only from people you trust.')}</div>
    {:else}
        <div class="it-muted">{t('Nothing in it can act on its own: no side effects, commands, scripts, automations, runs when shown or Never Ask approvals.')}</div>
    {/if}
    {#if here.length}
        <div class="it-heading">{t('What here runs it')}</div>
        <div class="it-list">
            {#each here as h (h.kind + h.id)}
                <div class="it-thing">
                    <Icon icon={kindOf(h.kind).icon} size="0.9rem" colour="var(--colour-text-secondary)" />
                    <div class="it-body">
                        <div class="it-name">{h.name}</div>
                        <div>{t('Runs {names}', { names: quoted(h.uses) })}</div>
                        {#if h.off}<div>{keep.automations ? t("An automation that's on") : t("An automation that's on: turned off")}</div>{/if}
                        {#if h.never?.length}
                            {@const tools = listOf(h.never)}
                            <div>{h.locked ? t('Never Ask: {tools} (locked, left as it is)', { tools }) : keep.approvals ? t('Never Ask: {tools}', { tools }) : t('Never Ask: {tools}: reset', { tools })}</div>
                        {/if}
                        {#if h.manual?.length}
                            {@const names = listOf(h.manual)}
                            <div>{keep.automations ? t('Runs it when shown: {names}', { names }) : t('Runs it when shown: {names}: only when asked from now on', { names })}</div>
                        {/if}
                        {#if h.behaviour}<div>{t('Its behaviour runs it with every message')}</div>{/if}
                    </div>
                </div>
            {/each}
        </div>
    {/if}
    {#if automations}
        <Checkbox compact label={t('Keep automations and runs when shown')} checked={keep.automations} onchange={(v) => (keep.automations = v)} />
        {#if !keep.automations}<div class="it-muted">{t("Automations arrive off, and dashboards and widgets run only when asked: change each once you've looked at it.")}</div>{/if}
    {/if}
    {#if approvals}
        <Checkbox compact label={t('Keep approvals')} checked={keep.approvals} onchange={(v) => (keep.approvals = v)} />
        {#if !keep.approvals}<div class="it-muted">{t('Never Ask becomes Default, so your Preferences › AI decides.')}</div>{/if}

    {/if}
</div>

<style>

    .it {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .it-heading {
        margin-top:  var(--space-2xs);
        font-weight: var(--font-weight-semibold);
    }

    .it-list {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        max-height:     14rem;
        overflow-y:     auto;
    }

    .it-thing {
        display:     flex;
        align-items: flex-start;
        gap:         var(--space-xs);
        min-width:   0;
    }

    .it-thing > :global(:first-child) { margin-top: 0.15em; }

    .it-body {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs, 2px);
        min-width:      0;
        color:          var(--colour-text-secondary);
    }

    .it-name { color: var(--colour-text-primary); }

    .it-command,
    .it-mono {
        font-family: var(--font-family-mono);
        font-size:   var(--font-size-xs);
    }

    .it-command {
        overflow-wrap: anywhere;
        color:         var(--colour-text-primary);
    }

    .it-code { white-space: pre-wrap; }

    .it-muted { color: var(--colour-text-secondary); }
    .it-unreadable { color: var(--colour-feedback-warning-text, var(--colour-feedback-warning)); }

</style>
