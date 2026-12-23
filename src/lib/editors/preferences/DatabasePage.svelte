<!-- Database settings (docs/architecture/database/server.md#surrealdb). JIG's own database server
     by default; a SurrealDB server of the user's instead when an address is set. The settings are
     the JIG_DATABASE_* environment variables (docs/architecture/deployment/settings.md#settings),
     so changing them here changes those, and the engine reconnects. The password is the system's
     alone (docs/architecture/sign-in/secrets.md#secrets). It doesn't copy data between the two:
     Export and Import Database in the Database editor do that. -->
<script lang="ts">
    import { errorText } from '#lib/app/errors.ts';

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import StatusLine, { type LineDetail } from '#lib/components/StatusLine.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { database, loadDatabase } from '#lib/editors/database/database.svelte.ts';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import PrefFields from './PrefFields.svelte';
    import PrefSection from './PrefSection.svelte';
    import { environment, loadEnvironment, resetVariable, setVariable } from './environment.svelte.ts';

    const URL = 'JIG_DATABASE_URL';
    const USER = 'JIG_DATABASE_USER';
    const PASSWORD = 'JIG_DATABASE_PASSWORD';
    /** The user a server is signed in as when none is set: a name, not translated. */
    const ROOT = 'root';

    const variable = (name: string) => environment.variables.find((v) => v.name === name);
    const url = $derived(variable(URL)?.value ?? '');
    const user = $derived(variable(USER)?.value ?? '');
    const has_password = $derived(!!variable(PASSWORD)?.value);

    let checking = $state(false);

    onMount(() => {
        void loadEnvironment();
        void loadDatabase();
    });

    async function change(name: string, value: string) {
        const v = value.trim();
        if (v === (variable(name)?.value ?? '')) return;
        await (v ? setVariable(name, v) : resetVariable(name));
        await check();
    }

    async function check() {
        checking = true;
        await loadDatabase();
        checking = false;
    }

    const status = $derived.by(() => {
        const info = database.info;
        if (!info) return { ok: false, text: database.error ?? t('Not checked yet') };
        if (info.status === 'ready') {
            const n = info.tables.user.length;
            return { ok: true, text: t(['Connected: {n} table in the user database.', 'Connected: {n} tables in the user database.'], { n }) };
        }
        return { ok: false, text: info.error ? errorText(info) : t('Not connected') };
    });

    // Where it is, and as whom, beside its name.
    const where = $derived.by((): LineDetail[] => {
        const info = database.info;
        if (!info) return [];
        const at = info.kind === 'own' ? tip('In {location}', { location: info.location }) : tip('At {location}', { location: info.location });
        return [{ text: at, tooltip: info.location, mono: true }, ...(info.user ? [tip('As {user}', { user: info.user })] : [])];
    });

    const blur_on_enter = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

</script>

<PrefSection id="database"
    title={t('Database')}
    description={tip("Where chats, agent memory and your own tables are kept. With no server set, JIG keeps its own database in the data folder, run by SurrealDB's server, which it installs the first time. A SurrealDB server can be used instead; JIG doesn't copy data between the two, so use Export and Import Database in the Database editor to move it.")}
>
    <StatusLine
        role="group"
        aria-label={t('Database server')}
        title={database.info?.kind === 'own' || (!database.info && !url) ? t("JIG's own") : url}
        icon="lucide:database"
        status={checking ? 'busy' : !database.info && !database.error ? 'none' : status.ok ? 'success' : 'error'}
        said={checking ? t('Checking') : status.ok ? t('Connected') : status.text}
        details={where}
    >
        {#snippet actions()}
            <Button size="sm" variant="ghost" icon="lucide:refresh-cw" tooltip={tip('Test Connection')} onclick={() => void check()} />
        {/snippet}
        <div role="status" class:db-error={!status.ok && !checking}>{status.text}</div>
        <PrefFields wide>
            <TextField
                label={t('Server')}
                placeholder={t("JIG's own")}
                value={url}
                onchange={(e) => void change(URL, (e.currentTarget as HTMLInputElement).value)}
                onkeydown={blur_on_enter}
            />
            {#if url}
                <TextField
                    label={t('User')}
                    placeholder={ROOT}
                    value={user}
                    onchange={(e) => void change(USER, (e.currentTarget as HTMLInputElement).value)}
                    onkeydown={blur_on_enter}
                />
                <FieldHint>
                    {has_password
                        ? t("The password is set in the system's environment as JIG_DATABASE_PASSWORD (in compose, or the OS). JIG connects before anyone signs in, so it doesn't keep the password itself.")
                        : t("No password is set in the system's environment as JIG_DATABASE_PASSWORD (in compose, or the OS). JIG connects before anyone signs in, so it doesn't keep the password itself.")}
                </FieldHint>
            {/if}
        </PrefFields>
        <div class="db-note">
            {t("A server's address is ws:// or wss:// (http:// and https:// work too), such as ws://localhost:8000. Its user needs to be able to define users (root, or an owner of the namespace): JIG makes one that can only read, for Query, and one that owns the user database and nothing else, for everything that changes it. The server and user are saved as JIG_DATABASE_URL and JIG_DATABASE_USER (see Environment).")}
        </div>
    </StatusLine>
</PrefSection>

<style>

    .db-error { color: var(--colour-feedback-error-text); }

    .db-note {
        max-width:   40rem;
        margin-top:  var(--space-sm);
        color:       var(--colour-text-tertiary);
        line-height: var(--font-leading-relaxed);
    }

</style>
