// A4 PDF invoices built in the browser with jsPDF (vector text, embedded Plus Jakarta Sans – includes ₹),
// laid out like the app: ColorOS-style grey groups, Rhythm Zone mono logo and blue accent.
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
    import('jspdf'), loadFonts(), settings.logo ? Promise.resolve(settings.logo) : dataUrl('/brand/rz-logo-mono.png'), dataUrl('/brand/tml-logo.png'),
  ]);
  const doc = new jsPDF({ unit: 'mm', format: 'a4', compress: true });
  for (const [w, b64] of Object.entries(fonts)) { doc.addFileToVFS(`PJS-${w}.ttf`, b64); doc.addFont(`PJS-${w}.ttf`, 'PJS', `w${w}`); }
  // ColorOS-style: white page, light grey rounded groups, thin dividers, Rhythm Zone blue accent
  const INK: RGB = [17, 17, 17], MUTED: RGB = [92, 92, 92], SOFT: RGB = [138, 138, 138], WHITE: RGB = [255, 255, 255];
  const BRAND: RGB = [59, 91, 246], PANEL: RGB = [243, 243, 245], LINE: RGB = [226, 226, 230];
  const GREEN: RGB = [22, 150, 72], RED: RGB = [214, 40, 40], AMBER: RGB = [196, 110, 0];
  const font = (w: W, size: number, color: RGB = INK) => { doc.setFont('PJS', `w${w}`); doc.setFontSize(size); doc.setTextColor(...color); };
  const W = 210, H = 297, L = 16, R = W - 16, CW = R - L;
  const isLegacy = !p.invoiceNo, isVoid = p.status === 'Void';
  const prev = Number(p.previousBalance) || 0, cur = Number(p.currentFee) || 0, paid = Number(p.amount) || 0;
  const remaining = p.remaining === '' ? Math.max(prev + cur - paid, 0) : Number(p.remaining);
  const datesFor = (month: string) => (classDates || []).find((c) => c.month === month)?.dates || [];
  const label = (t: string, x: number, yy: number) => { font('500', 8, SOFT); doc.text(t, x, yy); };

  // ---------------------------------------------------------------- header: logo, contact, invoice meta
  const fmt = logo.startsWith('data:image/jpeg') ? 'JPEG' : 'PNG';
  const props = doc.getImageProperties(logo);
  const lw = 34, lh = Math.min(30, (lw * props.height) / props.width);
  doc.addImage(logo, fmt, L, 14, (lh * props.width) / props.height, lh);
  font('400', 8, MUTED);
  const contact = [settings.tagline, settings.address, [settings.phone && fmtPhone(settings.phone), settings.email].filter(Boolean).join('   ·   '), settings.website?.replace(/^https?:\/\//, '')].filter(Boolean) as string[];
  let cy = 14 + lh + 6;
  for (const line of contact) { const ls = doc.splitTextToSize(line, 92).slice(0, 2); doc.text(ls, L, cy); cy += 4.1 * ls.length; if (cy > 70) break; }

  font('700', 24, INK); doc.text(isLegacy ? 'Receipt' : 'Invoice', R, 22, { align: 'right' });
  const metaRow = (k: string, v: string, yy: number) => { font('600', 9, INK); const vw = doc.getTextWidth(v); doc.text(v, R, yy, { align: 'right' }); font('400', 9, SOFT); doc.text(k, R - vw - 3, yy, { align: 'right' }); };
  metaRow(isLegacy ? 'Receipt for' : 'Invoice no.', isLegacy ? p.id : p.invoiceNo, 30);
  metaRow('Date', fmtDate(p.date), 35.5);
  const chip = isVoid ? 'Void' : remaining > 0 ? 'Partially paid' : 'Paid';
  const chipColor: RGB = isVoid ? RED : remaining > 0 ? AMBER : GREEN;
  const tint = (c: RGB, k = 0.12): RGB => c.map((v) => Math.round(255 - (255 - v) * k)) as RGB;
  font('700', 8.5, chipColor);
  const chw = doc.getTextWidth(chip) + 10;
  doc.setFillColor(...tint(chipColor)); doc.roundedRect(R - chw, 40, chw, 7.5, 3.75, 3.75, 'F'); doc.text(chip, R - chw / 2, 45, { align: 'center' });

  // ---------------------------------------------------------------- billed to / course (two grey groups)
  let y = Math.max(cy + 4, 58);
  const half = (CW - 5) / 2;
  const left = [`Student ID  ${p.studentId}`, student?.parentName ? `Parent / guardian  ${student.parentName}` : '', student ? `Phone  ${fmtPhone(student.whatsapp || student.phone)}` : ''].filter(Boolean);
  const right = [batchName ? `Batch  ${batchName}` : '', `Billing period  ${p.months || '—'}`, student ? `Monthly fee  ${rupees(student.fee)}` : ''].filter(Boolean);
  const rightLines = right.map((t) => doc.splitTextToSize(t, half - 10));
  const boxH = 18 + 4.8 * Math.max(left.length, rightLines.reduce((a, l) => a + l.length, 0));
  doc.setFillColor(...PANEL); doc.roundedRect(L, y, half, boxH, 5, 5, 'F'); doc.roundedRect(L + half + 5, y, half, boxH, 5, 5, 'F');
  label('Billed to', L + 5, y + 7.5); label('Course', L + half + 10, y + 7.5);
  font('700', 12, INK); doc.text(doc.splitTextToSize(p.studentName || '', half - 10)[0], L + 5, y + 14); doc.text(doc.splitTextToSize(p.course || student?.instrument || '—', half - 10)[0], L + half + 10, y + 14);
  font('400', 8.5, MUTED);
  left.forEach((t, i) => doc.text(t, L + 5, y + 20 + i * 4.8));
  let ry = y + 20; rightLines.forEach((ls) => { doc.text(ls, L + half + 10, ry); ry += 4.8 * ls.length; });
  y += boxH + 9;

  // ---------------------------------------------------------------- months & classes: one grey group, rows with dividers
  const months = p.allocation && p.allocation.length
    ? p.allocation.map((a) => ({ month: a.month, fee: a.fee, take: a.amount, after: a.dueAfter }))
    : String(p.months || '').split(',').map((m) => m.trim()).filter(Boolean).map((m) => ({ month: m, fee: NaN, take: NaN, after: NaN }));
  const cols = { month: L + 5, fee: 128, paid: 157, bal: R - 5 };
  label(isLegacy ? 'Payment for' : 'Payment applied to', L + 1, y); y += 3;
  const rows = months.map((m) => {
    font('400', 7.8, MUTED);
    const dates = datesFor(m.month);
    const dateLines: string[] = dates.length ? doc.splitTextToSize(`${dates.length} class${dates.length === 1 ? '' : 'es'}  ·  ${classDateList(dates)}`, cols.fee - cols.month - 26) : [];
    return { ...m, dateLines, h: 10 + dateLines.length * 4 };
  });
  const groupH = 10 + rows.reduce((a, r) => a + r.h, 0) + 2;
  doc.setFillColor(...PANEL); doc.roundedRect(L, y, CW, groupH, 5, 5, 'F');
  font('500', 8, SOFT);
  doc.text('Month & classes', cols.month, y + 6.5);
  if (!isLegacy) { doc.text('Fee', cols.fee, y + 6.5, { align: 'right' }); doc.text('Paid now', cols.paid, y + 6.5, { align: 'right' }); doc.text('Balance', cols.bal, y + 6.5, { align: 'right' }); }
  else doc.text('Amount', cols.bal, y + 6.5, { align: 'right' });
  y += 10;
  rows.forEach((m, i) => {
    doc.setDrawColor(...LINE); doc.setLineWidth(0.25); doc.line(L + 5, y, R - 5, y);
    font('600', 10, INK); doc.text(m.month, cols.month, y + 6.5);
    if (m.dateLines.length) { font('400', 7.8, MUTED); doc.text(m.dateLines, cols.month, y + 10.7); }
    font('600', 10, INK);
    if (!isLegacy) {
      doc.text(rupees(m.fee), cols.fee, y + 6.5, { align: 'right' });
      doc.setTextColor(...GREEN); doc.text(rupees(m.take), cols.paid, y + 6.5, { align: 'right' });
      doc.setTextColor(...(m.after > 0 ? RED : INK)); doc.text(rupees(m.after), cols.bal, y + 6.5, { align: 'right' });
    } else if (i === 0) doc.text(rupees(paid), cols.bal, y + 6.5, { align: 'right' });
    y += m.h;
  });
  y += 2 + 10;

  // ---------------------------------------------------------------- summary group + remaining due in Rhythm Zone blue
  const sx = 110, sw = R - sx;
  if (!isLegacy) {
    const startY = y;
    doc.setFillColor(...PANEL); doc.roundedRect(sx, y, sw, 33, 5, 5, 'F');
    let yy = y + 8;
    const row = (k: string, v: string, color: RGB = INK, w: W = '500', line = true) => { font('400', 9, MUTED); doc.text(k, sx + 5, yy); font(w, 9.5, color); doc.text(v, R - 5, yy, { align: 'right' }); if (line) { doc.setDrawColor(...LINE); doc.setLineWidth(0.25); doc.line(sx + 5, yy + 2.6, R - 5, yy + 2.6); } yy += 7.4; };
    row('Previous outstanding balance', rupees(prev));
    row('Current fee', rupees(cur));
    row('Total payable', rupees(prev + cur), INK, '700');
    row(`Amount paid${p.method ? ' · ' + p.method : ''}`, '− ' + rupees(paid), GREEN, '700', false);
    // payment details on the left
    label('Payment details', L + 1, startY + 4);
    font('400', 8.8, MUTED);
    const det = [`Method  ${p.method || '—'}`, p.reference ? `Reference  ${p.reference}` : '', `Status  ${isVoid ? 'Void' : remaining > 0 ? 'Partially paid' : 'Paid in full'}`, p.nextDueDate ? `${remaining > 0 ? 'Balance due by' : 'Next fee due'}  ${fmtDate(p.nextDueDate)}` : ''].filter(Boolean);
    det.forEach((t, i) => doc.text(t, L + 1, startY + 10.5 + i * 5.2));
    y += 37;
    doc.setFillColor(...(remaining > 0 ? BRAND : GREEN)); doc.roundedRect(sx, y, sw, 16, 5, 5, 'F');
    font('500', 9.5, WHITE); doc.text(remaining > 0 ? 'Remaining due' : 'Fully paid', sx + 5, y + 10);
    font('800', 16, WHITE); doc.text(rupees(remaining), R - 5, y + 10.8, { align: 'right' });
    y += 25;
  } else {
    doc.setFillColor(...BRAND); doc.roundedRect(sx, y, sw, 16, 5, 5, 'F');
    font('500', 9.5, WHITE); doc.text('Amount received', sx + 5, y + 10);
    font('800', 16, WHITE); doc.text(rupees(paid), R - 5, y + 10.8, { align: 'right' });
    font('400', 8.5, MUTED); doc.text('Imported from the earlier records (no invoice number).', L, y + 10);
    y += 25;
  }
  if (p.notes) { font('500', 8.5, MUTED); doc.text(doc.splitTextToSize(`Note: ${p.notes}`, CW), L, y); y += 8; }
  if (isVoid && p.voidReason) { font('600', 8.5, RED); doc.text(`Voided: ${p.voidReason}`, L, y); y += 8; }

  // ---------------------------------------------------------------- footer (on a new page if the content is long)
  if (y > 238) { doc.addPage(); y = 20; }
  const fy = Math.max(y + 4, 244);
  doc.setFillColor(...BRAND); doc.roundedRect(L, fy - 4.5, 1.4, 12, 0.7, 0.7, 'F');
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
    for (let i = 1; i <= pages; i++) { doc.setPage(i); font('800', 96, [252, 214, 214]); doc.text('VOID', W / 2, 185, { align: 'center', angle: 30 }); }
  }
  doc.setProperties({ title: `${isLegacy ? 'Receipt' : 'Invoice'} ${p.invoiceNo || p.id}`, author: settings.academyName, creator: 'RZAMS Pro' });
  return doc.output('blob');
}
