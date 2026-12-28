import { StrictMode, Suspense, lazy } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import './index.css';
import { DataProvider, useApp } from './lib/store';
import { ErrorState, Spinner, UiProvider } from './components/ui';
import Layout from './components/Layout';
import Login from './pages/Login';
import { isNative } from './lib/share';

// Android app: black status bar, and the phone's Back button goes back instead of closing the app.
// browser address bar / status bar colour follows the app's own theme switch
function syncThemeColor() {
  const c = document.documentElement.classList.contains('dark') ? '#000000' : '#f2f2f2';
  document.querySelectorAll('meta[name=theme-color]').forEach((m) => { m.setAttribute('content', c); m.removeAttribute('media'); });
}
syncThemeColor();
new MutationObserver(syncThemeColor).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });

if (isNative()) {
  // status bar + navigation bar icons follow the app's theme: dark icons in light mode, light icons in dark mode
  Promise.all([import('@capacitor/core'), import('@capacitor/status-bar')]).then(([{ SystemBars, SystemBarsStyle }, { StatusBar }]) => {
    const sync = () => {
      const dark = document.documentElement.classList.contains('dark');
      SystemBars.setStyle({ style: dark ? SystemBarsStyle.Dark : SystemBarsStyle.Light }).catch(() => {});
      StatusBar.setBackgroundColor({ color: dark ? '#000000' : '#f2f2f2' }).catch(() => {}); // older Android (before edge-to-edge)
    };
    sync();
    new MutationObserver(sync).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
  }).catch(() => {});
  import('@capacitor/app').then(({ App }) => {
    App.addListener('backButton', ({ canGoBack }) => {
      const dialog = document.querySelector('[role=dialog] button[aria-label=Close], [role=dialog] button[aria-label="Close menu"]') as HTMLButtonElement | null;
      if (dialog) dialog.click(); else if (canGoBack) window.history.back(); else App.exitApp();
    });
  }).catch(() => {});
}

const Dashboard = lazy(() => import('./pages/Dashboard'));
const Students = lazy(() => import('./pages/Students'));
const StudentProfile = lazy(() => import('./pages/StudentProfile'));
const Courses = lazy(() => import('./pages/Courses'));
const Classes = lazy(() => import('./pages/Classes'));
const Payments = lazy(() => import('./pages/Payments'));
const Invoices = lazy(() => import('./pages/Invoices'));
const Reminders = lazy(() => import('./pages/Reminders'));
const Schedule = lazy(() => import('./pages/Schedule'));
const Teachers = lazy(() => import('./pages/Teachers'));
const Expenses = lazy(() => import('./pages/Expenses'));
const Reports = lazy(() => import('./pages/Reports'));
const Studio = lazy(() => import('./pages/Studio'));
const SettingsPage = lazy(() => import('./pages/Settings'));

// After the app has loaded, fetch every page in the background so opening a page is instant.
const PAGE_IMPORTS = [() => import('./pages/Dashboard'), () => import('./pages/Students'), () => import('./pages/StudentProfile'), () => import('./pages/Classes'), () => import('./pages/Payments'), () => import('./pages/Invoices'), () => import('./pages/Reminders'), () => import('./pages/Schedule'), () => import('./pages/Courses'), () => import('./pages/Teachers'), () => import('./pages/Expenses'), () => import('./pages/Reports'), () => import('./pages/Studio'), () => import('./pages/Settings'), () => import('./lib/invoice')];
let warmed = false;
function warmUp() {
  if (warmed) return; warmed = true;
  const run = async () => { for (const load of PAGE_IMPORTS as (() => Promise<unknown>)[]) { try { await load(); } catch { /* offline: pages load when opened */ } } };
  const w = window as Window & { requestIdleCallback?: (cb: () => void) => void };
  if (w.requestIdleCallback) w.requestIdleCallback(run); else setTimeout(run, 800);
}

function Gate() {
  const { user, data, loading, error, reload, logout, isAdmin } = useApp();
  if (loading) return <div className="flex h-full items-center justify-center"><Spinner label="Loading RZAMS Pro…" /></div>;
  if (!user) return <Login />;
  warmUp();
  if (!data) return <div className="flex h-full items-center justify-center"><div className="card max-w-md"><ErrorState text={error || 'Could not load data.'} onRetry={reload} /><div className="pb-6 text-center"><button className="text-sm muted underline" onClick={logout}>Log out</button></div></div></div>;
  return (
    <Suspense fallback={<Spinner />}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="students" element={<Students />} />
          <Route path="students/:id" element={<StudentProfile />} />
          <Route path="courses" element={<Courses />} />
          <Route path="classes" element={<Classes />} />
          <Route path="attendance" element={<Navigate to="/classes" replace />} />
          <Route path="payments" element={<Payments />} />
          <Route path="invoices" element={<Invoices />} />
          <Route path="reminders" element={<Reminders />} />
          <Route path="schedule" element={<Schedule />} />
          <Route path="teachers" element={<Teachers />} />
          <Route path="expenses" element={isAdmin ? <Expenses /> : <Navigate to="/" replace />} />
          <Route path="reports" element={<Reports />} />
          <Route path="studio" element={<Studio />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </Suspense>
  );
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <UiProvider>
      <DataProvider>
        <BrowserRouter><Gate /></BrowserRouter>
      </DataProvider>
    </UiProvider>
  </StrictMode>,
);
