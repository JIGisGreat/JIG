<script lang="ts">
	import AccountGate from '#lib/app/account/AccountGate.svelte';
</script>

<svelte:head>
	<title>JIG</title>
</svelte:head>

<main id="main" class="page">
	<AccountGate />
</main>

<style>
	/* The app is the viewport, exactly: no scrollbars, and no scrolling or overscroll past it on
	   touch screens, whose toolbars make 100vh taller than what's shown (1fce). */
	:global(html),
	:global(body) {
		overflow: hidden;
		overscroll-behavior: none;
	}

	.page {
		position: fixed;
		inset: 0;
		overflow: hidden;
		padding: 0;
		margin: 0;
	}
</style>
