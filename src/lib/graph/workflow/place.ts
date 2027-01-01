/* A saved workflow renamed or filed in the library, the Resource Manager's Rename and Move to
   Catalogue (docs/editors/window/saving-and-undo.md#saving): the engine writes it at once, and a
   window with it open takes it into its document and what it was saved as
   (`Workflow.takePlace`), so it isn't an unsaved change, and edits not yet saved stay unsaved.
   The request is `./requests.ts`' `writePlace`. */

import type { GraphDoc } from '../editor.svelte.ts';
import type { DocGroup, WorkflowDoc } from '../types.ts';

/** Its name and its catalogue: an asset's is in its root's asset metadata, as the engine keeps
    it (docs/library/assets.md#catalogues). A field left out isn't changed. */
export interface Place {
	name?: string;
	catalogue?: string | null;
}

/** The catalogue a document is filed in. */
export function catalogueOf(groups: Record<string, DocGroup>, root: string, catalogue: string | null | undefined): string | null {
	const asset = groups[root]?.asset;
	return (asset ? asset.catalogue : catalogue) ?? null;
}

/** File an open workflow's document in `catalogue`, where `catalogueOf` reads it. */
export function fileIn(doc: GraphDoc, catalogue: string | null): void {
	const root = doc.groups[doc.rootId];
	if (root?.asset) doc.groups = { ...doc.groups, [doc.rootId]: { ...root, asset: { ...root.asset, catalogue } } };
	else doc.catalogue = catalogue;
}

/** Put `place` into a plain document, changed where it is: each field where `Workflow.toDocument`
    puts it, in the same order, so what's compared for unsaved changes stays comparable. */
function put(doc: WorkflowDoc, place: Place): void {
	const root = doc.groups[doc.root];
	if (place.name !== undefined) {
		doc.name = place.name;
		if (root) root.name = place.name;
	}
	if (place.catalogue === undefined) return;
	if (root?.asset) root.asset = { ...root.asset, catalogue: place.catalogue };
	else {
		delete doc.catalogue;
		if (place.catalogue) doc.catalogue = place.catalogue;
	}
}

/** A workflow's document as compared for unsaved changes (`changeKey`), with `place` in it. */
export function placedKey(key: string, place: Place): string {
	const doc = JSON.parse(key) as WorkflowDoc;
	put(doc, place);
	return JSON.stringify(doc);
}

/** What an undo step puts back (`doc`, `other` being its other end), keeping the name and
    catalogue as they are (`name`, `open`) unless the step changed them: a rename or filing in the
    library since isn't taken back by undoing an edit made before it. */
export function keepPlace(doc: WorkflowDoc, other: WorkflowDoc, name: string, open: GraphDoc): WorkflowDoc {
	const kept: Place = {};
	if (doc.name === other.name) kept.name = name;
	if (catalogueOf(doc.groups, doc.root, doc.catalogue) === catalogueOf(other.groups, other.root, other.catalogue)) kept.catalogue = catalogueOf(open.groups, open.rootId, open.catalogue);
	const copy = { ...doc, groups: { ...doc.groups } };
	if (copy.groups[doc.root]) copy.groups[doc.root] = { ...copy.groups[doc.root] };
	put(copy, kept);
	return copy;
}
