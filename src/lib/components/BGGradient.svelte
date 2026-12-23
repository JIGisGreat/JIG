<script lang="ts">

    import type { DirectionList } from "../config/properties.ts";

    interface Props {
        direction?: DirectionList;
        colour?:    string;
        opacity?:   string;
        /** Fill the nearest positioned ancestor (an editor area, say) instead of the viewport. */
        contained?: boolean;
    }

    let {
        direction = '135',
        colour    = 'var(--colour-primary)',
        opacity   = 'var(--opacity-10)',
        contained = false,
    }: Props = $props();

</script>

<div class="bg-gradient gradient-direction-{direction}" class:is-contained={contained} style="--bg-colour: {colour}; --bg-opacity: {opacity}"></div>

<style>

    .bg-gradient {
        position: fixed;
		inset: 0;
		pointer-events: none;
		z-index: var(--z-background);
		overflow: hidden;
        min-height: 100vh;
        min-width: 100vw;
        background: linear-gradient(
        var(--gradient-direction),
        color-mix(in srgb, var(--bg-colour)
            calc(var(--bg-opacity) * 100%), transparent) 0%,
        color-mix(in srgb, var(--primitive-neutral-1000)
            calc(var(--opacity-0) * 100%), transparent) 75%);
    }

    .is-contained {
        position:   absolute;
        min-height: 0;
        min-width:  0;
    }

    .gradient-direction-0   {--gradient-direction: 0deg;   }
    .gradient-direction-45  {--gradient-direction: 45deg;  }
    .gradient-direction-90  {--gradient-direction: 90deg;  } 
    .gradient-direction-135 {--gradient-direction: 135deg; }
    .gradient-direction-180 {--gradient-direction: 180deg; }
    .gradient-direction-225 {--gradient-direction: 225deg; }
    .gradient-direction-270 {--gradient-direction: 270deg; }
    .gradient-direction-315 {--gradient-direction: 315deg; }

</style>