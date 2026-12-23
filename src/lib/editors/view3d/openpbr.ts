/* OpenPBR's inputs three's physical model leaves out (docs/editors/3d-viewer.md#shading), added to
   the node material MaterialXLoader makes of an `open_pbr_surface`, from the surface's own input
   nodes, as MaterialX's graph for it (`libraries/bxdf/open_pbr_surface.mtlx`) and its real-time
   shaders work them out:
   - diffuse roughness, three's own EON diffuse;
   - subsurface, as MaterialX's shaders draw it lit by an environment: diffuse in its own colour;
   - the coat's darkening of what's under it, its colour, the roughness it adds to the specular
     beneath, and its anisotropy (its reflection bent as three bends the base's, a GGX of its own
     for a light);
   - transmission's scattering, the light its volume scatters back out once.
   The rest is the loader's. */

import {
	cameraViewMatrix, clamp, clearcoat, clearcoatRoughness, D_GGX_Anisotropic, EnvironmentBRDF, exp, F_Schlick, float,
	log, max, metalness, min, mix, normalView, positionViewDirection, select, specularColor, specularF90, sqrt,
	tangentView, transformNormalToView, transmission, V_GGX_SmithCorrelated_Anisotropic, vec2, vec3, vec4
} from 'three/tsl';
import { MeshPhysicalNodeMaterial, PhysicalLightingModel, type Node, type NodeBuilder } from 'three/webgpu';

// TSL's types follow each node's kind; these are worked out the shader's way, so loosely typed.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type N = any;

/** The surface's inputs, by name: what the document gives and the definition's defaults. */
export type Inputs = Record<string, Node | undefined>;

type DirectInput = Parameters<PhysicalLightingModel['direct']>[0];

const COAT_F0 = vec3(0.04);
const COAT_F90 = float(1);

/** Whether a node is a constant zero: an input set to nothing, as a default's 0 is. */
function zero(node: Node | undefined): boolean {
	const n = node as { isConstNode?: boolean; value?: unknown } | undefined;
	if (!n?.isConstNode) return false;
	const v = n.value;
	if (typeof v === 'number') return v === 0;
	// A colour's or a vector's own numbers, not its flags.
	if (v && typeof v === 'object') return Object.values(v).every((c) => typeof c !== 'number' || c === 0);
	return false;
}

/** OpenPBR's anisotropic roughness: GGX's alpha along the tangent and along the bitangent. */
function anisotropic(roughness: N, anisotropy: N): N {
	const invert: N = float(1).sub(anisotropy);
	const along: N = roughness.mul(roughness).mul(sqrt(float(2).div(invert.mul(invert).add(1))));
	return vec2(along, invert.mul(along));
}

/** An anisotropic coat's frame, in the view's space, and its alphas. */
interface Coat {
	normal: N;
	tangent: N;
	bitangent: N;
	alpha: N;
}

class OpenPbrLighting extends PhysicalLightingModel {
	private scatter: N | null;
	private coat: Coat | null;

	constructor(flags: boolean[], scatter: N | null, coat: Coat | null) {
		super(...flags);
		this.scatter = scatter;
		this.coat = coat;
	}

	/** Three's own work, the coat left out when it's drawn here. */
	private own(work: () => void): void {
		const was = this.clearcoat;
		this.clearcoat = was && !this.coat;
		work();
		this.clearcoat = was;
	}

	private get scattered(): N {
		return this.scatter.mul(transmission).mul((metalness as N).oneMinus());
	}

