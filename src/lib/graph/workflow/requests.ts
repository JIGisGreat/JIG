/* Requests to the engine for workflows (docs/architecture/api.md), sent as this tab. */

import { clientHeaders } from '#lib/app/engine.svelte.ts';
import { failure } from '#lib/app/errors.ts';
import type { WorkflowDoc } from '../types.ts';
import type { Place } from './place.ts';

/** A request to the engine, JSON in and out, sent as this tab; a refusal throws its `ApiError`
    (`failure`, docs/architecture/api.md). */
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
	const res = await fetch(path, {
		...init,
		headers: init?.body ? { 'content-type': 'application/json', ...clientHeaders } : clientHeaders
	});
	if (!res.ok) throw await failure(res);
	return res.json();
}

/** A saved workflow's document, with the revision the engine gave it (`WorkflowDoc.revision`),
    which a save sends back (`./saving.ts`). */
export async function getWorkflow(id: string): Promise<WorkflowDoc> {
	const res = await fetch(`/api/workflows/${encodeURIComponent(id)}`, { headers: clientHeaders });
	if (!res.ok) throw await failure(res);
	return { ...(await res.json()), revision: res.headers.get('x-revision') ?? undefined };
}

/** The revision the engine's write replaced and the one the workflow has now. */
export interface Placed {
	was?: string;
	revision?: string;
	/** A rename's name as the engine kept it, tidied (docs/graph/model.md#names). */
	name?: string;
}

/** Rename a saved workflow, or file it (`catalogue`), through the engine. What's returned says
    which revisions it went between, for an open one to take it (`Workflow.takePlace`). */
export function writePlace(id: string, root: string, place: Place): Promise<Placed> {
	if (place.name !== undefined) {
		return api<Placed>(`/api/workflows/${encodeURIComponent(id)}/groups/${encodeURIComponent(root)}`, { method: 'PATCH', body: JSON.stringify({ name: place.name }) });
	}
	return api<Placed>('/api/resources/catalogue', { method: 'PUT', body: JSON.stringify({ key: `lib:${id}:${root}`, catalogue: place.catalogue ?? null }) });
}
