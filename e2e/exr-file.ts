/* A small EXR made by hand for the browser suite: one part, scanlines with no compression, each
   channel in half floats and the same value at every pixel, as the least OpenEXR reads. Channels
   are named as a layered file names them (`R`, `diffuse.R`). */

/** A float as a half's sixteen bits, for the values a test uses (normal numbers and 0). */
function half(v: number): number {
	if (v === 0) return 0;
	const sign = v < 0 ? 0x8000 : 0;
	const a = Math.abs(v);
	const exp = Math.floor(Math.log2(a));
	const frac = Math.round((a / 2 ** exp - 1) * 1024);
	return sign | ((exp + 15) << 10) | frac;
}

export function makeExr(width: number, height: number, channels: Record<string, number>): Buffer {
	const names = Object.keys(channels).sort();
	const parts: Buffer[] = [];
	const int = (n: number) => { const b = Buffer.alloc(4); b.writeInt32LE(n); return b; };
	const float = (n: number) => { const b = Buffer.alloc(4); b.writeFloatLE(n); return b; };
	const text = (s: string) => Buffer.from(`${s}\0`, 'latin1');
	const attr = (name: string, type: string, value: Buffer) => parts.push(text(name), text(type), int(value.length), value);

	parts.push(Buffer.from([0x76, 0x2f, 0x31, 0x01]), int(2));
	const list = Buffer.concat([...names.map((n) => Buffer.concat([text(n), int(1), Buffer.from([0, 0, 0, 0]), int(1), int(1)])), Buffer.from([0])]);
	attr('channels', 'chlist', list);
	attr('compression', 'compression', Buffer.from([0]));
	const box = Buffer.concat([int(0), int(0), int(width - 1), int(height - 1)]);
	attr('dataWindow', 'box2i', box);
	attr('displayWindow', 'box2i', box);
	attr('lineOrder', 'lineOrder', Buffer.from([0]));
	attr('pixelAspectRatio', 'float', float(1));
	attr('screenWindowCenter', 'v2f', Buffer.concat([float(0), float(0)]));
	attr('screenWindowWidth', 'float', float(1));
	parts.push(Buffer.from([0]));

	// A line a block: its y, its size, then each channel's values in turn.
	const size = names.length * width * 2;
	const start = parts.reduce((n, b) => n + b.length, 0) + height * 8;
	const offsets = Buffer.alloc(height * 8);
	const blocks: Buffer[] = [];
	for (let y = 0; y < height; y++) {
		offsets.writeBigUInt64LE(BigInt(start + y * (8 + size)), y * 8);
		const line = Buffer.alloc(size);
		names.forEach((n, c) => { for (let x = 0; x < width; x++) line.writeUInt16LE(half(channels[n]), (c * width + x) * 2); });
		blocks.push(int(y), int(size), line);
	}
	return Buffer.concat([...parts, offsets, ...blocks]);
}
