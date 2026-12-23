/* A picture drawn on WebGL2 through the view transform (`view-transform.ts`), for any canvas that
   shows one: the Image Viewer's, the Media Player's, and later the 3D Viewer's. Its source is a
   decoded picture (eight bits, sRGB, its alpha straight), half floats (linear, premultiplied, an
   EXR's) or a `<video>`, whose frame is put on the GPU again as each is shown (`frame()`), kept
   on the GPU as tiles no bigger than the context allows, so a change of view, exposure or gamma
   is one draw. Display Channels is drawn here too, as Blender's: the colour with
   its alpha over what's behind, opaque, the alpha as grey, or one channel as grey through the
   view. */

import { VIEW_GLSL, viewUniforms, type ViewSettings } from './view-transform.ts';

export type PictureSource =
	| { kind: 'bitmap'; bitmap: ImageBitmap }
	| { kind: 'half'; width: number; height: number; bits: Uint16Array }
	| { kind: 'video'; video: HTMLVideoElement };

/** Blender's Display Channels, in the shader's order. */
export const CHANNELS = ['colour_alpha', 'colour', 'alpha', 'r', 'g', 'b'] as const;
export type Channel = (typeof CHANNELS)[number];

export interface PictureDraw {
	/** Where the picture is drawn, in CSS pixels from the canvas's top left. */
	rect: { left: number; top: number; width: number; height: number };
	/** The canvas's size in CSS pixels, and device pixels to one of them. */
	width: number;
	height: number;
	scale: number;
	settings: ViewSettings;
	channels: Channel;
	/** Pixels drawn square past 1:1, as Blender draws them. */
	pixelated: boolean;
}

interface Tile {
	x: number;
	y: number;
	w: number;
	h: number;
	texture: WebGLTexture;
}

const VERTEX = /* glsl */ `#version 300 es
uniform vec4 u_rect;   // left, top, right, bottom in clip space
out vec2 v_uv;
void main() {
	vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1);
	v_uv = corner;
	gl_Position = vec4(mix(u_rect.xy, u_rect.zw, corner), 0.0, 1.0);
}`;

const FRAGMENT = /* glsl */ `#version 300 es
precision highp float;
uniform sampler2D u_image;
uniform bool u_premultiplied;
uniform int u_channels;
in vec2 v_uv;
out vec4 colour;
${VIEW_GLSL}
void main() {
	vec4 c = texture(u_image, v_uv);
	vec3 straight = u_premultiplied && c.a > 0.0 ? c.rgb / c.a : c.rgb;
	float a = clamp(c.a, 0.0, 1.0);
	if (u_channels == 2) { colour = vec4(vec3(a), 1.0); return; }
	vec3 linear = u_channels == 3 ? vec3(straight.r) : u_channels == 4 ? vec3(straight.g) : u_channels == 5 ? vec3(straight.b) : straight;
	vec3 shown = view_transform(linear);
	colour = u_channels == 0 ? vec4(shown * a, a) : vec4(shown, 1.0);
}`;

function shader(gl: WebGL2RenderingContext, type: number, source: string): WebGLShader {
	const s = gl.createShader(type)!;
	gl.shaderSource(s, source);
	gl.compileShader(s);
	if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) ?? 'shader');
	return s;
}

export class GlPicture {
	private gl: WebGL2RenderingContext;
	private program!: WebGLProgram;
	private at: Record<string, WebGLUniformLocation | null> = {};
	private tiles: Tile[] = [];
	private source: PictureSource | null = null;
	private mipHalf = false;
	private reader: WebGLFramebuffer | null = null;
	private last: PictureDraw | null = null;
	width = 0;
	height = 0;

	/** A picture on a canvas, or null where the browser has no WebGL2. */
	static on(canvas: HTMLCanvasElement): GlPicture | null {
		const gl = canvas.getContext('webgl2', { premultipliedAlpha: true, alpha: true, antialias: false, preserveDrawingBuffer: true });
		return gl ? new GlPicture(gl) : null;
	}

