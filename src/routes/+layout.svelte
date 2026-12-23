<script lang="ts">
	import '#lib/styles/style.css';
	import '@xyflow/svelte/dist/style.css';
	import type { LayoutProps } from './$types';
	import { overlay } from '#lib/state/overlay.svelte.ts';
	import Overlay from '#lib/components/Overlay.svelte';
	import Toaster from '#lib/components/Toaster.svelte';
	import TooltipLayer from '#lib/components/TooltipLayer.svelte';
	import { applyLanguage } from '#lib/i18n/i18n.svelte.ts';
	import { applyMotion } from '#lib/components/motion.svelte.ts';
	import { toastView, type ToastItem } from '#lib/state/toast.svelte.ts';

	let { children }: LayoutProps = $props();

	// The tray's toasts under it, the rest at the bottom (docs/editors/window/tray.md).
	const under_tray = (item: ToastItem) => !!item.tray && toastView.tray;

	// The language's catalogue, for setup and sign-in as for the window
	// (docs/architecture/i18n/language.md#the-language).
	$effect(() => applyLanguage());

	// Reduce Motion, the system's or Preferences' (docs/editors/preferences/interface.md).
	$effect(() => applyMotion());
</script>

{#if overlay.visible}
	<Overlay blur blur_strength="var(--blur-light)" onclick={() => (overlay.visible = false)} />
{/if}

<Toaster position="bottom-center" shows={(item) => !under_tray(item)} />
<Toaster position="top-right" shows={under_tray} inset="var(--window-header-height)" />
<TooltipLayer />

{@render children()}
