import type { Invoice, InvoiceLine } from '../types';
import { saveNow } from '../hooks/persist';

export async function fetchInvoices(): Promise<Invoice[]> {
  const res = await fetch('/api/invoices.php', { cache: 'no-store' });
  const json = await res.json();
  if (!Array.isArray(json)) throw new Error('keine Liste erhalten');
  return json;
}

/** Throws an Error whose message is the key of a text. */
async function change(body: object): Promise<Invoice[]> {
  await saveNow();
  const res = await fetch('/api/invoices.php', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }).catch(() => { throw new Error('storageError'); });
  const json = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(json.error ?? 'storageError');
  return json;
}

export const createInvoice = (invoice: {
  client: string; address: string; sender: string; date: string; rate: number; vat: number; lines: InvoiceLine[];
}) => change({ action: 'create', ...invoice });

export const cancelInvoice = (number: string) => change({ action: 'cancel', number });
