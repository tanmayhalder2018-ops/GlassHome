// Offline outbox: entries are saved on the device first and sent to the server in the background.
// Only actions that are safe to send twice are queued (class dates skip duplicates on the server,
// payments carry a requestId), so a retry after a lost connection can never create duplicates.
import type { AppData, ClassLog } from './types';
import { monthIndexOfIso, monthLabel } from './format';

export interface OutboxItem {
  id: string;
  action: 'classes.addDates' | 'classes.removeDate' | 'payments.record';
  payload: Record<string, unknown>;
  label: string;
  createdAt: string;
  status: 'pending' | 'failed';
  error?: string;
  /** temporary rows shown on screen until the server confirms */
  temp?: ClassLog[];
}

const KEY = 'rzams_outbox_v1';
export function loadOutbox(): OutboxItem[] { try { return JSON.parse(localStorage.getItem(KEY) || '[]') as OutboxItem[]; } catch { return []; } }
export function saveOutbox(items: OutboxItem[]) { try { if (items.length) localStorage.setItem(KEY, JSON.stringify(items)); else localStorage.removeItem(KEY); } catch { /* storage blocked */ } }
export function newId() { return (crypto as Crypto & { randomUUID?: () => string }).randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`; }

/** Show queued changes on top of server data (after a refresh they would otherwise disappear). */
export function overlayOutbox(d: AppData, items: OutboxItem[]): AppData {
  if (!items.length) return d;
  const removeIds = new Set(items.filter((i) => i.action === 'classes.removeDate').map((i) => String(i.payload.id)));
  const have = new Set(d.classlog.map((c) => `${c.studentId}|${c.date}`));
  const temps = items.flatMap((i) => i.temp || []).filter((t) => !have.has(`${t.studentId}|${t.date}`));
  if (!removeIds.size && !temps.length) return d;
  return { ...d, classlog: [...d.classlog.filter((c) => !removeIds.has(c.id)), ...temps] };
}

/** Temporary class-date rows for an addDates payload (dates the student does not already have). */
export function tempClassRows(d: AppData, itemId: string, payload: Record<string, unknown>, by: string): ClassLog[] {
  const pairs: [string, string][] = Array.isArray(payload.studentIds)
    ? (payload.studentIds as string[]).map((id) => [id, String(payload.date)])
    : ((payload.dates as string[]) || []).map((dt) => [String(payload.studentId), dt]);
  const have = new Set(d.classlog.map((c) => `${c.studentId}|${c.date}`));
  const out: ClassLog[] = [];
  pairs.forEach(([sid, date], i) => {
    if (have.has(`${sid}|${date}`)) return;
    have.add(`${sid}|${date}`);
    const s = d.students.find((x) => x.id === sid);
    out.push({ id: `tmp-${itemId}-${i}`, studentId: sid, studentName: s?.name || sid, date, month: monthLabel(monthIndexOfIso(date)), note: String(payload.note || ''), createdBy: by, createdAt: new Date().toISOString() });
  });
  return out;
}
