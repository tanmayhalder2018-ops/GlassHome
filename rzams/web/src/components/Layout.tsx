import { useEffect, useState, type ReactNode } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { BarChart3, Bell, CloudOff, CloudUpload, Loader2, RotateCw, Trash2, TriangleAlert, BookOpen, CalendarCheck, CalendarDays, ChevronRight, FileText, GraduationCap, Home, LayoutGrid, LogOut, Mic2, Moon, Receipt, Settings, Sun, Users, Wallet, X } from 'lucide-react';
import { useApp } from '../lib/store';
import { cx } from '../lib/format';
import { Avatar, Backdrop, Button, IconButton, Modal, TONE_BG, useUi } from './ui';

// ColorOS Settings-style navigation: a grouped list on the left (computers / tablets),
// bottom tabs + a "More" sheet with Settings rows on phones, large page titles.
interface NavItem { to: string; label: string; short?: string; icon: ReactNode; tone: string; admin?: boolean }
const ITEMS: Record<string, NavItem> = {
  dashboard: { to: '/', label: 'Dashboard', short: 'Home', icon: <Home />, tone: 'yellow' },
  students: { to: '/students', label: 'Students', icon: <Users />, tone: 'blue' },
  classes: { to: '/classes', label: 'Classes', icon: <CalendarCheck />, tone: 'green' },
  payments: { to: '/payments', label: 'Payments', icon: <Wallet />, tone: 'violet' },
  invoices: { to: '/invoices', label: 'Invoices', icon: <FileText />, tone: 'red' },
  reminders: { to: '/reminders', label: 'Reminders', icon: <Bell />, tone: 'orange' },
  schedule: { to: '/schedule', label: 'Class Schedule', short: 'Schedule', icon: <CalendarDays />, tone: 'teal' },
  courses: { to: '/courses', label: 'Courses & Batches', short: 'Courses', icon: <BookOpen />, tone: 'amber' },
  teachers: { to: '/teachers', label: 'Teachers', icon: <GraduationCap />, tone: 'lime' },
  reports: { to: '/reports', label: 'Reports', icon: <BarChart3 />, tone: 'indigo' },
  expenses: { to: '/expenses', label: 'Expenses', icon: <Receipt />, tone: 'pink', admin: true },
  studio: { to: '/studio', label: 'T Music Lab', short: 'Studio', icon: <Mic2 />, tone: 'sky' },
  settings: { to: '/settings', label: 'Settings', icon: <Settings />, tone: 'grey' },
};
const GROUPS: { title: string; keys: string[] }[] = [
  { title: 'Daily', keys: ['dashboard', 'students', 'classes', 'payments', 'invoices', 'reminders'] },
  { title: 'Academy', keys: ['schedule', 'courses', 'teachers', 'reports'] },
  { title: 'More', keys: ['expenses', 'studio', 'settings'] },
];
const PHONE_TABS = ['dashboard', 'students', 'classes', 'payments'];

function titleFor(path: string) {
  if (/^\/students\/./.test(path)) return 'Student';
  const k = Object.keys(ITEMS).find((x) => ITEMS[x].to !== '/' && path.startsWith(ITEMS[x].to));
  return k ? ITEMS[k].label : 'Home';
}

