/* JIG's own runtime for the scratch engine, lent from yours (run.mjs): llama.cpp and the model's
   files linked into its data folder, so nothing is downloaded or copied. Your JIG is only read:
   what the engine writes beside a model (its settings) is written in the scratch folder, and
   removing that folder removes the links, never what they point to. They're made once the engine
   has started: a data folder there before it is no first start, which leaves out the default
   content, the behaviour the agent runs among it. */

import { execFileSync } from 'node:child_process';
import { copyFileSync, existsSync, lstatSync, mkdirSync, readFileSync, symlinkSync } from 'node:fs';
import { join } from 'node:path';

/** Your JIG's data folder, as `jig paths` prints it, and its default chat model when that's one
    of JIG's own (`jig:<name>`). */
export function ownJig() {
	const printed = execFileSync('uv', ['run', '--project', 'engine', 'jig', 'paths'], { encoding: 'utf8' });
	const at = (name) => printed.match(new RegExp(`^${name}\\s+(.+)$`, 'm'))?.[1].trim();
	const [config, data] = [at('config'), at('data')];
	if (!config || !data) throw new Error(`jig paths didn't say where JIG keeps its files:\n${printed}`);
	let chat;
	try {
		chat = JSON.parse(readFileSync(join(config, 'settings.json'), 'utf8')).default_models?.chat;
	} catch {
		// No settings yet.
	}
	return { data, chat: chat?.startsWith('jig:') ? chat : undefined };
}

/** Where `own` keeps llama.cpp and its models, once it's checked there's the model `name` to lend. */
export function lendable(own, name) {
	const runtime = join(own.data, 'runtimes', 'llama.cpp');
	const llm = join(own.data, 'models', 'llm');
	if (!existsSync(runtime)) throw new Error('JIG’s llama.cpp isn’t installed (Preferences › System › Runtimes): install it, or name an Ollama server with --ollama.');
	if (!existsSync(join(llm, `${name}.gguf`))) throw new Error(`JIG has no model ${name} (${llm}): name one it has with --model, or an Ollama server with --ollama.`);
	return { runtime, llm };
}

/** A link at `path` to `target`, unless there's one there already. */
function link(target, path) {
	try {
		lstatSync(path);
	} catch {
		symlinkSync(target, path);
	}
}

/** Lend the scratch engine whose JIG_HOME is `home` llama.cpp and the model `name` (with its
    projector, and the embedding model JIG ships, where you have them), from `own`'s data folder.
    Lent again as each pass starts over (fresh.mjs): what's still there stays, the settings copied
    afresh. */
export function lendRuntime(own, home, name) {
	const { runtime, llm } = lendable(own, name);
	const data = join(home, 'data');
	mkdirSync(join(data, 'runtimes'), { recursive: true });
	mkdirSync(join(data, 'models', 'llm'), { recursive: true });
	link(runtime, join(data, 'runtimes', 'llama.cpp'));
	for (const file of [`${name}.gguf`, `${name}.mmproj.gguf`, 'nomic-embed-text.gguf']) {
		if (existsSync(join(llm, file))) link(join(llm, file), join(data, 'models', 'llm', file));
	}
	// The model's settings, a copy, so it loads as yours does and a change stays here.
	if (existsSync(join(llm, 'settings.json'))) copyFileSync(join(llm, 'settings.json'), join(data, 'models', 'llm', 'settings.json'));
}
