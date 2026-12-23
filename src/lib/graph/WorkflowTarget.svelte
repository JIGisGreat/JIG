<!-- What an automation or a task runs (docs/automation/automations.md#inputs): a picker of saved
     workflow assets with Open, then the workflow's Group Input values, drawn with the same widgets
     as a group instance's. Each input can instead take a field of the owner's event data (when a
     trigger fired, the task it does), with the ⚡ button. Typing in a widget is saved once it
     settles, as one change; picking another owner saves a pending one first. -->
<script lang="ts" module>

    import type { InterfaceSocket } from './types.ts';
    import type { PickerGroup } from '#lib/components/PickerList.svelte';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import type { Binding } from './bindings.ts';
    import type { Missing } from '#lib/app/errors.ts';
    import { libraryAssets } from '#lib/editors/assets/library.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    export type { Binding };

    /** Saved workflow assets, what can be run, as a picker's options (a phone's New Automation's
        too). */
    export const runnableWorkflows = () =>
        libraryAssets()
            .filter((x) => x.saved)
            .map((x) => ({ value: x.key, label: x.name, description: x.root ? undefined : t('In “{name}”', { name: x.workflow.name }), shipped: !!x.shipped }));

    /** The picker's groups: the user's own workflows, then JIG's own under JIG, folded away. */
    export function workflowGroups(options: { value: string; label: string; description?: string; shipped?: boolean }[]): PickerGroup[] {
        const own = options.filter((o) => !o.shipped);
        const jig = options.filter((o) => o.shipped);
        return jig.length ? [{ items: own }, { heading: 'JIG', items: jig, collapsible: true, collapsed: true }] : [{ items: own }];
    }

    export interface TargetInfo extends Missing {
        key:       string;
        name?:     string;
        workflow?: { id: string; name: string };
        inputs?:   InterfaceSocket[];
    }

</script>

<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import { library } from '#lib/editors/assets/library.svelte.ts';
    import { interfaceInput } from './registry.svelte.ts';
    import SocketWidget from './SocketWidget.svelte';
    import { tip } from '#lib/i18n/i18n.svelte.ts';
    import { missingText } from '#lib/app/errors.ts';

    interface Props {
        /** Whose target this is (an automation's or a task's id): a pending edit is saved to it. */
        owner:     string;
        /** The asset key it runs. */
        key:       string | undefined;
        target:    TargetInfo | null | undefined;
        bindings:  Record<string, Binding>;
        /** Event data fields an input can take instead of a value. */
        fields:    { value: string; label: string }[];
        /** The ⚡ button's tooltip. */
        from_hint: string;
        readonly?: boolean;
        onkey:     (key: string) => void;
        /** Saves the bindings for `owner`. */
        oninputs:  (owner: string, inputs: Record<string, Binding>) => Promise<unknown> | void;
        onopen:    () => void;
    }

    let { owner, key, target, bindings: saved, fields, from_hint, readonly = false, onkey, oninputs, onopen }: Props = $props();

    // Saved workflow assets: what can be run.
    const assets = $derived(runnableWorkflows());

    const options = $derived.by(() => {
        if (!key || assets.some((o) => o.value === key)) return assets;
        // An asset that's gone, or not loaded yet: keep it choosable, by its name while it's
        // known, never by its key.
        const label = target?.name ?? (target?.missing ? t('Missing') : t('Loading…'));
        return [{ value: key, label, description: missingText(target) || undefined, shipped: false }, ...assets];
    });
    const groups = $derived(workflowGroups(options));

    // Typing in a widget changes the value on every key: save once it settles, as one change.
    let draft = $state<Record<string, Binding> | null>(null);
    let timer: ReturnType<typeof setTimeout> | undefined;
    const bindings = $derived(draft ?? saved);

    function bind(id: string, b: Binding | null, now = false) {
        const next: Record<string, Binding> = { ...($state.snapshot(bindings) as Record<string, Binding>) };
        if (b) next[id] = b;
        else delete next[id];
        draft = next;
        clearTimeout(timer);
        const who = owner;
        timer = setTimeout(() => {
            timer = undefined;
            const inputs = draft;
            if (!inputs) return;
            // The draft shows until the saved bindings arrive with the change.
            void Promise.resolve(oninputs(who, inputs)).finally(() => {
                if (draft === inputs) draft = null;
            });
        }, now ? 0 : 500);
    }

    // Another owner shown: an edit to the last one is saved first.
    let shown = $state<string | undefined>(undefined);
    $effect.pre(() => {
        const id = owner;
        if (id === shown) return;
        if (timer && draft && shown) {
            clearTimeout(timer);
            timer = undefined;
            oninputs(shown, draft);
        }
        draft = null;
        shown = id;
    });

</script>

<div class="wt">
    <div class="wt-row">
        <div class="wt-grow">
            <Select
                compact
                aria_label={t('Workflow to run')}
                disabled={readonly}
                placeholder={library.loaded && !assets.length ? t('No workflow assets yet') : t('Choose a workflow…')}
                {options}
                {groups}
                value={key ?? ''}
                onchange={(o) => o && o.value !== key && onkey(o.value)}
            />
        </div>
        <!-- A wall display has no node editor to open it in
             (docs/editors/dashboard/wall-display.md). -->
        {#if !onWall()}<Button size="xs" compact variant="ghost" icon="lucide:external-link" disabled={!target?.workflow} tooltip={tip('Open the workflow in a node editor')} onclick={onopen}>{t('Open')}</Button>{/if}
    </div>
    {#if target?.missing}
        <div class="wt-note">{t("It can't run: {problem}.", { problem: missingText(target) })}</div>
    {:else if !key && library.loaded && !assets.some((a) => !a.shipped)}
        <!-- Only JIG's own: how to offer one of the user's (docs/editors/automations.md#sidebar). -->
        <div class="wt-muted">{t("Mark a workflow as an asset (the node editor's Node menu) to choose it here.")}</div>
    {/if}

    {#if target?.inputs?.length}
        <div class="wt-head">{t('Inputs')}</div>
        {#each target.inputs as s (s.id)}
            {@const b = bindings[s.id]}
            <div class="wt-row" data-tooltip={s.description || undefined}>
                <div class="wt-grow">
                    {#if b?.kind === 'event'}
                        <Select
                            compact
                            label={s.name}
                            disabled={readonly}
                            options={fields}
                            value={b.field}
                            placeholder={t('A field')}
                            onchange={(o) => o && bind(s.id, { kind: 'event', field: o.value }, true)}
                        />
                    {:else}
                        {@const socket = interfaceInput(s)}
                        <SocketWidget {socket} value={b?.value ?? socket.input?.default} onchange={(v) => !readonly && bind(s.id, { kind: 'static', value: v })} />
                    {/if}
                </div>
                <Button
                    size="xs" compact
                    variant={b?.kind === 'event' ? 'solid' : 'ghost'}
                    icon="lucide:zap"
                    disabled={readonly || !fields.length}
                    aria_label={t('From event data')}
                    tooltip={b?.kind === 'event' ? tip('Type a value instead') : from_hint}
                    onclick={() => bind(s.id, b?.kind === 'event' ? null : { kind: 'event', field: fields[0]?.value }, true)}
                />
            </div>
        {/each}
    {/if}
</div>

<style>

    .wt {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .wt-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .wt-grow { flex: 1; min-width: 0; }

    .wt-head {
        margin-top:  var(--space-2xs);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .wt-muted { color: var(--colour-text-tertiary); }

    .wt-note {
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-feedback-warning) 14%, transparent);
        color:         var(--colour-text-primary);
    }

</style>
