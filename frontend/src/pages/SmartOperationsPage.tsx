import React, { useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../services/api';
import { CalendarCheck, Wrench, ClipboardCheck, Cpu, Plus, RefreshCw, CheckCircle2, Download } from 'lucide-react';

export const SmartOperationsPage: React.FC = () => {
  const { user } = useAuth();
  const canManage = ['ADMIN', 'SERVER', 'LAB_INSTRUCTOR', 'HOD'].includes(user?.role || '');

  const [tab, setTab] = useState<'reservations' | 'maintenance' | 'audits' | 'compat'>('reservations');
  const [labs, setLabs] = useState<any[]>([]);
  const [assets, setAssets] = useState<any[]>([]);
  const [reservations, setReservations] = useState<any[]>([]);
  const [schedules, setSchedules] = useState<any[]>([]);
  const [audits, setAudits] = useState<any[]>([]);
  const [msg, setMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  // Reservation form
  const [resAssetId, setResAssetId] = useState('');
  const [resDate, setResDate] = useState(new Date().toISOString().slice(0, 10));
  const [resStart, setResStart] = useState('10:00');
  const [resEnd, setResEnd] = useState('12:00');
  const [resPurpose, setResPurpose] = useState('');

  // Maintenance form
  const [mLabId, setMLabId] = useState('');
  const [mTitle, setMTitle] = useState('');
  const [mCategory, setMCategory] = useState('Preventive Service');
  const [mFreq, setMFreq] = useState(90);
  const [mDue, setMDue] = useState(new Date().toISOString().slice(0, 10));
  const [mAssigned, setMAssigned] = useState('');

  // Audit form
  const [audLabId, setAudLabId] = useState('');
  const [audTitle, setAudTitle] = useState('Semester Physical Stock Audit');
  const [activeAuditId, setActiveAuditId] = useState<number | null>(null);
  const [scanInput, setScanInput] = useState('');
  const [auditReport, setAuditReport] = useState<any>(null);

  // Compatibility form
  const [compTargetId, setCompTargetId] = useState('');
  const [compPartName, setCompPartName] = useState('');
  const [compPartRole, setCompPartRole] = useState('RAM');
  const [compSpecs, setCompSpecs] = useState('');
  const [compResult, setCompResult] = useState<any>(null);

  const loadAll = async () => {
    try {
      const [l, a, r, m, au] = await Promise.all([
        apiRequest<any[]>('/labs').catch(() => []),
        apiRequest<any[]>('/inventory/assets?limit=200').catch(() => []),
        apiRequest<any[]>('/smart-ops/reservations').catch(() => []),
        apiRequest<any[]>('/smart-ops/maintenance').catch(() => []),
        apiRequest<any[]>('/smart-ops/audits').catch(() => []),
      ]);
      setLabs(l || []);
      const aList = Array.isArray(a) ? a : [];
      setAssets(aList);
      setReservations(r || []);
      setSchedules(m || []);
      setAudits(au || []);
      if (!mLabId && l?.length) setMLabId(String(l[0].id));
      if (!audLabId && l?.length) setAudLabId(String(l[0].id));
      if (!resAssetId && aList.length) setResAssetId(String(aList[0].id));
      if (!compTargetId && aList.length) setCompTargetId(String(aList[0].id));
    } catch (err) {
      console.error('SmartOps load error:', err);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleBook = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await apiRequest('/smart-ops/reservations', {
        method: 'POST',
        body: JSON.stringify({
          asset_id: Number(resAssetId),
          booking_date: resDate,
          start_time: resStart,
          end_time: resEnd,
          purpose: resPurpose.trim() || 'Academic lab session',
        }),
      });
      setResPurpose('');
      setMsg({ type: 'ok', text: 'Reservation confirmed!' });
      await loadAll();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message || 'Booking failed' });
    }
  };

  const handleAddMaintenance = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await apiRequest('/smart-ops/maintenance', {
        method: 'POST',
        body: JSON.stringify({
          lab_id: Number(mLabId),
          task_title: mTitle.trim(),
          task_category: mCategory,
          frequency_days: Number(mFreq),
          next_due_date: mDue,
          assigned_to: mAssigned.trim() || undefined,
        }),
      });
      setMTitle('');
      setMAssigned('');
      setMsg({ type: 'ok', text: 'Maintenance schedule added!' });
      await loadAll();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message || 'Failed to add schedule' });
    }
  };

  const handleStartAudit = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      const res = await apiRequest<any>('/smart-ops/audits/start', {
        method: 'POST',
        body: JSON.stringify({ lab_id: Number(audLabId), title: audTitle.trim() }),
      });
      setActiveAuditId(res.id);
      setMsg({ type: 'ok', text: `Audit ${res.audit_code} started (${res.expected_count} expected assets).` });
      await loadAll();
      const rep = await apiRequest<any>(`/smart-ops/audits/${res.id}/report`);
      setAuditReport(rep);
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message || 'Failed to start audit' });
    }
  };

  const handleScanAudit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeAuditId || !scanInput.trim()) return;
    setMsg(null);
    try {
      const res = await apiRequest<any>(`/smart-ops/audits/${activeAuditId}/scan`, {
        method: 'POST',
        body: JSON.stringify({ identifier: scanInput.trim() }),
      });
      setScanInput('');
      setMsg({
        type: res.scan_status === 'Wrong Lab' ? 'err' : 'ok',
        text: res.already_scanned ? `${res.asset_code} was already scanned.` : `${res.asset_code}: ${res.scan_status}`,
      });
      const rep = await apiRequest<any>(`/smart-ops/audits/${activeAuditId}/report`);
      setAuditReport(rep);
      await loadAll();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message || 'Scan failed' });
    }
  };

  const handleExportAuditCsv = () => {
    if (!auditReport) return;
    const rows = [
      ['Audit Code', 'Lab', 'Asset ID', 'Status'].join(','),
      ...(auditReport.scanned || []).map((s: any) => [auditReport.audit_code, auditReport.lab_name, s.asset_code, s.scan_status].join(',')),
      ...(auditReport.missing || []).map((m: any) => [auditReport.audit_code, auditReport.lab_name, m.asset_code, 'Missing / Unscanned'].join(',')),
    ];
    const blob = new Blob([rows.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${auditReport.audit_code}_discrepancy_report.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleCheckCompat = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      const res = await apiRequest<any>('/smart-ops/compatibility-check', {
        method: 'POST',
        body: JSON.stringify({
          target_asset_id: Number(compTargetId),
          candidate_part_name: compPartName.trim(),
          candidate_part_role: compPartRole,
          candidate_specs: compSpecs.trim(),
        }),
      });
      setCompResult(res);
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message || 'Compatibility check failed' });
    }
  };

  return (
    <div className="space-y-5">
      <div className="bg-white p-5 rounded-2xl border border-slate-200 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Smart Lab Operations</h2>
          <p className="text-xs text-slate-500">Equipment reservations, preventive maintenance scheduler, QR stock audit mode, and compatibility checker.</p>
        </div>
        <button onClick={loadAll} className="px-3 py-2 bg-navy-900 text-white rounded-xl text-xs font-bold flex items-center gap-1">
          <RefreshCw className="h-3.5 w-3.5" /> Refresh
        </button>
      </div>

      {msg && (
        <div className={`p-3 rounded-xl border text-xs font-semibold ${msg.type === 'ok' ? 'bg-emerald-50 text-emerald-800 border-emerald-200' : 'bg-rose-50 text-rose-800 border-rose-200'}`}>
          {msg.text}
        </div>
      )}

      <div className="flex flex-wrap gap-2 text-xs font-semibold">
        {[
          { id: 'reservations', label: 'Reservations & Booking', icon: CalendarCheck },
          { id: 'maintenance', label: 'Maintenance Scheduler', icon: Wrench },
          { id: 'audits', label: 'QR Stock Audit Mode', icon: ClipboardCheck },
          { id: 'compat', label: 'Compatibility Checker', icon: Cpu },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button key={t.id} onClick={() => { setTab(t.id as any); setMsg(null); }} className={`px-3.5 py-2 rounded-xl flex items-center gap-1.5 ${tab === t.id ? 'bg-navy-900 text-white' : 'bg-white border border-slate-200 text-slate-700'}`}>
              <Icon className="h-3.5 w-3.5" /> {t.label}
            </button>
          );
        })}
      </div>

      {tab === 'reservations' && (
        <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-4 text-xs">
          <form onSubmit={handleBook} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5 items-end">
            <select value={resAssetId} onChange={(e) => setResAssetId(e.target.value)} className="px-2.5 py-2 border border-slate-300 rounded-xl bg-white">
              {assets.map((a) => <option key={a.id} value={String(a.id)}>{a.asset_id} — {a.name}</option>)}
            </select>
            <input type="date" value={resDate} onChange={(e) => setResDate(e.target.value)} className="px-2.5 py-2 border border-slate-300 rounded-xl" />
            <div className="flex gap-1.5">
              <input type="time" value={resStart} onChange={(e) => setResStart(e.target.value)} className="w-1/2 px-2 py-2 border border-slate-300 rounded-xl" />
              <input type="time" value={resEnd} onChange={(e) => setResEnd(e.target.value)} className="w-1/2 px-2 py-2 border border-slate-300 rounded-xl" />
            </div>
            <input required type="text" placeholder="Purpose" value={resPurpose} onChange={(e) => setResPurpose(e.target.value)} className="px-2.5 py-2 border border-slate-300 rounded-xl" />
            <button type="submit" className="px-3 py-2 bg-navy-900 text-white rounded-xl font-bold flex items-center justify-center gap-1"><Plus className="h-3.5 w-3.5" /> Book Slot</button>
          </form>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead><tr className="bg-slate-50 border-y border-slate-200"><th className="py-2 px-3">Asset</th><th className="py-2 px-3">Date &amp; Time</th><th className="py-2 px-3">By</th><th className="py-2 px-3">Purpose</th><th className="py-2 px-3">Status</th>{canManage && <th className="py-2 px-3 text-right">Actions</th>}</tr></thead>
              <tbody className="divide-y divide-slate-100">
                {reservations.map((r) => (
                  <tr key={r.id}>
                    <td className="py-2 px-3 font-mono font-bold">{r.asset_code}</td>
                    <td className="py-2 px-3">{r.booking_date} ({r.start_time}–{r.end_time})</td>
                    <td className="py-2 px-3">{r.reserved_by_name}</td>
                    <td className="py-2 px-3">{r.purpose}</td>
                    <td className="py-2 px-3"><span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${r.status === 'Confirmed' ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-600'}`}>{r.status}</span></td>
                    {canManage && (
                      <td className="py-2 px-3 text-right space-x-1">
                        {r.status === 'Confirmed' && (
                          <>
                            <button onClick={async () => { await apiRequest(`/smart-ops/reservations/${r.id}/status?new_status=Returned`, { method: 'PUT' }); loadAll(); }} className="px-2 py-1 rounded-lg bg-emerald-50 text-emerald-700 font-semibold">Returned</button>
                            <button onClick={async () => { await apiRequest(`/smart-ops/reservations/${r.id}/status?new_status=Cancelled`, { method: 'PUT' }); loadAll(); }} className="px-2 py-1 rounded-lg bg-rose-50 text-rose-700 font-semibold">Cancel</button>
                          </>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'maintenance' && (
        <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-4 text-xs">
          {canManage && (
            <form onSubmit={handleAddMaintenance} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 items-end">
              <select value={mLabId} onChange={(e) => setMLabId(e.target.value)} className="px-2.5 py-2 border border-slate-300 rounded-xl bg-white">{labs.map((l) => <option key={l.id} value={String(l.id)}>{l.name}</option>)}</select>
              <input required type="text" placeholder="Task (e.g., AC Cleaning)" value={mTitle} onChange={(e) => setMTitle(e.target.value)} className="px-2.5 py-2 border border-slate-300 rounded-xl" />
              <select value={mCategory} onChange={(e) => setMCategory(e.target.value)} className="px-2.5 py-2 border border-slate-300 rounded-xl bg-white"><option>Preventive Service</option><option>Calibration</option><option>UPS / Battery Check</option><option>AMC Renewal</option></select>
              <input type="number" min={1} value={mFreq} onChange={(e) => setMFreq(Number(e.target.value))} placeholder="Every N days" className="px-2.5 py-2 border border-slate-300 rounded-xl" />
              <input type="date" value={mDue} onChange={(e) => setMDue(e.target.value)} className="px-2.5 py-2 border border-slate-300 rounded-xl" />
              <button type="submit" className="px-3 py-2 bg-navy-900 text-white rounded-xl font-bold">Add Schedule</button>
            </form>
          )}
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead><tr className="bg-slate-50 border-y border-slate-200"><th className="py-2 px-3">Task</th><th className="py-2 px-3">Lab</th><th className="py-2 px-3">Every</th><th className="py-2 px-3">Next Due</th><th className="py-2 px-3">Status</th>{canManage && <th className="py-2 px-3 text-right">Action</th>}</tr></thead>
              <tbody className="divide-y divide-slate-100">
                {schedules.map((m) => (
                  <tr key={m.id}>
                    <td className="py-2 px-3 font-bold">{m.task_title} <span className="text-[10px] font-normal text-slate-500">({m.task_category})</span></td>
                    <td className="py-2 px-3">{m.lab_name}</td>
                    <td className="py-2 px-3">{m.frequency_days} days</td>
                    <td className="py-2 px-3 font-mono">{m.next_due_date}</td>
                    <td className="py-2 px-3"><span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${m.due_state === 'Overdue' ? 'bg-rose-100 text-rose-800' : m.due_state === 'Due Soon' ? 'bg-amber-100 text-amber-800' : 'bg-emerald-50 text-emerald-700'}`}>{m.due_state}</span></td>
                    {canManage && (
                      <td className="py-2 px-3 text-right"><button onClick={async () => { await apiRequest(`/smart-ops/maintenance/${m.id}/complete`, { method: 'POST' }); loadAll(); }} className="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-700 font-semibold inline-flex items-center gap-1"><CheckCircle2 className="h-3 w-3" /> Complete</button></td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'audits' && (
        <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-4 text-xs">
          {canManage && (
            <form onSubmit={handleStartAudit} className="flex flex-wrap gap-2 items-center">
              <select value={audLabId} onChange={(e) => setAudLabId(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-xl bg-white">{labs.map((l) => <option key={l.id} value={String(l.id)}>{l.name}</option>)}</select>
              <input required type="text" value={audTitle} onChange={(e) => setAudTitle(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-xl w-64" />
              <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-xl font-bold">Start Lab Audit</button>
            </form>
          )}
          {activeAuditId && auditReport && (
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
              <div className="flex flex-wrap justify-between items-center gap-2">
                <div className="font-bold text-sm">{auditReport.audit_code} — {auditReport.lab_name} (Verified: {auditReport.verified_count}/{auditReport.expected_count}, Missing: {auditReport.missing_count})</div>
                <button onClick={handleExportAuditCsv} className="px-3 py-1.5 rounded-lg border border-slate-300 bg-white font-semibold inline-flex items-center gap-1"><Download className="h-3.5 w-3.5" /> Export Discrepancy CSV</button>
              </div>
              <form onSubmit={handleScanAudit} className="flex gap-2">
                <input type="text" placeholder="Scan or type Asset ID / QR code..." value={scanInput} onChange={(e) => setScanInput(e.target.value)} className="flex-1 px-3 py-2 border border-slate-300 rounded-xl bg-white font-mono" />
                <button type="submit" className="px-4 py-2 bg-emerald-700 text-white rounded-xl font-bold">Verify Item</button>
              </form>
            </div>
          )}
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead><tr className="bg-slate-50 border-y border-slate-200"><th className="py-2 px-3">Audit Code</th><th className="py-2 px-3">Lab</th><th className="py-2 px-3">Verified / Expected</th><th className="py-2 px-3">Status</th><th className="py-2 px-3 text-right">Open</th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {audits.map((a) => (
                  <tr key={a.id}>
                    <td className="py-2 px-3 font-mono font-bold">{a.audit_code}</td>
                    <td className="py-2 px-3">{a.lab_name}</td>
                    <td className="py-2 px-3">{a.verified_count} / {a.expected_count}</td>
                    <td className="py-2 px-3">{a.status}</td>
                    <td className="py-2 px-3 text-right"><button onClick={async () => { setActiveAuditId(a.id); const rep = await apiRequest<any>(`/smart-ops/audits/${a.id}/report`); setAuditReport(rep); }} className="px-2.5 py-1 rounded-lg bg-slate-100 font-semibold">Open</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'compat' && (
        <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-4 text-xs">
          <form onSubmit={handleCheckCompat} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 items-end">
            <select value={compTargetId} onChange={(e) => setCompTargetId(e.target.value)} className="px-2.5 py-2 border border-slate-300 rounded-xl bg-white">{assets.map((a) => <option key={a.id} value={String(a.id)}>{a.asset_id} — {a.name}</option>)}</select>
            <input required type="text" placeholder="Replacement part name" value={compPartName} onChange={(e) => setCompPartName(e.target.value)} className="px-2.5 py-2 border border-slate-300 rounded-xl" />
            <select value={compPartRole} onChange={(e) => setCompPartRole(e.target.value)} className="px-2.5 py-2 border border-slate-300 rounded-xl bg-white"><option>RAM</option><option>Monitor</option><option>Keyboard</option><option>Mouse</option><option>Power Cable</option><option>Accessory</option></select>
            <input type="text" placeholder="Specs (e.g., DDR4 16GB, HDMI, USB)" value={compSpecs} onChange={(e) => setCompSpecs(e.target.value)} className="px-2.5 py-2 border border-slate-300 rounded-xl" />
            <button type="submit" className="sm:col-span-2 lg:col-span-4 py-2 bg-navy-900 text-white rounded-xl font-bold">Check Compatibility</button>
          </form>
          {compResult && (
            <div className={`p-4 rounded-xl border space-y-1 ${compResult.verdict === 'Likely Compatible' ? 'bg-emerald-50 border-emerald-200 text-emerald-900' : compResult.verdict === 'Mismatch Detected' ? 'bg-rose-50 border-rose-200 text-rose-900' : 'bg-amber-50 border-amber-200 text-amber-900'}`}>
              <div className="font-bold text-sm">Verdict: {compResult.verdict}</div>
              <div>{(compResult.notes || []).join(' ')}</div>
              <div className="text-[11px] opacity-80">{compResult.disclaimer}</div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
