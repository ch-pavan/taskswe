//! The command `plan`: how much work is due on each of the coming days

use std::io::{self, Write};

use chrono::{Duration, Months, NaiveDate};
use termcolor::StandardStream;
use todo_lib::{todo, todotxt};

use crate::conf;

const ESTIMATE_TAG: &str = "est";
const UNTIL_TAG: &str = "until";

/// One line of the plan: the numbers of its tasks and how long they take together
#[derive(Default)]
struct Line {
    ids: Vec<usize>,
    minutes: u32,
}

impl Line {
    fn add(&mut self, id: usize, minutes: u32) {
        self.ids.push(id);
        self.minutes += minutes;
    }

    fn print(&self, stdout: &mut StandardStream, name: &str) -> io::Result<()> {
        let ids: Vec<String> = self.ids.iter().map(|id| id.to_string()).collect();
        let line = format!("{name:<14} {:>5} {:>8}  {}", ids.len(), format_minutes(self.minutes), ids.join(" "));
        writeln!(stdout, "{}", line.trim_end())
    }
}

/// Reads `45m`, `2h`, and `1h30m`. Returns the number of minutes
fn parse_estimate(value: &str) -> Option<u32> {
    let number = |s: &str| if s.starts_with('+') { None } else { s.parse::<u16>().ok().map(u32::from) };
    let (hours, rest) = match value.split_once('h') {
        Some((h, rest)) => (number(h)? * 60, rest),
        None => (0, value),
    };
    if rest.is_empty() && !value.is_empty() {
        return Some(hours);
    }
    Some(hours + number(rest.strip_suffix('m')?)?)
}

fn format_minutes(total: u32) -> String {
    match (total / 60, total % 60) {
        (0, m) => format!("{m}m"),
        (h, 0) => format!("{h}h"),
        (h, m) => format!("{h}h{m}m"),
    }
}

/// When a task that was due on `due` comes back for the n-th time. `previous` is the date before that
fn come_back(rec: &todotxt::Recurrence, due: NaiveDate, previous: NaiveDate, n: u32) -> Option<NaiveDate> {
    let count = n * u32::from(rec.count);
    match rec.period {
        // Counted from the due date, so that one short month does not change the day for good
        todotxt::Period::Month => due.checked_add_months(Months::new(count)),
        todotxt::Period::Year => due.checked_add_months(Months::new(count * 12)),
        _ => Some(rec.next_date(previous)),
    }
}

/// All dates of a task from `from` to `last`
fn dates_between(task: &todotxt::Task, due: NaiveDate, from: NaiveDate, last: NaiveDate) -> Vec<NaiveDate> {
    // A recurrent task does not come back after the date in its tag `until`
    let until = task.tags.get(UNTIL_TAG).and_then(|value| NaiveDate::parse_from_str(value, "%Y-%m-%d").ok());
    let mut dates = Vec::new();
    let mut day = due;
    for n in 1.. {
        if day > last {
            break;
        }
        if day >= from {
            dates.push(day);
        }
        let Some(rec) = &task.recurrence else { break };
        match come_back(rec, due, day, n) {
            Some(next) if next > day && until.is_none_or(|end| next <= end) => day = next,
            _ => break,
        }
    }
    dates
}

pub fn show_plan(
    stdout: &mut StandardStream,
    tasks: &todo::TaskSlice,
    ids: &todo::IDSlice,
    conf: &conf::Conf,
) -> io::Result<()> {
    let from = conf.plan_from.unwrap_or_else(|| chrono::Local::now().date_naive());
    let last = from + Duration::days(i64::from(conf.plan_days) - 1);
    let mut overdue = Line::default();
    let mut undated = Line::default();
    let mut days: Vec<Line> = (0..conf.plan_days).map(|_| Line::default()).collect();

    for &id in ids.iter() {
        let task = &tasks[id];
        if task.finished {
            continue;
        }
        let minutes = task.tags.get(ESTIMATE_TAG).and_then(|value| parse_estimate(value)).unwrap_or(0);
        let Some(due) = task.due_date else {
            undated.add(id + 1, minutes);
            continue;
        };
        if due < from {
            overdue.add(id + 1, minutes);
        }
        for (n, day) in dates_between(task, due, from, last).into_iter().enumerate() {
            let line = &mut days[(day - from).num_days() as usize];
            line.add(id + 1, if n == 0 { minutes } else { 0 });
        }
    }

    writeln!(stdout, "{:<14} {:>5} {:>8}  Todos", "Day", "Count", "Time")?;
    overdue.print(stdout, "overdue")?;
    for (index, line) in days.iter().enumerate() {
        let day = from + Duration::days(index as i64);
        line.print(stdout, &day.format("%a %Y-%m-%d").to_string())?;
    }
    undated.print(stdout, "no date")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn estimates() {
        assert_eq!(parse_estimate("45m"), Some(45));
        assert_eq!(parse_estimate("2h"), Some(120));
        assert_eq!(parse_estimate("1h30m"), Some(90));
        assert_eq!(parse_estimate("soon"), None);
        assert_eq!(format_minutes(0), "0m");
        assert_eq!(format_minutes(150), "2h30m");
    }

    #[test]
    fn weekly_task() {
        let day = |d| NaiveDate::from_ymd_opt(2026, 3, d).unwrap();
        let task = todotxt::Task::parse("water the plants due:2026-03-02 rec:1w", day(1));
        assert_eq!(dates_between(&task, day(2), day(1), day(20)), vec![day(2), day(9), day(16)]);
    }
}
