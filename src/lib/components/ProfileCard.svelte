<script lang="ts">

    import Avatar from './Avatar.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        username?:       string;
        url?:            string;
        settings_url?:   string;
        profile_picture?: string;
    }

    let {
        url             = '/',
        username: given_username,
        settings_url    = '/settings',
        profile_picture,
    }: Props = $props();
    const username = $derived(given_username ?? t('Username'));

</script>

<div class="profile">
    <Avatar
        profile_picture={profile_picture}
        username={username}
        url={url}
    />
    <div class="details">
        <p>{username}</p>
        <div class="options">
            <a href={url}>{t('Home')}</a>
            <a href={settings_url}>{t('Settings')}</a>
        </div>
    </div>
</div>

<style>

    .profile {
        display: flex;
        max-width: var(--breakpoint-xs);
        padding: var(--space-md) var(--space-md);
        align-items: center;
        gap: var(--space-md);
    }

    .profile a {
        color: var(--colour-text-on-primary);
        text-decoration: none;
    }

    .profile a:hover {
        color: var(--colour-text-on-secondary);
        text-decoration: none;
    }

    .details {
        display: flex;
        flex-direction: column;
        flex: 1;
        gap: var(--space-2xs);
    }

    .profile .options {
        display: flex;
        column-gap: var(--space-md);
        font-size: var(--font-size-sm)
    }

    .profile .options a {
        text-decoration: none;
        color: var(--colour-text-secondary);
    }

    .profile .options a:hover {
        color: var(--colour-text-primary);
        text-decoration: none;
    }

</style>