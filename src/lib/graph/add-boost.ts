// Which of the Add menu's nodes its search lists first among those found as closely
// (`popup-menu.ts`'s `search`), apart from `add-items.ts` so a unit test can reach it.

/** The headings (by their English path) whose nodes come first among names found as closely:
    the basics most workflows use, Utilities' Input, Math, Colour and Text, and pictures, Media's
    Image and its transforms and filters under Transform, Colour and Mix. So "trim" finds Trim
    String before Media's Trim (QA-20c), which cuts video, while "string" and "mix" still find
    String and Mix first. A short name in a specialist domain (3D's shader Range) comes after
    a common node that has it as a whole word (Map Range). */
export const COMMON = ['Utilities/Input/', 'Utilities/Math/', 'Utilities/Colour/', 'Utilities/Text/', 'Media/Image/', 'Media/Transform/', 'Media/Colour/', 'Media/Mix/'];
const COMMON_BOOST = 8;

/** The boost a node under `path` (its headings' English labels, `Media/Colour/`) is searched with. */
export function commonBoost(path: string): { boost?: number } {
	return COMMON.some((c) => path.startsWith(c)) ? { boost: COMMON_BOOST } : {};
}
