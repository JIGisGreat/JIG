/* Model files with only a header, for tests of what JIG reads from one, without a model. */

/** A GGUF file with only a header: a model of `label` parameters and `architecture` (llama),
    whose chat template is given tools. */
export function gguf(label: string, architecture = 'llama'): Buffer {
	const text = (t: string) => {
		const b = Buffer.from(t);
		const n = Buffer.alloc(8);
		n.writeBigUInt64LE(BigInt(b.length));
		return Buffer.concat([n, b]);
	};
	const head = Buffer.alloc(24);
	head.write('GGUF', 0);
	head.writeUInt32LE(3, 4);
	head.writeBigUInt64LE(0n, 8);
	head.writeBigUInt64LE(3n, 16);
	const type = Buffer.alloc(4);
	type.writeUInt32LE(8);
	const kv = (k: string, v: string) => Buffer.concat([text(k), type, text(v)]);
	const template = kv('tokenizer.chat_template', '{% if tools %}{{ tools }}{% endif %}');
	return Buffer.concat([head, kv('general.architecture', architecture), kv('general.size_label', label), template, Buffer.alloc(4096)]);
}
