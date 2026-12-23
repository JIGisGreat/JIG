/* How deep widgets are drawn inside widgets (docs/editors/layout-editor/interface-and-bindings.md#a-widget-in-a-widget),
   as dashboards are drawn `NESTED_DASHBOARDS` deep: one nested past it is named instead, and
   nothing is refused (a chain of widgets in widgets that long drew nothing at all from about 30,
   and overflowed the stack at 150). Plain data, so `npm run test:editor` runs it. */

export const NESTED_WIDGETS = 12;

/** Whether a widget inside these widgets (`WidgetInstance.within`, outermost first) is past the
    depth drawn in full. */
export const tooDeep = (within: readonly string[]): boolean => within.length >= NESTED_WIDGETS;
