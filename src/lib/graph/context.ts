/* The open workflow a node editor area shows, and the area's editor (its path into the
   workflow's groups), given to the components inside it through Svelte context, so node
   editors can show different workflows, or different groups of one, at once. */

import { getContext, setContext } from 'svelte';
import type { GraphEditor } from './editor.svelte.ts';
import type { Workflow } from './workflow.svelte.ts';

const KEY = Symbol('jig:workflow');
const EDITOR = Symbol('jig:editor');

/** Call during setup of the component that shows a workflow. */
export function provideWorkflow(wf: Workflow, editor: GraphEditor): void {
	setContext(KEY, wf);
	setContext(EDITOR, editor);
}

export function useWorkflow(): Workflow {
	const wf = getContext<Workflow | undefined>(KEY);
	if (!wf) throw new Error('useWorkflow() outside a node editor');
	return wf;
}

export function useEditor(): GraphEditor {
	const editor = getContext<GraphEditor | undefined>(EDITOR);
	if (!editor) throw new Error('useEditor() outside a node editor');
	return editor;
}

/** The workflow and editor, inside a node editor; null elsewhere (a widget drawn in a form). */
export function nodeEditorContext(): { wf: Workflow; editor: GraphEditor } | null {
	const wf = getContext<Workflow | undefined>(KEY);
	const editor = getContext<GraphEditor | undefined>(EDITOR);
	return wf && editor ? { wf, editor } : null;
}
