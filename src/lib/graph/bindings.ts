/* Bindings (docs/editors/layout-editor/interface-and-bindings.md#bindings): where a value comes
   from, one model for whatever sets a workflow's inputs or a component's properties, as the
   engine's `bindings.py`. A widget binds to typed values, its parameters, data sources' outputs and
   menus' options, and controls; an
   automation or a task to typed values and fields of the event that started it; a dashboard's
   placement to another placement's output (docs/editors/dashboard/apps.md). */

export type BindingKind = 'static' | 'param' | 'output' | 'options' | 'control' | 'event' | 'placement' | 'item';

export interface Binding {
	kind: BindingKind;
	/** static */
	value?: unknown;
	/** param */
	param?: string;
	/** output: a data source and one of its outputs; placement: another placement and one of
	    its outputs */
	source?: string;
	output?: string;
	/** options: a data source's menu input, whose options it gives without a run */
	input?: string;
	/** control */
	component?: string;
	/** control, for a yes or no (a Visible): true while the control holds this value, or a list
	    holding it, rather than its value converted (docs/editors/layout-editor/layout.md#visible) */
	equals?: string;
	/** event: a field of the event data; item: a field of a Repeat's item, none for the item itself */
	field?: string;
	/** placement */
	placement?: string;
}

/** Whether a control's value is `equals`, as a `control` binding with one gives a yes or no: the
    value as text, or one of a list's (Checkboxes, Multi Select). The engine's `control_is` is its
    twin. */
export function controlIs(value: unknown, equals: string): boolean {
	const text = (v: unknown) => (v === null || v === undefined ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v));
	return Array.isArray(value) ? value.some((v) => text(v) === equals) : text(value) === equals;
}
