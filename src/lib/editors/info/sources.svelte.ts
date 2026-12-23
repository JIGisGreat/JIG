/* What an Info editor can show (docs/editors/info.md#sources): JIG's log, the security log, or one container's
   output, the containers listed by name while Docker or Podman can be reached; the area's
   source, and Logs, a container's output shown in an Info area of this workspace (the one used
   last), as the File Browser's Open Terminal Here opens a Terminal. */

import { onDataChange } from '#lib/app/engine.svelte.ts';
import { layout, space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import type { Stream } from './container-log.svelte.ts';
import { containers, listPage, loadStatus, type Container } from '../containers/containers.svelte.ts';

export type LogKind = 'info' | 'warning' | 'error' | 'result';

export interface InfoSpace extends Record<string, unknown> {
	/** The log's kinds filter, and a container's streams'. */
	filter: 'all' | LogKind;
	stream: 'all' | Stream;
	query: string;
	/** A container's id, its output shown; `jig:security` (`SECURITY`), the security log; null for
	    JIG's log. */
	source: string | null;
	/** Its name when it was chosen, shown while it's read and once it's gone. */
	source_name: string;
}

export const infoSpace = (area: AreaLeaf) =>
	space<InfoSpace>(area, 'info', () => ({ filter: 'all', stream: 'all', query: '', source: null, source_name: '' }));

export const sources = $state<{ list: Pick<Container, 'id' | 'name' | 'state'>[] }>({ list: [] });

let loading: Promise<void> | null = null;

/** The containers to choose from, by name: none while they can't be reached. */
export function loadSources(): Promise<void> {
	loading ??= (async () => {
		const status = containers.status ?? (await loadStatus());
		const page = status?.available ? await listPage('containers', { limit: 500, sort: 'name' }) : null;
		sources.list = ((page?.items ?? []) as Container[]).map(({ id, name, state }) => ({ id, name, state }));
	})().finally(() => (loading = null));
	return loading;
}

// Made, removed, renamed, started or stopped: listed again, if anything lists them.
const LISTED = new Set(['create', 'destroy', 'rename', 'start', 'die', 'stop']);
let followers = 0;
onDataChange((c) => {
	if (!followers) return;
	if (c.what === '*' || c.what === 'reset' || (c.what === 'containers' && (c.kind === 'daemon' || (c.kind === 'container' && LISTED.has(c.event ?? '')))))
		void loadSources();
});

/** From an Info editor's `$effect`: the list kept current while it's shown. */
export function followSources(): () => void {
	followers++;
	void loadSources();
	return () => void followers--;
}

/** Logs: a container's output in an Info area of this workspace, the one used last, else the
    first, else one opened as Preferences › Interface says. */
export async function showContainerOutput(id: string, name: string): Promise<void> {
	const target = await editorArea('info', layout.lastInfo);
	if (!target) return;
	const s = infoSpace(target);
	s.source = id;
	s.source_name = name;
}
