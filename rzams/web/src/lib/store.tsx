import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { api, ApiError, getToken, setAuthLostHandler, setToken } from './api';
import type { ApiResult, AppData, CollectionName, User } from './types';
import { loadOutbox, newId, overlayOutbox, saveOutbox, tempClassRows, type OutboxItem } from './outbox';

const KEYS: Record<CollectionName, (x: any) => string> = {
  students: (x) => x.id, courses: (x) => x.id, batches: (x) => x.id, teachers: (x) => x.id, classes: (x) => x.id,
  attendance: (x) => `${x.date}|${x.studentId}`, classlog: (x) => x.id, fees: (x) => `${x.studentId}|${x.month}`, payments: (x) => x.id,
  pending: (x) => `${x.studentId}|${x.month}`, reminders: (x) => x.id, expenses: (x) => x.id,
  studio: (x) => String(x.row), tasks: (x) => String(x.row), users: (x) => x.username,
};

export function applyResult(data: AppData, r: ApiResult): AppData {
  const next = { ...data } as AppData & Record<string, unknown[]>;
  const n = next as unknown as Record<CollectionName, unknown[]>;
  if (r.replace) for (const [k, v] of Object.entries(r.replace)) n[k as CollectionName] = v as unknown[];
  if (r.delta) for (const [k, items] of Object.entries(r.delta)) {
    const key = KEYS[k as CollectionName]; if (!key || !items) continue;
    const map = new Map(n[k as CollectionName].map((x) => [key(x), x]));
    for (const it of items) map.set(key(it), it);
    n[k as CollectionName] = Array.from(map.values());
  }
  if (r.removed) for (const [k, ids] of Object.entries(r.removed)) {
    const key = KEYS[k as CollectionName]; if (!key || !ids) continue;
    const set = new Set(ids);
    n[k as CollectionName] = n[k as CollectionName].filter((x) => !set.has(key(x)));
  }
  if (r.settings) next.settings = r.settings;
  return next;
}

interface Ctx {
  user: User | null;
  data: AppData | null;
  loading: boolean;
  /** true while fresh data is loading behind data saved on this device */
  refreshing: boolean;
  error: string;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  reload: () => Promise<void>;
  /** call an API action and merge its delta into the store */
  mutate: <T extends ApiResult = ApiResult>(action: string, payload?: unknown, opts?: { retries?: number; offline?: string }) => Promise<T>;
  isAdmin: boolean;
  /** entries saved on this device that are waiting for (or failed) the server */
  outbox: OutboxItem[];
  online: boolean;
  syncing: boolean;
  syncNow: () => void;
  discardOutbox: (id: string) => void;
}

const DataCtx = createContext<Ctx | null>(null);

// Last loaded data is kept on this device so the app opens instantly; it is refreshed in the
// background, and removed on logout or when the session ends.
const SNAP_KEY = 'rzams_snapshot_v1';
function readSnapshot(): AppData | null {
  try { const raw = localStorage.getItem(SNAP_KEY); return raw ? (JSON.parse(raw) as AppData) : null; } catch { return null; }
}
function writeSnapshot(d: AppData | null) {
  try { if (d) localStorage.setItem(SNAP_KEY, JSON.stringify(d)); else localStorage.removeItem(SNAP_KEY); } catch { /* storage full or blocked: just skip */ }
}

