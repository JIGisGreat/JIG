<!-- JIG's word mark, the icon's (static/jig-icon.svg) drawn in the text's colour: the JIG
     menu's button on the top bar, and About JIG. Its box is the letters' own, so `height` sets
     how tall they stand. -->
<script lang="ts">

    interface Props {
        /** How tall the letters stand, a CSS length. */
        height?: string;
        /** Its name for a screen reader; leave it out where what holds it is named already. */
        aria_label?: string;
    }

    let { height = '1em', aria_label }: Props = $props();

</script>

<svg class="jm" viewBox="5.83 35.38 200 140.91" style:height={height} role={aria_label ? 'img' : undefined} aria-label={aria_label} aria-hidden={aria_label ? undefined : 'true'}>
    <path d="m 8.1822665,176.28873 q -2.3485124,0 -2.3485124,-2.34852 v -24.33059 q 0,-1.78487 0.939405,-2.81821 L 20.676353,132.88822 q 1.127286,-1.03335 1.127286,-3.0061 V 37.72649 q 0,-2.348512 2.348512,-2.348512 h 34.476163 q 2.348513,0 2.348513,2.348512 v 114.70135 q 0,0.84546 -0.187881,1.59699 -0.187881,0.65758 -0.939405,1.4091 l -19.445684,19.44569 q -1.409107,1.40911 -2.818214,1.40911 z M 71.216336,160.60066 q -2.348513,0 -2.348513,-2.34851 V 37.72649 q 0,-2.348512 2.348513,-2.348512 h 34.382224 q 2.34851,0 2.34851,2.348512 v 120.52566 q 0,2.34851 -2.34851,2.34851 z m 68.670504,0 q -2.16063,0 -3.75762,-1.59699 l -18.7881,-18.7881 q -1.50305,-1.50304 -1.50305,-3.75762 V 59.426746 q 0,-2.160632 1.50305,-3.75762 l 18.7881,-18.7881 q 1.59699,-1.503048 3.75762,-1.503048 h 56.834 q 2.34851,0 2.34851,2.348512 v 32.879175 q 0,2.348512 -2.34851,2.348512 H 158.1113 q -1.31517,0 -2.25458,0.939405 -0.9394,0.845465 -0.9394,2.160632 v 43.870216 q 0,1.22122 0.9394,2.16063 0.93941,0.9394 2.25458,0.9394 h 13.24561 v -13.90319 l -7.79706,-0.18788 q -2.34852,0 -2.34852,-2.34851 V 83.099751 q 0,-2.348512 2.34852,-2.348512 h 39.92471 q 2.34851,0 2.34851,2.348512 v 53.358199 q 0,2.25458 -1.59699,3.75762 l -18.7881,18.7881 q -1.50305,1.59699 -3.75762,1.59699 z" />
</svg>

<style>

    .jm {
        display: block;
        width:   auto;
        fill:    currentColor;
        flex:    none;
    }

</style>
