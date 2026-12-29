import React, { useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../services/api';
import { Monitor, Plus, QrCode, History, ArrowLeftRight, AlertTriangle, RefreshCw, Wrench, Edit3 } from 'lucide-react';
import { HodComputerSetsView } from '../components/HodComputerSetsView';

export const ComputerSetsPage: React.FC = () => {
  const { user } = useAuth();
  const canManage = ['ADMIN', 'SERVER', 'LAB_INSTRUCTOR'].includes(user?.role || '');

  const [sets, setSets] = useState<any[]>([]);
  const [labs, setLabs] = useState<any[]>([]);
  const [unassigned, setUnassigned] = useState<any[]>([]);
  const [analytics, setAnalytics] = useState<any>(null);
  const [search, setSearch] = useState('');
  const [labFilter, setLabFilter] = useState('');
  const [loading, setLoading] = useState(true);

  // Create Set Modal
  const [showCreate, setShowCreate] = useState(false);
  const [newSetCode, setNewSetCode] = useState('');
  const [newSetName, setNewSetName] = useState('');
  const [newSetLabId, setNewSetLabId] = useState('');
  const [newSetLocation, setNewSetLocation] = useState('Row 1, Seat 1');

  // QR Modal
  const [qrModal, setQrModal] = useState<any>(null);

  // History Modal
  const [historyModal, setHistoryModal] = useState<any>(null);

  // Damage & Replace Modal
  const [replaceModal, setReplaceModal] = useState<{ set: any; comp: any } | null>(null);
  const [damageReason, setDamageReason] = useState('Hardware failure');
  const [damageDesc, setDamageDesc] = useState('');
  const [damagedCondition, setDamagedCondition] = useState('Damaged');
  const [repSource, setRepSource] = useState('Newly Purchased');
  const [repCompId, setRepCompId] = useState('');
  const [repNewName, setRepNewName] = useState('');

  // Transfer Modal
  const [transferModal, setTransferModal] = useState<any>(null);
  const [targetSetId, setTargetSetId] = useState('');
  const [transferReason, setTransferReason] = useState('');

  // Edit Computer Set Modal
  const [editSetModal, setEditSetModal] = useState<any>(null);
  const [editSetName, setEditSetName] = useState('');
  const [editSetLabId, setEditSetLabId] = useState('');
  const [editSetLocation, setEditSetLocation] = useState('');
  const [editSetCond, setEditSetCond] = useState('Working');

  // Edit Component Modal
  const [editCompModal, setEditCompModal] = useState<any>(null);
  const [editCompName, setEditCompName] = useState('');
  const [editCompRole, setEditCompRole] = useState('');
  const [editCompBrand, setEditCompBrand] = useState('');
  const [editCompModel, setEditCompModel] = useState('');
  const [editCompSerial, setEditCompSerial] = useState('');
  const [editCompCond, setEditCompCond] = useState('Working');
  const [editCompSource, setEditCompSource] = useState('Newly Purchased');

  const loadAll = async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (labFilter) qs.set('lab_id', labFilter);
      if (search.trim()) qs.set('search', search.trim());
      const [sRes, lRes, uRes, aRes] = await Promise.all([
        apiRequest<any[]>(`/computer-sets${qs.toString() ? `?${qs.toString()}` : ''}`),
        apiRequest<any[]>('/labs').catch(() => []),
        apiRequest<any[]>('/computer-sets/unassigned-components').catch(() => []),
        apiRequest<any>('/computer-sets/analytics').catch(() => null),
      ]);
      setSets(sRes || []);
      setLabs(lRes || []);
      setUnassigned(uRes || []);
      setAnalytics(aRes);
      if (!newSetLabId && lRes?.length) setNewSetLabId(String(lRes[0].id));
    } catch (err) {
      console.error('Failed to load computer sets:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [labFilter]);

  const handleCreateSet = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/computer-sets', {
        method: 'POST',
        body: JSON.stringify({
          set_code: newSetCode.trim() || undefined,
          set_name: newSetName.trim(),
          lab_id: Number(newSetLabId),
          location_in_lab: newSetLocation.trim(),
          components: [
            { component_role: 'CPU', name: `${newSetName.trim()} CPU`, acquisition_source: 'Newly Purchased' },
            { component_role: 'Monitor', name: `${newSetName.trim()} Monitor`, acquisition_source: 'Newly Purchased' },
            { component_role: 'Keyboard', name: `${newSetName.trim()} Keyboard`, acquisition_source: 'Newly Purchased' },
            { component_role: 'Mouse', name: `${newSetName.trim()} Mouse`, acquisition_source: 'Newly Purchased' },
            { component_role: 'Power Cable', name: `${newSetName.trim()} Power Cable`, acquisition_source: 'Newly Purchased' },
          ],
        }),
      });
      setShowCreate(false);
      setNewSetCode('');
      setNewSetName('');
      await loadAll();
    } catch (err: any) {
      alert(err.message || 'Failed to create computer set');
    }
  };

  const handleShowQr = async (setId: number) => {
    try {
      const res = await apiRequest<any>(`/computer-sets/${setId}/qr`);
      setQrModal(res);
    } catch (err: any) {
      alert(err.message || 'Failed to load QR code');
    }
  };

  const handleShowHistory = async (compId: number) => {
    try {
      const res = await apiRequest<any>(`/computer-sets/components/${compId}/history`);
      setHistoryModal(res);
    } catch (err: any) {
      alert(err.message || 'Failed to load component history');
    }
  };

  const handleDamageAndReplace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!replaceModal) return;
    try {
      await apiRequest('/computer-sets/components/damage-and-replace', {
        method: 'POST',
        body: JSON.stringify({
          computer_set_id: replaceModal.set.id,
          damaged_component_id: replaceModal.comp.id,
          damage_reason: damageReason,
          damage_description: damageDesc.trim() || damageReason,
          new_damaged_condition: damagedCondition,
          replacement_source: repSource,
          replacement_component_id: repCompId ? Number(repCompId) : undefined,
          new_component_name: !repCompId ? repNewName.trim() : undefined,
        }),
      });
      setReplaceModal(null);
      setDamageDesc('');
      setRepCompId('');
      setRepNewName('');
      await loadAll();
    } catch (err: any) {
      alert(err.message || 'Failed to replace component');
    }
  };

  const handleTransfer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!transferModal) return;
    try {
      await apiRequest('/computer-sets/components/assign-or-transfer', {
        method: 'POST',
        body: JSON.stringify({
          component_id: transferModal.id,
          target_set_id: targetSetId ? Number(targetSetId) : null,
          reason: transferReason.trim() || 'Component reassignment',
        }),
      });
      setTransferModal(null);
      setTargetSetId('');
      setTransferReason('');
      await loadAll();
    } catch (err: any) {
      alert(err.message || 'Transfer failed');
    }
  };

  if (user?.role === 'HOD') {
    return <HodComputerSetsView sets={sets} labs={labs} loading={loading} />;
  }

  return (
    <div className="space-y-5">
      <div className="bg-white p-5 rounded-2xl border border-slate-200 flex flex-col lg:flex-row justify-between items-start lg:items-center gap-4">
        <div className="flex items-start space-x-3">
          <div className="p-2.5 bg-indigo-950 rounded-xl border border-indigo-500/40 text-indigo-300">
            <Monitor className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-slate-900">Computer Sets &amp; Component-Level Management</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Category: <strong>IT and Computing Assets → Computer Sets</strong>. Every component has a unique ID, separate condition vs. acquisition source, and immutable history.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {canManage && (
            <button onClick={() => setShowCreate(true)} className="px-3.5 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-xl text-xs font-bold flex items-center gap-1.5">
              <Plus className="h-3.5 w-3.5" />
              <span>New Computer Set</span>
            </button>
          )}
          <button onClick={loadAll} className="px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold flex items-center gap-1">
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Analytics KPIs */}
      {analytics && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div className="bg-white p-3.5 rounded-xl border border-slate-200">
            <span className="text-[11px] text-slate-500 block">Total Computer Sets</span>
            <span className="text-xl font-bold text-slate-900">{analytics.total_computer_sets}</span>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-slate-200">
            <span className="text-[11px] text-slate-500 block">Tracked Components</span>
            <span className="text-xl font-bold text-indigo-600">{analytics.total_components}</span>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-slate-200">
            <span className="text-[11px] text-amber-700 block">Under Repair</span>
            <span className="text-xl font-bold text-amber-600">{analytics.components_under_repair}</span>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-slate-200">
            <span className="text-[11px] text-emerald-700 block">Recorded Repair Cost</span>
            <span className="text-xl font-bold text-emerald-600">₹{analytics.total_repair_expense_inr}</span>
          </div>
        </div>
      )}

      {/* Search & Filter */}
      <div className="flex flex-wrap gap-2 text-xs">
        <input
          type="text"
          placeholder="Search Set ID, name, or seat location..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && loadAll()}
          className="px-3 py-2 border border-slate-300 rounded-xl bg-white w-64"
        />
        <select value={labFilter} onChange={(e) => setLabFilter(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-xl bg-white">
          <option value="">All Laboratories</option>
          {labs.map((l) => (
            <option key={l.id} value={String(l.id)}>{l.name}</option>
          ))}
        </select>
        <button onClick={loadAll} className="px-3 py-2 bg-slate-100 rounded-xl font-semibold text-slate-700">Apply</button>
      </div>

      {/* Computer Sets List */}
      <div className="space-y-4">
        {sets.length === 0 ? (
          <div className="bg-white p-8 rounded-2xl border border-slate-200 text-center text-xs text-slate-500">
            No Computer Sets registered yet. Click &quot;New Computer Set&quot; to create one with CPU, Monitor, Keyboard, Mouse, and Power Cable.
          </div>
        ) : (
          sets.map((cs) => (
            <div key={cs.id} className="bg-white p-5 rounded-2xl border border-slate-200 space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-bold text-sm text-slate-900">{cs.set_code}</span>
                    <span className="text-sm font-semibold text-slate-800">{cs.set_name}</span>
                    <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700">{cs.status}</span>
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5">
                    {cs.lab_name} · {cs.location_in_lab || 'Location not set'} · QR: <span className="font-mono">{cs.qr_code}</span>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  {canManage && (
                    <button
                      onClick={() => {
                        setEditSetModal(cs);
                        setEditSetName(cs.set_name);
                        setEditSetLabId(String(cs.lab_id));
                        setEditSetLocation(cs.location_in_lab || '');
                        setEditSetCond(cs.condition || 'Working');
                      }}
                      className="px-3 py-1.5 rounded-xl border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50 flex items-center gap-1"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                      <span>Edit Set</span>
                    </button>
                  )}
                  <button
                    onClick={() => handleShowQr(cs.id)}
                    className="px-3 py-1.5 rounded-xl border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50 flex items-center gap-1"
                  >
                    <QrCode className="h-3.5 w-3.5" />
                    <span>View Set QR</span>
                  </button>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left border-collapse">
                  <thead>
                    <tr className="bg-slate-50 border-y border-slate-200 text-slate-600">
                      <th className="py-2 px-3">Component ID</th>
                      <th className="py-2 px-3">Role / Name</th>
                      <th className="py-2 px-3">Condition</th>
                      <th className="py-2 px-3">Acquisition Source</th>
                      <th className="py-2 px-3">Defects</th>
                      <th className="py-2 px-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(cs.components || []).map((c: any) => (
                      <tr key={c.id}>
                        <td className="py-2 px-3 font-mono font-bold text-slate-900">{c.component_code}</td>
                        <td className="py-2 px-3">
                          <span className="font-semibold text-slate-800">{c.component_role}</span> — {c.name}
                        </td>
                        <td className="py-2 px-3">
                          <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${c.condition === 'Working' ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'}`}>
                            {c.condition}
                          </span>
                        </td>
                        <td className="py-2 px-3 text-slate-600">{c.acquisition_source}</td>
                        <td className="py-2 px-3 font-semibold">{c.defect_count || 0}</td>
                        <td className="py-2 px-3 text-right space-x-1.5 whitespace-nowrap">
                          <button onClick={() => handleShowHistory(c.id)} className="px-2 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold inline-flex items-center gap-1">
                            <History className="h-3 w-3" /> History
                          </button>
                          {canManage && (
                            <>
                              <button
                                onClick={() => {
                                  setEditCompModal(c);
                                  setEditCompName(c.name);
                                  setEditCompRole(c.component_role || 'Accessory');
                                  setEditCompBrand(c.brand || '');
                                  setEditCompModel(c.model || '');
                                  setEditCompSerial(c.serial_number || '');
                                  setEditCompCond(c.condition || 'Working');
                                  setEditCompSource(c.acquisition_source || 'Existing College Inventory');
                                }}
                                className="px-2 py-1 rounded-lg bg-cyan-50 hover:bg-cyan-100 text-cyan-800 font-semibold inline-flex items-center gap-1"
                              >
                                <Edit3 className="h-3 w-3" /> Edit
                              </button>
                              <button onClick={() => setTransferModal(c)} className="px-2 py-1 rounded-lg bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-semibold inline-flex items-center gap-1">
                                <ArrowLeftRight className="h-3 w-3" /> Transfer
                              </button>
                              <button onClick={() => setReplaceModal({ set: cs, comp: c })} className="px-2 py-1 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 font-semibold inline-flex items-center gap-1">
                                <Wrench className="h-3 w-3" /> Damage / Replace
                              </button>
                            </>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))
        )}
      </div>

      {/* Create Computer Set Modal */}
      {showCreate && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <form onSubmit={handleCreateSet} className="bg-white rounded-2xl border border-slate-200 p-5 w-full max-w-md space-y-3 text-xs">
            <h3 className="text-sm font-bold text-slate-900">Create Computer Set</h3>
            <input type="text" placeholder="Set ID (leave blank for auto CS-xxx)" value={newSetCode} onChange={(e) => setNewSetCode(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl font-mono" />
            <input type="text" required placeholder="Set Name (e.g., Computer Set 001)" value={newSetName} onChange={(e) => setNewSetName(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
            <select required value={newSetLabId} onChange={(e) => setNewSetLabId(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl bg-white">
              {labs.map((l) => <option key={l.id} value={String(l.id)}>{l.name}</option>)}
            </select>
            <input type="text" placeholder="Row & Seat (e.g., Row 1, Seat 4)" value={newSetLocation} onChange={(e) => setNewSetLocation(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
            <p className="text-[11px] text-slate-500">Automatically creates CPU, Monitor, Keyboard, Mouse, and Power Cable linked to this Computer Set.</p>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setShowCreate(false)} className="px-3 py-2 rounded-xl border border-slate-300">Cancel</button>
              <button type="submit" className="px-3 py-2 rounded-xl bg-navy-900 text-white font-bold">Create Set</button>
            </div>
          </form>
        </div>
      )}

      {/* QR Modal */}
      {qrModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4" onClick={() => setQrModal(null)}>
          <div className="bg-white rounded-2xl p-5 text-center space-y-3 max-w-xs w-full" onClick={(e) => e.stopPropagation()}>
            <h3 className="text-sm font-bold text-slate-900">{qrModal.set_code} ({qrModal.qr_code})</h3>
            <img src={qrModal.qr_image_base64} alt={qrModal.set_code} className="mx-auto w-48 h-48 border rounded-xl" />
            <button onClick={() => setQrModal(null)} className="px-4 py-1.5 rounded-xl bg-navy-900 text-white text-xs font-bold">Close</button>
          </div>
        </div>
      )}

      {/* History Modal */}
      {historyModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4" onClick={() => setHistoryModal(null)}>
          <div className="bg-white rounded-2xl p-5 max-w-lg w-full max-h-[80vh] overflow-y-auto space-y-3 text-xs" onClick={(e) => e.stopPropagation()}>
            <h3 className="text-sm font-bold text-slate-900">History: {historyModal.component.component_code} — {historyModal.component.name}</h3>
            <div className="space-y-2">
              {(historyModal.events || []).map((ev: any) => (
                <div key={ev.id} className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="font-bold text-slate-900">{ev.event_type} · {new Date(ev.created_at).toLocaleString()}</div>
                  <div className="text-slate-600">{ev.from_set_code || 'Store'} → {ev.to_set_code || 'Unassigned'} · Source: {ev.acquisition_source || '—'}</div>
                  <div className="text-slate-700">{ev.reason}</div>
                </div>
              ))}
            </div>
            <button onClick={() => setHistoryModal(null)} className="px-4 py-1.5 rounded-xl bg-navy-900 text-white font-bold">Close</button>
          </div>
        </div>
      )}

      {/* Damage & Replace Modal */}
      {replaceModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <form onSubmit={handleDamageAndReplace} className="bg-white rounded-2xl border border-slate-200 p-5 w-full max-w-md space-y-3 text-xs">
            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
              <AlertTriangle className="h-4 w-4 text-rose-600" />
              Report Damage &amp; Replace {replaceModal.comp.component_code}
            </h3>
            <input type="text" required placeholder="Damage reason" value={damageReason} onChange={(e) => setDamageReason(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
            <textarea rows={2} placeholder="Detailed damage description" value={damageDesc} onChange={(e) => setDamageDesc(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
            <select value={damagedCondition} onChange={(e) => setDamagedCondition(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl bg-white">
              <option>Damaged</option>
              <option>Under Repair</option>
              <option>Needs Maintenance</option>
              <option>Disposed</option>
            </select>
            <select value={repSource} onChange={(e) => setRepSource(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl bg-white">
              <option>Newly Purchased</option>
              <option>Existing College Inventory</option>
              <option>Transferred from Another Computer Set</option>
              <option>Repaired and Returned</option>
              <option>Other</option>
            </select>
            <select value={repCompId} onChange={(e) => setRepCompId(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl bg-white">
              <option value="">-- Or Register New Replacement Component Below --</option>
              {unassigned.map((u) => <option key={u.id} value={String(u.id)}>{u.component_code} ({u.name})</option>)}
            </select>
            {!repCompId && (
              <input type="text" required placeholder="New replacement component name" value={repNewName} onChange={(e) => setRepNewName(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
            )}
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setReplaceModal(null)} className="px-3 py-2 rounded-xl border border-slate-300">Cancel</button>
              <button type="submit" className="px-3 py-2 rounded-xl bg-rose-600 text-white font-bold">Record &amp; Replace</button>
            </div>
          </form>
        </div>
      )}

      {/* Transfer Modal */}
      {transferModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <form onSubmit={handleTransfer} className="bg-white rounded-2xl border border-slate-200 p-5 w-full max-w-md space-y-3 text-xs">
            <h3 className="text-sm font-bold text-slate-900">Transfer / Remove {transferModal.component_code}</h3>
            <select value={targetSetId} onChange={(e) => setTargetSetId(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl bg-white">
              <option value="">Remove to Unassigned Inventory</option>
              {sets.map((s) => <option key={s.id} value={String(s.id)}>{s.set_code} — {s.set_name}</option>)}
            </select>
            <input type="text" required placeholder="Reason for transfer/removal" value={transferReason} onChange={(e) => setTransferReason(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setTransferModal(null)} className="px-3 py-2 rounded-xl border border-slate-300">Cancel</button>
              <button type="submit" className="px-3 py-2 rounded-xl bg-navy-900 text-white font-bold">Save Transfer</button>
            </div>
          </form>
        </div>
      )}

      {/* Edit Computer Set Modal */}
      {editSetModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/computer-sets/${editSetModal.id}`, {
                  method: 'PUT',
                  body: JSON.stringify({
                    set_name: editSetName.trim(),
                    lab_id: Number(editSetLabId),
                    location_in_lab: editSetLocation.trim(),
                    condition: editSetCond,
                  }),
                });
                setEditSetModal(null);
                await loadAll();
              } catch (err: any) {
                alert(err.message || 'Failed to update computer set');
              }
            }}
            className="bg-white rounded-2xl border border-slate-200 p-5 w-full max-w-md space-y-3 text-xs"
          >
            <h3 className="text-sm font-bold text-slate-900">Edit Computer Set ({editSetModal.set_code})</h3>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Set Name</label>
              <input required type="text" value={editSetName} onChange={(e) => setEditSetName(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Laboratory</label>
              <select value={editSetLabId} onChange={(e) => setEditSetLabId(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl bg-white">
                {labs.map((l) => <option key={l.id} value={String(l.id)}>{l.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Row &amp; Seat Location</label>
              <input type="text" value={editSetLocation} onChange={(e) => setEditSetLocation(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Condition</label>
              <select value={editSetCond} onChange={(e) => setEditSetCond(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl bg-white">
                <option>Working</option>
                <option>Damaged</option>
                <option>Under Repair</option>
                <option>Needs Maintenance</option>
                <option>Disposed</option>
              </select>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditSetModal(null)} className="px-3 py-2 rounded-xl border border-slate-300">Cancel</button>
              <button type="submit" className="px-3 py-2 rounded-xl bg-navy-900 text-white font-bold">Save Changes</button>
            </div>
          </form>
        </div>
      )}

      {/* Edit Component Modal */}
      {editCompModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/computer-sets/components/${editCompModal.id}`, {
                  method: 'PUT',
                  body: JSON.stringify({
                    name: editCompName.trim(),
                    component_role: editCompRole.trim(),
                    brand: editCompBrand.trim() || undefined,
                    model: editCompModel.trim() || undefined,
                    serial_number: editCompSerial.trim() || undefined,
                    condition: editCompCond,
                    acquisition_source: editCompSource,
                  }),
                });
                setEditCompModal(null);
                await loadAll();
              } catch (err: any) {
                alert(err.message || 'Failed to update component');
              }
            }}
            className="bg-white rounded-2xl border border-slate-200 p-5 w-full max-w-md space-y-2.5 text-xs"
          >
            <h3 className="text-sm font-bold text-slate-900">Edit Component ({editCompModal.component_code})</h3>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block font-semibold text-slate-700 mb-0.5">Name</label>
                <input required type="text" value={editCompName} onChange={(e) => setEditCompName(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-xl" />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-0.5">Role</label>
                <input required type="text" value={editCompRole} onChange={(e) => setEditCompRole(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-xl" />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-0.5">Brand</label>
                <input type="text" value={editCompBrand} onChange={(e) => setEditCompBrand(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-xl" />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-0.5">Model</label>
                <input type="text" value={editCompModel} onChange={(e) => setEditCompModel(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-xl" />
              </div>
              <div className="col-span-2">
                <label className="block font-semibold text-slate-700 mb-0.5">Serial Number</label>
                <input type="text" value={editCompSerial} onChange={(e) => setEditCompSerial(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-xl" />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-0.5">Condition</label>
                <select value={editCompCond} onChange={(e) => setEditCompCond(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-xl bg-white">
                  <option>Working</option>
                  <option>Damaged</option>
                  <option>Under Repair</option>
                  <option>Needs Maintenance</option>
                  <option>Disposed</option>
                </select>
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-0.5">Acquisition Source</label>
                <select value={editCompSource} onChange={(e) => setEditCompSource(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-xl bg-white">
                  <option>Newly Purchased</option>
                  <option>Existing College Inventory</option>
                  <option>Transferred from Another Computer Set</option>
                  <option>Repaired and Returned</option>
                  <option>Other</option>
                </select>
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditCompModal(null)} className="px-3 py-2 rounded-xl border border-slate-300">Cancel</button>
              <button type="submit" className="px-3 py-2 rounded-xl bg-navy-900 text-white font-bold">Save Changes</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
