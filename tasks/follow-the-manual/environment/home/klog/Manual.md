# klog – Manual

This manual says what the commands do with your files.
How a file has to be written is in the [specification](Specification.md).

It covers `total`, `report`, `tags`, `print`, `json`, `start`, `stop`, `switch`, `track`, `create` and `note`.
All other commands, and options that aren't mentioned here, are explained by `klog COMMAND --help`.

## Basics

The commands that read (`total`, `report`, `tags`, `print`, `json`) take one or more files, e.g. `klog total work.klg home.klg`.
Records are taken in the order in which they stand in the files, one file after the other.

If a file breaks the specification, nothing is evaluated or changed.
klog then prints every mistake, with the number of its line counted from the top of the file, and exits with an error.
(`klog json` reports mistakes in its output instead, see below.)

The commands that write (`start`, `stop`, `switch`, `track`, `create`, `note`) take one file and change it in place.
If they can't do what was asked, they exit with an error and leave the file as it is.

`KLOG_NOW` sets the time that klog takes as the current one, e.g. `KLOG_NOW=2026-03-02T09:17`. Without it, that's the clock of your computer.

## Periods

A period is written like this:

| Period  | Example    |                                        |
|---------|------------|----------------------------------------|
| Year    | `2026`     |                                        |
| Quarter | `2026-Q1`  | January to March                       |
| Month   | `2026-03`  |                                        |
| Week    | `2026-W01` | Monday 2025-12-29 to Sunday 2026-01-04 |

Weeks are those of ISO 8601. They start on Monday, and the whole week belongs to the year in which its Thursday lies.
So the days around New Year can belong to a week of the other year.

## Choosing records

All commands that read accept these options:

| Option                                                          | Keeps                                           |
|-----------------------------------------------------------------|-------------------------------------------------|
| `--date DATE`, `--today`, `--yesterday`                         | records of that day                             |
| `--since DATE`, `--until DATE`                                  | records from / up to that day, itself included  |
| `--period PERIOD`                                               | records of that period                          |
| `--this-week`, `--this-month`, `--this-quarter`, `--this-year`  | records of the period in which the current day lies |
| `--last-week`, `--last-month`, `--last-quarter`, `--last-year`  | records of the period right before that one     |
| `--tag TAG`                                                     | entries with that tag                           |
| `--filter EXPRESSION`                                           | whatever matches the expression                 |

If you give several of them, all have to match.

An entry has a tag if the tag appears in its own summary or in the summary of its record.
`--tag '#project'` also matches `#project=467`, but `--tag '#project=467'` only matches that value.

A record is kept with those of its entries that match, and left out if none does.
A record that has no entries at all is kept if its date and its summary match.

An expression is made of these parts:

- `2026-03-02`, or a period like `2026-03`: records of that day or period.
- `2026-01...2026-03`: from the start of the first to the end of the second, here from January 1 until March 31. Both sides can be a day or a period, and one of them can be left out.
- `#tag` or `#tag=value`: as with `--tag`.
- `type:range`, `type:open-range`, `type:duration`, `type:duration-positive` or `type:duration-negative`: entries of that kind.
- `!` turns the part behind it into its opposite, and `&&` and `||` connect parts. To use both of these together, you need parentheses, e.g. `2026-03 && (#gym || #run)`.

## Reading commands

### Shared options

- `--now` counts open ranges as if they ended at the current time. In a record of yesterday, the end is then a time on the next day, like `0:30>`. Open ranges in any other record are an error.
- `--diff` shows how far the total time is from the should-total: total time minus should-total. A record without should-total counts as `0m`.
- `--decimal` prints durations as a plain number of minutes.
- `--no-warn` leaves out the warnings.

### total

Prints the total time of all records together, and how many records that are.

### report

Prints the total time per day, oldest first. `--aggregate` (`-a`) takes `day`, `week`, `month`, `quarter` or `year` instead.
Each day, week, month, quarter or year has exactly one line, and the last line is the overall total.
If there are no records, it prints nothing.

It leaves out days (weeks, …) without records. `--fill` (`-f`) shows them as empty lines.
If you ask for one period (`--period`, `--this-month`, `--last-week`, …), the report then goes from the first to the last day of that period, whether or not there are records at both ends.
Otherwise it goes from the first to the last record.

### tags

Prints the total time per tag, in alphabetical order. A tag in the summary of a record goes for all of its entries, and a tag in the summary of an entry for that entry.
However often a tag appears for an entry, the entry only counts once for it. An entry with `#project=467` counts for `#project` as well.

- `--values` (`-v`) adds a line for each value of a tag.
- `--count` (`-c`) adds how many entries a tag has.
- `--with-untagged` (`-u`) adds a line for the entries without any tag.

### print

