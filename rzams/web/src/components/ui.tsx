import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react';
import { createPortal } from 'react-dom';
import { AlertTriangle, CheckCircle2, ChevronRight, Info, Loader2, Search, X, XCircle } from 'lucide-react';
import { cx, initials } from '../lib/format';

// ---------------- Background glow behind the glass ----------------
/** plain page background (the invoice theme has no glow) */
export function Backdrop() { return null; }

// ---------------- Button ----------------
type Variant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'brand';
export function Button({ variant = 'secondary', size = 'md', loading, icon, children, className, ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: 'sm' | 'md'; loading?: boolean; icon?: ReactNode }) {
  const base = 'inline-flex items-center justify-center gap-2 rounded-full font-semibold transition-colors disabled:opacity-50 disabled:pointer-events-none select-none whitespace-nowrap focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]';
  const sizes = { sm: 'h-8 px-3.5 text-[13px]', md: 'h-11 px-5 text-[15px]' };
  // ColorOS buttons: filled accent pill for the main action, grey pill for the rest
  const variants: Record<Variant, string> = {
    primary: 'bg-brand-500 text-zinc-900 hover:bg-brand-400',
    brand: 'bg-brand-500 text-zinc-900 hover:bg-brand-400',
    secondary: 'bg-[var(--fill)] text-[var(--text)] hover:bg-[var(--fill-2)]',
    ghost: 'text-[var(--accent-text)] hover:bg-[var(--fill)]',
    danger: 'bg-[#e5484d] text-white hover:bg-red-600',
  };
  return (
    <button className={cx(base, sizes[size], variants[variant], className)} disabled={loading || rest.disabled} {...rest}>
      {loading ? <Loader2 className="size-4 animate-spin" /> : icon}
      {children}
    </button>
  );
}
export function IconButton({ label, children, className, ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { label: string }) {
  return <button aria-label={label} title={label} className={cx('inline-flex size-10 items-center justify-center rounded-full text-[var(--text)] transition-colors hover:bg-[var(--fill)] disabled:opacity-40', className)} {...rest}>{children}</button>;
}

// ---------------- Form fields ----------------
export function Field({ label, hint, error, children, className }: { label?: string; hint?: ReactNode; error?: string; children: ReactNode; className?: string }) {
  return (
    <label className={cx('block', className)}>
      {label && <span className="label">{label}</span>}
      {children}
      {error ? <span className="mt-1.5 block text-xs text-red-600">{error}</span> : hint ? <span className="mt-1.5 block text-xs faint">{hint}</span> : null}
    </label>
  );
}
export function Input(props: InputHTMLAttributes<HTMLInputElement>) { return <input {...props} className={cx('input', props.className)} />; }
export function Textarea(props: TextareaHTMLAttributes<HTMLTextAreaElement>) { return <textarea rows={3} {...props} className={cx('input', props.className)} />; }
export function Select({ children, ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...props} className={cx('input appearance-none bg-[length:16px] bg-[right_10px_center] bg-no-repeat pr-9', props.className)} style={{ backgroundImage: "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%2371717a' stroke-width='2'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E\")", ...props.style }}>{children}</select>;
}
export function SearchInput({ value, onChange, placeholder = 'Search…', className }: { value: string; onChange: (v: string) => void; placeholder?: string; className?: string }) {
  return (
    <div className={cx('relative', className)}>
      <Search className="pointer-events-none absolute left-3.5 top-1/2 size-[18px] -translate-y-1/2 faint" />
      <input className="input rounded-full pl-10" value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} type="search" />
    </div>
  );
}
export function Segmented<T extends string>({ value, options, onChange, size = 'md' }: { value: T; options: { value: T; label: ReactNode }[]; onChange: (v: T) => void; size?: 'sm' | 'md' }) {
  return (
    <div className="inline-flex rounded-full bg-[var(--fill)] p-[3px]">
      {options.map((o) => (
        <button key={o.value} type="button" onClick={() => onChange(o.value)} className={cx('rounded-full px-3.5 font-medium transition-all', size === 'sm' ? 'h-7 text-[12.5px]' : 'h-8 text-[13.5px]', value === o.value ? 'bg-[var(--surface)] text-[var(--text)] shadow-[0_1px_4px_rgb(0_0_0/.12)] dark:bg-[var(--surface-2)]' : 'text-[var(--text-2)] hover:text-[var(--text)]')}>{o.label}</button>
      ))}
    </div>
  );
}
export function Tabs<T extends string>({ value, tabs, onChange }: { value: T; tabs: { value: T; label: string; count?: number }[]; onChange: (v: T) => void }) {
  return (
    <div className="no-print flex max-w-full gap-0.5 overflow-x-auto rounded-full bg-[var(--fill)] p-[3px] [scrollbar-width:none] sm:inline-flex" role="tablist">
      {tabs.map((t) => (
        <button key={t.value} role="tab" aria-selected={value === t.value} onClick={() => onChange(t.value)}
          className={cx('h-9 flex-1 shrink-0 whitespace-nowrap rounded-full px-4 text-[13.5px] font-medium transition-all sm:flex-none',
            value === t.value ? 'bg-[var(--surface)] text-[var(--text)] shadow-[0_1px_4px_rgb(0_0_0/.12)] dark:bg-[var(--surface-2)]' : 'text-[var(--text-2)] hover:text-[var(--text)]')}>
          {t.label}{t.count !== undefined && <span className="ml-1.5 text-[12px] faint">{t.count}</span>}
        </button>
      ))}
    </div>
  );
}

