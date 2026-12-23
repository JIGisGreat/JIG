export interface CalDay { date: Date; in_month: boolean; }

/** The day a week starts on in `locale`, 0 for Sunday to 6, from `Intl.Locale`'s week
    information (docs/architecture/i18n/language.md#dates-and-numbers); Monday where the browser
    can't tell. */
export function first_weekday(locale: string): number {
    try {
        type WeekInfo = { firstDay: number };
        const l = new Intl.Locale(locale) as Intl.Locale & { getWeekInfo?: () => WeekInfo; weekInfo?: WeekInfo };
        const info = l.getWeekInfo?.() ?? l.weekInfo;
        if (info) return info.firstDay % 7;
    } catch {
        /* a locale the browser doesn't know */
    }
    return 1;
}

/** The weekdays' short names in `locale`, from `first` (0 for Sunday). */
export function weekday_names(locale: string, first: number): string[] {
    const f = new Intl.DateTimeFormat(locale, { weekday: 'short' });
    // 7 January 2024 was a Sunday.
    return Array.from({ length: 7 }, (_, i) => f.format(new Date(2024, 0, 7 + ((first + i) % 7))));
}

export function day_ts(d: Date): number {
    return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
}

/** A month's six weeks of days, each week starting on `first_day` (0 for Sunday). */
export function get_calendar_days(year: number, month: number, first_day = 1): CalDay[] {
    const first        = new Date(year, month, 1);
    const start_offset = (first.getDay() - first_day + 7) % 7;
    const days: CalDay[] = [];

    for (let i = start_offset; i > 0; i--)
        days.push({ date: new Date(year, month, 1 - i), in_month: false });

    const last = new Date(year, month + 1, 0).getDate();
    for (let d = 1; d <= last; d++)
        days.push({ date: new Date(year, month, d), in_month: true });

    let next = 1;
    while (days.length < 42)
        days.push({ date: new Date(year, month + 1, next++), in_month: false });

    return days;
}

const pad2 = (n: number) => String(n).padStart(2, '0');

/** A day as `YYYY-MM-DD`, in local time (how dates are kept as text). */
export function iso_day(d: Date): string {
    return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
}

/** The local day a `YYYY-MM-DD…` text names, or undefined. */
export function parse_day(v: unknown): Date | undefined {
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v ?? ''));
    return m ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : undefined;
}

/** A time typed as people write it (`9`, `930`, `9:30`, `17.30`, `5pm`, `5:30 am`) as `HH:MM`, or
    undefined when it isn't one. */
export function parse_time(v: string): string | undefined {
    const m = /^\s*(\d{1,2})(?:[:.h]?(\d{2}))?\s*(?:([ap])\.?\s*m?\.?)?\s*$/i.exec(v);
    if (!m) return undefined;
    let h = Number(m[1]);
    const min = Number(m[2] ?? 0);
    const half = m[3]?.toLowerCase();
    if (half) {
        if (h < 1 || h > 12) return undefined;
        h = (h % 12) + (half === 'p' ? 12 : 0);
    }
    if (h > 23 || min > 59) return undefined;
    return `${pad2(h)}:${pad2(min)}`;
}

/** `v`'s day (or today, when it names none) at `time`, as `YYYY-MM-DDTHH:MM`; only the day when
    `time` is empty. */
export function with_time(v: string | null | undefined, time: string): string {
    const day = parse_day(v) ? String(v).slice(0, 10) : iso_day(new Date());
    return time ? `${day}T${time}` : day;
}

/** The wall-clock date and time at moment `d` in time zone `zone` (an IANA name; this machine's
    when empty), as `YYYY-MM-DDTHH:MM`: a schedule's times are its zone's. */
export function zoned_input(d: Date, zone = ''): string {
    // Only its numbers are read, never shown, so the language doesn't matter.
    const f = new Intl.DateTimeFormat('en-CA', {
        timeZone: zone || undefined, hourCycle: 'h23', numberingSystem: 'latn',
        year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit'
    });
    const p = Object.fromEntries(f.formatToParts(d).map((x) => [x.type, x.value]));
    return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
}

/** The `HH:MM` of a `YYYY-MM-DDTHH:MM…` text, or ''. */
export function time_of(v: string | null | undefined): string {
    return /^\d{4}-\d{2}-\d{2}T(\d{2}:\d{2})/.exec(String(v ?? ''))?.[1] ?? '';
}

// ── Zooming out: a year's months, a decade's years ──────────────────────────

/** A cell of a grid of months or years: a month's index (0 to 11) in its year, or a year; `outside`
    for the years either side of a decade, shown muted. */
export interface PeriodCell { value: number; year: number; month?: number; outside: boolean; }

/** The first year of the decade `year` is in. */
export const decade_of = (year: number): number => Math.floor(year / 10) * 10;

/** A grid of twelve, four to a row: `year`'s months, or the years of its decade with the one
    before and the one after. */
export function period_cells(kind: 'months' | 'years', year: number): PeriodCell[] {
    if (kind === 'months') return Array.from({ length: 12 }, (_, m) => ({ value: m, year, month: m, outside: false }));
    const start = decade_of(year);
    return Array.from({ length: 12 }, (_, i) => ({ value: start - 1 + i, year: start - 1 + i, outside: i === 0 || i === 11 }));
}

/** Whether a month (or with none, a year) is wholly outside `min` to `max`. */
export function period_off(year: number, month: number | undefined, min?: Date, max?: Date): boolean {
    const first = new Date(year, month ?? 0, 1);
    const last = new Date(year, month === undefined ? 12 : month + 1, 0);
    return (min !== undefined && day_ts(last) < day_ts(min)) || (max !== undefined && day_ts(first) > day_ts(max));
}

/** How far an arrow key moves in a grid `columns` wide: a cell along the row, mirrored right to
    left, or a row up or down; null for another key. */
export function arrow_step(key: string, columns: number, rtl = false): number | null {
    if (key === 'ArrowLeft') return rtl ? 1 : -1;
    if (key === 'ArrowRight') return rtl ? -1 : 1;
    if (key === 'ArrowUp') return -columns;
    if (key === 'ArrowDown') return columns;
    return null;
}
