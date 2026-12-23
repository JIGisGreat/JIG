/* A 3D file's thumbnail drawn (docs/editors/file-browser/previews.md#3d-files): its binary glTF
   read as the 3D Viewer reads it (`scene-model.ts`), shaded Solid in its materials' colours under
   the viewer's studio light, framed from the viewer's starting angle and drawn through the view
   transform's Standard, where nothing is drawn clear. One renderer, the viewer's WebGPURenderer,
   made the first time and kept, as a page has few GPU contexts to spare; each picture is drawn
   into a target and read back, rather than copied off a canvas that's never shown, which WebGPU
   needn't keep. Loaded with three.js, the first time one's drawn. */

import { LinearSRGBColorSpace, NoToneMapping, PerspectiveCamera, Scene } from 'three';
import { RenderTarget, WebGPURenderer } from 'three/webgpu';
import { VIEW_DEFAULTS } from '#lib/colour/view-transform.ts';
import { readModel } from './scene-model.ts';
import { Studio } from './studio.ts';
import { ViewPass } from './view-pass.ts';
import { basis, eye, HOME_POSE, LENS, quaternion, verticalFov, type Pose, type Vec3 } from './view3d-view.ts';

interface Drawer {
	renderer: WebGPURenderer;
	pass: ViewPass;
	scene: Scene;
	studio: Studio;
	camera: PerspectiveCamera;
	output: RenderTarget;
}

let drawer: Promise<Drawer> | null = null;

/** The space left around the geometry, a part of the view's width. */
const MARGIN = 0.08;

/** The viewer's starting angle, as close as the box's corners fit a square view: closer than
    the viewer's Frame All, which fits a sphere around the box, as a thumbnail is small. */
function fitted(min: Vec3, max: Vec3, fov: number): Pose {
	const target: Vec3 = [(min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2];
	const { right, up, back } = basis(HOME_POSE.az, HOME_POSE.el);
	const tan = Math.tan(fov / 2) * (1 - 2 * MARGIN);
	const dot = (a: Vec3, b: Vec3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
	let dist = 1e-3;
	for (let i = 0; i < 8; i++) {
		const c: Vec3 = [i & 1 ? max[0] : min[0], i & 2 ? max[1] : min[1], i & 4 ? max[2] : min[2]].map((v, k) => v - target[k]) as Vec3;
		// Far enough that the corner is inside the view across and up, in front of the camera.
		dist = Math.max(dist, Math.max(Math.abs(dot(c, right)), Math.abs(dot(c, up))) / tan + dot(c, back));
	}
	return { ...HOME_POSE, target, dist };
}

async function make(): Promise<Drawer> {
	const canvas = document.createElement('canvas');
	const renderer = new WebGPURenderer({ canvas, alpha: true, antialias: false });
	renderer.toneMapping = NoToneMapping;
	renderer.outputColorSpace = LinearSRGBColorSpace;
	renderer.setPixelRatio(1);
	// A device or context lost is made again for the next thumbnail.
	renderer.onDeviceLost = () => forget();
	await renderer.init();
	const scene = new Scene();
	const studio = new Studio();
	scene.add(...studio.lights);
	return { renderer, pass: new ViewPass(), scene, studio, camera: new PerspectiveCamera(), output: new RenderTarget(1, 1) };
}

function forget(): void {
	const gone = drawer;
	drawer = null;
	void gone?.then((d) => {
		d.pass.dispose();
		d.output.dispose();
		d.renderer.dispose();
	}, () => {});
}

/** The pixels read back as a picture: their alpha made straight, as the view pass leaves it
    multiplied in, and their rows turned top first where WebGL gave them bottom first. */
function picture(read: Uint8Array, size: number, bottomFirst: boolean): ImageData {
	const out = new ImageData(size, size);
	const row = size * 4;
	for (let y = 0; y < size; y++) {
		const from = (bottomFirst ? size - 1 - y : y) * row;
		for (let i = 0; i < row; i += 4) {
			const a = read[from + i + 3];
			const k = a ? 255 / a : 0;
			const at = y * row + i;
			out.data[at] = Math.min(255, Math.round(read[from + i] * k));
			out.data[at + 1] = Math.min(255, Math.round(read[from + i + 1] * k));
			out.data[at + 2] = Math.min(255, Math.round(read[from + i + 2] * k));
			out.data[at + 3] = a;
		}
	}
	return out;
}

/** A geometry's binary glTF drawn as a PNG `size` pixels square. */
export async function drawThumbnail(glb: ArrayBuffer, size: number): Promise<Blob> {
	const model = await readModel(glb);
	const d = await (drawer ??= make().catch((e) => {
		drawer = null;
		throw e;
	}));
	try {
		d.renderer.setSize(size, size, false);
		model.shade('solid', 'material');
		d.scene.add(model.root);
		const fov = verticalFov(LENS.default, 1);
		const pose = fitted(model.info.min, model.info.max, fov);
		const c = d.camera;
		c.position.set(...eye(pose));
		c.quaternion.set(...quaternion(pose.az, pose.el));
		c.fov = (fov * 180) / Math.PI;
		c.aspect = 1;
		c.near = pose.dist / 100;
		c.far = pose.dist * 100;
		c.updateProjectionMatrix();
		c.updateMatrixWorld();
		d.studio.aim(pose);
		if (d.output.width !== size) d.output.setSize(size, size);
		d.pass.render(d.renderer, d.scene, c, VIEW_DEFAULTS, d.output);
		const read = (await d.renderer.readRenderTargetPixelsAsync(d.output, 0, 0, size, size)) as Uint8Array;
		const canvas = document.createElement('canvas');
		canvas.width = canvas.height = size;
		canvas.getContext('2d')!.putImageData(picture(read, size, !(d.renderer.backend as { isWebGPUBackend?: boolean }).isWebGPUBackend), 0, 0);
		return await new Promise<Blob>((done, fail) => canvas.toBlob((b) => (b ? done(b) : fail(new Error('The thumbnail could not be drawn'))), 'image/png'));
	} finally {
		d.scene.remove(model.root);
		model.dispose();
	}
}
