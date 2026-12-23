/* Colours as hue, saturation and value, as a colour picker edits them, to and from hex. */

/** Hue in degrees (0–360), saturation, value and alpha (0–1) as `#rrggbb`, or `#rrggbbaa` when
    it isn't opaque. */
export function hsv_to_hex(h: number, s: number, v: number, a = 1): string {
    const c = v * s, x = c * (1 - Math.abs((h / 60) % 2 - 1)), m = v - c;
    let r = 0, g = 0, b = 0;
    if      (h < 60)  { r = c; g = x; b = 0; }
    else if (h < 120) { r = x; g = c; b = 0; }
    else if (h < 180) { r = 0; g = c; b = x; }
    else if (h < 240) { r = 0; g = x; b = c; }
    else if (h < 300) { r = x; g = 0; b = c; }
    else              { r = c; g = 0; b = x; }
    const hex = (n: number) => Math.round(n * 255).toString(16).padStart(2, '0');
    return '#' + hex(r + m) + hex(g + m) + hex(b + m) + (a < 1 ? hex(a) : '');
}

/** `#rrggbb` or `#rrggbbaa` (the `#` optional) as hue, saturation, value and alpha; undefined
    when it isn't one. */
export function hex_to_hsv(hex: string): [number, number, number, number] | undefined {
    const m = /^#?([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})?$/i.exec(hex);
    if (!m) return undefined;
    const [r, g, b] = [m[1], m[2], m[3]].map(x => parseInt(x, 16) / 255);
    const max = Math.max(r, g, b), d = max - Math.min(r, g, b);
    let h = 0;
    if (d !== 0) {
        if      (max === r) h = ((g - b) / d) % 6;
        else if (max === g) h = (b - r) / d + 2;
        else                h = (r - g) / d + 4;
        h = Math.round(h * 60);
        if (h < 0) h += 360;
    }
    return [h, max === 0 ? 0 : d / max, max, m[4] ? parseInt(m[4], 16) / 255 : 1];
}