	private constructor(gl: WebGL2RenderingContext) {
		this.gl = gl;
		this.setUp();
		const canvas = gl.canvas as HTMLCanvasElement;
		canvas.addEventListener('webglcontextlost', (e) => e.preventDefault());
		canvas.addEventListener('webglcontextrestored', () => {
			this.tiles = [];
			this.reader = null;
			this.setUp();
			if (this.source) void this.set(this.source).then(() => this.last && this.draw(this.last));
		});
	}

	private setUp(): void {
		const gl = this.gl;
		this.mipHalf = !!gl.getExtension('EXT_color_buffer_float') || !!gl.getExtension('EXT_color_buffer_half_float');
		const p = gl.createProgram()!;
		gl.attachShader(p, shader(gl, gl.VERTEX_SHADER, VERTEX));
		gl.attachShader(p, shader(gl, gl.FRAGMENT_SHADER, FRAGMENT));
		gl.linkProgram(p);
		if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p) ?? 'program');
		this.program = p;
		for (const name of ['u_rect', 'u_image', 'u_premultiplied', 'u_channels', 'u_view', 'u_exposure', 'u_power']) this.at[name] = gl.getUniformLocation(p, name);
	}

	/** The picture to draw, its old one let go; tiles of the most a texture can hold. */
	async set(source: PictureSource): Promise<void> {
		this.clear(source);
		this.source = source;
		const gl = this.gl;
		const max = Math.min(gl.getParameter(gl.MAX_TEXTURE_SIZE) as number, 16384);
		const [width, height] = source.kind === 'bitmap' ? [source.bitmap.width, source.bitmap.height]
			: source.kind === 'video' ? [source.video.videoWidth, source.video.videoHeight]
			: [source.width, source.height];
		// A video's frame is one texture, put there again for each frame.
		if (source.kind === 'video' && (width > max || height > max || !width)) return;
		for (let y = 0; y < height; y += max) {
			for (let x = 0; x < width; x += max) {
				const w = Math.min(max, width - x);
				const h = Math.min(max, height - y);
				const part = source.kind === 'bitmap' && (w < width || h < height)
					? await createImageBitmap(source.bitmap, x, y, w, h, { premultiplyAlpha: 'none' })
					: null;
				if (this.source !== source) return part?.close();
				this.tiles.push({ x, y, w, h, texture: this.upload(source, x, y, w, h, part) });
				part?.close();
			}
		}
		this.width = width;
		this.height = height;
	}

	private upload(source: PictureSource, x: number, y: number, w: number, h: number, part: ImageBitmap | null): WebGLTexture {
		const gl = this.gl;
		const texture = gl.createTexture()!;
		gl.bindTexture(gl.TEXTURE_2D, texture);
		gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
		gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
		gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
		if (source.kind !== 'half') {
			// sRGB, so it's sampled linear and filtered in light, as the view transform wants it.
			gl.texImage2D(gl.TEXTURE_2D, 0, gl.SRGB8_ALPHA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, part ?? (source.kind === 'bitmap' ? source.bitmap : source.video));
		} else {
			gl.pixelStorei(gl.UNPACK_ROW_LENGTH, source.width);
			gl.pixelStorei(gl.UNPACK_SKIP_PIXELS, x);
			gl.pixelStorei(gl.UNPACK_SKIP_ROWS, y);
			gl.pixelStorei(gl.UNPACK_ALIGNMENT, 2);
			gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, w, h, 0, gl.RGBA, gl.HALF_FLOAT, source.bits);
			gl.pixelStorei(gl.UNPACK_ROW_LENGTH, 0);
			gl.pixelStorei(gl.UNPACK_SKIP_PIXELS, 0);
			gl.pixelStorei(gl.UNPACK_SKIP_ROWS, 0);
			gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
		}
		const mip = source.kind !== 'half' || this.mipHalf;
		if (mip) gl.generateMipmap(gl.TEXTURE_2D);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, mip ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
		return texture;
	}

	/** A video's frame shown now, put on the GPU and drawn as last drawn; a change of its size
	    (a stream that changes) sets it again. */
	frame(): void {
		const source = this.source;
		if (source?.kind !== 'video') return;
		const { video } = source;
		if (video.videoWidth !== this.width || video.videoHeight !== this.height) {
			void this.set(source).then(() => this.last && this.draw(this.last));
			return;
		}
		const tile = this.tiles[0];
		if (!tile || this.gl.isContextLost() || video.readyState < 2 || video.seeking) return;
		const gl = this.gl;
		gl.bindTexture(gl.TEXTURE_2D, tile.texture);
		gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
		gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
		gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
		// Specified again rather than written into: Chromium copies a video frame on the GPU only
		// for texImage2D, and a 4K frame through texSubImage2D took 100 ms, texImage2D 4.
		gl.texImage2D(gl.TEXTURE_2D, 0, gl.SRGB8_ALPHA8, gl.RGBA, gl.UNSIGNED_BYTE, video);
		gl.generateMipmap(gl.TEXTURE_2D);
		if (this.last) this.draw(this.last);
	}

	draw(d: PictureDraw): void {
		this.last = d;
		const gl = this.gl;
		const canvas = gl.canvas as HTMLCanvasElement;
		const w = Math.max(1, Math.round(d.width * d.scale));
		const h = Math.max(1, Math.round(d.height * d.scale));
		if (canvas.width !== w || canvas.height !== h) {
			canvas.width = w;
			canvas.height = h;
		}
		gl.viewport(0, 0, w, h);
		gl.clearColor(0, 0, 0, 0);
		gl.clear(gl.COLOR_BUFFER_BIT);
		if (!this.tiles.length || gl.isContextLost()) return;
		gl.useProgram(this.program);
		const u = viewUniforms(d.settings);
		gl.uniform1i(this.at.u_image, 0);
		gl.uniform1i(this.at.u_premultiplied, this.source?.kind === 'half' ? 1 : 0);
		gl.uniform1i(this.at.u_channels, Math.max(0, CHANNELS.indexOf(d.channels)));
		gl.uniform1i(this.at.u_view, u.view);
		gl.uniform1f(this.at.u_exposure, u.exposure);
		gl.uniform1f(this.at.u_power, u.power);
		gl.activeTexture(gl.TEXTURE0);
		const clipX = (px: number) => (px / d.width) * 2 - 1;
		const clipY = (px: number) => 1 - (px / d.height) * 2;
		const sx = d.rect.width / this.width;
		const sy = d.rect.height / this.height;
		for (const t of this.tiles) {
			gl.bindTexture(gl.TEXTURE_2D, t.texture);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, d.pixelated ? gl.NEAREST : gl.LINEAR);
			const left = d.rect.left + t.x * sx;
			const top = d.rect.top + t.y * sy;
			gl.uniform4f(this.at.u_rect, clipX(left), clipY(top), clipX(left + t.w * sx), clipY(top + t.h * sy));
			gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
		}
	}

	/** A decoded picture's or a video frame's pixel as stored, its eight bits a channel, read
	    back from the GPU. */
	byteAt(x: number, y: number): number[] | null {
		const gl = this.gl;
		const t = this.tiles.find((t) => x >= t.x && y >= t.y && x < t.x + t.w && y < t.y + t.h);
		if (!t || !this.source || this.source.kind === 'half') return null;
		this.reader ??= gl.createFramebuffer();
		gl.bindFramebuffer(gl.FRAMEBUFFER, this.reader);
		gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t.texture, 0);
		const out = new Uint8Array(4);
		gl.readPixels(x - t.x, y - t.y, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, out);
		gl.bindFramebuffer(gl.FRAMEBUFFER, null);
		return [...out];
	}

	/** Let the picture go, its bitmap too unless it's the one coming (a lost context's). */
	private clear(next: PictureSource | null = null): void {
		for (const t of this.tiles) this.gl.deleteTexture(t.texture);
		this.tiles = [];
		if (this.source?.kind === 'bitmap' && this.source !== next) this.source.bitmap.close();
		this.source = null;
		this.width = this.height = 0;
	}

	dispose(): void {
		this.clear();
		if (this.reader) this.gl.deleteFramebuffer(this.reader);
		this.gl.deleteProgram(this.program);
		this.gl.getExtension('WEBGL_lose_context')?.loseContext();
	}
}
