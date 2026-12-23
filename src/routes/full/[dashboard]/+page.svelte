<!-- A wall display: one dashboard alone, full screen (docs/editors/dashboard/wall-display.md),
     behind sign-in as the window is. -->
<script lang="ts">
	import AccountGate from '#lib/app/account/AccountGate.svelte';
	import type { PageProps } from './$types';

	let { params }: PageProps = $props();
</script>

<main id="main" class="page">
	<AccountGate wall={params.dashboard} />
</main>

<style>
	/* The page is the viewport, as the window's (../../+page.svelte). */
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
