import { useEffect, useRef, useState, type ReactNode } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { BarChart3, Bell, CloudOff, CloudUpload, Loader2, RotateCw, Trash2, TriangleAlert, BookOpen, CalendarCheck, CalendarDays, ChevronDown, FileText, GraduationCap, Home, LayoutGrid, LogOut, Mic2, Moon, Receipt, Settings, Sun, Users, Wallet, X } from 'lucide-react';
import { useApp } from '../lib/store';
import { cx } from '../lib/format';
import { Avatar, Backdrop, Button, IconButton, Modal, useUi } from './ui';

// Jio-style navigation in the Rhythm Zone colours: black bar + yellow active pill on
// desktop, bottom tab bar + "More" sheet with colourful tiles on phones.
interface NavItem { to: string; label: string; short?: string; icon: ReactNode; tile: string; admin?: boolean }
const ITEMS: Record<string, NavItem> = {
  dashboard: { to: '/', label: 'Dashboard', short: 'Home', icon: <Home />, tile: 'bg-amber-100 text-amber-700 dark:bg-amber-950/60 dark:text-amber-400' },
  students: { to: '/students', label: 'Students', icon: <Users />, tile: 'bg-sky-100 text-sky-700 dark:bg-sky-950/60 dark:text-sky-400' },
  classes: { to: '/classes', label: 'Classes', icon: <CalendarCheck />, tile: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-400' },
  payments: { to: '/payments', label: 'Payments', icon: <Wallet />, tile: 'bg-violet-100 text-violet-700 dark:bg-violet-950/60 dark:text-violet-400' },
  invoices: { to: '/invoices', label: 'Invoices', icon: <FileText />, tile: 'bg-rose-100 text-rose-700 dark:bg-rose-950/60 dark:text-rose-400' },
  schedule: { to: '/schedule', label: 'Class Schedule', short: 'Schedule', icon: <CalendarDays />, tile: 'bg-teal-100 text-teal-700 dark:bg-teal-950/60 dark:text-teal-400' },
  reports: { to: '/reports', label: 'Reports', icon: <BarChart3 />, tile: 'bg-indigo-100 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-400' },
  courses: { to: '/courses', label: 'Courses & Batches', short: 'Courses', icon: <BookOpen />, tile: 'bg-orange-100 text-orange-700 dark:bg-orange-950/60 dark:text-orange-400' },
  teachers: { to: '/teachers', label: 'Teachers', icon: <GraduationCap />, tile: 'bg-lime-100 text-lime-700 dark:bg-lime-950/60 dark:text-lime-400' },
  reminders: { to: '/reminders', label: 'Reminders', icon: <Bell />, tile: 'bg-yellow-100 text-yellow-700 dark:bg-yellow-950/60 dark:text-yellow-400' },
  expenses: { to: '/expenses', label: 'Expenses', icon: <Receipt />, tile: 'bg-red-100 text-red-700 dark:bg-red-950/60 dark:text-red-400', admin: true },
  studio: { to: '/studio', label: 'T Music Lab', short: 'Studio', icon: <Mic2 />, tile: 'bg-fuchsia-100 text-fuchsia-700 dark:bg-fuchsia-950/60 dark:text-fuchsia-400' },
  settings: { to: '/settings', label: 'Settings', icon: <Settings />, tile: 'bg-zinc-200 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300' },
};
const DESKTOP_MAIN = ['dashboard', 'students', 'classes', 'payments', 'invoices', 'schedule', 'reports'];
const PHONE_TABS = ['dashboard', 'students', 'classes', 'payments'];
const ALL = Object.keys(ITEMS);

export function useTheme() {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains('dark'));
  const toggle = () => {
    const next = !dark; setDark(next);
    document.documentElement.classList.toggle('dark', next);
    try { localStorage.setItem('rzams_theme', next ? 'dark' : 'light'); } catch { /* ignore */ }
  };
  return { dark, toggle };
}

