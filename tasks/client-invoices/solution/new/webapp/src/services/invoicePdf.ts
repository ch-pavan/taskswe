import { format } from 'date-fns/format';
import jsPDF from 'jspdf';
import autoTable from 'jspdf-autotable';
import type { Invoice } from '../types';
import { formatDuration } from '../entryTimes';
import { formatMoney, showHundredths } from '../invoices';
import { AMBER, INK, MARGIN, META_LINE_1, META_LINE_2, META_SIZE, MUTED, RULE, RULE_Y, TITLE_SIZE, drawFooter } from './pdfService';

export function invoiceToPdf(invoice: Invoice, language: 'de' | 'en', t: (key: string) => string) {
  const doc = new jsPDF();
  const right = doc.internal.pageSize.getWidth() - MARGIN;
  const day = (date: Date) => format(date, language === 'de' ? 'dd.MM.yyyy' : 'MM/dd/yyyy');
  const money = (cents: number) => formatMoney(cents, language);

  doc.setFont('helvetica', 'bold').setFontSize(TITLE_SIZE).setTextColor(...INK);
  doc.text(t('invoice'), MARGIN, META_LINE_2);
  doc.setFont('helvetica', 'normal').setFontSize(META_SIZE).setTextColor(...MUTED);
  doc.text(invoice.number, right, META_LINE_1, { align: 'right' });
  doc.text(day(new Date(`${invoice.date}T00:00`)), right, META_LINE_2, { align: 'right' });
  doc.setDrawColor(...AMBER).setLineWidth(0.8).line(MARGIN, RULE_Y, right, RULE_Y);

  const half = (right - MARGIN) / 2 - 4;
  const block = (text: string, x: number, align: 'left' | 'right') => {
    const lines: string[] = doc.splitTextToSize(text.trim(), half);
    lines.forEach((line, i) => doc.text(line, x, RULE_Y + 10 + i * 5, { align }));
    return lines.length;
  };
  doc.setTextColor(...INK);
  const height = Math.max(block(invoice.address || invoice.client, MARGIN, 'left'), block(invoice.sender, right, 'right')) * 5;

  autoTable(doc, {
    startY: RULE_Y + 14 + height,
    margin: { top: 20, bottom: 22, left: MARGIN, right: MARGIN },
    head: [[t('thDate'), t('thActivity'), t('thDuration'), t('invoiceAmount')]],
    body: invoice.lines.map(line => [day(new Date(line.start)), line.activity.trim() || '–', formatDuration(line.minutes * 60000), money(line.amount)]),
    foot: [
      [t('invoiceNet'), money(invoice.net)],
      [`${t('invoiceVat')} ${showHundredths(invoice.vat, language)} %`, money(invoice.tax)],
      [t('invoiceTotal'), money(invoice.total)],
    ].map(([label, amount]) => [{ content: label, colSpan: 3 }, { content: amount }]),
    showFoot: 'lastPage',
    rowPageBreak: 'avoid',
    theme: 'plain',
    styles: { font: 'helvetica', fontSize: 9, textColor: INK, cellPadding: { top: 2.6, right: 3, bottom: 2.6, left: 3 }, valign: 'middle' },
    headStyles: { fontStyle: 'bold', fontSize: 8, textColor: MUTED, lineColor: RULE, lineWidth: { top: 0, right: 0, bottom: 0.4, left: 0 } },
    footStyles: { fontStyle: 'bold', fontSize: 9.5, halign: 'right' },
    columnStyles: { 0: { cellWidth: 26 }, 2: { halign: 'right', cellWidth: 26 }, 3: { halign: 'right', cellWidth: 34 } },
    didParseCell: data => {
      if (data.section === 'head' && data.column.index > 1) data.cell.styles.halign = 'right';
    },
  });

  drawFooter(doc, '');
  doc.save(`invoice-${invoice.number}.pdf`);
}
