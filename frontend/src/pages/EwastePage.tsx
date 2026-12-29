import React, { useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../services/api';
import {
  Plus,
  RefreshCw,
  ShieldCheck,
  Truck,
  FileText,
  X,
  CheckCircle2,
  AlertTriangle,
  Edit2,
  Recycle,
  Printer,
  Box,
} from 'lucide-react';

export const EwastePage: React.FC = () => {
  const { user } = useAuth();
  const canRecommend = ['LAB_INSTRUCTOR', 'SERVER', 'ADMIN'].includes(user?.role || '');
  const canApprove = ['PRINCIPAL', 'ADMIN'].includes(user?.role || '');
  const canDispatch = ['SERVER', 'ADMIN'].includes(user?.role || '');

  const [items, setItems] = useState<any[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const [assets, setAssets] = useState<any[]>([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(false);
  const [defectHistoryItem, setDefectHistoryItem] = useState<any>(null);

  // Recommend Modal
  const [showRecommendModal, setShowRecommendModal] = useState(false);
  const [recAssetId, setRecAssetId] = useState('');
  const [recCondition, setRecCondition] = useState('Beyond Repair');
  const [recDamage, setRecDamage] = useState('');
  const [recReason, setRecReason] = useState('');
  const [recWeight, setRecWeight] = useState('5');

  // Approve Modal (Principal / Admin ONLY)
  const [showApproveModal, setShowApproveModal] = useState<any>(null);
  const [apNotes, setApNotes] = useState('Verified beyond economical repair. Approved for authorized E-Waste disposal.');

  // Dispatch Modal (Redesigned)
  const [showDispatchModal, setShowDispatchModal] = useState<any>(null);
  const [dpDate, setDpDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [dpShowDetails, setDpShowDetails] = useState(false);
  const [dpRecycler, setDpRecycler] = useState('KSPCB Authorized E-Waste Recycler');
  const [dpLicense, setDpLicense] = useState('KSPCB/CPCB/EW-2026/8492');
  const [dpGatePass, setDpGatePass] = useState('');
  const [dpSalvage, setDpSalvage] = useState('0');

  // Certificate Modal (Redesigned)
  const [certData, setCertData] = useState<any>(null);

  // Edit Modal (Status is read-only — approval not editable in Server)
  const [editingItem, setEditingItem] = useState<any>(null);
  const [edName, setEdName] = useState('');
  const [edWeight, setEdWeight] = useState('2');
  const [edDamage, setEdDamage] = useState('');
  const [edReason, setEdReason] = useState('');
  const [edCondition, setEdCondition] = useState('Beyond Repair');

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingItem) return;
    try {
      await apiRequest(`/ewaste/${editingItem.id}`, {
        method: 'PUT',
        body: JSON.stringify({
          item_name: edName.trim(),
          estimated_weight_kg: Number(edWeight || 1),
          damage_details: edDamage.trim(),
          reason_for_condemnation: edReason.trim(),
          condition_at_recommendation: edCondition,
        }),
      });
      setEditingItem(null);
      loadData();
    } catch (err: any) {
      alert(err.message);
    }
  };

  useEffect(() => {
    loadData();
    loadRefs();
  }, [statusFilter]);

  const loadRefs = async () => {
    try {
      const aRes = await apiRequest<any>('/inventory/assets?page=1&page_size=100');
      setAssets(aRes.items || []);
    } catch {
      // ignore
    }
  };

  const loadData = async () => {
    setLoading(true);
    try {
      const [listRes, sumRes] = await Promise.all([
        apiRequest<any[]>(`/ewaste${statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : ''}`),
        apiRequest<any>('/ewaste/summary'),
      ]);
      setItems(listRes || []);
      setSummary(sumRes || null);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleRecommend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!recAssetId) {
      alert('Please select equipment to recommend for E-Waste review.');
      return;
    }
    try {
      await apiRequest('/ewaste/recommend', {
        method: 'POST',
        body: JSON.stringify({
          asset_id: Number(recAssetId),
          condition_at_recommendation: recCondition,
          damage_details: recDamage.trim(),
          reason_for_condemnation: recReason.trim(),
          estimated_weight_kg: Number(recWeight || 2),
        }),
      });
      setShowRecommendModal(false);
      setRecDamage('');
      setRecReason('');
      loadData();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleApprove = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!showApproveModal) return;
    try {
      await apiRequest(`/ewaste/${showApproveModal.id}/approve`, {
        method: 'PUT',
        body: JSON.stringify({ approval_notes: apNotes.trim() }),
      });
      setShowApproveModal(null);
      loadData();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleDispatch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!showDispatchModal) return;
    try {
      await apiRequest(`/ewaste/${showDispatchModal.id}/dispatch`, {
        method: 'PUT',
        body: JSON.stringify({
          recycler_name: dpRecycler.trim() || 'KSPCB Authorized E-Waste Recycler',
          recycler_license_no: dpLicense.trim() || 'KSPCB/CPCB/EW-2026/8492',
          gate_pass_number: dpGatePass.trim() || undefined,
          salvage_value: Number(dpSalvage || 0),
          dispatch_date: dpDate || undefined,
        }),
      });
      setShowDispatchModal(null);
      setDpGatePass('');
      setDpShowDetails(false);
      loadData();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const openCertificate = async (id: number) => {
    try {
      const data = await apiRequest<any>(`/ewaste/${id}/certificate`);
      setCertData(data);
    } catch (err: any) {
      alert(err.message);
    }
  };

  return (
    <div className="space-y-5">
      <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-navy-900">E-Waste & Condemnation Management</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Track and manage damaged equipment disposal: Recommendation → Principal Approval → Certified Recycler Dispatch (history preserved).
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={loadData} className="flex items-center space-x-1.5 px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold">
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
          {canRecommend && (
            <button onClick={() => setShowRecommendModal(true)} className="flex items-center space-x-1.5 px-4 py-2 bg-rose-600 hover:bg-rose-700 text-white rounded-xl text-xs font-semibold">
              <Plus className="h-4 w-4" />
              <span>Recommend Equipment for E-Waste</span>
            </button>
          )}
        </div>
      </div>

      {summary && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="bg-white p-4 rounded-xl border border-slate-200">
            <div className="text-[11px] text-slate-500">Total E-Waste Records</div>
            <div className="text-2xl font-bold text-navy-900">{summary.total_items}</div>
          </div>
          <div className="bg-amber-50 p-4 rounded-xl border border-amber-200">
            <div className="text-[11px] text-amber-800">Pending Principal Approval</div>
            <div className="text-2xl font-bold text-amber-800">{summary.pending_approval}</div>
          </div>
          <div className="bg-emerald-50 p-4 rounded-xl border border-emerald-200">
            <div className="text-[11px] text-emerald-800">Approved Condemnations</div>
            <div className="text-2xl font-bold text-emerald-800">{summary.approved_count}</div>
          </div>
          <div className="bg-blue-50 p-4 rounded-xl border border-blue-200">
            <div className="text-[11px] text-blue-800">Dispatched / Salvage</div>
            <div className="text-xl font-bold text-blue-900">{summary.dispatched_count} ({summary.total_weight_kg} kg)</div>
          </div>
        </div>
      )}

      <div className="bg-white p-3.5 rounded-xl border border-slate-200 flex items-center justify-between text-xs gap-3 flex-wrap">
        <span className="font-semibold text-slate-700 flex items-center space-x-1.5">
          <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0" />
          <span>Approval is strictly restricted to the Principal Dashboard. Server can edit record details, dispatch approved items, and view certificates.</span>
        </span>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="px-3 py-1.5 border border-slate-300 rounded-xl bg-white">
          <option value="">All E-Waste Stages</option>
          <option value="Recommended for E-Waste">Recommended for E-Waste</option>
          <option value="Awaiting Principal Approval">Awaiting Principal Approval</option>
          <option value="Approved for Condemnation">Approved for Condemnation</option>
          <option value="Dispatched to Recycler">Dispatched to Recycler</option>
          <option value="Rejected">Rejected</option>
        </select>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
        {items.length === 0 ? (
          <div className="p-10 text-center text-xs text-slate-500">No e-waste records found.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                  <th className="py-3 px-4">Batch #</th>
                  <th className="py-3 px-4">Equipment & Location</th>
                  <th className="py-3 px-4">Condition & Defects</th>
                  <th className="py-3 px-4">Reason & Damage</th>
                  <th className="py-3 px-4">Recommended / Approved</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Workflow Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((it) => (
                  <tr key={it.id} className="hover:bg-slate-50">
                    <td className="py-3 px-4 font-mono font-bold text-navy-900">
                      {it.batch_number}
                      <div className="text-[10px] font-sans text-slate-400">{it.estimated_weight_kg} kg</div>
                    </td>
                    <td className="py-3 px-4">
                      <div className="font-bold text-slate-900">{it.item_name}</div>
                      <div className="text-[10px] text-slate-500">{it.asset_custom_id || 'Manual'} • {it.lab_name || `Lab ${it.lab_id || ''}`}</div>
                    </td>
                    <td className="py-3 px-4">
                      <div className="font-semibold text-slate-800">{it.asset_condition || it.condition_at_recommendation || 'E-Waste'}</div>
                      <div className="flex items-center gap-1.5 mt-0.5">
                        <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${(it.defect_count ?? 0) >= 3 ? 'bg-rose-100 text-rose-800' : 'bg-slate-100 text-slate-700'}`}>
                          Defects: {it.defect_count ?? 0}
                        </span>
                        {it.defect_history && it.defect_history.length > 0 && (
                          <button
                            onClick={() => setDefectHistoryItem(it)}
                            className="text-[10px] text-cyan-700 hover:underline font-semibold"
                          >
                            View History ({it.defect_history.length})
                          </button>
                        )}
                      </div>
                    </td>
                    <td className="py-3 px-4 max-w-xs">
                      <div className="text-slate-800">{it.reason_for_condemnation}</div>
                      {it.damage_details && <div className="text-[10px] text-slate-500">{it.damage_details}</div>}
                    </td>
                    <td className="py-3 px-4 text-[11px]">
                      <div>Rec: <strong>{it.recommended_by_name || 'Auto'}</strong></div>
                      {it.approved_by_name && <div>Approved: <strong>{it.approved_by_name}</strong></div>}
                    </td>
                    <td className="py-3 px-4">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${it.status.includes('Approved') || it.status.includes('Dispatched') ? 'bg-emerald-100 text-emerald-800' : it.status === 'Rejected' ? 'bg-rose-100 text-rose-800' : 'bg-amber-100 text-amber-800'}`}>
                        {it.status}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-right space-x-1.5 whitespace-nowrap">
                      {canApprove && ['Awaiting Principal Approval', 'Awaiting Store Review', 'Recommended for E-Waste', 'Identified'].includes(it.status) && (
                        <button onClick={() => setShowApproveModal(it)} className="px-2.5 py-1 bg-indigo-700 hover:bg-indigo-800 text-white rounded-lg text-[11px] font-semibold">
                          <ShieldCheck className="h-3 w-3 inline mr-1" />Approve
                        </button>
                      )}
                      {canDispatch && it.status === 'Approved for Condemnation' && (
                        <button
                          onClick={() => {
                            setDpDate(new Date().toISOString().slice(0, 10));
                            setDpShowDetails(false);
                            setShowDispatchModal(it);
                          }}
                          className="px-2.5 py-1 bg-emerald-700 hover:bg-emerald-800 text-white rounded-lg text-[11px] font-semibold"
                        >
                          <Truck className="h-3 w-3 inline mr-1" />Dispatch
                        </button>
                      )}
                      {canRecommend && !['Approved for Condemnation', 'Dispatched to Recycler', 'Recycled & Destroyed'].includes(it.status) && (
                        <button
                          onClick={() => {
                            setEditingItem(it);
                            setEdName(it.item_name || '');
                            setEdWeight(String(it.estimated_weight_kg || 2));
                            setEdDamage(it.damage_details || '');
                            setEdReason(it.reason_for_condemnation || '');
                            setEdCondition(it.condition_at_recommendation || 'Beyond Repair');
                          }}
                          className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 border border-slate-300 rounded-lg text-[11px] font-semibold"
                        >
                          <Edit2 className="h-3 w-3 inline mr-1" />Edit
                        </button>
                      )}
                      <button onClick={() => openCertificate(it.id)} className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 rounded-lg text-[11px] font-medium">
                        <FileText className="h-3 w-3 inline mr-1" />Certificate
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* RECOMMEND MODAL */}
      {showRecommendModal && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full overflow-hidden border border-slate-200">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <h3 className="font-semibold text-sm">Recommend Equipment for E-Waste</h3>
              <button onClick={() => setShowRecommendModal(false)}><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleRecommend} className="p-5 space-y-3 text-xs">
              <div>
                <label className="block font-semibold mb-1">Select Equipment *</label>
                <select required value={recAssetId} onChange={(e) => setRecAssetId(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                  <option value="">-- Choose Equipment --</option>
                  {assets.map(a => <option key={a.id} value={a.id}>{a.asset_id} - {a.name}</option>)}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block font-semibold mb-1">Condition *</label>
                  <select value={recCondition} onChange={(e) => setRecCondition(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                    <option value="Beyond Repair">Beyond Repair</option>
                    <option value="Recommended for E-Waste">Recommended for E-Waste</option>
                  </select>
                </div>
                <div>
                  <label className="block font-semibold mb-1">Est. Weight (kg)</label>
                  <input type="number" step="0.5" min="0.5" value={recWeight} onChange={(e) => setRecWeight(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
              </div>
              <textarea rows={2} required placeholder="Physical Damage / Inspection Details *" value={recDamage} onChange={(e) => setRecDamage(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              <textarea rows={2} required placeholder="Reason for Recommending E-Waste Disposal *" value={recReason} onChange={(e) => setRecReason(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowRecommendModal(false)} className="px-4 py-2 bg-slate-100 rounded-xl font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-rose-600 text-white rounded-xl font-semibold">Submit Recommendation</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* APPROVE MODAL (Principal / Admin ONLY) */}
      {showApproveModal && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full overflow-hidden border border-slate-200">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <h3 className="font-semibold text-sm">Principal Approval: {showApproveModal.batch_number}</h3>
              <button onClick={() => setShowApproveModal(null)}><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleApprove} className="p-5 space-y-3 text-xs">
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                <div className="font-bold text-slate-900">{showApproveModal.item_name}</div>
                <div className="text-slate-500">{showApproveModal.lab_name} • {showApproveModal.estimated_weight_kg} kg</div>
              </div>
              <textarea rows={3} required value={apNotes} onChange={(e) => setApNotes(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowApproveModal(null)} className="px-4 py-2 bg-slate-100 rounded-xl font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-indigo-700 hover:bg-indigo-800 text-white rounded-xl font-semibold">Confirm Approval</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* REDESIGNED DISPATCH TO RECYCLER MODAL */}
      {showDispatchModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/75 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="w-full max-w-md rounded-2xl border border-cyan-500/30 bg-[#0b152a] text-white shadow-2xl overflow-hidden">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800">
              <div className="flex items-center gap-2.5">
                <Truck className="h-5 w-5 text-sky-400" />
                <h3 className="font-semibold text-base tracking-tight">Dispatch to Recycler</h3>
              </div>
              <button
                onClick={() => setShowDispatchModal(null)}
                className="text-slate-400 hover:text-white transition-colors"
                aria-label="Close dispatch modal"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleDispatch} className="p-6 space-y-5">
              <div className="text-center space-y-2.5">
                <div className="mx-auto h-14 w-14 rounded-full bg-emerald-500/15 border border-emerald-400/40 flex items-center justify-center shadow-[0_0_24px_rgba(16,185,129,0.25)]">
                  <CheckCircle2 className="h-8 w-8 text-emerald-400" />
                </div>
                <div className="text-lg font-bold text-white">Confirm Dispatch?</div>
                <p className="text-xs text-slate-300 max-w-xs mx-auto leading-relaxed">
                  This item (<span className="text-cyan-300 font-semibold">{showDispatchModal.batch_number}</span>) will be marked as dispatched to the certified recycler.
                </p>
              </div>

              <div className="space-y-1.5">
                <label className="block text-xs font-medium text-slate-300">Dispatch Date</label>
                <input
                  type="date"
                  required
                  value={dpDate}
                  onChange={(e) => setDpDate(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#0f1d38] border border-slate-700 text-white text-sm focus:outline-none focus:border-emerald-400"
                />
              </div>

              <div>
                <button
                  type="button"
                  onClick={() => setDpShowDetails((v) => !v)}
                  className="text-[11px] font-medium text-sky-400 hover:text-sky-300"
                >
                  {dpShowDetails ? '− Hide recycler & gate pass details' : '+ Optional: Edit recycler / gate pass / salvage'}
                </button>
                {dpShowDetails && (
                  <div className="mt-3 space-y-2.5 text-xs">
                    <input
                      type="text"
                      placeholder="Recycler Name"
                      value={dpRecycler}
                      onChange={(e) => setDpRecycler(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl bg-[#0f1d38] border border-slate-700 text-white placeholder-slate-400"
                    />
                    <input
                      type="text"
                      placeholder="License Number"
                      value={dpLicense}
                      onChange={(e) => setDpLicense(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl bg-[#0f1d38] border border-slate-700 text-white placeholder-slate-400"
                    />
                    <div className="grid grid-cols-2 gap-2.5">
                      <input
                        type="text"
                        placeholder="Gate Pass # (auto)"
                        value={dpGatePass}
                        onChange={(e) => setDpGatePass(e.target.value)}
                        className="w-full px-3 py-2 rounded-xl bg-[#0f1d38] border border-slate-700 text-white placeholder-slate-400"
                      />
                      <input
                        type="number"
                        min="0"
                        placeholder="Salvage Value (₹)"
                        value={dpSalvage}
                        onChange={(e) => setDpSalvage(e.target.value)}
                        className="w-full px-3 py-2 rounded-xl bg-[#0f1d38] border border-slate-700 text-white placeholder-slate-400"
                      />
                    </div>
                  </div>
                )}
              </div>

              <div className="flex items-center justify-center gap-3 pt-1">
                <button
                  type="button"
                  onClick={() => setShowDispatchModal(null)}
                  className="px-5 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-600 text-slate-100 text-xs font-semibold transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-6 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-bold flex items-center gap-1.5 shadow-lg shadow-emerald-500/20 transition-colors"
                >
                  <Truck className="h-4 w-4" />
                  <span>Dispatch</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* EDIT E-WASTE MODAL (Status is Read-Only — Approval Not Editable in Server) */}
      {editingItem && (
        <div className="fixed inset-0 z-50 bg-slate-950/75 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-[#0b152a] text-white rounded-2xl max-w-md w-full overflow-hidden border border-cyan-500/30 shadow-2xl">
            <div className="px-5 py-4 border-b border-slate-800 flex justify-between items-center">
              <div className="flex items-center gap-2">
                <Edit2 className="h-4 w-4 text-sky-400" />
                <h3 className="font-semibold text-sm">Edit E-Waste Record</h3>
              </div>
              <button onClick={() => setEditingItem(null)} className="text-slate-400 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleSaveEdit} className="p-5 space-y-3.5 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-medium text-slate-300 mb-1">Equipment Name *</label>
                  <input type="text" required value={edName} onChange={(e) => setEdName(e.target.value)} className="w-full px-3 py-2 bg-[#0f1d38] border border-slate-700 rounded-xl text-white" />
                </div>
                <div>
                  <label className="block font-medium text-slate-300 mb-1">Location</label>
                  <input type="text" readOnly value={editingItem.lab_name || `Lab ${editingItem.lab_id || ''}`} className="w-full px-3 py-2 bg-[#0f1d38]/60 border border-slate-700 rounded-xl text-slate-300 cursor-not-allowed" />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-medium text-slate-300 mb-1">Condition</label>
                  <select value={edCondition} onChange={(e) => setEdCondition(e.target.value)} className="w-full px-3 py-2 bg-[#0f1d38] border border-slate-700 rounded-xl text-white">
                    <option value="Beyond Repair">Beyond Repair</option>
                    <option value="Recommended for E-Waste">Recommended for E-Waste</option>
                    <option value="Not Working">Not Working</option>
                  </select>
                </div>
                <div>
                  <label className="block font-medium text-slate-300 mb-1">Est. Weight (kg)</label>
                  <input type="number" step="0.1" min="0.1" value={edWeight} onChange={(e) => setEdWeight(e.target.value)} className="w-full px-3 py-2 bg-[#0f1d38] border border-slate-700 rounded-xl text-white" />
                </div>
              </div>
              <div>
                <label className="block font-medium text-slate-300 mb-1">Damage Details *</label>
                <input type="text" required value={edDamage} onChange={(e) => setEdDamage(e.target.value)} className="w-full px-3 py-2 bg-[#0f1d38] border border-slate-700 rounded-xl text-white" />
              </div>
              <div>
                <label className="block font-medium text-slate-300 mb-1">Reason for Condemnation *</label>
                <textarea rows={2} required value={edReason} onChange={(e) => setEdReason(e.target.value)} className="w-full px-3 py-2 bg-[#0f1d38] border border-slate-700 rounded-xl text-white" />
              </div>
              <div className="grid grid-cols-2 gap-3 items-end">
                <div>
                  <label className="block font-medium text-slate-300 mb-1">Recommended By</label>
                  <input type="text" readOnly value={editingItem.recommended_by_name || 'Auto'} className="w-full px-3 py-2 bg-[#0f1d38]/60 border border-slate-700 rounded-xl text-slate-300 cursor-not-allowed" />
                </div>
                <div>
                  <label className="block font-medium text-slate-300 mb-1">Approval Status (Locked)</label>
                  <div className="w-full px-3 py-2 rounded-xl border border-amber-500/40 bg-amber-500/10 text-amber-300 font-semibold truncate">
                    {editingItem.status}
                  </div>
                </div>
              </div>
              <div className="text-[10px] text-slate-400">
                Approval status can only be changed from the <strong className="text-slate-200">Principal Dashboard</strong>.
              </div>
              <div className="flex justify-end gap-2 pt-1">
                <button type="button" onClick={() => setEditingItem(null)} className="px-4 py-2 bg-slate-800 hover:bg-slate-700 border border-slate-600 rounded-xl font-semibold text-slate-100">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-sky-500 hover:bg-sky-400 text-slate-950 rounded-xl font-bold">Save Changes</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* DEFECT HISTORY MODAL */}
      {defectHistoryItem && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full overflow-hidden border border-slate-200">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <div>
                <h3 className="font-semibold text-sm">Equipment Defect History: {defectHistoryItem.item_name}</h3>
                <span className="text-[10px] text-slate-300 font-mono">{defectHistoryItem.asset_custom_id || defectHistoryItem.batch_number}</span>
              </div>
              <button onClick={() => setDefectHistoryItem(null)}><X className="h-5 w-5" /></button>
            </div>
            <div className="p-5 space-y-2.5 text-xs max-h-[70vh] overflow-y-auto">
              {(defectHistoryItem.defect_history || []).map((dh: any) => (
                <div key={dh.id || dh.fault_id} className="p-3 bg-slate-50 border border-slate-200 rounded-xl space-y-1">
                  <div className="flex justify-between font-bold text-navy-900">
                    <span>Defect #{dh.defect_occurrence_number}: {dh.report_number} — {dh.title}</span>
                    <span className="text-[10px] text-slate-500">{(dh.created_at || dh.reported_at) ? new Date(dh.created_at || dh.reported_at).toLocaleDateString() : ''}</span>
                  </div>
                  <div className="text-slate-700">{dh.status}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* REDESIGNED E-WASTE DISPOSAL CERTIFICATE MODAL */}
      {certData && (
        <div className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="max-w-2xl w-full space-y-3">
            <div className="bg-white rounded-2xl border-4 border-sky-400 shadow-2xl p-6 sm:p-8 text-slate-900">
              {/* Header */}
              <div className="flex items-start justify-between gap-4 pb-4 border-b border-slate-200">
                <div className="flex items-center gap-2.5">
                  <div className="h-9 w-9 rounded-lg bg-blue-600 text-white flex items-center justify-center shrink-0">
                    <Box className="h-5 w-5" />
                  </div>
                  <div className="leading-tight">
                    <div className="font-extrabold text-sm sm:text-base text-slate-900">SMVITM Bantakal</div>
                    <div className="text-[10px] text-slate-500">{certData.department || 'Dept. of AI & DS'}</div>
                  </div>
                </div>
                <div className="text-right text-[11px] text-slate-600 font-medium">
                  Certificate No: <span className="font-bold text-slate-900">{certData.batch_number || certData.certificate_id}</span>
                </div>
              </div>

              {/* Title */}
              <div className="text-center py-5">
                <h3 className="text-xl sm:text-2xl font-extrabold tracking-wide text-slate-900 border-b-2 border-slate-200 inline-block pb-2 px-4">
                  E-WASTE DISPOSAL CERTIFICATE
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 max-w-lg mx-auto mt-4 leading-relaxed">
                  This is to certify that the equipment mentioned below has been officially disposed of as e-waste in accordance with institutional policies and environmental guidelines.
                </p>
              </div>

              {/* Table */}
              <div className="overflow-x-auto my-4">
                <table className="w-full text-center text-xs border-collapse border border-slate-300">
                  <thead>
                    <tr className="bg-slate-100 text-slate-700 font-bold">
                      <th className="py-2.5 px-3 border border-slate-300">Equipment Name</th>
                      <th className="py-2.5 px-3 border border-slate-300">Location</th>
                      <th className="py-2.5 px-3 border border-slate-300">Dispatch Date</th>
                      <th className="py-2.5 px-3 border border-slate-300">Handled By</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr className="bg-white text-slate-800 font-medium">
                      <td className="py-3 px-3 border border-slate-300">{certData.item_name}</td>
                      <td className="py-3 px-3 border border-slate-300">{certData.location || certData.asset_custom_id || 'SMVITM Lab'}</td>
                      <td className="py-3 px-3 border border-slate-300">{certData.disposal?.disposal_date || 'Pending'}</td>
                      <td className="py-3 px-3 border border-slate-300">{certData.disposal?.recycler_name || 'Recycler Partner'}</td>
                    </tr>
                  </tbody>
                </table>
              </div>

              {/* Footer */}
              <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 pt-6">
                <div className="flex items-center gap-2 text-emerald-700 font-semibold text-xs">
                  <Recycle className="h-7 w-7 text-emerald-600 shrink-0" />
                  <span>Go Green • Reduce E-Waste • Protect Environment</span>
                </div>
                <div className="text-center sm:text-right">
                  <div className="w-40 border-b border-slate-400 mb-1 sm:ml-auto" />
                  <div className="text-[11px] font-bold text-slate-800">Authorized Signatory</div>
                  <div className="text-[10px] text-slate-500">{certData.approval?.approved_by || 'Principal, SMVITM'}</div>
                </div>
              </div>
            </div>

            <div className="flex justify-end gap-2 print:hidden">
              <button
                onClick={() => window.print()}
                className="px-4 py-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 text-xs font-bold flex items-center gap-1.5"
              >
                <Printer className="h-4 w-4" />
                <span>Print Certificate</span>
              </button>
              <button
                onClick={() => setCertData(null)}
                className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-600 text-white text-xs font-semibold"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