/** lock the page behind an open phone sheet so only the sheet scrolls */
function useScrollLock(on: boolean) {
  useEffect(() => {
    if (!on) return;
    const html = document.documentElement, body = document.body, y = window.scrollY, path = window.location.pathname;
    const prev = { h: html.style.overflow, b: body.style.overflow, pos: body.style.position, top: body.style.top, w: body.style.width };
    html.style.overflow = 'hidden'; body.style.overflow = 'hidden';
    body.style.position = 'fixed'; body.style.top = `-${y}px`; body.style.width = '100%'; // iOS Safari ignores overflow:hidden alone
    return () => { html.style.overflow = prev.h; body.style.overflow = prev.b; body.style.position = prev.pos; body.style.top = prev.top; body.style.width = prev.w; window.scrollTo(0, window.location.pathname === path ? y : 0); };
  }, [on]);
}

export default function Layout() {
  const { user, logout: doLogout, isAdmin, data, refreshing, error, outbox, online, syncing, syncNow, discardOutbox } = useApp();
  const { confirm } = useUi();
  const [syncOpen, setSyncOpen] = useState(false);
  const pendingCount = outbox.filter((i) => i.status === 'pending').length, failedCount = outbox.length - pendingCount;
  const logout = async () => {
    if (outbox.length && !(await confirm({ title: 'Log out with unsynced entries?', text: `${outbox.length} entr${outbox.length === 1 ? 'y is' : 'ies are'} saved on this device but not in the Google Sheet yet. They stay on this device and are sent after you log in again here.`, confirmLabel: 'Log out anyway' }))) return;
    doLogout();
  };
  const [sheet, setSheet] = useState(false);
  const [menu, setMenu] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const { dark, toggle } = useTheme();
  const loc = useLocation();
  useEffect(() => { setSheet(false); setMenu(false); window.scrollTo(0, 0); }, [loc.pathname]);
  useEffect(() => {
    if (!menu) return;
    const close = (e: MouseEvent) => { if (!menuRef.current?.contains(e.target as Node)) setMenu(false); };
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, [menu]);
  useScrollLock(sheet);
  const logo = data?.settings.logo || '/brand/rza-logo.png';
  const allowed = (k: string) => !ITEMS[k].admin || isAdmin;
  const moreDesktop = ALL.filter((k) => !DESKTOP_MAIN.includes(k) && allowed(k));
  const moreActive = moreDesktop.some((k) => ITEMS[k].to !== '/' && loc.pathname.startsWith(ITEMS[k].to));

  return (
    <div className="min-h-full">
      <Backdrop />
      {/* ---------- top bar (dark frosted glass) ---------- */}
      <header className="no-print sticky top-0 z-30 border-b-[3px] border-brand-500 bg-[var(--ink)] pt-[var(--sat)] text-white">
        <div className="mx-auto flex h-16 max-w-[1400px] items-center gap-3 px-4 sm:px-6 lg:px-8">
          <NavLink to="/" className="flex shrink-0 items-center gap-2.5">
            <img src={logo} alt="" className="size-9 rounded-xl object-cover ring-1 ring-white/10" />
            <span className="leading-tight"><span className="block text-[14px] font-bold">{data?.settings.academyName || 'Rhythm Zone Academy'}</span><span className="block text-[11px] font-medium text-brand-400">RZAMS Pro</span></span>
          </NavLink>
          <nav className="ml-6 hidden items-center gap-1 lg:flex" data-navbar>
            {DESKTOP_MAIN.filter(allowed).map((k) => (
              <NavLink key={k} to={ITEMS[k].to} end={k === 'dashboard'} data-nav={ITEMS[k].label}
                className={({ isActive }) => cx('h-9 rounded-full px-3.5 text-[13.5px] font-semibold leading-9 transition-colors xl:px-4', isActive ? 'bg-brand-500 text-zinc-900' : 'text-white/75 hover:bg-white/10 hover:text-white')}>
                {ITEMS[k].short && k !== 'dashboard' ? ITEMS[k].short : ITEMS[k].label}
              </NavLink>
            ))}
            <div className="relative" ref={menuRef}>
              <button onClick={() => setMenu(!menu)} data-testid="more-btn" aria-expanded={menu} className={cx('flex h-9 items-center gap-1 rounded-full px-3.5 text-[13.5px] font-semibold transition-colors', moreActive ? 'bg-brand-500 text-zinc-900' : 'text-white/75 hover:bg-white/10 hover:text-white')}>More<ChevronDown className="size-4" /></button>
              {menu && (
                <div className="glass glass-strong anim-rise absolute left-0 top-11 z-40 grid w-[340px] grid-cols-2 gap-1 rounded-[22px] p-2 text-[var(--text)] shadow-2xl" data-more>
                  {moreDesktop.map((k) => (
                    <NavLink key={k} to={ITEMS[k].to} data-nav={ITEMS[k].label} className={({ isActive }) => cx('flex items-center gap-3 rounded-2xl p-2.5 text-[13.5px] font-semibold hover:bg-[var(--surface-2)]', isActive && 'bg-[var(--surface-2)]')}>
                      <span className={cx('flex size-9 items-center justify-center rounded-xl [&>svg]:size-[18px]', ITEMS[k].tile)}>{ITEMS[k].icon}</span>{ITEMS[k].label}
                    </NavLink>
                  ))}
                </div>
              )}
            </div>
          </nav>
          <div className="ml-auto flex items-center gap-1">
            {refreshing && <span className="mr-1 flex items-center gap-1.5 rounded-full bg-white/10 px-2.5 py-1 text-[11.5px] font-semibold text-white/80" data-testid="refreshing"><Loader2 className="size-3.5 animate-spin" />Updating…</span>}
            {(outbox.length > 0 || !online) && (
              <button onClick={() => setSyncOpen(true)} data-testid="sync-pill" className={cx('mr-1 flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11.5px] font-semibold', failedCount ? 'bg-red-500/25 text-red-100' : 'bg-brand-500/20 text-brand-400')}>
                {failedCount ? <TriangleAlert className="size-3.5" /> : !online ? <CloudOff className="size-3.5" /> : syncing ? <Loader2 className="size-3.5 animate-spin" /> : <CloudUpload className="size-3.5" />}
                {failedCount ? `${failedCount} failed` : pendingCount ? `${pendingCount} to sync` : 'Offline'}
              </button>
            )}
            {!refreshing && error && <span className="mr-1 hidden rounded-full bg-red-500/20 px-2.5 py-1 text-[11.5px] font-semibold text-red-200 sm:inline" title={error}>Offline – showing saved data</span>}
            <IconButton label={dark ? 'Light theme' : 'Dark theme'} onClick={toggle} className="text-white/80 hover:bg-white/10 hover:text-white">{dark ? <Sun className="size-[18px]" /> : <Moon className="size-[18px]" />}</IconButton>
            <div className="ml-1 hidden items-center gap-2.5 sm:flex">
              <Avatar name={user?.name || ''} size={32} />
              <div className="hidden leading-tight md:block"><p className="text-[13px] font-semibold">{user?.name}</p><p className="text-[11.5px] text-white/60">{user?.role}</p></div>
            </div>
            <IconButton label="Log out" onClick={logout} className="text-white/80 hover:bg-white/10 hover:text-white"><LogOut className="size-[18px]" /></IconButton>
          </div>
        </div>
      </header>

      <main className="print-area mx-auto w-full max-w-[1400px] px-4 pb-[calc(7rem+var(--sab))] pt-6 sm:px-6 lg:px-8 lg:pb-10"><div key={loc.pathname} className="anim-page"><Outlet /></div></main>

      {/* ---------- phone: bottom tab bar ---------- */}
      <nav className="glass no-print fixed inset-x-0 bottom-0 z-30 rounded-t-[24px] border-x-0 border-b-0 pb-[var(--sab)] lg:hidden" data-navbar data-testid="tabbar">
        <div className="mx-auto grid h-16 max-w-md grid-cols-5">
          {PHONE_TABS.map((k) => (
            <NavLink key={k} to={ITEMS[k].to} end={k === 'dashboard'} data-nav={ITEMS[k].label} aria-label={ITEMS[k].label}
              className={({ isActive }) => cx('flex flex-col items-center justify-center gap-0.5 text-[11px] font-semibold', isActive ? 'text-[var(--text)]' : 'text-[var(--text-3)]')}>
              {({ isActive }) => <><span className={cx('flex h-7 w-12 items-center justify-center rounded-full transition-all duration-300 [&>svg]:size-5', isActive && 'scale-105 bg-brand-500 text-zinc-900 shadow-[0_4px_14px_-4px_rgb(245_179_1/.7)]')}>{ITEMS[k].icon}</span>{ITEMS[k].short || ITEMS[k].label}</>}
            </NavLink>
          ))}
          <button onClick={() => setSheet(true)} data-testid="more-btn" aria-label="More" className={cx('flex flex-col items-center justify-center gap-0.5 text-[11px] font-semibold', sheet ? 'text-[var(--text)]' : 'text-[var(--text-3)]')}>
            <span className={cx('flex h-7 w-12 items-center justify-center rounded-full [&>svg]:size-5', sheet && 'bg-brand-500 text-zinc-900')}><LayoutGrid /></span>More
          </button>
        </div>
      </nav>

      {/* ---------- entries saved on this device ---------- */}
      <Modal open={syncOpen} onClose={() => setSyncOpen(false)} title="Saved on this device" description={online ? 'These are sent to the Google Sheet in the background.' : 'You are offline. Entries are sent when the connection is back.'}
        footer={<><Button onClick={() => setSyncOpen(false)}>Close</Button><Button variant="primary" icon={<RotateCw className="size-4" />} loading={syncing} disabled={!online || !pendingCount} onClick={() => syncNow()}>Sync now</Button></>}>
        {!outbox.length ? <p className="text-[13.5px] muted">Everything is in the Google Sheet.</p> : (
          <ul className="divide-y divide-[var(--border)]" data-testid="sync-list">{outbox.map((i) => (
            <li key={i.id} className="flex items-start gap-3 py-3">
              <span className="min-w-0 flex-1">
                <span className="block text-[13.5px] font-semibold">{i.label}</span>
                <span className="block text-[12px] faint">{new Date(i.createdAt).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })}</span>
                {i.status === 'failed' && <span className="mt-1 block text-[12.5px] text-red-600">Not saved: {i.error}</span>}
              </span>
              {i.status === 'failed'
                ? <Button size="sm" variant="ghost" className="text-red-600" icon={<Trash2 className="size-3.5" />} onClick={async () => { if (await confirm({ title: 'Discard this entry?', text: i.label, confirmLabel: 'Discard', danger: true })) discardOutbox(i.id); }}>Discard</Button>
                : <span className="rounded-full bg-[var(--panel)] px-2 py-0.5 text-[11.5px] font-semibold muted">Waiting</span>}
            </li>))}</ul>)}
      </Modal>

      {/* ---------- phone: "More" sheet with colourful tiles ---------- */}
      {sheet && (
        <div className="no-print fixed inset-0 z-40 overscroll-contain lg:hidden">
          <div className="anim-fade absolute inset-0 touch-none bg-black/45" onClick={() => setSheet(false)} />
          <div className="glass glass-strong anim-rise-sheet absolute inset-x-0 bottom-0 flex max-h-[85dvh] flex-col rounded-t-[30px] border-x-0 border-b-0 pb-[var(--sab)] shadow-2xl" data-more data-testid="more-sheet">
            <div className="flex items-center justify-between px-5 pb-2 pt-4">
              <div className="flex items-center gap-3"><Avatar name={user?.name || ''} size={36} /><div className="leading-tight"><p className="text-[14px] font-bold">{user?.name}</p><p className="text-[12px] muted">{user?.role}</p></div></div>
              <IconButton label="Close menu" onClick={() => setSheet(false)}><X className="size-5" /></IconButton>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 pb-4">
              <div className="grid grid-cols-4 gap-x-2 gap-y-4 pt-2">
                {ALL.filter(allowed).map((k) => (
                  <NavLink key={k} to={ITEMS[k].to} end={k === 'dashboard'} data-nav={ITEMS[k].label} onClick={() => setSheet(false)} className="anim-rise flex flex-col items-center gap-1.5 text-center active:scale-95">
                    <span className={cx('flex size-14 items-center justify-center rounded-2xl [&>svg]:size-6', ITEMS[k].tile)}>{ITEMS[k].icon}</span>
                    <span className="text-[11.5px] font-semibold leading-tight">{ITEMS[k].short || ITEMS[k].label}</span>
                  </NavLink>
                ))}
              </div>
              <div className="mt-5 grid grid-cols-2 gap-2">
                <button onClick={toggle} className="glass flex h-11 items-center justify-center gap-2 rounded-full text-[13.5px] font-semibold">{dark ? <Sun className="size-4" /> : <Moon className="size-4" />}{dark ? 'Light theme' : 'Dark theme'}</button>
                <button onClick={logout} className="glass flex h-11 items-center justify-center gap-2 rounded-full text-[13.5px] font-semibold text-red-600"><LogOut className="size-4" />Log out</button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
