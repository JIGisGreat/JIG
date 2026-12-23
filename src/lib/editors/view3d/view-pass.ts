/* The 3D Viewer's colour (docs/editors/3d-viewer.md#colour-management): the scene drawn linear
   into a half-float target, smoothed by four samples a pixel, then drawn to the view through the
   Image Viewer's view transform, so the area's Colour Management is the Image Viewer's. The
   transform is `#lib/colour/view-transform.ts`'s maths in TSL, as WebGPURenderer draws with
   either of its backends, its matrices and constants taken from there. Where nothing is drawn
   stays clear, and the theme's background shows through: in Solid, as Material Preview draws its
   room behind the model. The renderer's own output is left linear and untouched
   (`LinearSRGBColorSpace`, no tone mapping), as this pass encodes it. */

import { HalfFloatType, Matrix3, Vector2, type Camera, type Object3D } from 'three';
import { clamp, Fn, log2, mat3, max, mix, pow, select, step, texture, uniform, uv, vec3, vec4 } from 'three/tsl';
import { NodeMaterial, QuadMesh, RenderTarget, type Node, type WebGPURenderer } from 'three/webgpu';
import { AGX, viewUniforms, type ViewSettings } from '#lib/colour/view-transform.ts';

type Vec3Node = Node<'vec3'>;

const matrix = (rows: number[][]) => mat3(new Matrix3().set(...(rows.flat() as Parameters<Matrix3['set']>)));
const INSET = matrix(AGX.inset);
const OUTSET = matrix(AGX.outset);

/** AgX's sigmoid, the polynomial `view-transform.ts`'s `sigmoid` is. */
const sigmoid = (x: Vec3Node) => {
	const x2 = x.mul(x);
	const x4 = x2.mul(x2);
	return x4.mul(x2).mul(15.5).sub(x4.mul(x).mul(40.14)).add(x4.mul(31.96)).sub(x2.mul(x).mul(6.868)).add(x2.mul(0.4298)).add(x.mul(0.1191)).sub(0.00232);
};

const agx = (v: Vec3Node) => {
	const ev = clamp(log2(max(INSET.mul(v), vec3(1e-10))), AGX.minEv, AGX.maxEv);
	return OUTSET.mul(sigmoid(ev.sub(AGX.minEv).div(AGX.maxEv - AGX.minEv)));
};

const toSrgb = (v: Vec3Node) => {
	const l = clamp(v, 0, 1);
	return mix(l.mul(12.92), pow(l, vec3(1 / 2.4)).mul(1.055).sub(0.055), step(0.0031308, l));
};

export class ViewPass {
	private target = new RenderTarget(1, 1, { type: HalfFloatType, samples: 4 });
	private view = uniform(0, 'int');
	private exposure = uniform(1);
	private power = uniform(1);
	private material = new NodeMaterial();
	private quad = new QuadMesh(this.material);
	private size = new Vector2();

	constructor() {
		const shown = Fn(() => {
			const c = texture(this.target.texture, uv());
			const linear = select(c.a.greaterThan(0), c.rgb.div(c.a), vec3(0));
			const lit = linear.mul(this.exposure);
			const viewed = select(this.view.equal(1), agx(lit), select(this.view.equal(2), lit, toSrgb(lit)));
			return vec4(clamp(pow(clamp(viewed, 0, 1), vec3(this.power)), 0, 1).mul(c.a), c.a);
		});
		this.material.fragmentNode = shown();
		this.material.depthTest = false;
		this.material.depthWrite = false;
	}

	/** The scene drawn through the view transform, into the view, or into `output` to be read back. */
	render(renderer: WebGPURenderer, scene: Object3D, camera: Camera, settings: ViewSettings, output: RenderTarget | null = null): void {
		renderer.getDrawingBufferSize(this.size);
		if (this.target.width !== this.size.x || this.target.height !== this.size.y) this.target.setSize(this.size.x, this.size.y);
		renderer.setClearColor(0x000000, 0);
		renderer.setRenderTarget(this.target);
		renderer.clear();
		renderer.render(scene, camera);
		renderer.setRenderTarget(null);
		const u = viewUniforms(settings);
		this.view.value = u.view;
		this.exposure.value = u.exposure;
		this.power.value = u.power;
		renderer.setRenderTarget(output);
		this.quad.render(renderer);
		renderer.setRenderTarget(null);
	}

	dispose(): void {
		this.target.dispose();
		this.material.dispose();
	}
}
