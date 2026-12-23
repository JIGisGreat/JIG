/* Which side of its theme a site drawn on both is shown on in the Layout Editor
   (docs/library/sites/publishing-basics.md#light-and-dark): light until View's Dark Side, or a Theme Switch
   pressed on the canvas, shows the other, in every area, as a reader's system would choose. */

export const sidePreview = $state({ dark: false });