Prints the records in a uniform way: indented by four spaces, with one blank line between records. Dates, times and summaries look the way they were written, except that `24:00` turns into `0:00>`, and times lose a leading zero.
Durations are shown in hours and minutes, so `90m` turns into `1h30m`. If there are no records, it prints nothing.

- `--sort asc` prints the oldest record first, `--sort desc` the latest one. Records of the same day stay in the order in which they stand in the file, with both.
- `--with-totals` prints the time of every record and entry in front of it. The time of a range that was closed by `--now` has a `*`.

### json

Prints an object with `records`, `warnings` and `errors`. `--pretty` makes it easier to read, and `--sort` works as with `print`.

If a file breaks the specification, `errors` has one object for each mistake, with its `line` as described above, and the others are `null`. This isn't an error for `klog json` itself.

### Warnings

After the output, the reading commands warn about things that are allowed, but look like a mistake. They only look at the records that were chosen.
Warnings are sorted by date, starting with the latest. For each record there's at most one of each kind, in this order:

- `Unclosed open range`: an open range in a record of any day but today. If it's from yesterday, that's fine as long as there is no record for today.
- `Entry in the future`: an entry that starts or ends more than 30 minutes after the current time. For a duration, it's one in a record after today.
- `Overlapping time ranges`: two ranges of the record have some time in common. An open range counts until 23:59 here. A range that ends when it starts takes no time, so it can't overlap with anything.
- `Total time exceeds 24 hours`

With `--now`, klog also tells you if there was no open range.

## Writing commands

### What they have in common

They work on today's record, or on the one of the day given with `--date`. If there are several records for that day, it's the first one.

Where a command needs a time, it's the current one. With `--round` (`-r`) it's rounded to the nearest multiple of `5m`, `10m`, `12m`, `15m`, `20m`, `30m` or `60m`; a time exactly in the middle is rounded up. With `--time` (`-t`), it's the one you give.
A time after midnight that goes into yesterday's record gets a `>`, like `0:20>`.

Nothing else in the file is touched. What klog adds is written like the record it's added to: with the same indentation, with the 24-hour or the 12-hour clock, with or without spaces around the dash, and with as many `?` for an open end.
What can't be seen in that record, klog takes from what's most common in the file, and if it can't be seen there either, it uses the forms that the specification recommends.
The same goes for the date of a new record. Dates and times that you give yourself are written the way you give them.

`--summary` (`-s`) and the text for `track` and `note` can have several lines, separated by `\n`.

### start

Adds an open range at the end of the record. If there's no record for that day, it creates one.
It's an error if the record already has an open range.

- `--summary TEXT` sets the summary.
- `--resume` (`-R`) takes the summary of the last entry in the record. If the record has no entries, it's the last entry of the latest record before that day.

### stop

Ends the open range in the record: the placeholder is replaced with the time, and the rest of the line stays as it is.
If neither `--date` nor `--time` is given and there's no record for today, it takes yesterday's.

- `--summary TEXT` adds the text to the end of the summary of that entry.

### switch

Ends the open range in the record and adds a new one that starts at the same time.
`--summary` and `--resume` are for the new one, as with `start`.

### track

Adds an entry at the end of the record, e.g. `klog track '1h30m #work' work.klg`. If there's no record for that day, it creates one.
A minus at the start needs a backslash: `klog track '\-30m' work.klg`.

### create

Creates a new record, also if there are others for that day.
In a file that's sorted from oldest to latest, it's put where it belongs by its date. If there are already records for that day, it comes after them.

- `--should DURATION` sets the should-total, e.g. `--should 8h!`.
- `--summary TEXT` sets the summary.

### note

Adds a text to the end of the summary of the open range.
If `--date` isn't given and there's no record for today, it takes yesterday's.

- `--entry N` (`-e`) takes the Nth entry instead. `-1` is the last one, `-2` the one before.
- `--append-mode newline` (`-a`) adds the text as a new line of the summary.

## Settings

klog reads `config.ini` in the folder that `KLOG_CONFIG_HOME` names (`klog config --location` prints where it is). A setting looks like `date_format = YYYY/MM/DD`.

| Setting                | Value                                  |                                                                |
|------------------------|----------------------------------------|----------------------------------------------------------------|
| `default_rounding`     | like `15m`                             | used where `--round` could be given but isn't                  |
| `default_should_total` | like `8h!`                             | for every record that klog creates, unless `--should` is given |
| `date_format`          | `YYYY-MM-DD` or `YYYY/MM/DD`           | how klog writes the date of a new record, whatever the file does |
| `time_convention`      | `24h` or `12h`                         | how klog writes times, whatever the file does                  |
| `no_warnings`          | like `FUTURE_ENTRIES, MORE_THAN_24H`   | warnings to leave out, see `klog config`                       |
