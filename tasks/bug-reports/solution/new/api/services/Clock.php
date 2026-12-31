<?php

/**
 * The database keeps every moment in UTC. The app shows them, and counts days,
 * in the time zone of the household (APP_TIMEZONE), which is PHP's time zone.
 */
class Clock
{
    /** "2026-11-27 21:10:00" from the database as the household's time. */
    public static function local(?string $utc): ?string
    {
        return $utc === null ? null : self::moment($utc)->format('Y-m-d H:i:s');
    }

    public static function moment(string $utc): DateTimeImmutable
    {
        return (new DateTimeImmutable($utc, new DateTimeZone('UTC')))->setTimezone(new DateTimeZone(date_default_timezone_get()));
    }

    /** A time of the household as the database keeps it. */
    public static function utc(string $local): string
    {
        return (new DateTimeImmutable($local))->setTimezone(new DateTimeZone('UTC'))->format('Y-m-d H:i:s');
    }

    public static function today(): string
    {
        return date('Y-m-d');
    }

    /** Changes the given columns of rows from the database to the household's time. */
    public static function rows(array $rows, string ...$columns): array
    {
        return array_map(fn(array $row) => self::row($row, ...$columns), $rows);
    }

    public static function row(array $row, string ...$columns): array
    {
        foreach ($columns as $column) {
            if (isset($row[$column])) {
                $row[$column] = self::local($row[$column]);
            }
        }
        return $row;
    }
}
