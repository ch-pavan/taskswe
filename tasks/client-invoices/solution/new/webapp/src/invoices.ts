import { entryDuration, periodBounds, type RoundingSettings } from './entryTimes';
import type { Invoice, InvoiceLine, TimeEntry } from './types';

// Amounts are in cents, VAT in hundredths of a percent, so that nothing gets lost on the way.

/** amount * times / of, half a cent up */
const part = (amount: number, times: number, of: number) => Math.floor((2 * amount * times + of) / (2 * of));

/** "92.50" and "92,50" are 9250; null if it's not a number */
export function parseHundredths(text: string): number | null {
  const match = text.trim().match(/^(\d{1,6})(?:[.,](\d{1,2}))?$/);
  return match ? Number(match[1]) * 100 + Number((match[2] ?? '').padEnd(2, '0')) : null;
}

export const showHundredths = (value: number, language: 'de' | 'en') =>
  new Intl.NumberFormat(language, { maximumFractionDigits: 2, useGrouping: false }).format(value / 100);

export const formatMoney = (cents: number, language: 'de' | 'en') =>
  `${new Intl.NumberFormat(language, { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(cents / 100)} €`;

/** entry id → number of the invoice that it's on */
export function invoiceNumbers(invoices: Invoice[]): Map<string, string> {
  return new Map(invoices.filter(i => !i.cancelled).flatMap(i => i.lines.map(line => [line.id, i.number] as const)));
}

/** The finished entries of a client that aren't on an invoice yet, the oldest first. `from` and `to` are days like 2026-03-01. */
export function openLines(
  entries: TimeEntry[],
  invoices: Invoice[],
  choice: { client: string; from: string; to: string; rate: number },
  settings: RoundingSettings
): InvoiceLine[] {
  const start = periodBounds('day', new Date(`${choice.from}T00:00`))?.from.getTime() ?? NaN;
  const end = periodBounds('day', new Date(`${choice.to}T00:00`))?.to.getTime() ?? NaN;
  const taken = invoiceNumbers(invoices);
  return entries
    .filter(e => e.end !== null && e.client === choice.client && e.start >= start && e.start <= end && !taken.has(e.id))
    .sort((a, b) => a.start - b.start)
    .map(e => {
      const minutes = Math.floor(entryDuration(e, settings) / 60000);
      return { ...e, minutes, amount: part(choice.rate, minutes, 60) };
    });
}

export function sums(lines: InvoiceLine[], vat: number) {
  const net = lines.reduce((sum, line) => sum + line.amount, 0);
  const tax = part(net, vat, 10000);
  return { net, tax, total: net + tax };
}
