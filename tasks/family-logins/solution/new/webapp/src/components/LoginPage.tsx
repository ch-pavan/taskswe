import React, { useId, useState } from 'react';
import { changeAccount, type AccountState } from '../services/account';
import { PRIMARY_BUTTON, SECTION_LABEL } from '../ui';

export const TextField: React.FC<{
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: 'text' | 'password';
  autoComplete?: string;
}> = ({ label, value, onChange, type = 'text', autoComplete = 'off' }) => {
  const id = useId();
  return (
    <div className="flex-1 min-w-[160px] flex flex-col gap-[7px]">
      <label className={SECTION_LABEL} htmlFor={id}>{label}</label>
      <input
        id={id}
        type={type}
        value={value}
        autoComplete={autoComplete}
        onChange={e => onChange(e.target.value)}
        className="h-12 px-[15px] bg-card border border-border-color rounded-md text-base lg:text-[15px] transition"
      />
    </div>
  );
};

const LoginPage: React.FC<{
  first: boolean;
  t: (key: string) => string;
  onLogin: (account: AccountState) => void;
}> = ({ first, t, onLogin }) => {
  const [name, setName] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      onLogin(await changeAccount(first ? 'create' : 'login', { name, password }));
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <main className="min-h-dvh flex flex-col items-center justify-center bg-darker text-light font-sans p-5">
      <form onSubmit={submit} className="w-full max-w-[380px] bg-dark border border-border-color rounded-xl p-6 flex flex-col gap-[18px]">
        <div className="flex items-center gap-3">
          <img src="/pocketwatch.svg" alt="" width={20} height={20} />
          <h1 className="text-lg font-semibold tracking-tight">pocketwatch</h1>
        </div>
        {first && <p className="text-sm leading-normal text-muted">{t('accountCreateHint')}</p>}
        <TextField label={t('accountName')} value={name} onChange={setName} autoComplete="username" />
        <TextField label={t('accountPassword')} value={password} onChange={setPassword} type="password" autoComplete={first ? 'new-password' : 'current-password'} />
        {error && <p role="alert" className="text-sm text-danger">{t(error)}</p>}
        <button type="submit" className={`h-12 rounded-lg text-base ${PRIMARY_BUTTON}`}>
          {t(first ? 'accountCreate' : 'accountLogin')}
        </button>
      </form>
    </main>
  );
};

export default LoginPage;
