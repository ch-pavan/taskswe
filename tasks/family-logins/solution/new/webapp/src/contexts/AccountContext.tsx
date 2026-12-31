import React, { createContext, useContext, useEffect, useState } from 'react';
import { browserLanguage, fetchAccount, showPerson, type AccountState } from '../services/account';
import LoginPage from '../components/LoginPage';

interface AccountContextType {
  account: AccountState;
  setAccount: (account: AccountState) => void;
}

const AccountContext = createContext<AccountContextType | undefined>(undefined);

/** Shows the login page until someone is logged in. */
export const AccountProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [account, setState] = useState<AccountState | null>(null);
  const [texts, setTexts] = useState<Record<string, string> | null>(null);
  const [failed, setFailed] = useState(false);

  const setAccount = (next: AccountState) => {
    showPerson(next.person?.id ?? '');
    setState(next);
  };

  useEffect(() => {
    fetchAccount().then(setAccount).catch(() => setFailed(true));
    fetch(`/locales/${browserLanguage()}.json`, { cache: 'no-cache' }).then(r => r.json()).then(setTexts).catch(() => setTexts({}));
  }, []);

  if (account && (!account.login || account.person)) {
    return <AccountContext.Provider value={{ account, setAccount }}>{children}</AccountContext.Provider>;
  }
  if (!texts || !(account || failed)) return null;

  const t = (key: string) => texts[key] || key;
  if (!account) return <p role="alert" className="p-6 text-danger">{t('storageError')}</p>;
  return <LoginPage first={!!account.first} t={t} onLogin={setAccount} />;
};

export const useAccount = () => {
  const context = useContext(AccountContext);
  if (context === undefined) throw new Error('useAccount must be used within an AccountProvider');
  return context;
};
