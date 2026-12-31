export interface Person {
  id: string;
  name: string;
}

export interface AccountState {
  /** false in the demo and in `npm run dev`, which have no logins */
  login: boolean;
  /** there's nobody yet: the first person makes the account of the admin */
  first?: boolean;
  person?: (Person & { admin: boolean }) | null;
  /** for the admin only */
  people?: Person[];
}

// Whose page this is. Sent along with everything, because another tab can have logged in someone else.
let shown = '';

export const shownPerson = () => shown;

export const showPerson = (id: string) => { shown = id; };

export async function fetchAccount(): Promise<AccountState> {
  const res = await fetch('/api/account.php', { cache: 'no-store' });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

/** Throws an Error whose message is the key of a text. */
export async function changeAccount(action: string, values: Record<string, string> = {}): Promise<AccountState> {
  const res = await fetch('/api/account.php', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action, person: shown, ...values }),
  }).catch(() => { throw new Error('storageError'); });
  if (res.status === 401) loginEnded();
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error ?? 'storageError');
  return body;
}

/** Nobody or somebody else is logged in now: start again with what the server says. */
export function loginEnded() {
  window.location.reload();
}

export function browserLanguage(): 'de' | 'en' {
  for (const language of navigator.languages) {
    if (language.startsWith('de')) return 'de';
    if (language.startsWith('en')) return 'en';
  }
  return 'en';
}
