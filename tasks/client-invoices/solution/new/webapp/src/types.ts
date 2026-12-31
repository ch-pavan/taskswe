
export interface TimeEntry {
  id: string;
  start: number;
  end: number | null;
  client: string;
  activity: string;
}

export interface InvoiceLine extends TimeEntry {
  minutes: number;
  amount: number;
}

/** Amounts in cents, `vat` in hundredths of a percent. Never changes, except that it can be cancelled. */
export interface Invoice {
  number: string;
  date: string;
  client: string;
  address: string;
  sender: string;
  rate: number;
  vat: number;
  lines: InvoiceLine[];
  net: number;
  tax: number;
  total: number;
  cancelled: boolean;
}