export function DataProvider({ children }: { children: ReactNode }) {
  const snap = getToken() ? readSnapshot() : null;
  const [data, setData] = useState<AppData | null>(() => (snap ? overlayOutbox(snap, loadOutbox()) : null));
  const [user, setUser] = useState<User | null>(snap?.user ?? null);
  const [loading, setLoading] = useState<boolean>(!!getToken() && !snap);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [outbox, setOutboxState] = useState<OutboxItem[]>(loadOutbox);
  const [online, setOnline] = useState(() => navigator.onLine !== false);
  const [syncing, setSyncing] = useState(false);
  const dataRef = useRef<AppData | null>(null);
  dataRef.current = data;
  const userRef = useRef<User | null>(user);
  userRef.current = user;
  const outboxRef = useRef<OutboxItem[]>(outbox);
  const setOutbox = useCallback((fn: (o: OutboxItem[]) => OutboxItem[]) => { const next = fn(outboxRef.current); outboxRef.current = next; saveOutbox(next); setOutboxState(next); }, []);

  const logout = useCallback(() => {
    const t = getToken();
    if (t) api('auth.logout', { token: t }).catch(() => {});
    setToken(null); setUser(null); setData(null); setLoading(false); writeSnapshot(null);
  }, []);

  useEffect(() => { setAuthLostHandler(() => { setToken(null); setUser(null); setData(null); writeSnapshot(null); setError('Your session expired. Please log in again.'); }); }, []);

  const reload = useCallback(async () => {
    setError(''); setRefreshing(true);
    try {
      const d = await api<AppData>('app.bootstrap', {}, { retries: 1 });
      setData(overlayOutbox(d, outboxRef.current)); setUser(d.user); // keep entries not yet synced on screen
    } catch (e) {
      if (!(e instanceof ApiError && e.code === 'AUTH')) setError((e as Error).message);
    } finally { setLoading(false); setRefreshing(false); }
  }, []);

  // keep the device copy in step with what is on screen (debounced)
  useEffect(() => {
    if (!data || !getToken()) return;
    const t = setTimeout(() => writeSnapshot(data), 400);
    return () => clearTimeout(t);
  }, [data]);

  useEffect(() => { if (getToken()) reload(); }, [reload]);

  const login = useCallback(async (username: string, password: string) => {
    const r = await api<{ token: string; user: User }>('auth.login', { username, password });
    setToken(r.token); setUser(r.user); setLoading(true);
    await reload();
  }, [reload]);

  // ---------- background sync of the outbox ----------
  const syncingRef = useRef(false);
  const syncNow = useCallback(async () => {
    if (syncingRef.current || !getToken()) return;
    syncingRef.current = true; setSyncing(true);
    try {
      for (;;) {
        const item = outboxRef.current.find((i) => i.status === 'pending');
        if (!item) break;
        try {
          const r = await api<ApiResult>(item.action, item.payload);
          const tempIds = (item.temp || []).map((t) => t.id);
          setData((d) => (d ? applyResult(applyResult(d, { removed: { classlog: tempIds } }), r) : d));
          setOutbox((o) => o.filter((i) => i.id !== item.id));
        } catch (e) {
          const err = e as ApiError;
          if (err.code === 'NETWORK' || err.code === 'AUTH' || err.code === 'SETUP') break; // try again later
          if (item.action === 'classes.removeDate' && /not found/i.test(err.message)) { setOutbox((o) => o.filter((i) => i.id !== item.id)); continue; }
          setOutbox((o) => o.map((i) => (i.id === item.id ? { ...i, status: 'failed', error: err.message } : i)));
          const tempIds = (item.temp || []).map((t) => t.id);
          if (tempIds.length) setData((d) => (d ? applyResult(d, { removed: { classlog: tempIds } }) : d));
        }
      }
    } finally { syncingRef.current = false; setSyncing(false); }
  }, [setOutbox]);

  useEffect(() => {
    const on = () => { setOnline(true); syncNow(); }, off = () => setOnline(false);
    window.addEventListener('online', on); window.addEventListener('offline', off);
    return () => { window.removeEventListener('online', on); window.removeEventListener('offline', off); };
  }, [syncNow]);
  useEffect(() => { if (user) syncNow(); }, [user, syncNow]);
  useEffect(() => {
    if (!outbox.some((i) => i.status === 'pending')) return;
    const t = setInterval(syncNow, 20000);
    return () => clearInterval(t);
  }, [outbox, syncNow]);

  const enqueue = useCallback((action: OutboxItem['action'], payload: Record<string, unknown>, label: string, temp?: OutboxItem['temp']) => {
    const item: OutboxItem = { id: newId(), action, payload, label, createdAt: new Date().toISOString(), status: 'pending', temp };
    setOutbox((o) => [...o, item]);
    setTimeout(syncNow, 0);
    return item;
  }, [setOutbox, syncNow]);

  const discardOutbox = useCallback((id: string) => {
    const item = outboxRef.current.find((i) => i.id === id);
    setOutbox((o) => o.filter((i) => i.id !== id));
    const tempIds = (item?.temp || []).map((t) => t.id);
    if (tempIds.length) setData((d) => (d ? applyResult(d, { removed: { classlog: tempIds } }) : d));
  }, [setOutbox]);

  const mutate = useCallback(async <T extends ApiResult = ApiResult>(action: string, payload: unknown = {}, opts?: { retries?: number; offline?: string }) => {
    const p = (payload || {}) as Record<string, unknown>;
    const d0 = dataRef.current;
    // class dates: saved on the device at once, sent in the background
    if (action === 'classes.addDates' && d0) {
      const id = newId(), temp = tempClassRows(d0, id, p, userRef.current?.username || '');
      const pairs = Array.isArray(p.studentIds) ? (p.studentIds as unknown[]).length : ((p.dates as unknown[]) || []).length;
      if (temp.length) {
        const item: OutboxItem = { id, action, payload: p, label: opts?.offline || `${temp.length} class date(s)`, createdAt: new Date().toISOString(), status: 'pending', temp };
        setOutbox((o) => [...o, item]); setTimeout(syncNow, 0);
        setData((d) => (d ? applyResult(d, { delta: { classlog: temp } }) : d));
      }
      return { added: temp.length, skipped: pairs - temp.length, queued: true, delta: {} } as unknown as T;
    }
    if (action === 'classes.removeDate' && d0) {
      const cid = String(p.id);
      if (cid.startsWith('tmp-')) {
        // not sent yet: take it out of the waiting entry instead
        const owner = outboxRef.current.find((i) => (i.temp || []).some((t) => t.id === cid));
        if (owner) {
          const row = owner.temp!.find((t) => t.id === cid)!;
          const rest = owner.temp!.filter((t) => t.id !== cid);
          const pl = { ...owner.payload };
          if (Array.isArray(pl.studentIds)) pl.studentIds = (pl.studentIds as string[]).filter((x) => x !== row.studentId);
          else pl.dates = ((pl.dates as string[]) || []).filter((x) => x !== row.date);
          setOutbox((o) => (rest.length ? o.map((i) => (i.id === owner.id ? { ...i, payload: pl, temp: rest } : i)) : o.filter((i) => i.id !== owner.id)));
        }
      } else enqueue('classes.removeDate', { id: cid }, opts?.offline || 'Remove class date');
      setData((d) => (d ? applyResult(d, { removed: { classlog: [cid] } }) : d));
      return { removed: { classlog: [cid] }, queued: true } as unknown as T;
    }
    try {
      const r = await api<T>(action, payload, opts);
      setData((d) => (d ? applyResult(d, r) : d));
      return r;
    } catch (e) {
      // payments: if the phone is offline, keep it on the device and send it when the connection is back
      if (action === 'payments.record' && e instanceof ApiError && e.code === 'NETWORK' && p.requestId) {
        enqueue('payments.record', p, opts?.offline || 'Payment');
        return { queued: true } as unknown as T;
      }
      throw e;
    }
  }, [enqueue, setOutbox, syncNow]);

  const value = useMemo<Ctx>(() => ({ user, data, loading, refreshing, error, login, logout, reload, mutate, isAdmin: user?.role === 'Admin', outbox, online, syncing, syncNow, discardOutbox }),
    [user, data, loading, refreshing, error, login, logout, reload, mutate, outbox, online, syncing, syncNow, discardOutbox]);
  return <DataCtx.Provider value={value}>{children}</DataCtx.Provider>;
}

export function useApp() {
  const c = useContext(DataCtx);
  if (!c) throw new Error('useApp outside provider');
  return c;
}
/** Only use inside the logged-in layout (data is loaded). */
export function useData(): AppData { const { data } = useApp(); if (!data) throw new Error('data not loaded'); return data; }
