/* The countries PhoneInput offers, with their dial codes and flags. */

export interface Country {
	code:  string;   // ISO 3166-1 alpha-2
	dial:  string;   // e.g. "+1"
	name:  string;
	flag:  string;   // emoji flag
}

export const COUNTRIES: Country[] = [
	{ code: 'AU', dial: '+61',  name: 'Australia',      flag: '🇦🇺' },
	{ code: 'BR', dial: '+55',  name: 'Brazil',         flag: '🇧🇷' },
	{ code: 'CA', dial: '+1',   name: 'Canada',         flag: '🇨🇦' },
	{ code: 'CN', dial: '+86',  name: 'China',          flag: '🇨🇳' },
	{ code: 'DE', dial: '+49',  name: 'Germany',        flag: '🇩🇪' },
	{ code: 'FR', dial: '+33',  name: 'France',         flag: '🇫🇷' },
	{ code: 'GB', dial: '+44',  name: 'United Kingdom', flag: '🇬🇧' },
	{ code: 'IN', dial: '+91',  name: 'India',          flag: '🇮🇳' },
	{ code: 'ID', dial: '+62',  name: 'Indonesia',      flag: '🇮🇩' },
	{ code: 'IT', dial: '+39',  name: 'Italy',          flag: '🇮🇹' },
	{ code: 'JP', dial: '+81',  name: 'Japan',          flag: '🇯🇵' },
	{ code: 'MX', dial: '+52',  name: 'Mexico',         flag: '🇲🇽' },
	{ code: 'NL', dial: '+31',  name: 'Netherlands',    flag: '🇳🇱' },
	{ code: 'NZ', dial: '+64',  name: 'New Zealand',    flag: '🇳🇿' },
	{ code: 'NG', dial: '+234', name: 'Nigeria',        flag: '🇳🇬' },
	{ code: 'KR', dial: '+82',  name: 'South Korea',    flag: '🇰🇷' },
	{ code: 'ES', dial: '+34',  name: 'Spain',          flag: '🇪🇸' },
	{ code: 'SE', dial: '+46',  name: 'Sweden',         flag: '🇸🇪' },
	{ code: 'CH', dial: '+41',  name: 'Switzerland',    flag: '🇨🇭' },
	{ code: 'US', dial: '+1',   name: 'United States',  flag: '🇺🇸' },
	{ code: 'ZA', dial: '+27',  name: 'South Africa',   flag: '🇿🇦' },
];

/** The number in a full one (`+15551234567`) without its country's dial code, as the field
	shows it. */
export function nationalPart(full: string, code: string): string {
	const dial = (COUNTRIES.find((c) => c.code === code) ?? COUNTRIES[19]).dial;
	return full.startsWith(dial) ? full.slice(dial.length) : full;
}

/** The countries' names in `language`, as the browser has them (Intl.DisplayNames), else the English above. */
export function countryNames(language: string): Map<string, string> {
	let names: Intl.DisplayNames | null = null;
	try {
		names = new Intl.DisplayNames([language], { type: 'region' });
	} catch {
		/* not a tag the browser knows */
	}
	return new Map(COUNTRIES.map((c) => [c.code, names?.of(c.code) ?? c.name]));
}
