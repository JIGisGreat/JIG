/* With no default chat model, the chat offers one (docs/editors/chat/chat-editor.md#no-model-yet):
   of every connection's chat models in the pickers' order, the first whose details say it can use
   tools, or failing that the first whose details say nothing of what it can do (an online
   service's), asked about one at a time and remembered until the models or the defaults change. */

import { onDataChange } from '#lib/app/engine.svelte.ts';
import { fetchModels, knownModels, models, type ModelGroup } from '#lib/graph/models.svelte.ts';
import { modelInfo } from '#lib/editors/agents/models.svelte.ts';

/** The most models asked about before giving up: each is a request to its connection. */
const MOST = 12;

type Offered = { value: string; name: string };

export const offer = $state<{ model: Offered | null; looked: boolean }>({ model: null, looked: false });

let looking: Promise<void> | null = null;
// Bumped when what's offered may have changed: a look started before writes nothing.
let generation = 0;

/** The model to offer of `groups`: one that lists `tools`, else the first that lists nothing. */
async function look(groups: ModelGroup[], mine: number): Promise<void> {
	// Started while a `$derived` is worked out, so nothing is written before this.
	await Promise.resolve();
	if (mine !== generation) return;
	const chat = groups.flatMap((g) => g.models.map((m) => ({ value: m.value, name: m.name })));
	let unknown: Offered | null = null;
	let found: Offered | null = null;
	for (const m of chat.slice(0, MOST)) {
		const info = await modelInfo(m.value);
		if (mine !== generation) return;
		if ('error' in info) continue;
		if (info.capabilities?.includes('tools')) {
			found = m;
			break;
		}
		if (!info.capabilities?.length) unknown ??= m;
	}
	offer.model = found ?? unknown;
	offer.looked = true;
}

/** The model to offer, looked for once the chat models are listed and while nothing has
    changed. Reactive. */
export function offeredModel(): Offered | null {
	knownModels('chat');
	const groups = models.groups.chat;
	if (groups && !offer.looked && !looking) {
		const mine = generation;
		looking = look(groups, mine).finally(() => {
			if (mine === generation) looking = null;
		});
	}
	return offer.model;
}

function reset(): void {
	generation++;
	looking = null;
	offer.looked = false;
	offer.model = null;
}

onDataChange((c) => {
	// JIG's own models added or deleted: listed again first (a download's progress isn't a change).
	if (c.what === 'models' && !c.download) void fetchModels('chat').then(reset);
	else if (['connections', 'environment', '*'].includes(c.what)) reset();
});
