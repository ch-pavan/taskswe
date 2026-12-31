# cronjs

cronjs reads cron expressions and works out when they match. It's written in TypeScript and has two packages.

- `@datasert/cronjs-parser` reads an expression and says if it's wrong.
- `@datasert/cronjs-matcher` finds the times an expression matches.

## Cron expressions

An expression has several fields with spaces between them. A time matches if all fields match.

|         | second    | minute    | hour      | day of month    | month     | day of week     | year        |
| ------- | --------- | --------- | --------- | --------------- | --------- | --------------- | ----------- |
| Needed  | see below | yes       | yes       | yes             | yes       | no              | no          |
| Values  | `0-59`    | `0-59`    | `0-23`    | `1-31`          | `1-12`    | `0-7`           | `1970-2099` |
| Special | `, - * /` | `, - * /` | `, - * /` | `, - * / ? L W` | `, - * /` | `, - * / ? L #` | `, - * /`   |
| Names   |           |           |           |                 | jan-dec   | sun-sat         |             |

Normally an expression starts with the minute and has 4 to 6 fields. Without a day of week it's `?`, and without a year it's `*`. The second is 0.

With the option `hasSeconds` the expression starts with the second and has 5 to 7 fields.

### Values

- `*` is every value of the field.
- A number is that value.
- `{lower}-{higher}` is a range, with both ends in it. `0-4` is 0, 1, 2, 3, 4.
- `{start}/{step}` starts at a value and goes on in steps to the end of the field. `*` starts at the lowest value. A range before the `/` says where to stop.

  For example, for the hour:

  ```
  0/2    => 0,2,4,6,8...22
  */2    => (same as 0/2)
  10/3   => 10,13,16,19,22
  9/5    => 9,14,19
  1-10/5 => 1,6
  ```

- Several of these can be put together with commas.

  ```
  1,2            => 1,2
  1-3,5-8        => 1,2,3,5,6,7,8
  1,2,5-8        => 1,2,5,6,7,8
  1-5/2,10-12,15 => 1,3,5,10,11,12,15
  ```

Months and days of the week can also be written with their names, in upper or lower case, in ranges and lists too: `MON-FRI`, `jan,Jul`.

### Day of month

- A day that a month doesn't have is skipped. `31` only matches in months with 31 days, and 29 February only in leap years.
- `?` leaves the field out, so that only the day of week counts.
- `L` is the last day of the month. In February that's the 28th, or the 29th in a leap year.
- `15W` is the weekday (Monday to Friday) closest to the 15th. If the 15th is a Saturday it's Friday the 14th, and if it's a Sunday it's Monday the 16th. It never leaves the month: if the 1st is a Saturday, `1W` is Monday the 3rd, and if the 31st is a Sunday, `31W` is Friday the 29th. In a shorter month, `31W` goes by the last day.
- `LW` is the last weekday (Monday to Friday) of the month. If the month ends on a Saturday or a Sunday, it's the Friday before.

### Day of week

- Sunday is 0, Monday is 1 and Saturday is 6. Sunday can also be written as 7, and a range can end on it: `fri-sun` and `5-7` are Friday, Saturday and Sunday.
- `?` leaves the field out, so that only the day of month counts.
- `L` alone is Saturday.
- `1L` is the last Monday of the month, whether it has four or five of them.
- `1#2` is the second Monday of the month, and `fri#1` the first Friday. The number behind the `#` goes from 1 to 5. A month without a fifth Friday is skipped by `5#5`.

### Day of month and day of week together

- If both are `*`, every day matches.
- If the day of month says something and the day of week is `*`, only the day of month counts.
- If the day of month is `*` and the day of week says something, only the day of week counts.
- If both say something, a day matches if either of them does. `0 0 13 * 5` is every 13th and every Friday.

### Short forms

| Short form | Same as       |
| ---------- | ------------- |
| `@yearly`  | `0 0 1 1 ?`   |
| `@monthly` | `0 0 1 * ?`   |
| `@weekly`  | `0 0 ? * 0`   |
| `@daily`   | `0 0 * * ?`   |
| `@hourly`  | `0 * * * ?`   |

### Several expressions

`|` puts several expressions together: `0 9 * * 1-5 | 0 11 * * 6`. A time matches if one of them does.

### Examples

```
0 13 * * ?         => every day at 1 PM
0 22 ? * 5L        => last Friday of every month at 10 PM
0 10 ? * MON-FRI   => Monday to Friday at 10 AM
0 20 * * ? 2010    => every day at 8 PM in 2010
```

## Parser

```javascript
import {parse} from '@datasert/cronjs-parser';

const expr = parse('0 10 ? * MON-FRI');
const withSeconds = parse('30 0 10 ? * MON-FRI', {hasSeconds: true});
```

`parse` returns an object that both functions of the matcher take in place of the text.

It throws an `Error` if the expression is wrong:

- it's empty, or has too few or too many fields
- a value is lower or higher than the field allows
- a range doesn't go from a lower to a higher value, like `5-1`
- a value is neither a number nor a name
- one of `?`, `L`, `W` and `#` is in a field that doesn't allow it

## Matcher

```javascript
import {getFutureMatches, isTimeMatches} from '@datasert/cronjs-matcher';
```

### `getFutureMatches(expr, options?)`

Returns the next times that match, the earliest first and each time once.

```javascript
getFutureMatches('0/12 * * *', {startAt: '2020-01-01T00:00:00Z'});
```

```
['2020-01-01T00:00:00Z', '2020-01-01T00:12:00Z', '2020-01-01T00:24:00Z', '2020-01-01T00:36:00Z', '2020-01-01T00:48:00Z']
```

| Option           | Default      | What it does                                                                                                            |
| ---------------- | ------------ | ----------------------------------------------------------------------------------------------------------------------- |
| hasSeconds       | false        | The expression starts with the second. Only for an expression given as text.                                            |
| timezone         | Etc/UTC      | The time zone the expression is meant in.                                                                               |
| startAt          | current time | Where to start, as an ISO 8601 time. If this time matches, it's the first one returned.                                 |
| endAt            |              | Where to stop. Only times before it are returned, not this time itself.                                                 |
| matchCount       | 5            | How many times to return.                                                                                               |
| formatInTimezone | false        | The times are returned in UTC, like `2020-01-01T09:00:00Z`. With `true` they're in the time zone, like `2020-01-01T01:00:00-08:00`. |
| matchValidator   |              | A function that gets each time as it would be returned, and says with `true` or `false` if it's wanted. Times that aren't wanted are left out and don't count towards `matchCount`. |
| maxLoopCount     | 100000       | A safeguard against searching too long. How it counts may change.                                                       |

### `isTimeMatches(expr, time, timezone?)`

Says if a time matches. All fields count, the year too. The time zone is the one the expression is meant in, and UTC if there is none.

If the expression has no seconds, any second of a matching minute is fine: `0 13 * * ?` matches 13:00:45.

```javascript
isTimeMatches('0 0 l * ?', '2020-02-28T00:00:00Z'); // false
isTimeMatches('0 0 l * ?', '2020-02-29T00:00:00Z'); // true
```

An expression with seconds has to be parsed first, with `hasSeconds`.
