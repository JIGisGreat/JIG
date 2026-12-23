/* A zip made by hand for the browser suite's files (`xlsx-file.ts`, `docx-file.ts`): each part
   stored as it is, without compression. */

import { crc32 } from 'node:zlib';

/** A zip of the parts, each stored as it is. */
export function storedZip(parts: [string, string | Buffer][]): Buffer {
	const local: Buffer[] = [];
	const central: Buffer[] = [];
	let offset = 0;
	for (const [name, text] of parts) {
		const data = typeof text === 'string' ? Buffer.from(text, 'utf8') : text;
		const file = Buffer.from(name, 'utf8');
		const crc = crc32(data);
		const head = Buffer.alloc(30);
		head.writeUInt32LE(0x04034b50, 0);
		head.writeUInt16LE(20, 4);
		head.writeUInt32LE(crc, 14);
		head.writeUInt32LE(data.length, 18);
		head.writeUInt32LE(data.length, 22);
		head.writeUInt16LE(file.length, 26);
		local.push(head, file, data);
		const entry = Buffer.alloc(46);
		entry.writeUInt32LE(0x02014b50, 0);
		entry.writeUInt16LE(20, 4);
		entry.writeUInt16LE(20, 6);
		entry.writeUInt32LE(crc, 16);
		entry.writeUInt32LE(data.length, 20);
		entry.writeUInt32LE(data.length, 24);
		entry.writeUInt16LE(file.length, 28);
		entry.writeUInt32LE(offset, 42);
		central.push(entry, file);
		offset += head.length + file.length + data.length;
	}
	const directory = Buffer.concat(central);
	const end = Buffer.alloc(22);
	end.writeUInt32LE(0x06054b50, 0);
	end.writeUInt16LE(central.length / 2, 8);
	end.writeUInt16LE(central.length / 2, 10);
	end.writeUInt32LE(directory.length, 12);
	end.writeUInt32LE(offset, 16);
	return Buffer.concat([...local, directory, end]);
}
