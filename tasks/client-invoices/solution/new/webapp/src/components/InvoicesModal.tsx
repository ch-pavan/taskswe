import React, { useId, useState } from 'react';
import { format } from 'date-fns/format';
import { startOfMonth } from 'date-fns/startOfMonth';
import { endOfMonth } from 'date-fns/endOfMonth';
import { subMonths } from 'date-fns/subMonths';
import { X } from 'lucide-react';
import type { Invoice, TimeEntry } from '../types';
import { useAppContext } from '../contexts/AppContext';
import { useEscape } from '../hooks/useEscape';
import { formatDuration } from '../entryTimes';
import { formatMoney, openLines, parseHundredths, showHundredths, sums } from '../invoices';
import { cancelInvoice, createInvoice } from '../services/invoiceService';
import { invoiceToPdf } from '../services/invoicePdf';
import ConfirmDialog from './ConfirmDialog';
import { CARD_BUTTON, MODAL_BACKDROP, PRIMARY_BUTTON, SECTION_LABEL } from '../ui';

const FIELD = 'w-full px-[15px] bg-card border border-border-color rounded-md text-base lg:text-[15px] text-light transition';
const SMALL_BUTTON = `h-9 px-3.5 rounded-[11px] text-sm ${CARD_BUTTON}`;

const Field: React.FC<{ label: string; className?: string; children: (id: string) => React.ReactNode }> = ({ label, className = '', children }) => {
  const id = useId();
  return (
    <div className={`flex flex-col gap-[7px] ${className}`}>
      <label className={SECTION_LABEL} htmlFor={id}>{label}</label>
      {children(id)}
    </div>
  );
};

