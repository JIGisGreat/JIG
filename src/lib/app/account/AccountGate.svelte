<!-- What the page shows for the account (docs/architecture/sign-in/README.md): the first-start
     notice until it's answered (docs/architecture/safeguards/image-safety-check.md#the-notice), before
     anything else, sign-in off too; then setup while there's
     no account, sign-in without a session, and the window once signed in, with the locked bar over
     it while the secrets are locked. Setup and sign-in are pages of their own: the window isn't
     on the page under them, so nothing it showed can be found there. It isn't drawn before the
     first sign-in, since all it asks for would be refused; when a session ends it's taken off
     the page, its open documents kept in their stores, and drawn again at sign-in, so nothing
     unsaved is lost. Leaving the page with unsaved changes asks first, under sign-in too. Given a
     `wall`, it's a wall display's page, `/full/<dashboard>`, and shows that in place of the window
     (docs/editors/dashboard/wall-display.md). -->
<script lang="ts">

    import { onMount } from 'svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import SignIn from './SignIn.svelte';
    import Setup from './Setup.svelte';
    import FirstStartNotice from './FirstStartNotice.svelte';
    import UnlockBar from './UnlockBar.svelte';
    import PlainHttpBar from './PlainHttpBar.svelte';
    import { account, loadAccount, needsNotice, needsSetup, needsSignIn } from './account.svelte.ts';
    import { editable } from '../editable.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** The dashboard a wall display shows, by its id. */
        wall?: string;
    }

    let { wall }: Props = $props();

    // Signed in at least once: the window's stores are loaded, and kept from then on.
    let shown = $state(false);
    // Whether anything open has unsaved changes, once the window's stores are loaded.
    let unsaved: (() => boolean) | null = null;

    onMount(loadAccount);

    $effect(() => {
        if (account.status === 'ready' && account.signed_in && !needsSetup() && !needsNotice()) shown = true;
    });

    $effect(() => {
        if (shown && !unsaved) void import('../saving.svelte.ts').then((m) => (unsaved = m.unsavedWork));
    });

    const locked = $derived(shown && account.signed_in && account.locked && !account.setup && !account.later);

    function beforeunload(e: BeforeUnloadEvent) {
        if (unsaved?.()) e.preventDefault();
    }

    // Setup, sign-in and the wait have no menus, so no browser one either, but in their text
    // fields; the window does the same for itself (docs/editors/window/commands.md#context-menus).
    const windowless = $derived(needsNotice() || needsSetup() || needsSignIn() || !shown);

    function contextmenu(e: MouseEvent) {
        if (windowless && !editable(e.target)) e.preventDefault();
    }

</script>

<svelte:window onbeforeunload={beforeunload} oncontextmenu={contextmenu} />

{#if needsNotice()}
    <FirstStartNotice />
{:else if needsSetup()}
    <Setup />
{:else if needsSignIn()}
    <SignIn />
{:else if shown}
    <div class="ag">
        {#if locked}<UnlockBar />{/if}
        {#if account.plain_http && !account.http_later && !wall}<PlainHttpBar />{/if}
        <div class="ag-window">
            {#if wall}
                {#await import('../wall/WallDisplay.svelte') then { default: WallDisplay }}
                    <WallDisplay dashboard={wall} />
                {/await}
            {:else}
                {#await import('../Window.svelte') then { default: Window }}
                    <Window />
                {/await}
            {/if}
        </div>
    </div>
{:else if account.status !== 'ready'}
    <div class="ag-wait" role="status">
        <Spinner size="1rem" />
        {account.status === 'loading' ? t('Connecting to the engine…') : t("Can't reach the engine: trying again…")}
    </div>
{/if}

<style>

    .ag {
        display:        flex;
        flex-direction: column;
        width:          100%;
        height:         100%;
    }

    .ag-window {
        display:    grid;
        flex:       1;
        min-height: 0;
    }

    .ag-wait {
        display:         flex;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        height:          100%;
        font-family:     var(--font-family-body);
        color:           var(--colour-text-secondary);
    }

</style>