/** one Settings row that navigates */
function NavRow({ k, onClick }: { k: string; onClick?: () => void }) {
  const it = ITEMS[k];
  return (
    <NavLink to={it.to} end={k === 'dashboard'} data-nav={it.label} onClick={onClick}
      className={({ isActive }) => cx('row min-h-[52px]', isActive && 'bg-[var(--fill)] font-semibold')}>
      <span className="squircle" style={{ background: TONE_BG[it.tone] }}>{it.icon}</span>
      <span className="min-w-0 flex-1 truncate text-[15.5px]">{it.label}</span>
      <ChevronRight className="size-[18px] shrink-0 text-[var(--text-3)]" />
    </NavLink>
  );
}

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
  const [scrolled, setScrolled] = useState(false);
  const { dark, toggle } = useTheme();
  const loc = useLocation();
  useEffect(() => { setSheet(false); window.scrollTo(0, 0); }, [loc.pathname]);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 44);
    on(); window.addEventListener('scroll', on, { passive: true });
    return () => window.removeEventListener('scroll', on);
  }, []);
  useScrollLock(sheet);
  const logo = data?.settings.logo || '/brand/rza-logo.png';
  const academy = data?.settings.academyName || 'Rhythm Zone Academy';
  const allowed = (k: string) => !ITEMS[k].admin || isAdmin;
  const status = (
    <>
      {refreshing && <span className="flex items-center gap-1.5 rounded-full bg-[var(--fill)] px-2.5 py-1 text-[12px] font-medium muted" data-testid="refreshing"><Loader2 className="size-3.5 animate-spin" />Updating…</span>}
      {(outbox.length > 0 || !online) && (
        <button onClick={() => setSyncOpen(true)} data-testid="sync-pill" className={cx('flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[12px] font-semibold', failedCount ? 'bg-red-500/15 text-red-600 dark:text-red-400' : 'bg-brand-500/20 text-[var(--accent-text)]')}>
          {failedCount ? <TriangleAlert className="size-3.5" /> : !online ? <CloudOff className="size-3.5" /> : syncing ? <Loader2 className="size-3.5 animate-spin" /> : <CloudUpload className="size-3.5" />}
          {failedCount ? `${failedCount} failed` : pendingCount ? `${pendingCount} to sync` : 'Offline'}
        </button>
      )}
      {!refreshing && error && <span className="hidden rounded-full bg-red-500/15 px-2.5 py-1 text-[12px] font-medium text-red-600 sm:inline dark:text-red-400" title={error}>Offline – showing saved data</span>}
    </>
  );

  return (
    <div className="min-h-full">
      <Backdrop />
      {/* ---------- computers / tablets: Settings-style list on the left ---------- */}
      <aside className="no-print fixed inset-y-0 left-0 z-30 hidden w-[288px] flex-col overflow-y-auto bg-[var(--bg)] px-3 [&>*]:shrink-0 pb-4 pt-[calc(16px+var(--sat))] lg:flex" data-navbar>
        <NavLink to="/" className="card mb-4 flex items-center gap-3 p-3">
          <img src={logo} alt="" className="size-11 rounded-[14px] object-cover" />
          <span className="min-w-0 leading-tight"><span className="block truncate text-[15px] font-semibold">{academy}</span><span className="block text-[12.5px] faint">RZAMS Pro</span></span>
        </NavLink>
        {GROUPS.map((g) => {
          const keys = g.keys.filter(allowed);
          return keys.length ? <div key={g.title} className="mb-4"><p className="mb-1.5 px-4 text-[12.5px] faint">{g.title}</p><div className="card overflow-hidden">{keys.map((k) => <NavRow key={k} k={k} />)}</div></div> : null;
        })}
        <div className="card mt-auto overflow-hidden">
          <div className="row min-h-[56px]"><Avatar name={user?.name || ''} size={32} /><span className="min-w-0 flex-1 leading-tight"><span className="block truncate text-[14.5px] font-medium">{user?.name}</span><span className="block text-[12px] faint">{user?.role}</span></span></div>
          <button onClick={toggle} className="row min-h-[48px] text-[14.5px]"><span className="squircle" style={{ background: TONE_BG.indigo }}>{dark ? <Sun /> : <Moon />}</span><span className="flex-1">{dark ? 'Light theme' : 'Dark theme'}</span></button>
          <button onClick={logout} className="row min-h-[48px] text-[14.5px] text-[#e5484d]"><span className="squircle" style={{ background: TONE_BG.red }}><LogOut /></span><span className="flex-1">Log out</span></button>
        </div>
      </aside>

      <div className="lg:pl-[288px]">
        {/* ---------- top bar: the small title appears once the large one scrolls away ---------- */}
        <header className={cx('no-print sticky top-0 z-20 bg-[var(--bg)] pt-[var(--sat)] transition-shadow', scrolled && 'shadow-[0_1px_0_var(--border)]')}>
          <div className="mx-auto flex h-[52px] max-w-[1200px] items-center gap-2 px-3 sm:px-6 lg:px-8">
            <NavLink to="/" className={cx('flex items-center gap-2 transition-opacity duration-200 lg:hidden', scrolled ? 'opacity-0' : 'opacity-100')} aria-label="Home">
              <img src={logo} alt="" className="size-8 rounded-[10px] object-cover" />
              <span className="text-[15px] font-semibold">RZAMS Pro</span>
            </NavLink>
            <span className={cx('pointer-events-none absolute left-1/2 -translate-x-1/2 text-[17px] font-semibold transition-all duration-200 lg:static lg:translate-x-0', scrolled ? 'translate-y-0 opacity-100' : 'translate-y-1 opacity-0')} data-testid="bar-title">{titleFor(loc.pathname)}</span>
            <div className="ml-auto flex items-center gap-1.5">
              {status}
              <IconButton label={dark ? 'Light theme' : 'Dark theme'} onClick={toggle} className="lg:hidden">{dark ? <Sun className="size-5" /> : <Moon className="size-5" />}</IconButton>
              <IconButton label="Log out" onClick={logout} className="lg:hidden"><LogOut className="size-5" /></IconButton>
            </div>
          </div>
        </header>

        <main className="print-area mx-auto w-full max-w-[1200px] px-3 pb-[calc(6.5rem+var(--sab))] pt-2 sm:px-6 lg:px-8 lg:pb-10"><div key={loc.pathname} className="anim-page"><Outlet /></div></main>
      </div>

      {/* ---------- phone: bottom tab bar ---------- */}
      <nav className="no-print fixed inset-x-0 bottom-0 z-30 border-t border-[var(--border)] bg-[var(--surface)]/95 pb-[var(--sab)] backdrop-blur-md lg:hidden" data-navbar data-testid="tabbar">
        <div className="mx-auto grid h-[58px] max-w-md grid-cols-5">
          {PHONE_TABS.map((k) => (
            <NavLink key={k} to={ITEMS[k].to} end={k === 'dashboard'} data-nav={ITEMS[k].label} aria-label={ITEMS[k].label}
              className={({ isActive }) => cx('flex flex-col items-center justify-center gap-1 text-[11px] font-medium transition-colors [&_svg]:size-[22px]', isActive ? 'text-[var(--accent-text)]' : 'text-[var(--text-3)]')}>
              {({ isActive }) => <><span className={cx('transition-transform duration-200 [&_svg]:stroke-[2.1]', isActive && 'scale-110')}>{ITEMS[k].icon}</span>{ITEMS[k].short || ITEMS[k].label}</>}
            </NavLink>
          ))}
          <button onClick={() => setSheet(true)} data-testid="more-btn" aria-label="More" className={cx('flex flex-col items-center justify-center gap-1 text-[11px] font-medium [&_svg]:size-[22px]', sheet ? 'text-[var(--accent-text)]' : 'text-[var(--text-3)]')}>
            <LayoutGrid />More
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

      {/* ---------- phone: "More" sheet, laid out like the Settings app ---------- */}
      {sheet && (
        <div className="no-print fixed inset-0 z-40 overscroll-contain lg:hidden">
          <div className="anim-fade absolute inset-0 touch-none bg-black/40" onClick={() => setSheet(false)} />
          <div className="anim-rise-sheet absolute inset-x-0 bottom-0 flex max-h-[88dvh] flex-col rounded-t-[28px] bg-[var(--bg)] pb-[var(--sab)] shadow-2xl" data-more data-testid="more-sheet">
            <div aria-hidden className="mx-auto mt-2 h-1 w-9 rounded-full bg-[var(--border-strong)]" />
            <div className="flex items-center justify-between px-5 pb-1 pt-2">
              <h2 className="text-[20px] font-semibold">All options</h2>
              <IconButton label="Close menu" onClick={() => setSheet(false)} className="bg-[var(--fill)]"><X className="size-5" /></IconButton>
            </div>
            <div className="min-h-0 flex-1 space-y-4 overflow-y-auto overscroll-contain px-3 pb-4 pt-2">
              <div className="card flex items-center gap-3 p-3.5">
                <Avatar name={user?.name || ''} size={46} />
                <span className="min-w-0 flex-1 leading-tight"><span className="block truncate text-[16px] font-semibold">{user?.name}</span><span className="block truncate text-[12.5px] faint">{user?.role} · {academy}</span></span>
              </div>
              {GROUPS.map((g) => {
                const keys = g.keys.filter(allowed);
                return keys.length ? <div key={g.title}><p className="mb-1.5 px-4 text-[12.5px] faint">{g.title}</p><div className="card overflow-hidden">{keys.map((k) => <NavRow key={k} k={k} onClick={() => setSheet(false)} />)}</div></div> : null;
              })}
              <div className="card overflow-hidden">
                <button onClick={toggle} className="row min-h-[52px] text-[15.5px]"><span className="squircle" style={{ background: TONE_BG.indigo }}>{dark ? <Sun /> : <Moon />}</span><span className="flex-1">{dark ? 'Light theme' : 'Dark theme'}</span></button>
                <button onClick={logout} className="row min-h-[52px] text-[15.5px] text-[#e5484d]"><span className="squircle" style={{ background: TONE_BG.red }}><LogOut /></span><span className="flex-1">Log out</span></button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
