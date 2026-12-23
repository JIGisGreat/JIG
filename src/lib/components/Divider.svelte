<script lang="ts">

    import type { ColourList, SizeList } from "../config/properties.ts";

    interface Props {
        thickness?: SizeList;
        colour?:    ColourList;
    }

    let {
        thickness = 'sm',
        colour    = 'normal',
    }: Props = $props();

</script>

<hr class="divider-{thickness} divider-{colour}">

<style>

    .divider-sm {
        height: var(--border-width-sm);
   }

    .divider-md {
        height: var(--border-width-md);
   }

    .divider-lg {
        height: var(--border-width-lg);
    }

    .divider-normal {
        background: linear-gradient(90deg, rgb(0,0,0,0) 0%, var(--colour-border-default) 25%, var(--colour-border-default) 75%, rgb(0,0,0,0) 100%);
    }

    .divider-primary {
        background: linear-gradient(90deg, rgb(0,0,0,0) 0%, var(--colour-primary) 25%, var(--colour-primary) 75%, rgb(0,0,0,0) 100%);
    }

    .divider-accent {
        background: linear-gradient(90deg, rgb(0,0,0,0) 0%, var(--colour-accent) 25%, var(--colour-accent) 75%, rgb(0,0,0,0) 100%);
    }

</style>