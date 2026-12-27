import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { CalendarPlus, Download, Plus, X } from 'lucide-react';
import { useApp, useData } from '../lib/store';
import type { Student } from '../lib/types';
import { classDates, classTarget } from '../lib/derive';
import { cx, fmtDate, monthLabel } from '../lib/format';
import { downloadCsv } from '../lib/share';
import { Avatar, Badge, Button, Card, EmptyState, Field, Input, Modal, PageHeader, SearchInput, Select, useUi } from '../components/ui';

export default function Classes() {
  const d = useData(); const { mutate } = useApp(); const { toast, confirm } = useUi();
  const cur = d.meta.currentMonthIndex;
  const [month, setMonth] = useState(monthLabel(cur));
  const [q, setQ] = useState('');
  const [sel, setSel] = useState<Set<string>>(new Set());
  const [bulkDate, setBulkDate] = useState(d.meta.today);
  const [busy, setBusy] = useState(false);
  const [adding, setAdding] = useState<Student | null>(null);

  const rows = useMemo(() => d.students.filter((s) => (s.status === 'Active' || d.classlog.some((c) => c.studentId === s.id && c.month === month)) && (!q || `${s.name} ${s.id}`.toLowerCase().includes(q.toLowerCase())))
    .sort((a, b) => a.name.localeCompare(b.name)).map((s) => ({ s, dates: classDates(d, s.id, month), target: classTarget(d, s) })), [d, month, q]);
  const total = rows.reduce((a, r) => a + r.dates.length, 0);

  const addBulk = async () => {
    if (!sel.size) { toast('Tick the students who had class.', 'error'); return; }
    setBusy(true);
    try { const r = await mutate<{ added: number; skipped: number }>('classes.addDates', { studentIds: Array.from(sel), date: bulkDate }, { offline: `Class ${fmtDate(bulkDate, { day: 'numeric', month: 'short' })} · ${sel.size} student(s)` }); toast(`${fmtDate(bulkDate, { day: 'numeric', month: 'short' })} added for ${r.added} student(s)${r.skipped ? ` · ${r.skipped} already had it` : ''}`); setSel(new Set()); }
    catch (e) { toast((e as Error).message, 'error'); } finally { setBusy(false); }
  };
  const remove = async (id: string, label: string) => {
    if (!(await confirm({ title: 'Remove this class date?', text: label, confirmLabel: 'Remove', danger: true }))) return;
    try { await mutate('classes.removeDate', { id }); toast('Class date removed'); } catch (e) { toast((e as Error).message, 'error'); }
  };
  const toggle = (id: string) => { const n = new Set(sel); if (n.has(id)) n.delete(id); else n.add(id); setSel(n); };
  const exportCsv = () => downloadCsv([['Student ID', 'Name', 'Month', 'Classes', 'Target', 'Dates'], ...rows.map((r) => [r.s.id, r.s.name, month, r.dates.length, r.target, r.dates.map((c) => c.date).join(' ')])], `classes_${month.replace(' ', '-')}.csv`);

  return (
    <>
      <PageHeader title="Classes" description="The dates each student had class. They are printed on that month's invoice."
        actions={<Button icon={<Download className="size-4" />} onClick={exportCsv}>Export</Button>} />
      <Card padded={false}>
        <div className="flex flex-wrap items-end gap-3 border-b border-[var(--border)] p-4">
          <Field label="Month"><Select value={month} onChange={(e) => setMonth(e.target.value)} className="w-[180px]" data-testid="cls-month">{Array.from({ length: 12 }, (_, i) => monthLabel(cur - i)).map((m) => <option key={m}>{m}</option>)}</Select></Field>
          <SearchInput className="min-w-[180px] flex-1" value={q} onChange={setQ} placeholder="Search student…" />
          <div className="flex flex-wrap items-end gap-2">
            <Field label="Class date"><Input type="date" max={d.meta.today} value={bulkDate} onChange={(e) => setBulkDate(e.target.value)} className="w-[165px]" data-testid="cls-bulk-date" /></Field>
            <Button variant="primary" icon={<CalendarPlus className="size-4" />} loading={busy} onClick={addBulk} data-testid="cls-bulk-add">Add for ticked{sel.size ? ` (${sel.size})` : ''}</Button>
          </div>
        </div>
        <div className="flex flex-wrap gap-x-4 gap-y-1 border-b border-[var(--border)] px-4 py-2.5 text-[12.5px] muted">
          <span><b className="num text-[var(--text)]">{total}</b> class date(s) in {month}</span>
          <span>Tick students and press “Add for ticked” to add one date for many students, or use + on a row.</span>
        </div>
        {!rows.length ? <EmptyState icon={<CalendarPlus />} title="No students" /> : (
          <ul className="divide-y divide-[var(--border)]">
            {rows.map(({ s, dates, target }) => (
              <li key={s.id} className="flex flex-wrap items-center gap-3 px-4 py-3" data-testid="cls-row">
                <input type="checkbox" aria-label={`Select ${s.name}`} className="size-4 accent-zinc-900 dark:accent-zinc-100" checked={sel.has(s.id)} onChange={() => toggle(s.id)} />
                <Link to={`/students/${s.id}`} className="flex min-w-[180px] flex-1 items-center gap-3"><Avatar name={s.name} src={s.photo} size={32} /><span className="min-w-0"><span className="block truncate text-[13.5px] font-medium">{s.name}</span><span className="block text-[12px] faint">{s.id}</span></span></Link>
                <div className="flex flex-[3] flex-wrap items-center gap-1.5">
                  {dates.map((c) => (
                    <span key={c.id} data-pending={c.id.startsWith('tmp-') || undefined} className={cx('inline-flex items-center gap-1 rounded-full border bg-[var(--surface-2)] py-0.5 pl-2.5 pr-1 text-[12.5px]', c.id.startsWith('tmp-') ? 'border-dashed border-brand-500' : 'border-[var(--border)]')} title={c.id.startsWith('tmp-') ? 'Saved on this device, sending to the Sheet…' : c.note || undefined}>
                      {fmtDate(c.date, { day: 'numeric', month: 'short' })}
                      <button aria-label={`Remove ${c.date}`} className="rounded-full p-0.5 faint hover:bg-[var(--border)] hover:text-[var(--text)]" onClick={() => remove(c.id, `${s.name} · ${fmtDate(c.date, { weekday: 'long', day: 'numeric', month: 'long' })}`)}><X className="size-3" /></button>
                    </span>))}
                  <button onClick={() => setAdding(s)} className="inline-flex items-center gap-1 rounded-full border border-dashed border-[var(--border-strong)] px-2.5 py-0.5 text-[12.5px] muted hover:text-[var(--text)]" data-testid="cls-add"><Plus className="size-3" />Date</button>
                </div>
                <Badge tone={dates.length >= target ? 'green' : dates.length ? 'amber' : 'neutral'}><span data-testid="cls-count">{dates.length}/{target}</span></Badge>
              </li>))}
          </ul>)}
      </Card>
      <AddDates student={adding} month={month} onClose={() => setAdding(null)} />
    </>
  );
}