// ---------------- Display ----------------
type Tone = 'neutral' | 'green' | 'amber' | 'red' | 'blue' | 'violet';
export function Badge({ tone = 'neutral', children, dot }: { tone?: Tone; children: ReactNode; dot?: boolean }) {
  const t: Record<Tone, string> = {
    neutral: 'bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300',
    green: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-400',
    amber: 'bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-400',
    red: 'bg-red-50 text-red-700 dark:bg-red-950/60 dark:text-red-400',
    blue: 'bg-sky-50 text-sky-700 dark:bg-sky-950/60 dark:text-sky-400',
    violet: 'bg-violet-50 text-violet-700 dark:bg-violet-950/60 dark:text-violet-400',
  };
  return <span className={cx('inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11.5px] font-medium', t[tone])}>{dot && <span className="size-1.5 rounded-full bg-current" />}{children}</span>;
}
export function Card({ children, className, title, action, padded = true }: { children: ReactNode; className?: string; title?: ReactNode; action?: ReactNode; padded?: boolean }) {
  return (
    <section className={cx('card', className)}>
      {(title || action) && <header className="flex min-h-[44px] items-center justify-between gap-3 px-4 pt-3 sm:px-5"><h2 className="text-[15px] font-semibold">{title}</h2><span className="text-[13px] accent [&_a]:text-[var(--accent-text)]">{action}</span></header>}
      <div className={padded ? 'p-4 pt-2 sm:p-5 sm:pt-2' : ''}>{children}</div>
    </section>
  );
}
export function StatCard({ label, value, sub, icon, tone = 'neutral', onClick }: { label: string; value: ReactNode; sub?: ReactNode; icon?: ReactNode; tone?: Tone; onClick?: () => void }) {
  const Comp = onClick ? 'button' : 'div';
  return (
    <Comp onClick={onClick} className={cx('panel flex w-full min-w-0 flex-col items-start gap-2.5 p-4 text-left text-[var(--text)]', onClick && 'lift')}>
      {icon && <span className="squircle" style={{ background: TONE_BG[tone] }}>{icon}</span>}
      <span className="w-full min-w-0">
        <span className="block truncate text-[13px] muted">{label}</span>
        <span className="num mt-0.5 block truncate text-[22px] font-semibold tracking-tight">{value}</span>
        {sub && <span className="mt-0.5 block truncate text-[12px] faint">{sub}</span>}
      </span>
    </Comp>
  );
}
export function Avatar({ name, src, size = 36 }: { name: string; src?: string; size?: number }) {
  return src
    ? <img src={src} alt="" width={size} height={size} className="shrink-0 rounded-full object-cover" style={{ width: size, height: size }} />
    : <span className="flex shrink-0 items-center justify-center rounded-full bg-zinc-100 font-semibold text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300" style={{ width: size, height: size, fontSize: size * 0.36 }}>{initials(name)}</span>;
}
/** ColorOS large title at the top of a page */
export function PageHeader({ title, description, actions }: { title: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3 px-1">
      <div className="min-w-0"><h1 className="text-[30px] font-semibold leading-tight tracking-tight" data-page-title>{title}</h1>{description && <p className="mt-1 text-[13.5px] muted">{description}</p>}</div>
      {actions && <div className="no-print flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

/** solid icon colours for the squircle icons */
export const TONE_BG: Record<string, string> = { neutral: '#8e8e93', green: '#22b573', amber: '#f5a300', red: '#f2484f', blue: '#2f7cf6', violet: '#7c5cf2', teal: '#14b8a6', orange: '#fb7d2b', pink: '#ec4f8f', indigo: '#5468ff', lime: '#7cb518', yellow: '#e8b100', sky: '#0ea5e9', grey: '#8e8e93' };

/** A group of Settings-style rows */
export function ListGroup({ title, children, className }: { title?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <div className={className}>
      {title && <p className="mb-2 px-4 text-[13px] faint">{title}</p>}
      <div className="card overflow-hidden">{children}</div>
    </div>
  );
}
/** One Settings-style row: coloured icon, title, optional subtitle and value, chevron */
export function ListRow({ icon, tone = 'neutral', title, sub, value, onClick, to, chevron = true, danger, className, ...rest }: { icon?: ReactNode; tone?: string; title: ReactNode; sub?: ReactNode; value?: ReactNode; onClick?: () => void; to?: string; chevron?: boolean; danger?: boolean; className?: string; [k: `data-${string}`]: string | undefined }) {
  const inner = (<>
    {icon && <span className="squircle" style={{ background: TONE_BG[tone] || tone }}>{icon}</span>}
    <span className="min-w-0 flex-1"><span className={cx('block truncate text-[15.5px]', danger && 'text-[#e5484d]')}>{title}</span>{sub && <span className="block truncate text-[12.5px] faint">{sub}</span>}</span>
    {value !== undefined && <span className="num shrink-0 text-[14px] muted">{value}</span>}
    {chevron && <ChevronRight className="size-[18px] shrink-0 text-[var(--text-3)]" />}
  </>);
  const cls = cx('row', !icon && '[--row-inset:16px]', className);
  if (to) return <a href={to} onClick={(e) => { if (onClick) { e.preventDefault(); onClick(); } }} className={cls} {...rest}>{inner}</a>;
  return <button type="button" onClick={onClick} className={cls} {...rest}>{inner}</button>;
}
export function EmptyState({ icon, title, text, action }: { icon?: ReactNode; title: string; text?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-12 text-center">
      {icon && <span className="mb-3 flex size-11 items-center justify-center rounded-full bg-[var(--surface-2)] faint [&>svg]:size-5">{icon}</span>}
      <p className="font-medium">{title}</p>
      {text && <p className="mt-1 max-w-sm text-[13px] muted">{text}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
export function ErrorState({ text, onRetry }: { text: string; onRetry?: () => void }) {
  return <EmptyState icon={<AlertTriangle />} title="Something went wrong" text={text} action={onRetry && <Button onClick={onRetry}>Try again</Button>} />;
}
export function Spinner({ label }: { label?: string }) { return <div className="flex items-center justify-center gap-2 py-10 text-sm muted"><Loader2 className="size-4 animate-spin" />{label}</div>; }
/** Tables scroll sideways on computers; on phones CSS turns each row into a list item and
 *  uses the column headings (copied into data-label here) as labels for the values. */
export function TableWrap({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    ref.current?.querySelectorAll('table').forEach((t) => {
      const heads = Array.from(t.querySelectorAll('thead th')).map((th) => (th.textContent || '').trim());
      t.querySelectorAll('tbody tr, tfoot tr').forEach((tr) => {
        let col = 0;
        Array.from(tr.children).forEach((td) => {
          const h = heads[col] || '';
          if (h) td.setAttribute('data-label', h); else td.removeAttribute('data-label');
          col += (td as HTMLTableCellElement).colSpan || 1;
        });
      });
    });
  });
  return <div ref={ref} className="sm:overflow-x-auto">{children}</div>;
}
export function Progress({ value, tone = 'neutral' }: { value: number; tone?: 'neutral' | 'green' | 'amber' | 'red' }) {
  const c = { neutral: 'bg-zinc-800 dark:bg-zinc-200', green: 'bg-emerald-500', amber: 'bg-amber-500', red: 'bg-red-500' }[tone];
  return <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--surface-2)]"><div className={cx('h-full rounded-full', c)} style={{ width: `${Math.max(0, Math.min(100, value))}%` }} /></div>;
}

// ---------------- Modal ----------------
export function Modal({ open, onClose, title, description, children, footer, size = 'md' }: { open: boolean; onClose: () => void; title: ReactNode; description?: ReactNode; children: ReactNode; footer?: ReactNode; size?: 'sm' | 'md' | 'lg' }) {
  const ref = useRef<HTMLDivElement>(null);
  // keep the latest onClose without re-running the effect: callers pass a new function on every
  // render, and re-running would move the cursor back to the first field after each keystroke
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') closeRef.current(); };
    document.addEventListener('keydown', onKey);
    const prev = document.body.style.overflow; document.body.style.overflow = 'hidden';
    const t = setTimeout(() => { const box = ref.current; if (box && !box.contains(document.activeElement)) box.querySelector<HTMLElement>('input:not([type=hidden]),select,textarea')?.focus(); }, 30);
    return () => { clearTimeout(t); document.removeEventListener('keydown', onKey); document.body.style.overflow = prev; };
  }, [open]);
  if (!open) return null;
  const w = { sm: 'sm:max-w-md', md: 'sm:max-w-xl', lg: 'sm:max-w-3xl' }[size];
  // rendered at the end of <body>: a glass (backdrop-filter) parent would otherwise trap a fixed dialog inside it
  return createPortal(
    <div className="anim-fade fixed inset-0 z-50 flex items-end justify-center bg-black/45 sm:items-center sm:p-4" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div ref={ref} role="dialog" aria-modal="true" className={cx('anim-rise anim-rise-sheet flex max-h-[calc(92dvh-var(--sat))] w-full flex-col rounded-t-[28px] bg-[var(--bg)] shadow-2xl sm:rounded-[28px]', w)}>
        <div aria-hidden className="mx-auto mt-2 h-1 w-9 rounded-full bg-[var(--border-strong)] sm:hidden" />
        <div className="flex items-start justify-between gap-4 px-5 pb-3 pt-3 sm:pt-5">
          <div className="min-w-0"><h2 className="text-[18px] font-semibold">{title}</h2>{description && <p className="mt-0.5 text-[13px] muted">{description}</p>}</div>
          <IconButton label="Close" onClick={onClose} className="-mr-2 -mt-1 bg-[var(--fill)]"><X className="size-4" /></IconButton>
        </div>
        <div className="overflow-y-auto px-5 pb-4 pt-1">{children}</div>
        {footer && <div className="flex gap-2 px-5 pb-[max(16px,var(--sab))] pt-2 [&>button]:flex-1 sm:justify-end sm:[&>button]:flex-none">{footer}</div>}
      </div>
    </div>,
    document.body,
  );
}

// ---------------- Toasts & confirm ----------------
type ToastTone = 'success' | 'error' | 'info';
interface ToastItem { id: number; tone: ToastTone; text: string }
interface ConfirmOpts { title: string; text?: ReactNode; confirmLabel?: string; danger?: boolean; requireText?: string }
const UiCtx = createContext<{ toast: (text: string, tone?: ToastTone) => void; confirm: (o: ConfirmOpts) => Promise<boolean> } | null>(null);

export function UiProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [conf, setConf] = useState<(ConfirmOpts & { resolve: (v: boolean) => void }) | null>(null);
  const [typed, setTyped] = useState('');
  const toast = useCallback((text: string, tone: ToastTone = 'success') => {
    const id = Date.now() + Math.random();
    setToasts((t) => [...t.slice(window.innerWidth < 640 ? -1 : -3), { id, tone, text }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), tone === 'error' ? 6000 : 3500);
  }, []);
  const confirm = useCallback((o: ConfirmOpts) => new Promise<boolean>((resolve) => { setTyped(''); setConf({ ...o, resolve }); }), []);
  const close = (v: boolean) => { conf?.resolve(v); setConf(null); };
  const icons = { success: <CheckCircle2 className="size-4 text-emerald-500" />, error: <XCircle className="size-4 text-red-500" />, info: <Info className="size-4 text-sky-500" /> };
  return (
    <UiCtx.Provider value={{ toast, confirm }}>
      {children}
      <div className="pointer-events-none fixed inset-x-0 bottom-[calc(84px+var(--sab))] z-[70] flex flex-col items-center gap-2 px-4 sm:items-end sm:px-6 lg:bottom-6" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} role={t.tone === 'error' ? 'alert' : 'status'} className="anim-rise pointer-events-auto flex max-w-sm items-start gap-2.5 rounded-[22px] bg-[#2c2c2e]/95 px-4 py-2.5 text-[13.5px] text-white shadow-lg dark:bg-[#3a3a3c]/95">
            <span className="mt-0.5">{icons[t.tone]}</span><span className="toast-text">{t.text}</span>
          </div>
        ))}
      </div>
      <Modal open={!!conf} onClose={() => close(false)} title={conf?.title} size="sm"
        footer={<><Button onClick={() => close(false)}>Cancel</Button><Button variant={conf?.danger ? 'danger' : 'primary'} disabled={!!conf?.requireText && typed !== conf.requireText} onClick={() => close(true)} data-testid="confirm-yes">{conf?.confirmLabel || 'Confirm'}</Button></>}>
        <div className="text-[13.5px] muted">{conf?.text}</div>
        {conf?.requireText && <Field className="mt-4" label={`Type "${conf.requireText}" to confirm`}><Input value={typed} onChange={(e) => setTyped(e.target.value)} /></Field>}
      </Modal>
    </UiCtx.Provider>
  );
}
export function useUi() { const c = useContext(UiCtx); if (!c) throw new Error('useUi outside provider'); return c; }
