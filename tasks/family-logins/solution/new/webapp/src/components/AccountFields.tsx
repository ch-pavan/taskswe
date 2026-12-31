import React, { useState } from 'react';
import { useAppContext } from '../contexts/AppContext';
import { useAccount } from '../contexts/AccountContext';
import { changeAccount, type Person } from '../services/account';
import { saveNow } from '../hooks/persist';
import { TextField } from './LoginPage';
import ConfirmDialog from './ConfirmDialog';
import { CARD_BUTTON, SECTION_LABEL } from '../ui';

const GROUP = 'bg-card border border-border-color rounded-[16px] overflow-hidden divide-y divide-divider';
const ROW = 'flex flex-wrap items-end gap-3 px-[18px] py-[15px]';
const BUTTON = `h-[38px] px-3.5 rounded-[12px] text-sm ${CARD_BUTTON}`;

/** The part of the settings about logins: the own password, and for the admin the others. */
const AccountFields: React.FC = () => {
  const { t } = useAppContext();
  const { account, setAccount } = useAccount();
  const [message, setMessage] = useState('');
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [name, setName] = useState('');
  const [password, setPassword] = useState('');
  const [resetting, setResetting] = useState<string | null>(null);
  const [resetPassword, setResetPassword] = useState('');
  const [removing, setRemoving] = useState<Person | null>(null);

  const me = account.person;
  if (!me) return null;

  const change = async (action: string, values: Record<string, string>, done: () => void) => {
    try {
      setAccount(await changeAccount(action, values));
      setMessage('');
      done();
    } catch (err) {
      setMessage((err as Error).message);
    }
  };

  const logOut = async () => {
    await saveNow();
    await changeAccount('logout').catch(() => undefined);
    window.location.reload();
  };

  return (
    <>
      <div className="flex flex-col gap-[11px]">
        <span className={SECTION_LABEL}>{t('account')}</span>
        <div className={GROUP}>
          <div className={`${ROW} items-center justify-between`}>
            <span className="text-[15px] text-light">{t('accountLoggedInAs', { name: me.name })}</span>
            <button type="button" onClick={logOut} className={BUTTON}>{t('accountLogout')}</button>
          </div>
          <form
            className={ROW}
            onSubmit={e => {
              e.preventDefault();
              change('password', { old: oldPassword, new: newPassword }, () => {
                setOldPassword('');
                setNewPassword('');
                setMessage('accountPasswordChanged');
              });
            }}
          >
            <TextField label={t('accountOldPassword')} type="password" value={oldPassword} onChange={setOldPassword} autoComplete="current-password" />
            <TextField label={t('accountNewPassword')} type="password" value={newPassword} onChange={setNewPassword} autoComplete="new-password" />
            <button type="submit" className={BUTTON}>{t('accountChangePassword')}</button>
          </form>
        </div>
        {message && <p role="status" className="text-sm text-primary">{t(message)}</p>}
      </div>

      {account.people && (
        <div className="flex flex-col gap-[11px]">
          <span className={SECTION_LABEL}>{t('accountPeople')}</span>
          <div className={GROUP}>
            {account.people.map(person => (
              <div key={person.id} className={ROW}>
                <span className="flex-1 self-center text-[15px] text-light">{person.name}</span>
                {person.id !== me.id && (
                  <>
                    <button type="button" className={BUTTON} onClick={() => { setResetting(person.id); setResetPassword(''); }}>{t('accountResetPassword')}</button>
                    <button type="button" className={BUTTON} onClick={() => setRemoving(person)}>{t('accountRemove')}</button>
                  </>
                )}
                {resetting === person.id && (
                  <form
                    className="w-full flex flex-wrap items-end gap-3"
                    onSubmit={e => { e.preventDefault(); change('reset', { id: person.id, new: resetPassword }, () => setResetting(null)); }}
                  >
                    <TextField label={t('accountNewPasswordFor', { name: person.name })} type="password" value={resetPassword} onChange={setResetPassword} autoComplete="new-password" />
                    <button type="submit" className={BUTTON}>{t('accountSetPassword')}</button>
                  </form>
                )}
              </div>
            ))}
            <form
              className={ROW}
              onSubmit={e => { e.preventDefault(); change('add', { name, password }, () => { setName(''); setPassword(''); }); }}
            >
              <TextField label={t('accountName')} value={name} onChange={setName} />
              <TextField label={t('accountPassword')} type="password" value={password} onChange={setPassword} autoComplete="new-password" />
              <button type="submit" className={BUTTON}>{t('accountAdd')}</button>
            </form>
          </div>
        </div>
      )}

      {removing && (
        <ConfirmDialog
          message={t('accountRemoveConfirm', { name: removing.name })}
          confirmLabel={t('accountRemove')}
          onConfirm={() => { change('remove', { id: removing.id }, () => undefined); setRemoving(null); }}
          onCancel={() => setRemoving(null)}
        />
      )}
    </>
  );
};

export default AccountFields;
