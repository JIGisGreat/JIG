<script lang="ts">

	/* A grid of lines or dots behind something. Lines can carry pulses of light travelling along
	   them, and dots can twinkle, growing and fading at random; both in the grid's colour, brighter,
	   on its own lines and dots, and still under Reduce Motion. */

	import type { SizeList } from "../config/properties.ts";

	type GridType = 'dot' | 'line';
	type Pulses   = 'off' | 'few' | 'many';
	type Twinkle  = 'off' | 'some' | 'lots';

	interface Spark {
		id:       number;
		/** Along the line, or the dot's column, and across it, its row: 0–1 of the box. */
		x:        number;
		y:        number;
		/** Pulses: along a row or down a column, and which way. */
		down:     boolean;
		back:     boolean;
		duration: number;
		delay:    number;
	}

	interface Props {
		type?:    GridType;
		size?:    SizeList;
		colour?:  string;
		opacity?: string;
		/** Lines: pulses travelling along them. */
		pulses?:  Pulses;
		/** Dots: dots growing and fading at random. */
		twinkle?: Twinkle;
		/** Fill the nearest positioned ancestor (an editor area, say) instead of the viewport. */
		contained?: boolean;
	}

	let {
		type    = 'line',
		size    = 'md',
		colour  = 'var(--colour-primary)',
		opacity = 'var(--opacity-5)',
		pulses  = 'off',
		twinkle = 'off',
		contained = false,
	}: Props = $props();

	const PULSES: Record<Pulses, number> = { off: 0, few: 4, many: 10 };
	const TWINKLES: Record<Twinkle, number> = { off: 0, some: 12, lots: 30 };

	const count = $derived(type === 'line' ? PULSES[pulses] : TWINKLES[twinkle]);

	function spark(id: number): Spark {
		const pulse = type === 'line';
		const duration = pulse ? 4 + Math.random() * 4 : 2 + Math.random() * 3;
		return {
			id, x: Math.random(), y: Math.random(), down: Math.random() < 0.5, back: Math.random() < 0.5,
			duration, delay: -Math.random() * duration,
		};
	}

	// Made again when how many changes; each moves to another line or dot as its run ends, so
	// what lights up isn't the same each time round.
	let sparks = $state<Spark[]>([]);
	$effect(() => {
		sparks = Array.from({ length: count }, (_, i) => spark(i));
	});

	function again(i: number) {
		sparks[i] = { ...spark(i), delay: 0 };
	}

</script>

<div class="grid-wrap grid-{type} grid-size-{size}" class:is-contained={contained} style="--grid-colour: {colour}; --grid-opacity: {opacity}" aria-hidden="true">
	{#each sparks as s, i (s.id)}
		{#key s}
			<div
				class={type === 'line' ? 'grid-pulse' : 'grid-twinkle'}
				class:is-down={s.down}
				class:is-back={s.back}
				style="--x: {s.x}; --y: {s.y}; animation-duration: {s.duration}s; animation-delay: {s.delay}s"
				onanimationiteration={() => again(i)}
			></div>
		{/key}
	{/each}
</div>

<style>

	.grid-wrap {
		position: fixed;
		inset: 0;
		pointer-events: none;
		z-index: var(--z-below);
		overflow: hidden;
		container-type: size;
		/* Pulses and twinkles: the grid's colour, six times as strong. */
		--grid-bright: color-mix(in srgb, var(--grid-colour) calc(min(1, var(--grid-opacity) * 6) * 100%), transparent);
	}

	.is-contained { position: absolute; }

	.grid-dot {
		background-image: radial-gradient(
			color-mix(in srgb, var(--grid-colour) calc(var(--grid-opacity) * 100%), transparent)
				var(--border-width-sm),
			transparent var(--border-width-sm)
		);
	}

	.grid-line {
		background-image:
			linear-gradient(
				to right,
				color-mix(in srgb, var(--grid-colour) calc(var(--grid-opacity) * 100%), transparent)
					var(--border-width-sm),
				transparent var(--border-width-sm)
			),
			linear-gradient(
				to bottom,
				color-mix(in srgb, var(--grid-colour) calc(var(--grid-opacity) * 100%), transparent)
					var(--border-width-sm),
				transparent var(--border-width-sm)
			);
	}

	.grid-size-sm { --grid-cell: var(--space-md);  }
	.grid-size-md { --grid-cell: var(--space-2xl); }
	.grid-size-lg { --grid-cell: var(--space-4xl); }

	.grid-wrap { background-size: var(--grid-cell) var(--grid-cell); }

	/* ── Pulses: a short bright stretch of one line, crossing the box ───────── */

	.grid-pulse {
		position: absolute;
		top: round(down, calc(100cqh * var(--y)), var(--grid-cell));
		left: 0; /* physical: on the grid's lines, which start at the box's top left */
		width: calc(var(--grid-cell) * 4);
		height: var(--border-width-sm);
		background: linear-gradient(to right, transparent, var(--grid-bright), transparent);
		animation: grid-across linear infinite;
	}

	.grid-pulse.is-back { animation-direction: reverse; }

	.grid-pulse.is-down {
		top: 0;
		left: round(down, calc(100cqw * var(--x)), var(--grid-cell)); /* physical: the grid's columns */
		width: var(--border-width-sm);
		height: calc(var(--grid-cell) * 4);
		background: linear-gradient(to bottom, transparent, var(--grid-bright), transparent);
		animation-name: grid-down;
	}

	@keyframes grid-across {
		from { transform: translateX(calc(var(--grid-cell) * -4)); }
		to   { transform: translateX(100cqw); }
	}

	@keyframes grid-down {
		from { transform: translateY(calc(var(--grid-cell) * -4)); }
		to   { transform: translateY(100cqh); }
	}

	/* ── Twinkles: a dot growing bright and fading ──────────────────────────── */

	.grid-twinkle {
		position: absolute;
		left: calc(round(down, calc(100cqw * var(--x)), var(--grid-cell)) + var(--grid-cell) / 2 - var(--border-width-sm) * 2); /* physical: the grid's dots */
		top: calc(round(down, calc(100cqh * var(--y)), var(--grid-cell)) + var(--grid-cell) / 2 - var(--border-width-sm) * 2);
		width: calc(var(--border-width-sm) * 4);
		height: calc(var(--border-width-sm) * 4);
		border-radius: 50%;
		background: var(--grid-bright);
		transform: scale(0);
		animation: grid-twinkle ease-in-out infinite;
	}

	@keyframes grid-twinkle {
		0%, 100% { transform: scale(0);   opacity: 0; }
		50%      { transform: scale(1.5); opacity: 1; }
	}

	:global(:root[data-motion='reduce']) :is(.grid-pulse, .grid-twinkle) { display: none; }
	/* A published page has no `data-motion`: there the reader's system asks for less
	 * (docs/library/sites/publishing.md#background-effects). */
	@media (prefers-reduced-motion: reduce) { :is(.grid-pulse, .grid-twinkle) { display: none; } }

</style>
