// A4 PDF invoices built in the browser with jsPDF (vector text, embedded Plus Jakarta Sans – includes ₹).
import type { Payment, Settings, Student } from './types';
import { fmtDate, fmtPhone, rupees } from './format';

let fontCache: Record<string, string> | null = null;
const assetCache = new Map<string, string>();
const WEIGHTS = ['400', '500', '600', '700', '800'] as const;
type W = (typeof WEIGHTS)[number];
type RGB = [number, number, number];

function toBase64(buf: ArrayBuffer) {
  const bytes = new Uint8Array(buf); let s = '';
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(s);
}
async function loadFonts() {
  if (fontCache) return fontCache;
  const out: Record<string, string> = {};
  await Promise.all(WEIGHTS.map(async (w) => {
    const r = await fetch(`/fonts/PlusJakartaSans-${w}.ttf`);
    if (!r.ok) throw new Error('Could not load the invoice font.');
    out[w] = toBase64(await r.arrayBuffer());
  }));
  return (fontCache = out);
}
async function dataUrl(path: string) {
  if (assetCache.has(path)) return assetCache.get(path)!;
  const r = await fetch(path); const b = await r.blob();
  const url = await new Promise<string>((res, rej) => { const fr = new FileReader(); fr.onload = () => res(String(fr.result)); fr.onerror = rej; fr.readAsDataURL(b); });
  assetCache.set(path, url); return url;
}

export interface InvoiceInput { payment: Payment; student?: Student; batchName?: string; settings: Settings; classDates?: { month: string; dates: string[] }[] }

export function invoiceFileName(p: Payment) { return `${p.invoiceNo || 'Receipt-' + p.id}_${(p.studentName || '').replace(/[^\w]+/g, '-')}.pdf`; }

/** "Mon 2 Nov, Thu 5 Nov, …" */
export function classDateList(dates: string[]) { return dates.map((d) => fmtDate(d, { weekday: 'short', day: 'numeric', month: 'short' })).join(', '); }

