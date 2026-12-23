/* The view transform (docs/editors/image-viewer.md#colour-management), as Blender's
   Color Management panel has it: Display sRGB, View Standard, AgX or Raw, Exposure in stops
   applied to the scene's linear values first, and Gamma applied to the display's after. The GLSL is drawn by
   `gl-picture.ts`, and the 3D Viewer's TSL (`editors/view3d/view-pass.ts`) builds the same from
   `AGX`; the same maths in JavaScript gives a sampled pixel's colour as shown, and is
   tested beside it (`view-transform.test.ts`), so the two are kept the same by hand.

   AgX is Troy Sobotka's, by the widely used fitted curve (Benjamin Wrensch's minimal AgX): its
   inset matrix, a log2 encoding from -12.47393 to 4.026069 stops, a polynomial sigmoid, and the
   matrix's inverse, giving values encoded for the display. Blender's own AgX is an OpenColorIO
   LUT with a wider range, so the two are close but not the same. */

export type View = 'standard' | 'agx' | 'raw';

export interface ViewSettings {
	view: View;
	/** Stops: each doubles the scene's values. */
	exposure: number;
	/** Applied to the display's values, as a power of 1 / gamma. */
	gamma: number;
}

export const VIEWS: readonly View[] = ['standard', 'agx', 'raw'];
export const VIEW_DEFAULTS: Readonly<ViewSettings> = { view: 'standard', exposure: 0, gamma: 1 };

/** Blender's ranges: Exposure from -32 to 32 (dragged from -10 to 10), Gamma to 5, from just
    over 0 here, as a power of 1 / 0 has no value. */
export const EXPOSURE = { min: -32, max: 32, soft_min: -10, soft_max: 10 };
export const GAMMA = { min: 0.01, max: 5 };

export type RGB = [number, number, number];

const clamp01 = (v: number) => Math.min(1, Math.max(0, v));

/** An sRGB-encoded value (0 to 1) made linear, as a picture's eight bits are. */
export const toLinear = (s: number): number => (s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4);

/** A linear value encoded for an sRGB display: Standard. */
export const toSrgb = (l: number): number => (l <= 0.0031308 ? l * 12.92 : 1.055 * l ** (1 / 2.4) - 0.055);

// AgX's matrices, by rows: the inset into its working space, and back out.
const INSET: RGB[] = [
	[0.842479062253094, 0.0784335999999992, 0.0792237451477643],
	[0.0423282422610123, 0.878468636469772, 0.0791661274605434],
	[0.0423756549057051, 0.0784336, 0.879142973793104]
];
const OUTSET: RGB[] = [
	[1.19687900512017, -0.0980208811401368, -0.0990297440797205],
	[-0.0528968517574562, 1.15190312990417, -0.0989611768448433],
	[-0.0529716355144438, -0.0980434501171241, 1.15107367264116]
];
const MIN_EV = -12.47393;
const MAX_EV = 4.026069;

/** AgX's matrices, by rows, and its range in stops, for the 3D Viewer's TSL (`editors/view3d/view-pass.ts`). */
export const AGX = { inset: INSET, outset: OUTSET, minEv: MIN_EV, maxEv: MAX_EV } as const;

const times = (m: RGB[], v: RGB): RGB => m.map((r) => r[0] * v[0] + r[1] * v[1] + r[2] * v[2]) as RGB;

/** AgX's sigmoid, a polynomial fitted to its curve over the encoded 0 to 1. */
function sigmoid(x: number): number {
	const x2 = x * x;
	const x4 = x2 * x2;
	return 15.5 * x4 * x2 - 40.14 * x4 * x + 31.96 * x4 - 6.868 * x2 * x + 0.4298 * x2 + 0.1191 * x - 0.00232;
}

export function agx(linear: RGB): RGB {
	const encoded = times(INSET, linear).map((v) => {
		const ev = Math.min(MAX_EV, Math.max(MIN_EV, Math.log2(Math.max(v, 1e-10))));
		return sigmoid((ev - MIN_EV) / (MAX_EV - MIN_EV));
	}) as RGB;
	return times(OUTSET, encoded);
}

/** A colour's scene-linear values as the view shows them: display-encoded, each 0 to 1. */
export function displayed(linear: RGB, s: ViewSettings): RGB {
	const scale = 2 ** s.exposure;
	const lit = linear.map((v) => v * scale) as RGB;
	const shown: RGB = s.view === 'agx' ? agx(lit) : s.view === 'raw' ? lit : (lit.map((v) => toSrgb(clamp01(v))) as RGB);
	const power = 1 / Math.max(GAMMA.min, s.gamma);
	return shown.map((v) => clamp01(clamp01(v) ** power)) as RGB;
}

/** The same in GLSL ES 3.00: `vec3 view_transform(vec3 linear)`, given its uniforms. */
export const VIEW_GLSL = /* glsl */ `
uniform int u_view;        // 0 Standard, 1 AgX, 2 Raw
uniform float u_exposure;  // 2 to the exposure
uniform float u_power;     // 1 / gamma

const mat3 AGX_INSET = mat3(
	${INSET.map((_, c) => INSET.map((r) => r[c]).join(', ')).join(',\n\t')});
const mat3 AGX_OUTSET = mat3(
	${OUTSET.map((_, c) => OUTSET.map((r) => r[c]).join(', ')).join(',\n\t')});

vec3 agx_sigmoid(vec3 x) {
	vec3 x2 = x * x;
	vec3 x4 = x2 * x2;
	return 15.5 * x4 * x2 - 40.14 * x4 * x + 31.96 * x4 - 6.868 * x2 * x + 0.4298 * x2 + 0.1191 * x - 0.00232;
}

vec3 agx(vec3 v) {
	v = clamp(log2(max(AGX_INSET * v, vec3(1e-10))), ${MIN_EV}, ${MAX_EV});
	return AGX_OUTSET * agx_sigmoid((v - ${MIN_EV}) / (${MAX_EV - MIN_EV}));
}

vec3 to_srgb(vec3 l) {
	l = clamp(l, 0.0, 1.0);
	return mix(l * 12.92, 1.055 * pow(l, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, l));
}

vec3 view_transform(vec3 linear) {
	vec3 lit = linear * u_exposure;
	vec3 shown = u_view == 1 ? agx(lit) : u_view == 2 ? lit : to_srgb(lit);
	return clamp(pow(clamp(shown, 0.0, 1.0), vec3(u_power)), 0.0, 1.0);
}
`;

/** The uniforms' values for some settings. */
export const viewUniforms = (s: ViewSettings) => ({
	view: Math.max(0, VIEWS.indexOf(s.view)),
	exposure: 2 ** s.exposure,
	power: 1 / Math.max(GAMMA.min, s.gamma)
});
