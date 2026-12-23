// What a resource does when opened, and what it carries when dragged (docs/editors/resource-manager.md).
import { NODE_DRAG_TYPE } from '#lib/graph/editor.svelte.ts';
import { showWorkflow } from '#lib/graph/show-workflow.ts';
import { imageView } from '#lib/graph/images.svelte.ts';
import { showAgent, showPrompt, showSkill } from '#lib/editors/agents/show.ts';
import { showDashboard } from '#lib/editors/dashboard/dashboards.svelte.ts';
import { showLayout } from '#lib/editors/layout/layouts.svelte.ts';
import { addSavedWorkspace, WORKSPACE_DRAG_TYPE } from '#lib/app/saved-workspaces.svelte.ts';
import { ASSET_DRAG_TYPE, RESOURCES_DRAG_TYPE } from './library.svelte.ts';
import { nodeDrag, type Resource } from './resources.svelte.ts';

/** Open a workflow in a node editor, anything else in its own editor. */
export async function openResource(r: Resource): Promise<void> {
	if (r.library) return;
	if (r.workflow) return showWorkflow(r.workflow.id);
	if (r.agent) showAgent(r.agent.key);
	else if (r.dashboard) void showDashboard(r.dashboard.key);
	else if (r.layout) void showLayout(r.layout.key);
	else if (r.workspace) addSavedWorkspace(r.workspace.key);
	else if (r.skill) showSkill(r.skill.key);
	else if (r.prompt) showPrompt(r.prompt.key);
	else if (r.theme) void import('#lib/editors/theme/theme-view.svelte.ts').then(({ showTheme }) => showTheme(r.theme!.key));
	else if (r.image) imageView.shown = r.image.key;
}

/** What a dragged resource carries: a node to add, its key, a saved workspace, and the whole selection. */
export function setDragData(e: DragEvent, r: Resource, chosen: Resource[]): void {
	const id = nodeDrag(r);
	if (id) e.dataTransfer?.setData(NODE_DRAG_TYPE, id);
	e.dataTransfer?.setData(ASSET_DRAG_TYPE, r.key);
	if (r.workspace) e.dataTransfer?.setData(WORKSPACE_DRAG_TYPE, r.key);
	if (chosen.length > 1) e.dataTransfer?.setData(RESOURCES_DRAG_TYPE, chosen.map((x) => x.key).join('\n'));
	if (e.dataTransfer) e.dataTransfer.effectAllowed = 'copyMove';
}