export async function buildInvoicePdf({ payment: p, student, batchName, settings, classDates }: InvoiceInput): Promise<Blob> {
  const [{ jsPDF }, fonts, logo, tml] = await Promise.all([
    import('jspdf'), loadFonts(), settings.logo ? Promise.resolve(settings.logo) : dataUrl('/brand/rza-logo.png'), dataUrl('/brand/tml-logo.png'),
  ]);
  const doc = new jsPDF({ unit: 'mm', format: 'a4', compress: true });
  for (const [w, b64] of Object.entries(fonts)) { doc.addFileToVFS(`PJS-${w}.ttf`, b64); doc.addFont(`PJS-${w}.ttf`, 'PJS', `w${w}`); }
  const INK: RGB = [17, 17, 19], MUTED: RGB = [96, 96, 104], SOFT: RGB = [140, 140, 148], WHITE: RGB = [255, 255, 255];
  const BRAND: RGB = [245, 179, 1], BAND: RGB = [10, 10, 10], PANEL: RGB = [247, 246, 242], LINE: RGB = [232, 231, 226];
  const GREEN: RGB = [22, 150, 72], RED: RGB = [214, 40, 40], AMBER: RGB = [217, 119, 6];
  const font = (w: W, size: number, color: RGB = INK) => { doc.setFont('PJS', `w${w}`); doc.setFontSize(size); doc.setTextColor(...color); };
  const W = 210, H = 297, L = 16, R = W - 16, CW = R - L;
  const isLegacy = !p.invoiceNo, isVoid = p.status === 'Void';
  const prev = Number(p.previousBalance) || 0, cur = Number(p.currentFee) || 0, paid = Number(p.amount) || 0;
  const remaining = p.remaining === '' ? Math.max(prev + cur - paid, 0) : Number(p.remaining);
  const datesFor = (month: string) => (classDates || []).find((c) => c.month === month)?.dates || [];

  // ---------------------------------------------------------------- header band
  doc.setFillColor(...BAND); doc.rect(0, 0, W, 54, 'F');
  doc.setFillColor(...BRAND); doc.rect(0, 54, W, 1.4, 'F');
  doc.addImage(logo, logo.startsWith('data:image/jpeg') ? 'JPEG' : 'PNG', L, 13, 28, 28);
  font('800', 17, WHITE); doc.text(settings.academyName || 'Rhythm Zone Academy', L + 33, 21);
  font('400', 8.3, [190, 190, 196]);
  const contact = [settings.tagline, settings.address, [settings.phone && fmtPhone(settings.phone), settings.email].filter(Boolean).join('   ·   '), settings.website?.replace(/^https?:\/\//, '')].filter(Boolean) as string[];
  let cy = 27;
  for (const line of contact) { const ls = doc.splitTextToSize(line, 86).slice(0, 2); if (cy + 4.2 * (ls.length - 1) > 49) break; doc.text(ls, L + 33, cy); cy += 4.2 * ls.length; }

  font('800', 26, BRAND); doc.text(isLegacy ? 'RECEIPT' : 'INVOICE', R, 24, { align: 'right' });
  // label sits just left of its value, so long invoice numbers never touch the label
  const metaRow = (k: string, v: string, yy: number) => { font('700', 8.5, WHITE); const vw = doc.getTextWidth(v); doc.text(v, R, yy, { align: 'right' }); font('500', 8.5, [190, 190, 196]); doc.text(k, R - vw - 3, yy, { align: 'right' }); };
  metaRow(isLegacy ? 'Receipt for' : 'Invoice no.', isLegacy ? p.id : p.invoiceNo, 31.5);
  metaRow('Date', fmtDate(p.date), 36.5);
  const chip = isVoid ? 'VOID' : remaining > 0 ? 'PARTIALLY PAID' : 'PAID';
  const chipColor: RGB = isVoid ? RED : remaining > 0 ? AMBER : GREEN;
  font('800', 7.5, WHITE);
  const cw = doc.getTextWidth(chip) + 9;
  doc.setFillColor(...chipColor); doc.roundedRect(R - cw, 40.5, cw, 7, 3.5, 3.5, 'F'); doc.text(chip, R - cw / 2, 45.2, { align: 'center' });

  // ---------------------------------------------------------------- billed to / course
  let y = 64;
  const half = (CW - 6) / 2;
  const left = [`Student ID  ${p.studentId}`, student?.parentName ? `Parent / guardian  ${student.parentName}` : '', student ? `Phone  ${fmtPhone(student.whatsapp || student.phone)}` : ''].filter(Boolean);
  const right = [batchName ? `Batch  ${batchName}` : '', `Billing period  ${p.months || '—'}`, student ? `Monthly fee  ${rupees(student.fee)}` : ''].filter(Boolean);
  const rightLines = right.map((t) => doc.splitTextToSize(t, half - 10));
  const boxH = 17 + 4.8 * Math.max(left.length, rightLines.reduce((a, l) => a + l.length, 0));
  doc.setFillColor(...PANEL); doc.roundedRect(L, y, half, boxH, 4, 4, 'F'); doc.roundedRect(L + half + 6, y, half, boxH, 4, 4, 'F');
  font('700', 7, SOFT); doc.text('BILLED TO', L + 5, y + 7); doc.text('COURSE DETAILS', L + half + 11, y + 7);
  font('700', 12, INK); doc.text(doc.splitTextToSize(p.studentName || '', half - 10)[0], L + 5, y + 13.5); doc.text(doc.splitTextToSize(p.course || student?.instrument || '—', half - 10)[0], L + half + 11, y + 13.5);
  font('500', 8.3, MUTED);
  left.forEach((t, i) => doc.text(t, L + 5, y + 19.5 + i * 4.8));
  let ry = y + 19.5; rightLines.forEach((ls) => { doc.text(ls, L + half + 11, ry); ry += 4.8 * ls.length; });
  y += boxH + 9;

  // ---------------------------------------------------------------- payment applied to (with class dates)
  const months = p.allocation && p.allocation.length
    ? p.allocation.map((a) => ({ month: a.month, fee: a.fee, take: a.amount, after: a.dueAfter }))
    : String(p.months || '').split(',').map((m) => m.trim()).filter(Boolean).map((m) => ({ month: m, fee: NaN, take: NaN, after: NaN }));
  const cols = { month: L + 4, fee: 128, paid: 158, bal: R - 4 };
  font('700', 7, SOFT); doc.text(isLegacy ? 'PAYMENT FOR' : 'PAYMENT APPLIED TO', L, y); y += 3;
  doc.setFillColor(...BAND); doc.roundedRect(L, y, CW, 8, 2.5, 2.5, 'F');
  font('700', 7.5, WHITE);
  doc.text('MONTH & CLASSES', cols.month, y + 5.3);
  if (!isLegacy) { doc.text('FEE', cols.fee, y + 5.3, { align: 'right' }); doc.text('PAID NOW', cols.paid, y + 5.3, { align: 'right' }); doc.text('BALANCE', cols.bal, y + 5.3, { align: 'right' }); }
  else doc.text('AMOUNT', cols.bal, y + 5.3, { align: 'right' });
  y += 8;
  months.forEach((m, i) => {
    const dates = datesFor(m.month);
    font('400', 7.8, MUTED);
    const dateLines: string[] = dates.length ? doc.splitTextToSize(`${dates.length} class${dates.length === 1 ? '' : 'es'}  ·  ${classDateList(dates)}`, cols.fee - cols.month - 26) : [];
    const rowH = 9 + dateLines.length * 4;
    if (i % 2 === 1) { doc.setFillColor(...PANEL); doc.rect(L, y, CW, rowH, 'F'); }
    font('700', 9.5, INK); doc.text(m.month, cols.month, y + 6);
    if (dateLines.length) { font('500', 7.8, MUTED); doc.text(dateLines, cols.month, y + 10.2); }
    font('600', 9.5, INK);
    if (!isLegacy) {
      doc.text(rupees(m.fee), cols.fee, y + 6, { align: 'right' });
      doc.setTextColor(...GREEN); doc.text(rupees(m.take), cols.paid, y + 6, { align: 'right' });
      doc.setTextColor(...(m.after > 0 ? RED : INK)); doc.text(rupees(m.after), cols.bal, y + 6, { align: 'right' });
    } else if (i === 0) doc.text(rupees(paid), cols.bal, y + 6, { align: 'right' });
    y += rowH;
    doc.setDrawColor(...LINE); doc.setLineWidth(0.25); doc.line(L, y, R, y);
  });
  y += 8;

  // ---------------------------------------------------------------- summary: previous + current − paid = remaining
  const sx = 112, sw = R - sx;
  if (!isLegacy) {
    const row = (k: string, v: string, color: RGB = INK, w: W = '500') => { font('500', 9, MUTED); doc.text(k, sx + 4, y); font(w, 9.5, color); doc.text(v, R - 4, y, { align: 'right' }); y += 6.5; };
    const startY = y;
    row('Previous outstanding balance', rupees(prev));
    row(`Current fee`, rupees(cur));
    doc.setDrawColor(...LINE); doc.line(sx + 4, y - 3.5, R - 4, y - 3.5);
    row('Total payable', rupees(prev + cur), INK, '700');
    row(`Amount paid${p.method ? ' · ' + p.method : ''}`, '− ' + rupees(paid), GREEN, '700');
    // payment details on the left, beside the summary
    font('700', 7, SOFT); doc.text('PAYMENT DETAILS', L, startY);
    font('500', 8.5, MUTED);
    const det = [`Method  ${p.method || '—'}`, p.reference ? `Reference  ${p.reference}` : '', `Status  ${isVoid ? 'Void' : remaining > 0 ? 'Partially paid' : 'Paid in full'}`, p.nextDueDate ? `${remaining > 0 ? 'Balance due by' : 'Next fee due'}  ${fmtDate(p.nextDueDate)}` : ''].filter(Boolean);
    det.forEach((t, i) => doc.text(t, L, startY + 6 + i * 5));
    y += 1;
    doc.setFillColor(...BAND); doc.roundedRect(sx, y, sw, 15, 4, 4, 'F');
    font('600', 9, [200, 200, 206]); doc.text('Remaining due', sx + 5, y + 9.5);
    font('800', 15, remaining > 0 ? BRAND : WHITE); doc.text(rupees(remaining), R - 5, y + 10, { align: 'right' });
    y += 24;
  } else {
    doc.setFillColor(...BAND); doc.roundedRect(sx, y, sw, 15, 4, 4, 'F');
    font('600', 9, [200, 200, 206]); doc.text('Amount received', sx + 5, y + 9.5);
    font('800', 15, BRAND); doc.text(rupees(paid), R - 5, y + 10, { align: 'right' });
    font('500', 8.5, MUTED); doc.text('Imported from the earlier records (no invoice number).', L, y + 9.5);
    y += 24;
  }
  if (p.notes) { font('500', 8.5, MUTED); doc.text(doc.splitTextToSize(`Note: ${p.notes}`, CW), L, y); y += 8; }
  if (isVoid && p.voidReason) { font('600', 8.5, RED); doc.text(`Voided: ${p.voidReason}`, L, y); y += 8; }

  // ---------------------------------------------------------------- footer (on a new page if the content is long)
  if (y > 238) { doc.addPage(); y = 20; }
  const fy = Math.max(y + 4, 244);
  doc.setFillColor(...BRAND); doc.rect(L, fy - 4.5, 1.2, 12, 'F');
  font('700', 11, INK); doc.text(doc.splitTextToSize(settings.invoiceFooter || 'Thank you!', 96), L + 4, fy);
  font('400', 7.8, SOFT); doc.text('This is a computer-generated invoice.', L + 4, fy + 9);
  doc.setDrawColor(...SOFT); doc.setLineWidth(0.3); doc.line(R - 58, fy + 7, R, fy + 7);
  font('600', 8.5, INK); doc.text(settings.signatory || 'Authorised Signatory', R, fy + 12, { align: 'right' });
  font('400', 7.5, MUTED); doc.text(`for ${settings.academyName || 'Rhythm Zone Academy'}`, R, fy + 16.5, { align: 'right' });

  doc.setDrawColor(...LINE); doc.line(L, H - 22, R, H - 22);
  doc.addImage(tml, 'PNG', L, H - 18.5, 9, 9);
  font('500', 7.5, MUTED);
  doc.text(`${settings.academyName || 'Rhythm Zone Academy'}  ·  in association with ${settings.studioName || 'T Music Lab'}`, L + 12, H - 14.5);
  font('400', 7, SOFT); doc.text(`Recorded by ${p.recordedBy || '—'}  ·  ${p.id}`, L + 12, H - 10.5);
  const pages = doc.getNumberOfPages();
  for (let i = 1; i <= pages; i++) { doc.setPage(i); font('400', 7, SOFT); doc.text(`Page ${i} of ${pages}`, R, H - 12.5, { align: 'right' }); }
  doc.setPage(pages);

  if (isVoid) {
    for (let i = 1; i <= pages; i++) { doc.setPage(i); font('800', 96, [252, 205, 205]); doc.text('VOID', W / 2, 185, { align: 'center', angle: 30 }); }
  }
  doc.setProperties({ title: `${isLegacy ? 'Receipt' : 'Invoice'} ${p.invoiceNo || p.id}`, author: settings.academyName, creator: 'RZAMS Pro' });
  return doc.output('blob');
}
