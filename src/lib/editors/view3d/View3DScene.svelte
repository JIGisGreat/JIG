<!-- What a 3D Viewer draws, inside Threlte's canvas (docs/editors/3d-viewer.md): the geometry the
     engine sends as binary glTF (`scene-model.ts`), shaded as the area asks, the floor's grid and
     its X and Y axes, the selection's boxes, and Solid's studio light, which turns with the view;
     drawn only when something changes, through the view transform (`view-pass.ts`). The pose is
     the area's `Navigation`'s; `api` is how the editor picks a part under the pointer. -->
<script lang="ts">

    import { onDestroy, untrack } from 'svelte';
    import { useTask, useThrelte } from '@threlte/core/webgpu';
    import { Grid } from '@threlte/extras/webgpu';
    import {
        BufferGeometry, Float32BufferAttribute, Line, LineBasicMaterial, OrthographicCamera,
        PerspectiveCamera, type Texture
    } from 'three';
    import { PMREMGenerator } from 'three/webgpu';
    import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
    import { failure, message } from '#lib/app/errors.ts';
    import { rootChanged } from '#lib/utils/root_changes.svelte.ts';
    import { cssHex } from '#lib/utils/css_colour.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import type { Navigation } from './navigation.svelte.ts';
    import { readModel, sceneColours, type Model, type ModelInfo, type SceneApi } from './scene-model.ts';
    import { Studio } from './studio.ts';
    import { ViewPass } from './view-pass.ts';
    import { glbUrl, view3dSpace } from './view3d-space.svelte.ts';
    import { eye, orthoHalfHeight, quaternion, verticalFov } from './view3d-view.ts';

    interface Props {
        area:     AreaLeaf;
        nav:      Navigation;
        /** What's drawn: a file's path or a geometry's reference. */
        value:    string;
        /** Counted up when the file shown changes on disk, so it's read again. */
        changes:  number;
        api:      SceneApi;
        onmodel:  (info: ModelInfo | null) => void;
        onerror:  (why: string) => void;
    }

    let { area, nav, value, changes, api, onmodel, onerror }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = view3dSpace(area);
    const { renderer, scene, camera, invalidate, renderStage } = useThrelte();

    const perspective = new PerspectiveCamera();
    const orthographic = new OrthographicCamera();
    const pass = new ViewPass();

    // Solid's studio light, which turns with the view.
    const studio = new Studio();
    scene.add(...studio.lights);

    // The viewer's colours, the theme's, read again when the look changes.
    const colours = $derived.by(() => {
        rootChanged();
        return sceneColours();
    });

    // The floor's X and Y axes, Blender's red and green.
    function axisLine(x: number, y: number): Line {
        const g = new BufferGeometry();
        g.setAttribute('position', new Float32BufferAttribute([-x, -y, 0, x, y, 0], 3));
        // Drawn after the grid, which is see-through, so its lines don't grey them.
        const line = new Line(g, new LineBasicMaterial({ transparent: true, depthWrite: false }));
        line.renderOrder = 1;
        return line;
    }
    const axes = [axisLine(1, 0), axisLine(0, 1)];
    scene.add(...axes);

    let model = $state.raw<Model | null>(null);
    let environment: Texture | null = null;

    $effect(() => {
        camera.set(space.ortho ? orthographic : perspective);
        invalidate();
    });

    // The geometry, read again when what's shown changes, or its file does.
    $effect(() => {
        const given = value;
        void changes;
        let gone = false;
        // A newer geometry (a live run's, as a value is dragged) stops the older's download.
        const stop = new AbortController();
        void (async () => {
            try {
                const res = await fetch(glbUrl(given, true), { signal: stop.signal });
                if (!res.ok) throw await failure(res);
                const made = await readModel(await res.arrayBuffer());
                if (gone) return made.dispose();
                made.onchange = invalidate;
                untrack(() => {
                    if (model) {
                        scene.remove(model.root, model.overlay);
                        model.dispose();
                    }
                    scene.add(made.root, made.overlay);
                    model = made;
                    onmodel(made.info);
                });
            } catch (e) {
                if (gone) return;
                // What was drawn before isn't left under the error.
                untrack(() => {
                    if (model) {
                        scene.remove(model.root, model.overlay);
                        model.dispose();
                        model = null;
                    }
                });
                onerror(message(e));
                invalidate();
            }
        })();
        return () => { gone = true; stop.abort(); };
    });

    onDestroy(() => {
        model?.dispose();
        pass.dispose();
        environment?.dispose();
        for (const a of axes) {
            a.geometry.dispose();
            (a.material as LineBasicMaterial).dispose();
        }
    });

    // Shading: Material Preview lit by a studio's room, the others by Solid's lights.
    $effect(() => {
        const m = model;
        const shading = space.shading;
        const colour = space.colour;
        if (!m) return;
        m.colours = colours;
        m.shade(shading, colour);
        if (shading === 'material' && !environment) {
            const pmrem = new PMREMGenerator(renderer);
            environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
            pmrem.dispose();
        }
        scene.environment = shading === 'material' ? environment : null;
        // The room drawn behind too, blurred as Blender's world is (its Blur, 0.5), since three's
        // refraction sees only what's drawn: glass and honey would show the theme through them.
        scene.background = scene.environment;
        scene.backgroundBlurriness = 0.5;
        studio.visible = shading !== 'material';
        invalidate();
    });

    $effect(() => {
        const selected = [...space.selected];
        void colours;
        model?.select(selected);
        invalidate();
    });

    // Anything drawn that changed: drawn again.
    $effect(() => {
        void JSON.stringify(nav.pose);
        void [nav.width, nav.height, space.lens, space.clip_start, space.clip_end, space.floor, space.axes, space.view, space.exposure, space.gamma];
        invalidate();
    });

    // The grid's lines in the theme's colours, its cells a power of ten that suits the zoom.
    const lines = $derived.by(() => {
        rootChanged();
        return { cell: cssHex('var(--colour-border-default)').slice(0, 7), section: cssHex('var(--colour-border-strong)').slice(0, 7) };
    });
    const cell = $derived(10 ** Math.floor(Math.log10(Math.max(nav.pose.dist, 1e-3))) / 10);
    const fade = $derived(Math.max(nav.pose.dist * 12, cell * 100));

    $effect(() => {
        (axes[0].material as LineBasicMaterial).color.set(colours.x);
        (axes[1].material as LineBasicMaterial).color.set(colours.y);
        for (const a of axes) {
            a.visible = space.axes;
            a.scale.setScalar(fade);
        }
    });

    /** The camera shown, posed as the view is. */
    function posed() {
        const p = nav.pose;
        const aspect = nav.aspect;
        const at = eye(p);
        const q = quaternion(p.az, p.el);
        const c = space.ortho ? orthographic : perspective;
        c.position.set(...at);
        c.quaternion.set(...q);
        if (c === perspective) {
            perspective.fov = (verticalFov(space.lens, aspect) * 180) / Math.PI;
            perspective.aspect = aspect;
            perspective.near = space.clip_start;
            perspective.far = space.clip_end;
        } else {
            const half = orthoHalfHeight(p.dist, space.lens, aspect);
            Object.assign(orthographic, { left: -half * aspect, right: half * aspect, top: half, bottom: -half, near: p.dist - space.clip_end / 2, far: p.dist + space.clip_end / 2 });
        }
        c.updateProjectionMatrix();
        c.updateMatrixWorld();
        studio.aim(p);
        return c;
    }

    useTask(() => {
        pass.render(renderer, scene, posed(), { view: space.view, exposure: space.exposure, gamma: space.gamma });
    }, { stage: renderStage, autoInvalidate: false });

    // svelte-ignore state_referenced_locally
    api.pick = async (x, y) => (model ? model.pick(x, y, posed(), renderer) : null);

</script>

{#if space.floor}
    <Grid
        plane="xy"
        infiniteGrid
        cellSize={cell}
        sectionSize={cell * 10}
        cellThickness={0.6}
        sectionThickness={1}
        cellColor={lines.cell}
        sectionColor={lines.section}
        fadeDistance={fade}
        fadeStrength={1.5}
    />
{/if}