/** add one or more dates for one student */
export function AddDates({ student, month, onClose }: { student: Student | null; month?: string; onClose: () => void }) {
  const d = useData(); const { mutate } = useApp(); const { toast } = useUi();
  const [date, setDate] = useState(d.meta.today); const [dates, setDates] = useState<string[]>([]); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const [seen, setSeen] = useState<Student | null>(null);
  if (student !== seen) { setSeen(student); setDates([]); setNote(''); setErr(''); setDate(d.meta.today); }
  if (!student) return null;
  const existing = d.classlog.filter((c) => c.studentId === student.id).map((c) => c.date);
  const add = () => { if (!date) return; if (date > d.meta.today) { setErr('Class dates cannot be in the future.'); return; } setErr(''); if (!dates.includes(date) && !existing.includes(date)) setDates([...dates, date].sort()); };
  const save = async () => {
    const list = dates.length ? dates : date ? [date] : [];
    if (!list.length) { setErr('Pick a date.'); return; }
    setBusy(true); setErr('');
    try { const r = await mutate<{ added: number; skipped: number }>('classes.addDates', { studentId: student.id, dates: list, note }, { offline: `Class dates · ${student.name}` }); toast(`${r.added} class date(s) added for ${student.name}${r.skipped ? ` · ${r.skipped} already there` : ''}`); onClose(); }
    catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  return (
    <Modal open onClose={onClose} size="sm" title={`Add class dates · ${student.name}`} description={month ? `Dates go into the month they fall in (viewing ${month}).` : undefined}
      footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" loading={busy} onClick={save} data-testid="cls-save">Save{dates.length > 1 ? ` ${dates.length} dates` : ''}</Button></>}>
      <div className="space-y-4">
        <div className="flex items-end gap-2"><Field label="Date" className="flex-1"><Input type="date" max={d.meta.today} value={date} onChange={(e) => setDate(e.target.value)} data-testid="cls-date" /></Field><Button onClick={add} icon={<Plus className="size-4" />} data-testid="cls-add-another">Add to list</Button></div>
        {dates.length > 0 && <div className="flex flex-wrap gap-1.5">{dates.map((x) => <span key={x} className={cx('inline-flex items-center gap-1 rounded-full bg-[var(--surface-2)] py-0.5 pl-2.5 pr-1 text-[12.5px]')}>{fmtDate(x, { day: 'numeric', month: 'short' })}<button aria-label="Remove" className="rounded-full p-0.5 faint" onClick={() => setDates(dates.filter((y) => y !== x))}><X className="size-3" /></button></span>)}</div>}
        <p className="text-[12px] muted">Add several dates with “Add to list”, or just pick one date and Save.</p>
        <Field label="Note" hint="Optional, e.g. extra class"><Input value={note} onChange={(e) => setNote(e.target.value)} /></Field>
        {err && <p role="alert" className="text-[13px] text-red-600">{err}</p>}
      </div>
    </Modal>
  );
}