	direct(input: DirectInput, builder: NodeBuilder): void {
		this.own(() => super.direct(input, builder));
		const l = input.lightDirection as N;
		const v = positionViewDirection as N;
		const h = l.add(v).normalize();
		const colour = input.lightColor as N;
		if (this.coat && this.clearcoat) {
			const { normal: n, tangent: t, bitangent: b, alpha } = this.coat;
			const alphaT = alpha.x.max(0.002);
			const alphaB = alpha.y.max(0.002);
			const dotNL = n.dot(l).clamp();
			const dotNV = n.dot(v).clamp();
			const visible = V_GGX_SmithCorrelated_Anisotropic({ alphaT, alphaB, dotTV: t.dot(v), dotBV: b.dot(v), dotTL: t.dot(l), dotBL: b.dot(l), dotNV, dotNL });
			const facing = D_GGX_Anisotropic({ alphaT, alphaB, dotNH: n.dot(h).clamp(), dotTH: t.dot(h), dotBH: b.dot(h) });
			const fresnel = F_Schlick({ f0: COAT_F0, f90: COAT_F90, dotVH: v.dot(h).clamp() });
			(this.clearcoatSpecularDirect as N).addAssign(dotNL.mul(colour).mul(fresnel).mul(visible).mul(facing));
		}
		if (this.scatter) {
			const fresnel = F_Schlick({ f0: specularColor, f90: specularF90, dotVH: v.dot(h).clamp() }) as N;
			const irradiance = (normalView as N).dot(l).clamp().mul(colour);
			(input.reflectedLight.directSpecular as N).addAssign(irradiance.mul(this.scattered).mul(fresnel.oneMinus()).mul(1 / Math.PI));
		}
	}

	indirectSpecular(builder: NodeBuilder): void {
		this.own(() => super.indirectSpecular(builder));
		const context = builder.context as N;
		if (this.coat && this.clearcoat) {
			const dotNV = this.coat.normal.dot(positionViewDirection).clamp();
			const env = EnvironmentBRDF({ dotNV, specularColor: COAT_F0, specularF90: COAT_F90, roughness: clearcoatRoughness });
			(this.clearcoatSpecularIndirect as N).addAssign((this.clearcoatRadiance as N).mul(env));
		}
		if (this.scatter) {
			// What the interface reflects doesn't reach the volume, as three keeps it from the diffuse.
			const kept = (this.singleScatteringDielectric as N).add(this.multiScatteringDielectric).oneMinus();
			context.reflectedLight.indirectSpecular.addAssign(context.iblIrradiance.mul(this.scattered).mul(kept).mul(1 / Math.PI));
		}
	}

	finish(builder: NodeBuilder): void {
		if (this.coat && this.clearcoat) {
			// The coat's Fresnel by its own normal, not the one bent for its reflection.
			const { outgoingLight } = builder.context as N;
			const fresnel = F_Schlick({ f0: COAT_F0, f90: COAT_F90, dotVH: this.coat.normal.dot(positionViewDirection).clamp() });
			const coat = (this.clearcoatSpecularDirect as N).add(this.clearcoatSpecularIndirect);
			outgoingLight.assign(outgoingLight.mul((clearcoat as N).mul(fresnel).oneMinus()).add(coat.mul(clearcoat)));
		}
		this.own(() => super.finish(builder));
	}
}

/** The loader's material of an `open_pbr_surface`, with what it leaves out drawn, changed where it
    is: `inputs` are the surface's, its defaults among them, `authored` what its document sets. */
export function drawOpenPbr(made: MeshPhysicalNodeMaterial, inputs: Inputs, authored: Inputs): MeshPhysicalNodeMaterial {
	const m = made;
	let scatter: N | null = null;
	let frame: Coat | null = null;
	const i = inputs as Record<string, N>;
	const set = (name: string) => authored[name] !== undefined && !zero(authored[name]);
	const metal = i.base_metalness;

	if (set('base_diffuse_roughness')) m.diffuseRoughnessNode = i.base_diffuse_roughness;

	// A metal has no subsurface: the dielectric's diffuse takes its colour.
	if (set('subsurface_weight')) m.colorNode = mix(m.colorNode as N, i.subsurface_color, i.subsurface_weight.mul(metal.oneMinus()));

	if (set('coat_weight')) frame = coat(m, i, set('coat_roughness_anisotropy'), authored);

	if (set('transmission_weight') && set('transmission_scatter') && set('transmission_depth')) {
		scatter = scattered(i);
	}
	// Its lighting three's with these added, when there are any.
	if (scatter || frame) {
		m.setupLightingModel = () => {
			const flags = [m.useClearcoat, m.useSheen, m.useIridescence, m.useAnisotropy, m.useTransmission, m.useDispersion, m.useRetroreflection, m.useDiffuseRoughness];
			return new OpenPbrLighting(flags, scatter, frame);
		};
	}
	return m;
}

