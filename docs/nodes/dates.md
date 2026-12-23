# Dates and waiting

> Status: **Implemented**. The Utility pack's date nodes, and the Logic pack's Wait For. How a node is written is [graph/nodes/README.md](../graph/nodes/README.md), and every pack is listed in [packs.md](packs.md).

## Date and time

The date nodes are in Utilities › Date (`nodes/utility/dates.py` and `date_math.py`). They take and give dates as ISO 8601 text, as Current Time gives them and a [date input](../graph/nodes/input-widgets.md#dates) holds them:

- **a date alone** (`2026-10-19`);
- **a date and time** (`2026-10-19T09:30`), with an offset from UTC (`-04:00`, `Z`), or without one for the engine's time zone.

A date and time is written to the second (`2026-10-19T09:30:00`), so Create Task's Due takes it. Every Date input is a date input with a calendar, and **empty is now**. So a model given Date Math as a tool can make a due date three days from now without calling Current Time. Those nodes aren't cached.

- **Current Time** (→ Date and Time, Date, Time, Weekday, Time Zone) gives now, in the engine's time zone.
- **Separate Date** (Date → Year, Month, Day, Hour, Minute, Second, Month Name, Weekday, Weekday Number, Day of Year, Week, Hour (12-Hour), a.m./p.m., Time Zone) gives a date's parts as numbers, and its names.
  - Weekday Number is 1 for Monday to 7 for Sunday.
  - Week is the ISO 8601 week (1 to 53), which starts on a Monday, so 2027-01-01 is in week 53.
  - Hour (12-Hour) is 12, then 1 to 11, and a.m./p.m. is written as The Canadian Style has it.
  - Time Zone is the date's offset (`-04:00`), empty for one without.
  - A date alone is at midnight.
- **Combine Date** (Year, Month, Day, Hour, Minute, Second → Date and Time, Date) makes a date from its parts, as a spreadsheet's DATE makes one. It has no offset.
  - A part past its end carries into the next: Month 13 is January of the next year, and Hour 25 is one o'clock the next day.
  - Day 0 is the last day of the month before, so Month + 1 with Day 0 is a month's last day.
- **Date Math** (Date, Operation, Amount, Unit → Date):
  - **Add** or **Subtract** an Amount of seconds, minutes, hours, days, weeks, months or years;
  - **Start Of** gives the first moment of the second, minute, hour, day, week (a Monday), month or year the date is in. Amount is hidden for it.

  Seconds, minutes and hours go as time passes. Days and longer go as the calendar and the clock read, so 09:00 two days later is 09:00, though the clocks went back between. That holds for a time in the engine's time zone. A time with another offset keeps that offset, and its days go as time passes. A month after January 31 is the last day of February, and a year after February 29 is February 28. Months and years are added whole. A date alone stays one, unless what's added isn't whole days.
- **Date Difference** (Start, End, Unit → Difference) gives the time from Start to End in a Unit, negative when End is first.
  - Seconds to hours count as time passes.
  - Days and weeks count by the clock: a day across a clock change is 1, not 0.96.
  - Months and years count whole, as a spreadsheet's DATEDIF counts them: January 31 to February 28 is 0 months.
- **Parse Date** (Text, Format → Date) reads a date written another way as ISO 8601. Format says how, in Python's `strptime` codes: `%d/%m/%Y` for 19/10/2026, `%b %d %Y %I:%M %p` for Oct 19 2026 3:30 PM. Without a time's codes it gives a date alone. Empty Format reads ISO 8601.
- **Format Date** (Date, Format → String) writes a date as text, in Python's `strftime` codes. The default is `%A, %B %d, %Y` (Monday, October 19, 2026). `%I:%M %p` gives 03:30 PM, `%j` the day of the year, and `%V` the ISO week. Names are in English.

Reading, moving, flooring, measuring and writing a date takes about 20 µs (20,000 in 0.4 s).

### Departures from Blender

Blender has no dates. The nodes follow its kinds of node: Separate Date and Combine Date as Separate XYZ and Combine XYZ, Date Math as Vector Math, with an Operation menu whose unused inputs hide.

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Dates | None | ISO 8601 text, with a date input's calendar | Text is what tasks, automations, models and files hold dates as; a socket type of its own would convert to and from it everywhere |
| An empty date | — | Now | A model or a person adds to now most often, without a Current Time node |
| Parts out of range | — | Combine Date carries them over, as a spreadsheet's DATE | Day 0 for a month's last day, and Month + n without working out the year |
| Months and years | — | Kept to the month's last day, counted whole | As spreadsheets and calendars do |

## Waiting a while

**Wait For** (Logic, `nodes/logic/wait.py`) passes its Value on once the steps linked into its After have run ([links being the only order](../graph/execution/running.md#group-output-semantics)). Its **Wait** menu says whether it then waits a while too, for polling loops, rate limits and spacing steps out:

- **Until Done**, the default, goes on at once.
- **For a Duration** waits Duration seconds (1 by default; 0 goes on at once).
- **Until a Time** waits until Time, a [date input](../graph/nodes/input-widgets.md#dates). A date alone is its midnight, and one without an offset is in the engine's time zone. A time already past goes on at once. An empty one is an error, since now would wait for nothing.

**While it waits.** The wait starts once Value and After have arrived, and follows the clock.

- **It lends its turn.** The run steps aside, as one waiting for another run does ([execution/run-queue.md](../graph/execution/run-queue.md#run-priority)). Other runs go, and it takes a slot back ahead of them when the wait is over.
- **Progress.** The node's progress fills as it waits, with when it'll go on ("Until 15:05:30"). The queue shows that too.
- **Stopping** the run stops the wait.
- **Not cached,** so every run waits.

**In a loop.** In a [Repeat zone](../graph/zones/README.md), Wait For spaces out the passes of a loop that polls. Each pass asks, and Continue stays on while the answer isn't ready. A Wait For carries the pass's item into the Repeat Output, so the next pass waits.

### Departures from Blender

Blender has no waiting: its node trees run at once. Wait For's timed waits follow n8n's **Wait** node, which resumes after a time interval or at a time.

| Behaviour | n8n | JIG | Why |
|---|---|---|---|
| Waiting for a webhook or a form | Resume on a webhook call or a form | Not yet | A trigger starts a run, and a run waits for another with Run Workflow |
| While it waits | Long waits saved to the database, the execution stopped | The run steps aside in the engine, and an engine restart ends it | A run lives in the engine's memory, never saved |

## Open questions

- None for now.
