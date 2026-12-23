<!-- Error page — shown for 404s and other HTTP errors: the design system's (ErrorPage), its
     tagline picked at random once it's on the page. -->
<script lang="ts">
	import { page } from '$app/state';
	import { t } from '#lib/i18n/i18n.svelte.ts';
	import ErrorPage from '#lib/components/ErrorPage.svelte';
</script>

<svelte:head>
	<title>{page.status} — {page.data?.settings?.['site.name'] ?? t('Error')}</title>
</svelte:head>

<main id="main">
	<ErrorPage status={page.status} message={page.error?.message} />
</main>
