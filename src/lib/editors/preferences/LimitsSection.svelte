<!-- Preferences › Account › Limits (docs/architecture/safeguards/what-goes-out.md#the-limits): how
     fast and how much JIG's runs may send out. Lowering one saves at once; raising one asks for the
     password and a code again (`AccountChange`), or with sign-in off for a confirmation, and the
     engine refuses anything past its ceiling. No node, agent or automation can change them. -->
<script lang="ts">

    import { onMount } from 'svelte';
    import { locale, rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import type { Part } from '#lib/i18n/translate.ts';
    import Button from '#lib/components/Button.svelte';
    import Callout from '#lib/components/Callout.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import FormActions from '#lib/components/FormActions.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import AccountChange from '#lib/app/account/AccountChange.svelte';
    import { report } from '#lib/app/engine.svelte.ts';
    import { message } from '#lib/app/errors.ts';
    import { toast } from '#lib/state/toast.svelte.ts';
    import PrefFields from './PrefFields.svelte';
    import PrefSection from './PrefSection.svelte';
    import PrefSub from './PrefSub.svelte';
    import { limits, loadLimits, raises, saveLimits, type LimitName, type Limits } from './limits.svelte.ts';

    // The values being edited, from what the engine last said.
    let draft = $state<Limits | null>(null);
    // Raising, while the password and a code (or a confirmation) are asked for.
    let raising = $state(false);
    let busy = $state(false);

    onMount(() => void loadLimits());

    $effect(() => {
        const shown = limits.shown;
        if (shown) draft = { ...shown.limits };
    });

    const changed = $derived(!!draft && !!limits.shown && (Object.keys(draft) as (keyof Limits)[]).some((k) => draft![k] !== limits.shown!.limits[k]));
    const loosens = $derived(!!draft && !!limits.shown && raises(limits.shown.limits, draft));

    interface Field { key: LimitName; label: () => string; hint: () => string; integer: boolean }

    const PACING: Field[] = [
        { key: 'rate', label: () => t('Requests a second, per site'), hint: () => tip('After a burst of five, the steady rate of requests to one site. This machine and the local network aren\'t paced.'), integer: false },
        { key: 'connections', label: () => t('Connections open at once, per site'), hint: () => tip('More wait their turn.'), integer: true }
    ];
    const RUNS: Field[] = [
        { key: 'refusals', label: () => t('Refusals from one site'), hint: () => tip('Answers that refuse (401, 403 or 429) before the run pauses and asks.'), integer: true },
        { key: 'hosts', label: () => t('Sites reached'), hint: () => tip('Different sites one run reaches before it pauses and asks.'), integer: true },
        { key: 'failures', label: () => t('Failed connections in a minute'), hint: () => tip('Connections that fail or time out within a minute before the run pauses and asks.'), integer: true }
    ];
    const MAIL: Field[] = [
        { key: 'mail', label: () => t('Recipients an hour, per account'), hint: () => tip("Runs' and agents' mail; what you send yourself isn't counted."), integer: true },
        { key: 'recipients', label: () => t("Recipients of one agent's message"), hint: () => tip('More than this and the agent asks first, even when it has written to them all before.'), integer: true }
    ];
    const SPENDING: Field[] = [
        { key: 'tokens', label: () => t('Tokens a day, per paid service'), hint: () => tip("Counted from what the service reports it used, by its address. Services on this machine or the local network aren't counted."), integer: true },
        { key: 'searches', label: () => t('Paid web searches a day'), hint: () => tip('Searches through a paid search service.'), integer: true }
    ];

    const GROUPS = $derived([
        { title: t('Pacing'), description: tip('How fast a run may ask one site for anything.'), fields: PACING },
        { title: t('Pausing a run'), description: tip('What makes a run stop and ask you whether to go on. Go On lets that run alone carry on, to twice as many.'), fields: RUNS },
        { title: t('Mail'), description: undefined, fields: MAIL },
        { title: t('Spending'), description: undefined, fields: SPENDING }
    ]);


    async function save(extra: { password?: string; code?: string; confirm?: boolean } = {}): Promise<void> {
        if (!draft) return;
        await saveLimits($state.snapshot(draft), extra);
        toast.success(rpt('Saved the limits on what goes out'));
    }

    async function apply(): Promise<void> {
        if (!draft || busy) return;
        if (loosens) {
            raising = true;
            return;
        }
        busy = true;
        try {
            await save();
        } catch (e) {
            report('error', rpt("Couldn't save the limits: {error}", { error: message(e) }));
        } finally {
            busy = false;
        }
    }

    /** With sign-in off: the user's confirmation stands in for the password and a code. */
    async function confirmed(): Promise<void> {
        raising = false;
        try {
            await save({ confirm: true });
        } catch (e) {
            report('error', rpt("Couldn't save the limits: {error}", { error: message(e) }));
        }
    }

</script>

<!-- A sentence with a service's or an account's name in it, which isn't translated. -->
{#snippet named(parts: Part[])}{#each parts as part, i (i)}{#if typeof part === 'string'}{part}{:else if part.name === 'name'}<span translate="no">{part.value}</span>{:else}{Number(part.value).toLocaleString(locale())}{/if}{/each}{/snippet}

<PrefSection id="limits" title={t('Limits on what goes out')} description={tip("How fast and how much runs and agents may send out, so JIG can't be made a bigger attack tool than what you already have. Raising one asks for the password and a code; lowering one doesn't. Programs and containers JIG runs are outside them.")}>
    {#if limits.error}
        <Callout variant="error" description={limits.error} />
    {:else if draft && limits.shown}
        {@const shown = limits.shown}
        {#each GROUPS as g (g.title)}
            <PrefSub title={g.title} description={g.description}>
                <PrefFields>
                    {#each g.fields as f (f.key)}
                        <div class="lm-field">
                            <NumberField
                                label={f.label()}
                                value={draft[f.key]}
                                onchange={(v) => { if (draft) draft[f.key] = v; }}
                                integer={f.integer}
                                step={f.integer ? 1 : 0.5}
                                min={shown.floors[f.key]}
                                max={shown.ceilings[f.key]}
                                default_value={shown.defaults[f.key]}
                            />
                            <FieldHint>{f.hint()} {t('At most {most}.', { most: shown.ceilings[f.key].toLocaleString(locale()) })}</FieldHint>
                        </div>
                    {/each}
                </PrefFields>
            </PrefSub>
        {/each}
        <PrefSub title={t('Crawling')}>
            <Switch bind:checked={draft.robots} label={t('Follow robots.txt')} />
            <div class="lm-hint">{t("Pages read by Read Page, and an agent's reads and downloads, follow each site's robots.txt and its Crawl-delay.")}</div>
        </PrefSub>
        {#if Object.keys(shown.today.used).length || Object.keys(shown.today.mail).length}
            <PrefSub title={t('Used today')}>
                <div class="lm-today">
                    {#each Object.entries(shown.today.used) as [key, n] (key)}
                        {#if key === 'searches'}
                            <div>{t(['{n} paid web search', '{n} paid web searches'], { n })}</div>
                        {:else}
                            <div>{@render named(t.parts(['{name}: {n} token', '{name}: {n} tokens'], { name: shown.today.names[key] ?? key, n }))}</div>
                        {/if}
                    {/each}
                    {#each Object.entries(shown.today.mail) as [acct, n] (acct)}
                        <div>{@render named(t.parts(['{name}: {n} recipient in the last hour', '{name}: {n} recipients in the last hour'], { name: shown.today.names[acct] ?? acct, n }))}</div>
                    {/each}
                </div>
            </PrefSub>
        {/if}
        <FormActions>
            <Button variant="ghost" disabled={!changed} onclick={() => (draft = { ...shown.limits })}>{t('Revert')}</Button>
            <Button icon={loosens ? 'lucide:shield-alert' : 'lucide:check'} disabled={!changed} loading={busy} onclick={apply}>{loosens ? t('Raise Limits…') : t('Save')}</Button>
        </FormActions>
    {/if}
</PrefSection>

{#if limits.shown?.asks_password}
    <AccountChange change={raising ? 'limits' : null} confirm={(password, code) => save({ password, code })} onclose={() => (raising = false)} />
{:else if raising}
    <ConfirmDialog
        open
        variant="danger"
        title={t('Raise the limits?')}
        description={tip('Higher limits let runs and agents send out more, faster. The change is written to the security log.')}
        confirm_label={t('Raise Limits')}
        onconfirm={confirmed}
        oncancel={() => (raising = false)}
        onclose={() => (raising = false)}
    />
{/if}

<style>

    .lm-field {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .lm-hint,
    .lm-today {
        color:       var(--colour-text-secondary);
        line-height: 1.5;
    }

</style>