/** What transmission's volume scatters back out once, as a slab of the depth does, lit and seen
    along its normal: its albedo by the share of its extinction that scatters, `ω(1 − e^(−2τ))/8`
    for an even phase. Its absorption and scattering are as MaterialX's graph works them out, the
    scattering reduced by its anisotropy, as forward scattering sends less back. Light scattered
    many times is left out: deep inside, it's mostly absorbed, and what's seen through the volume
    behind it is three's refraction. No depth, no volume. */
function scattered(i: Record<string, N>): N {
	const depth = max(i.transmission_depth, 1e-6);
	const scatter = i.transmission_scatter.div(depth);
	const absorption = log(max(i.transmission_color, vec3(1e-4))).negate().div(depth).sub(scatter);
	// A colour that would absorb less than nothing shifts them all, as MaterialX's graph has it.
	const least = min(absorption.x, min(absorption.y, absorption.z));
	const shifted = select(least.lessThan(0), absorption.sub(least), absorption);
	const scattering = max(scatter.mul(float(1).sub(i.transmission_scatter_anisotropy)), vec3(1e-6));
	const extinction = shifted.add(scattering);
	const albedo = scattering.div(extinction);
	const reflectance = albedo.mul(exp(extinction.mul(depth).mul(-2)).oneMinus()).div(8);
	return select(i.transmission_depth.greaterThan(0), reflectance, vec3(0));
}

/** The coat's effect on what's under it, as MaterialX's graph works it out, and its anisotropy. */
function coat(m: MeshPhysicalNodeMaterial, i: Record<string, N>, anisotropy: boolean, authored: Inputs): Coat | null {
	const weight = i.coat_weight;
	const ior = i.coat_ior;
	const f0 = ior.sub(1).div(ior.add(1)).pow(2);
	// The light the coat reflects back in, which the base absorbs some of each time.
	const inside = float(1).sub(f0.oneMinus().div(ior.mul(ior)));
	const dielectric = mix(i.base_color, i.subsurface_color, i.subsurface_weight);
	const albedo = mix(dielectric, i.base_color.mul(i.specular_weight), i.base_metalness);
	const darkening = vec3(inside.oneMinus()).div(vec3(1).sub(albedo.mul(inside)));
	const under = mix(vec3(1), darkening, weight.mul(i.coat_darkening)).mul(mix(vec3(1), i.coat_color, weight));
	m.colorNode = (m.colorNode as N).mul(under);
	m.specularColorNode = ((m.specularColorNode as N) ?? vec3(1)).mul(under);
	const rough = i.specular_roughness;
	const roughened = min(i.coat_roughness.pow(4).mul(2).add(rough.pow(4)), 1).pow(0.25);
	m.roughnessNode = mix(rough, roughened, weight);
	if (!anisotropy) return null;

	const n = authored.geometry_coat_normal ? transformNormalToView(authored.geometry_coat_normal) : (normalView as N);
	const given = authored.geometry_coat_tangent ? cameraViewMatrix.mul(vec4(authored.geometry_coat_tangent as N, 0)).xyz : (tangentView as N);
	const tangent = given.sub(n.mul(n.dot(given))).normalize();
	const bitangent = n.cross(tangent);
	const alpha = anisotropic(i.coat_roughness, i.coat_roughness_anisotropy);
	const sharp = sqrt(alpha.y);
	m.clearcoatRoughnessNode = sharp;
	// Its reflection seen along a normal bent toward the view, as three's for the base, Filament's.
	const v = positionViewDirection as N;
	const bent = bitangent.cross(v).cross(bitangent).normalize();
	const amount = clamp(i.coat_roughness_anisotropy, 0, 1).mul(sharp.oneMinus()).oneMinus().pow(4);
	m.clearcoatNormalNode = (mix(bent, n, amount) as N).normalize();
	return { normal: n, tangent, bitangent, alpha };
}