const InvoicesModal: React.FC<{
  entries: TimeEntry[];
  invoices: Invoice[];
  clients: string[];
  onChange: (invoices: Invoice[]) => void;
  onRefresh: () => Promise<void>;
  onClose: () => void;
}> = ({ entries, invoices, clients, onChange, onRefresh, onClose }) => {
  const { t, settings } = useAppContext();
  const { language } = settings;
  const lastMonth = subMonths(new Date(), 1);

  const [client, setClient] = useState('');
  const [from, setFrom] = useState(format(startOfMonth(lastMonth), 'yyyy-MM-dd'));
  const [to, setTo] = useState(format(endOfMonth(lastMonth), 'yyyy-MM-dd'));
  const [rate, setRate] = useState('');
  const [vat, setVat] = useState('19');
  const [address, setAddress] = useState('');
  const [sender, setSender] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [cancelling, setCancelling] = useState<string | null>(null);

  useEscape(onClose);

  const chooseClient = (name: string) => {
    const last = [...invoices].reverse().find(i => i.client === name);
    setClient(name);
    setRate(last ? showHundredths(last.rate, language) : '');
    setVat(last ? showHundredths(last.vat, language) : '19');
    setAddress(last?.address ?? '');
    setError('');
  };

  const shownSender = sender ?? invoices[invoices.length - 1]?.sender ?? settings.name;
  const rateCents = parseHundredths(rate);
  const vatParts = parseHundredths(vat);
  const lines = client && from && to ? openLines(entries, invoices, { client, from, to, rate: rateCents ?? 0 }, settings) : [];
  const total = sums(lines, vatParts ?? 0);

  const attempt = async (what: () => Promise<Invoice[]>) => {
    try {
      onChange(await what());
      setError('');
    } catch (err) {
      setError((err as Error).message);
      if ((err as Error).message === 'invoiceChanged') await onRefresh();
    }
  };

  const create = (e: React.FormEvent) => {
    e.preventDefault();
    if (!rateCents || vatParts === null || !lines.length) return setError('invoiceIncomplete');
    attempt(() => createInvoice({ client, address, sender: shownSender, date: format(new Date(), 'yyyy-MM-dd'), rate: rateCents, vat: vatParts, lines }));
  };

  const day = (date: Date) => format(date, language === 'de' ? 'dd.MM.yyyy' : 'MM/dd/yyyy');

  return (
    <div className={MODAL_BACKDROP}>
      <div
        role="dialog"
        aria-label={t('invoices')}
        className="flex-1 min-h-0 flex flex-col bg-dark lg:flex-none lg:w-[880px] lg:max-w-[calc(100vw-3rem)] lg:max-h-[calc(100dvh-2rem)] lg:border lg:border-active lg:rounded-xl lg:overflow-hidden"
      >
        <div className="flex-none flex items-center gap-5 px-5 lg:px-8 py-[18px] lg:py-[22px] border-b border-divider">
          <h2 className="text-[22px] font-semibold text-light tracking-[-0.01em] mr-auto">{t('invoices')}</h2>
          <button onClick={onClose} aria-label={t('close')} className={`w-9 h-9 flex-none rounded-[11px] flex items-center justify-center ${CARD_BUTTON}`}>
            <X size={15} strokeWidth={2} />
          </button>
        </div>

        <div className="flex-1 min-h-0 overflow-y-auto px-5 lg:px-8 py-[26px] flex flex-col gap-[26px]">
          <form onSubmit={create} className="flex flex-col gap-[18px]">
            <span className="text-[17px] font-semibold text-light">{t('invoiceNew')}</span>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <Field label={t('client')} className="col-span-2">
                {id => (
                  <select id={id} value={client} onChange={e => chooseClient(e.target.value)} className={`${FIELD} h-12`}>
                    <option value="" />
                    {clients.map(name => <option key={name} value={name}>{name}</option>)}
                  </select>
                )}
              </Field>
              <Field label={t('invoiceFrom')}>
                {id => <input id={id} type="date" value={from} onChange={e => setFrom(e.target.value)} className={`${FIELD} h-12`} />}
              </Field>
              <Field label={t('invoiceTo')}>
                {id => <input id={id} type="date" value={to} onChange={e => setTo(e.target.value)} className={`${FIELD} h-12`} />}
              </Field>
              <Field label={t('invoiceRate')} className="lg:col-span-2">
                {id => <input id={id} inputMode="decimal" value={rate} onChange={e => setRate(e.target.value)} className={`${FIELD} h-12`} />}
              </Field>
              <Field label={t('invoiceVatField')} className="lg:col-span-2">
                {id => <input id={id} inputMode="decimal" value={vat} onChange={e => setVat(e.target.value)} className={`${FIELD} h-12`} />}
              </Field>
              <Field label={t('invoiceAddress')} className="col-span-2">
                {id => <textarea id={id} rows={4} value={address} onChange={e => setAddress(e.target.value)} className={`${FIELD} py-3 resize-none`} />}
              </Field>
              <Field label={t('invoiceSender')} className="col-span-2">
                {id => <textarea id={id} rows={4} value={shownSender} onChange={e => setSender(e.target.value)} className={`${FIELD} py-3 resize-none`} />}
              </Field>
            </div>

            {client && (
              <table className="w-full text-[14px] text-muted">
                <tbody>
                  {lines.map(line => (
                    <tr key={line.id} className="border-b border-divider">
                      <td className="py-2 pr-3 whitespace-nowrap">{day(new Date(line.start))}</td>
                      <td className="py-2 pr-3 w-full">{line.activity}</td>
                      <td className="py-2 pr-3 font-mono text-right">{formatDuration(line.minutes * 60000)}</td>
                      <td className="py-2 font-mono text-right whitespace-nowrap">{formatMoney(line.amount, language)}</td>
                    </tr>
                  ))}
                  {!lines.length && <tr><td className="py-2">{t('invoiceNothing')}</td></tr>}
                </tbody>
                {lines.length > 0 && (
                  <tfoot className="text-light">
                    {([['invoiceNet', total.net], ['invoiceVat', total.tax], ['invoiceTotal', total.total]] as const).map(([key, cents]) => (
                      <tr key={key}>
                        <td colSpan={3} className="pt-2 pr-3 text-right">{t(key)}</td>
                        <td className="pt-2 font-mono text-right whitespace-nowrap">{formatMoney(cents, language)}</td>
                      </tr>
                    ))}
                  </tfoot>
                )}
              </table>
            )}

            {error && <p role="alert" className="text-sm text-danger">{t(error)}</p>}
            <button type="submit" className={`self-end h-11 px-[26px] rounded-lg text-[15px] ${PRIMARY_BUTTON}`}>{t('invoiceCreate')}</button>
          </form>

          <ul className="flex flex-col divide-y divide-divider border-t border-divider">
            {!invoices.length && <li className="py-4 text-sm text-muted">{t('invoiceNone')}</li>}
            {[...invoices].reverse().map(invoice => (
              <li key={invoice.number} className="py-3.5 flex flex-wrap items-center gap-x-5 gap-y-2 text-[15px] text-light">
                <span className="font-mono">{invoice.number}</span>
                <span className="text-muted">{day(new Date(`${invoice.date}T00:00`))}</span>
                <span className="flex-1 min-w-[120px]">{invoice.client}</span>
                {invoice.cancelled && <span className="text-danger text-sm">{t('invoiceCancelled')}</span>}
                <span className="font-mono">{formatMoney(invoice.total, language)}</span>
                <button type="button" className={SMALL_BUTTON} onClick={() => invoiceToPdf(invoice, language, t)}>PDF</button>
                {!invoice.cancelled && (
                  <button type="button" className={SMALL_BUTTON} onClick={() => setCancelling(invoice.number)}>{t('invoiceCancel')}</button>
                )}
              </li>
            ))}
          </ul>
        </div>
      </div>

      {cancelling && (
        <ConfirmDialog
          message={t('invoiceCancelConfirm', { number: cancelling })}
          confirmLabel={t('invoiceCancel')}
          onConfirm={() => { attempt(() => cancelInvoice(cancelling)); setCancelling(null); }}
          onCancel={() => setCancelling(null)}
        />
      )}
    </div>
  );
};

export default InvoicesModal;
