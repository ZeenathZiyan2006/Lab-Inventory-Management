import React, { useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../services/api';
import {
  Truck,
  Scale,
  Landmark,
  Plus,
  CheckCircle2,
  AlertTriangle,
  Clock,
  RefreshCw,
  X,
  ArrowRight,
  History,
  ShieldCheck,
  Wrench,
} from 'lucide-react';

interface AssetRef {
  id: number;
  asset_id: string;
  name: string;
  lab_id: number;
  lab_name?: string;
  status: string;
  condition?: string;
  purchase_cost?: number;
  warranty_status?: string;
  supplier_name?: string;
}

export const LifecyclePage: React.FC = () => {
  const { user } = useAuth();
  const isStore = user?.role === 'SERVER';
  const isPrincipal = user?.role === 'PRINCIPAL';
  const canHandover = ['SERVER', 'ADMIN', 'LAB_INSTRUCTOR', 'TECHNICIAN'].includes(user?.role || '');
  const canConfirmReturn = ['SERVER', 'ADMIN', 'LAB_INSTRUCTOR'].includes(user?.role || '');
  const canUpdateStage = ['SERVER', 'TECHNICIAN', 'ADMIN'].includes(user?.role || '');

  const [tab, setTab] = useState<'movements' | 'comparisons' | 'proposals'>('movements');
  const [loading, setLoading] = useState(false);

  // Shared Assets & Labs
  const [assets, setAssets] = useState<AssetRef[]>([]);
  const [labs, setLabs] = useState<{ id: number; name: string; code: string }[]>([]);

  // Movements State
  const [movementSummary, setMovementSummary] = useState<any>({});
  const [movements, setMovements] = useState<any[]>([]);
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [showHandoverModal, setShowHandoverModal] = useState(false);
  const [showStageModal, setShowStageModal] = useState<any>(null);
  const [showReturnModal, setShowReturnModal] = useState<any>(null);
  const [timelineData, setTimelineData] = useState<any>(null);

  // Handover Form
  const [hAssetId, setHAssetId] = useState<number | ''>('');
  const [hType, setHType] = useState('Service Handover');
  const [hToLocation, setHToLocation] = useState('');
  const [hToLabId, setHToLabId] = useState<string>('');
  const [hTechName, setHTechName] = useState('');
  const [hServiceCentre, setHServiceCentre] = useState('');
  const [hPhone, setHPhone] = useState('');
  const [hReason, setHReason] = useState('');
  const [hExpectedReturn, setHExpectedReturn] = useState('');

  // Stage Update Form
  const [stStage, setStStage] = useState('Under Inspection');
  const [stExpectedReturn, setStExpectedReturn] = useState('');
  const [stRevisionReason, setStRevisionReason] = useState('');
  const [stNotes, setStNotes] = useState('');

  // Return Confirm Form
  const [retCondition, setRetCondition] = useState('Working');
  const [retWork, setRetWork] = useState('');
  const [retCost, setRetCost] = useState('');
  const [retWorkingConfirmed, setRetWorkingConfirmed] = useState(true);

  // Comparisons State
  const [comparisons, setComparisons] = useState<any[]>([]);
  const [showCompModal, setShowCompModal] = useState(false);
  const [selectedComp, setSelectedComp] = useState<any>(null);
  const [cAssetId, setCAssetId] = useState<string>('');
  const [cRepairQuote, setCRepairQuote] = useState('0');
  const [cSpareCost, setCSpareCost] = useState('0');
  const [cServiceCost, setCServiceCost] = useState('0');
  const [cTransportCost, setCTransportCost] = useState('0');
  const [cRepairDays, setCRepairDays] = useState('5');
  const [cNewName, setCNewName] = useState('');
  const [cNewSupplier, setCNewSupplier] = useState('');
  const [cNewQuote, setCNewQuote] = useState('0');
  const [cNewAddCost, setCNewAddCost] = useState('0');
  const [cNewInstallCost, setCNewInstallCost] = useState('0');
  const [cRecommended, setCRecommended] = useState('Purchase New Equipment');
  const [cReason, setCReason] = useState('');

  // Proposals State
  const [proposals, setProposals] = useState<any[]>([]);
  const [showPropModal, setShowPropModal] = useState(false);
  const [showPrincipalModal, setShowPrincipalModal] = useState<any>(null);
  const [showExecuteModal, setShowExecuteModal] = useState<any>(null);

  const [pComparisonId, setPComparisonId] = useState('');
  const [pAssetId, setPAssetId] = useState('');
  const [pEquipName, setPEquipName] = useState('');
  const [pReason, setPReason] = useState('');
  const [pRecommended, setPRecommended] = useState('Purchase New Equipment');
  const [pAmount, setPAmount] = useState('0');
  const [pStoreRec, setPStoreRec] = useState('');

  const [decStatus, setDecStatus] = useState('Approved for New Equipment Purchase');
  const [decAmount, setDecAmount] = useState('');
  const [decRemarks, setDecRemarks] = useState('');

  const [exCost, setExCost] = useState('');
  const [exNotes, setExNotes] = useState('');

  useEffect(() => {
    loadReferenceData();
    loadAllTabs();
  }, [overdueOnly]);

  const loadReferenceData = async () => {
    try {
      const [aRes, lRes] = await Promise.all([
        apiRequest<any>('/inventory/assets?page=1&page_size=100'),
        apiRequest<any[]>('/labs'),
      ]);
      setAssets(aRes.items || []);
      setLabs(lRes || []);
      if (aRes.items?.length) setHAssetId(aRes.items[0].id);
    } catch {
      // ignore if restricted
    }
  };

  const loadAllTabs = async () => {
    setLoading(true);
    try {
      const [movRes, cmpRes, propRes] = await Promise.all([
        apiRequest<any>(`/lifecycle/movements${overdueOnly ? '?overdue_only=true' : ''}`),
        apiRequest<any[]>('/lifecycle/comparisons'),
        apiRequest<any[]>('/lifecycle/proposals'),
      ]);
      setMovementSummary(movRes.summary || {});
      setMovements(movRes.items || []);
      setComparisons(cmpRes || []);
      setProposals(propRes || []);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleOverdueScan = async () => {
    try {
      const res = await apiRequest<any>('/lifecycle/movements/overdue-check?notify=true');
      alert(`Overdue Check Complete: ${res.overdue_count} overdue return(s) highlighted and notifications sent to Store In-charge.`);
      loadAllTabs();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleCreateHandover = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!hAssetId) return;
    try {
      await apiRequest('/lifecycle/movements/handover', {
        method: 'POST',
        body: JSON.stringify({
          asset_id: Number(hAssetId),
          movement_type: hType,
          to_location: hToLocation.trim() || 'Authorized Service Centre',
          to_lab_id: hToLabId ? Number(hToLabId) : undefined,
          technician_name: hTechName.trim() || undefined,
          service_centre_name: hServiceCentre.trim() || undefined,
          service_phone: hPhone.trim() || undefined,
          handover_reason: hReason.trim(),
          expected_return_date: hExpectedReturn ? new Date(hExpectedReturn).toISOString() : undefined,
        }),
      });
      setShowHandoverModal(false);
      setHToLocation('');
      setHReason('');
      loadAllTabs();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleUpdateStage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!showStageModal) return;
    try {
      await apiRequest(`/lifecycle/movements/${showStageModal.id}/update`, {
        method: 'PUT',
        body: JSON.stringify({
          service_stage: stStage,
          expected_return_date: stExpectedReturn ? new Date(stExpectedReturn).toISOString() : undefined,
          return_date_revision_reason: stRevisionReason.trim() || undefined,
          notes: stNotes.trim() || undefined,
        }),
      });
      setShowStageModal(null);
      loadAllTabs();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleConfirmReturn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!showReturnModal) return;
    try {
      await apiRequest(`/lifecycle/movements/${showReturnModal.id}/confirm-return`, {
        method: 'POST',
        body: JSON.stringify({
          condition_after_return: retCondition,
          work_completed: retWork.trim(),
          actual_repair_cost: retCost ? Number(retCost) : 0,
          is_working_confirmed: retWorkingConfirmed,
        }),
      });
      setShowReturnModal(null);
      setRetWork('');
      setRetCost('');
      loadAllTabs();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleViewTimeline = async (assetId: number) => {
    try {
      const data = await apiRequest<any>(`/lifecycle/assets/${assetId}/timeline`);
      setTimelineData(data);
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleCreateComparison = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/lifecycle/comparisons', {
        method: 'POST',
        body: JSON.stringify({
          asset_id: cAssetId ? Number(cAssetId) : undefined,
          current_repair_quotation: Number(cRepairQuote || 0),
          spare_parts_cost: Number(cSpareCost || 0),
          service_charges: Number(cServiceCost || 0),
          transport_charges: Number(cTransportCost || 0),
          estimated_repair_days: Number(cRepairDays || 5),
          new_equipment_name: cNewName.trim(),
          new_supplier_name: cNewSupplier.trim() || undefined,
          new_quotation_amount: Number(cNewQuote || 0),
          new_additional_costs: Number(cNewAddCost || 0),
          new_installation_cost: Number(cNewInstallCost || 0),
          recommended_option: cRecommended,
          reason_for_recommendation: cReason.trim(),
        }),
      });
      setShowCompModal(false);
      setCNewName('');
      setCReason('');
      loadAllTabs();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleCreateProposal = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/lifecycle/proposals', {
        method: 'POST',
        body: JSON.stringify({
          comparison_id: pComparisonId ? Number(pComparisonId) : undefined,
          asset_id: pAssetId ? Number(pAssetId) : undefined,
          equipment_name: pEquipName.trim(),
          reason: pReason.trim(),
          recommended_option: pRecommended,
          amount_requested: Number(pAmount || 0),
          store_recommendation: pStoreRec.trim(),
        }),
      });
      setShowPropModal(false);
      setPEquipName('');
      setPReason('');
      setPStoreRec('');
      loadAllTabs();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handlePrincipalDecide = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!showPrincipalModal) return;
    try {
      await apiRequest(`/lifecycle/proposals/${showPrincipalModal.id}/principal-decision`, {
        method: 'POST',
        body: JSON.stringify({
          decision: decStatus,
          approved_amount: decAmount !== '' ? Number(decAmount) : undefined,
          principal_remarks: decRemarks.trim() || undefined,
        }),
      });
      setShowPrincipalModal(null);
      loadAllTabs();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleExecuteProposal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!showExecuteModal) return;
    try {
      await apiRequest(`/lifecycle/proposals/${showExecuteModal.id}/execute`, {
        method: 'POST',
        body: JSON.stringify({
          actual_expenditure: exCost ? Number(exCost) : undefined,
          execution_notes: exNotes.trim() || undefined,
        }),
      });
      setShowExecuteModal(null);
      loadAllTabs();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const liveRepairTotal = Number(cRepairQuote || 0) + Number(cSpareCost || 0) + Number(cServiceCost || 0) + Number(cTransportCost || 0);
  const liveNewTotal = Number(cNewQuote || 0) + Number(cNewAddCost || 0) + Number(cNewInstallCost || 0);

  return (
    <div className="space-y-5">
      {/* Page Header */}
      <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Equipment Tracking, Cost Comparison & Funding Proposals</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Track technician/service-centre handovers, overdue returns, repair vs new purchase cost analysis, and Principal funding approvals.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={loadAllTabs}
            className="flex items-center space-x-1.5 px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
          {tab === 'movements' && canHandover && (
            <button
              onClick={() => setShowHandoverModal(true)}
              className="flex items-center space-x-1.5 px-4 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-xl text-xs font-semibold"
            >
              <Plus className="h-4 w-4" /><span>Log Handover / Movement</span>
            </button>
          )}
          {tab === 'comparisons' && isStore && (
            <button
              onClick={() => setShowCompModal(true)}
              className="flex items-center space-x-1.5 px-4 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-xl text-xs font-semibold"
            >
              <Plus className="h-4 w-4" /><span>New Cost Comparison</span>
            </button>
          )}
          {tab === 'proposals' && isStore && (
            <button
              onClick={() => setShowPropModal(true)}
              className="flex items-center space-x-1.5 px-4 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-xl text-xs font-semibold"
            >
              <Plus className="h-4 w-4" /><span>Submit Funding Proposal</span>
            </button>
          )}
        </div>
      </div>

      {/* Sub-Tabs */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <button
          onClick={() => setTab('movements')}
          className={`p-3.5 rounded-2xl border-2 text-left flex items-center justify-between transition ${tab === 'movements' ? 'bg-blue-50 border-blue-400' : 'bg-white border-slate-200'}`}
        >
          <div className="flex items-center space-x-2.5">
            <Truck className="h-5 w-5 text-blue-600" />
            <div>
              <div className="text-xs font-bold text-slate-900">1. Equipment Movement & Return Tracking</div>
              <div className="text-[11px] text-slate-500">Handovers, Service Stages & Overdue Alerts</div>
            </div>
          </div>
          <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-blue-100 text-blue-800">{movements.length}</span>
        </button>

        <button
          onClick={() => setTab('comparisons')}
          className={`p-3.5 rounded-2xl border-2 text-left flex items-center justify-between transition ${tab === 'comparisons' ? 'bg-cyan-50 border-cyan-400' : 'bg-white border-slate-200'}`}
        >
          <div className="flex items-center space-x-2.5">
            <Scale className="h-5 w-5 text-cyan-600" />
            <div>
              <div className="text-xs font-bold text-slate-900">2. Repair vs New Cost Comparison</div>
              <div className="text-[11px] text-slate-500">Side-by-side Financial & Life Justification</div>
            </div>
          </div>
          <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-cyan-100 text-cyan-800">{comparisons.length}</span>
        </button>

        <button
          onClick={() => setTab('proposals')}
          className={`p-3.5 rounded-2xl border-2 text-left flex items-center justify-between transition ${tab === 'proposals' ? 'bg-emerald-50 border-emerald-400' : 'bg-white border-slate-200'}`}
        >
          <div className="flex items-center space-x-2.5">
            <Landmark className="h-5 w-5 text-emerald-600" />
            <div>
              <div className="text-xs font-bold text-slate-900">3. Principal Funding Proposals</div>
              <div className="text-[11px] text-slate-500">Approval Decisions & Financial Execution</div>
            </div>
          </div>
          <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800">{proposals.length}</span>
        </button>
      </div>

      {/* ================================================================ */}
      {/* TAB 1: EQUIPMENT MOVEMENT & OVERDUE RETURN TRACKING              */}
      {/* ================================================================ */}
      {tab === 'movements' && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
            <div className="bg-white p-3.5 rounded-xl border border-slate-200">
              <div className="text-[11px] text-slate-500">Sent for Repair</div>
              <div className="text-2xl font-bold text-navy-900">{movementSummary.sent_for_repair || 0}</div>
            </div>
            <div className="bg-white p-3.5 rounded-xl border border-slate-200">
              <div className="text-[11px] text-slate-500">Under Maintenance</div>
              <div className="text-2xl font-bold text-amber-700">{movementSummary.under_maintenance || 0}</div>
            </div>
            <div className="bg-white p-3.5 rounded-xl border border-slate-200">
              <div className="text-[11px] text-slate-500">Ready for Return</div>
              <div className="text-2xl font-bold text-cyan-700">{movementSummary.ready_for_return || 0}</div>
            </div>
            <div className="bg-white p-3.5 rounded-xl border border-slate-200">
              <div className="text-[11px] text-slate-500">Confirmed Returned</div>
              <div className="text-2xl font-bold text-emerald-700">{movementSummary.returned || 0}</div>
            </div>
            <div className="bg-rose-50 p-3.5 rounded-xl border border-rose-300">
              <div className="text-[11px] text-rose-800 font-semibold">Overdue Returns</div>
              <div className="text-2xl font-bold text-rose-700">{movementSummary.overdue_count || 0}</div>
            </div>
          </div>

          <div className="bg-white p-3.5 rounded-xl border border-slate-200 flex flex-wrap items-center justify-between gap-2 text-xs">
            <label className="flex items-center space-x-2 cursor-pointer font-medium text-slate-700">
              <input type="checkbox" checked={overdueOnly} onChange={(e) => setOverdueOnly(e.target.checked)} className="rounded text-rose-600" />
              <span>Show Overdue Returns Only</span>
            </label>
            <button onClick={handleOverdueScan} className="px-3 py-1.5 bg-rose-50 hover:bg-rose-100 text-rose-800 border border-rose-200 rounded-lg font-semibold">
              Scan & Alert Overdue Equipment
            </button>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
            {movements.length === 0 ? (
              <div className="p-10 text-center text-xs text-slate-500">No equipment movements recorded yet.</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                      <th className="py-3 px-4">Tracking ID & Type</th>
                      <th className="py-3 px-4">Equipment</th>
                      <th className="py-3 px-4">Movement Route & Custodian</th>
                      <th className="py-3 px-4">Stage & Return Date</th>
                      <th className="py-3 px-4 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {movements.map((m) => (
                      <tr key={m.id} className={m.is_overdue ? 'bg-rose-50' : 'hover:bg-slate-50'}>
                        <td className="py-3 px-4 font-mono">
                          <div className="font-bold text-navy-900">{m.tracking_id}</div>
                          <div className="text-[10px] font-sans text-slate-500">{m.movement_type}</div>
                        </td>
                        <td className="py-3 px-4">
                          <div className="font-bold text-slate-900">{m.asset_name}</div>
                          <div className="text-[10px] font-mono text-slate-500">{m.asset_code}</div>
                        </td>
                        <td className="py-3 px-4">
                          <div className="flex items-center space-x-1 font-medium text-slate-800">
                            <span>{m.from_location}</span>
                            <ArrowRight className="h-3 w-3 text-slate-400" />
                            <span>{m.to_location}</span>
                          </div>
                          <div className="text-[10px] text-slate-500">Custodian: {m.responsible_person || 'Assigned'}</div>
                        </td>
                        <td className="py-3 px-4">
                          <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${m.return_confirmed ? 'bg-emerald-100 text-emerald-800' : m.is_overdue ? 'bg-rose-600 text-white' : 'bg-amber-100 text-amber-800'}`}>
                            {m.return_confirmed ? `Returned (${m.condition_after_return})` : m.is_overdue ? `OVERDUE (${m.overdue_days}d) • ${m.service_stage}` : m.service_stage}
                          </span>
                          {m.expected_return_date && !m.return_confirmed && (
                            <div className="text-[10px] text-slate-500 mt-1">Due: {new Date(m.expected_return_date).toLocaleDateString()}</div>
                          )}
                        </td>
                        <td className="py-3 px-4 text-right space-x-1.5 whitespace-nowrap">
                          <button
                            onClick={() => handleViewTimeline(m.asset_id)}
                            className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-[11px] font-medium"
                          >
                            <History className="h-3 w-3 inline mr-1" />Timeline
                          </button>
                          {canUpdateStage && !m.return_confirmed && (
                            <button
                              onClick={() => {
                                setShowStageModal(m);
                                setStStage(m.service_stage || 'Under Inspection');
                                setStExpectedReturn(m.expected_return_date ? m.expected_return_date.slice(0, 10) : '');
                                setStNotes('');
                              }}
                              className="px-2.5 py-1 bg-blue-50 hover:bg-blue-100 text-blue-800 rounded-lg text-[11px] font-semibold"
                            >
                              <Wrench className="h-3 w-3 inline mr-1" />Stage
                            </button>
                          )}
                          {canConfirmReturn && !m.return_confirmed && (
                            <button
                              onClick={() => {
                                setShowReturnModal(m);
                                setRetCondition('Working');
                                setRetWorkingConfirmed(true);
                              }}
                              className="px-2.5 py-1 bg-emerald-700 hover:bg-emerald-800 text-white rounded-lg text-[11px] font-bold"
                            >
                              <CheckCircle2 className="h-3 w-3 inline mr-1" />Confirm Return
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ================================================================ */}
      {/* TAB 2: REPAIR VS NEW EQUIPMENT COST COMPARISONS                  */}
      {/* ================================================================ */}
      {tab === 'comparisons' && (
        <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
          {comparisons.length === 0 ? (
            <div className="p-10 text-center text-xs text-slate-500">No cost comparisons prepared yet.</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                    <th className="py-3 px-4">Comparison #</th>
                    <th className="py-3 px-4">Equipment</th>
                    <th className="py-3 px-4">Total Repair Cost</th>
                    <th className="py-3 px-4">Total New Purchase Cost</th>
                    <th className="py-3 px-4">Difference</th>
                    <th className="py-3 px-4">Store Recommendation</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {comparisons.map((c) => (
                    <tr key={c.id} className="hover:bg-slate-50">
                      <td className="py-3 px-4 font-mono font-bold text-navy-900">{c.comparison_number}</td>
                      <td className="py-3 px-4">
                        <div className="font-bold text-slate-900">{c.asset_name || c.new_equipment_name}</div>
                        <div className="text-[10px] text-slate-500">{c.asset_code || 'New Acquisition'}</div>
                      </td>
                      <td className="py-3 px-4 font-bold text-amber-800">₹{(c.total_repair_cost || 0).toLocaleString()}</td>
                      <td className="py-3 px-4 font-bold text-blue-800">₹{(c.total_new_cost || 0).toLocaleString()}</td>
                      <td className="py-3 px-4 font-bold text-slate-900">₹{(c.cost_difference || 0).toLocaleString()}</td>
                      <td className="py-3 px-4">
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-cyan-100 text-cyan-800">{c.recommended_option}</span>
                      </td>
                      <td className="py-3 px-4 text-right space-x-1.5">
                        <button onClick={() => setSelectedComp(c)} className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 rounded-lg text-[11px] font-medium">View Side-by-Side</button>
                        {isStore && (
                          <button
                            onClick={() => {
                              setPComparisonId(String(c.id));
                              setPAssetId(c.asset_id ? String(c.asset_id) : '');
                              setPEquipName(c.asset_name || c.new_equipment_name);
                              setPRecommended(c.recommended_option);
                              setPAmount(String(c.recommended_option.includes('Repair') ? c.total_repair_cost : c.total_new_cost));
                              setPReason(c.reason_for_recommendation);
                              setPStoreRec(`Recommended ${c.recommended_option} based on ${c.comparison_number}`);
                              setShowPropModal(true);
                            }}
                            className="px-2.5 py-1 bg-navy-900 text-white rounded-lg text-[11px] font-semibold"
                          >
                            Send Funding Proposal
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* ================================================================ */}
      {/* TAB 3: PRINCIPAL FUNDING PROPOSALS                             */}
      {/* ================================================================ */}
      {tab === 'proposals' && (
        <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
          {proposals.length === 0 ? (
            <div className="p-10 text-center text-xs text-slate-500">No funding proposals submitted yet.</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                    <th className="py-3 px-4">Proposal #</th>
                    <th className="py-3 px-4">Equipment & Option</th>
                    <th className="py-3 px-4">Requested (₹)</th>
                    <th className="py-3 px-4">Approved (₹)</th>
                    <th className="py-3 px-4">Status</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {proposals.map((p) => (
                    <tr key={p.id} className="hover:bg-slate-50">
                      <td className="py-3 px-4 font-mono font-bold text-navy-900">{p.proposal_number}</td>
                      <td className="py-3 px-4">
                        <div className="font-bold text-slate-900">{p.equipment_name}</div>
                        <div className="text-[10px] text-slate-500">{p.recommended_option} • {p.store_recommendation}</div>
                      </td>
                      <td className="py-3 px-4 font-bold">₹{(p.amount_requested || 0).toLocaleString()}</td>
                      <td className="py-3 px-4 font-bold text-emerald-700">{p.approved_amount != null ? `₹${p.approved_amount.toLocaleString()}` : 'Pending'}</td>
                      <td className="py-3 px-4">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${p.status === 'Executed' || p.status?.includes('Approved') ? 'bg-emerald-100 text-emerald-800' : p.status === 'Rejected' ? 'bg-rose-100 text-rose-800' : 'bg-amber-100 text-amber-800'}`}>
                          {p.status}
                        </span>
                        {p.principal_remarks && <div className="text-[10px] text-slate-500 mt-0.5">{p.principal_remarks}</div>}
                      </td>
                      <td className="py-3 px-4 text-right space-x-1.5">
                        {isPrincipal && ['Pending Principal Approval', 'Additional Information Required', 'Revised Quotation Requested'].includes(p.status) && (
                          <button
                            onClick={() => {
                              setShowPrincipalModal(p);
                              setDecAmount(String(p.amount_requested || 0));
                              setDecRemarks('');
                            }}
                            className="px-2.5 py-1 bg-indigo-700 text-white rounded-lg text-[11px] font-semibold"
                          >
                            <ShieldCheck className="h-3 w-3 inline mr-1" />Decide
                          </button>
                        )}
                        {isStore && p.status?.includes('Approved') && p.status !== 'Executed' && (
                          <button
                            onClick={() => {
                              setShowExecuteModal(p);
                              setExCost(String(p.approved_amount || p.amount_requested || 0));
                              setExNotes('');
                            }}
                            className="px-2.5 py-1 bg-emerald-700 text-white rounded-lg text-[11px] font-semibold"
                          >
                            Execute
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* MODAL: LOG HANDOVER */}
      {showHandoverModal && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full overflow-hidden border border-slate-200">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <h3 className="font-semibold text-sm">Log Equipment Handover / Movement</h3>
              <button onClick={() => setShowHandoverModal(false)}><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleCreateHandover} className="p-5 space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold mb-1">Equipment *</label>
                  <select required value={hAssetId} onChange={(e) => setHAssetId(Number(e.target.value))} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                    {assets.map(a => <option key={a.id} value={a.id}>{a.asset_id} - {a.name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold mb-1">Movement Type *</label>
                  <select value={hType} onChange={(e) => setHType(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                    <option value="Service Handover">Service Handover</option>
                    <option value="Warranty Service">Warranty Service</option>
                    <option value="Paid Repair">Paid Repair</option>
                    <option value="Lab Transfer">Lab Transfer</option>
                    <option value="Store Assignment">Store Assignment</option>
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold mb-1">Destination / Service Centre *</label>
                  <input type="text" required value={hToLocation} onChange={(e) => setHToLocation(e.target.value)} placeholder="e.g. Dell Authorized Centre" className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
                <div>
                  <label className="block font-semibold mb-1">Expected Return Date</label>
                  <input type="date" value={hExpectedReturn} onChange={(e) => setHExpectedReturn(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
              </div>
              {hType === 'Lab Transfer' && (
                <div>
                  <label className="block font-semibold mb-1">Destination Laboratory</label>
                  <select value={hToLabId} onChange={(e) => setHToLabId(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                    <option value="">-- Select Lab --</option>
                    {labs.map(l => <option key={l.id} value={l.id}>{l.name}</option>)}
                  </select>
                </div>
              )}
              <div className="grid grid-cols-3 gap-2">
                <input type="text" placeholder="Technician Name" value={hTechName} onChange={(e) => setHTechName(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-xl" />
                <input type="text" placeholder="Service Centre" value={hServiceCentre} onChange={(e) => setHServiceCentre(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-xl" />
                <input type="text" placeholder="Contact Phone" value={hPhone} onChange={(e) => setHPhone(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-xl" />
              </div>
              <div>
                <label className="block font-semibold mb-1">Handover Reason *</label>
                <textarea rows={2} required value={hReason} onChange={(e) => setHReason(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowHandoverModal(false)} className="px-4 py-2 bg-slate-100 rounded-xl font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-xl font-semibold">Record Handover</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: STAGE UPDATE */}
      {showStageModal && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full overflow-hidden border border-slate-200">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <h3 className="font-semibold text-sm">Update Service Stage: {showStageModal.tracking_id}</h3>
              <button onClick={() => setShowStageModal(null)}><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleUpdateStage} className="p-5 space-y-3 text-xs">
              <div>
                <label className="block font-semibold mb-1">Current Service Stage *</label>
                <select value={stStage} onChange={(e) => setStStage(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                  {['Handed Over', 'Received by Technician', 'Under Inspection', 'Awaiting Spare Parts', 'Repair in Progress', 'Ready for Return', 'Delayed'].map(s => <option key={s} value={s}>{s}</option>)}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block font-semibold mb-1">Revise Expected Return</label>
                  <input type="date" value={stExpectedReturn} onChange={(e) => setStExpectedReturn(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
                <div>
                  <label className="block font-semibold mb-1">Revision Reason</label>
                  <input type="text" value={stRevisionReason} onChange={(e) => setStRevisionReason(e.target.value)} placeholder="If revised..." className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
              </div>
              <div>
                <label className="block font-semibold mb-1">Progress Notes</label>
                <textarea rows={2} value={stNotes} onChange={(e) => setStNotes(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowStageModal(null)} className="px-4 py-2 bg-slate-100 rounded-xl font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-blue-700 text-white rounded-xl font-semibold">Save Stage</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: PHYSICAL RETURN CONFIRMATION */}
      {showReturnModal && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full overflow-hidden border border-slate-200">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <h3 className="font-semibold text-sm">Confirm Physical Return: {showReturnModal.tracking_id}</h3>
              <button onClick={() => setShowReturnModal(null)}><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleConfirmReturn} className="p-5 space-y-3 text-xs">
              <div>
                <label className="block font-semibold mb-1">Condition After Return *</label>
                <select value={retCondition} onChange={(e) => setRetCondition(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                  <option value="Working">Working</option>
                  <option value="Under Observation">Under Observation</option>
                  <option value="Repair Unsuccessful">Repair Unsuccessful</option>
                  <option value="Beyond Repair">Beyond Repair</option>
                </select>
              </div>
              <div>
                <label className="block font-semibold mb-1">Work Completed / Service Summary *</label>
                <textarea rows={2} required value={retWork} onChange={(e) => setRetWork(e.target.value)} placeholder="Describe parts replaced & inspection..." className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>
              <div>
                <label className="block font-semibold mb-1">Actual Repair Cost (₹, 0 if Warranty)</label>
                <input type="number" min="0" value={retCost} onChange={(e) => setRetCost(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>
              <label className="flex items-center space-x-2 p-2.5 bg-emerald-50 border border-emerald-200 rounded-xl cursor-pointer">
                <input type="checkbox" checked={retWorkingConfirmed} onChange={(e) => setRetWorkingConfirmed(e.target.checked)} className="rounded text-emerald-600" />
                <span className="font-semibold text-emerald-900">Physically received & tested working in lab</span>
              </label>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowReturnModal(null)} className="px-4 py-2 bg-slate-100 rounded-xl font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-emerald-700 text-white rounded-xl font-semibold">Confirm Physical Return</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: COST COMPARISON FORM */}
      {showCompModal && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl max-w-2xl w-full overflow-hidden border border-slate-200 my-auto">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <h3 className="font-semibold text-sm">Prepare Repair vs New Purchase Cost Comparison</h3>
              <button onClick={() => setShowCompModal(false)}><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleCreateComparison} className="p-5 space-y-3 text-xs max-h-[82vh] overflow-y-auto">
              <div>
                <label className="block font-semibold mb-1">Existing Damaged Equipment (Optional)</label>
                <select value={cAssetId} onChange={(e) => setCAssetId(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                  <option value="">-- Optional / General Equipment --</option>
                  {assets.map(a => <option key={a.id} value={a.id}>{a.asset_id} - {a.name}</option>)}
                </select>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="p-3 bg-amber-50 border border-amber-200 rounded-xl space-y-2">
                  <div className="font-bold text-amber-900">Option A: Repair Cost Breakdown (Total: ₹{liveRepairTotal.toLocaleString()})</div>
                  <input type="number" min="0" placeholder="Repair Quotation (₹)" value={cRepairQuote} onChange={(e) => setCRepairQuote(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
                  <input type="number" min="0" placeholder="Spare Parts Cost (₹)" value={cSpareCost} onChange={(e) => setCSpareCost(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
                  <input type="number" min="0" placeholder="Service Charges (₹)" value={cServiceCost} onChange={(e) => setCServiceCost(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
                  <input type="number" min="0" placeholder="Transport Charges (₹)" value={cTransportCost} onChange={(e) => setCTransportCost(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
                  <input type="number" min="1" placeholder="Estimated Repair Days" value={cRepairDays} onChange={(e) => setCRepairDays(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
                </div>
                <div className="p-3 bg-blue-50 border border-blue-200 rounded-xl space-y-2">
                  <div className="font-bold text-blue-900">Option B: New Purchase Cost (Total: ₹{liveNewTotal.toLocaleString()})</div>
                  <input type="text" required placeholder="New Equipment Name *" value={cNewName} onChange={(e) => setCNewName(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
                  <input type="text" placeholder="Supplier Name" value={cNewSupplier} onChange={(e) => setCNewSupplier(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
                  <input type="number" min="0" placeholder="New Equipment Quotation (₹)" value={cNewQuote} onChange={(e) => setCNewQuote(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
                  <input type="number" min="0" placeholder="GST / Additional Costs (₹)" value={cNewAddCost} onChange={(e) => setCNewAddCost(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
                  <input type="number" min="0" placeholder="Installation Cost (₹)" value={cNewInstallCost} onChange={(e) => setCNewInstallCost(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
                </div>
              </div>
              <div className="p-2.5 bg-cyan-50 border border-cyan-200 rounded-xl font-bold text-cyan-900 flex justify-between">
                <span>Cost Difference (New - Repair): ₹{(liveNewTotal - liveRepairTotal).toLocaleString()}</span>
                <span>{liveRepairTotal > liveNewTotal * 0.6 ? 'Repair exceeds 60% of New Cost' : 'Repair Economical'}</span>
              </div>
              <div>
                <label className="block font-semibold mb-1">Store In-charge Recommendation *</label>
                <select value={cRecommended} onChange={(e) => setCRecommended(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                  <option value="Repair Existing Equipment">Repair Existing Equipment</option>
                  <option value="Purchase New Equipment">Purchase New Equipment</option>
                  <option value="Replace Existing Equipment">Replace Existing Equipment</option>
                  <option value="Further Inspection Required">Further Inspection Required</option>
                </select>
              </div>
              <div>
                <label className="block font-semibold mb-1">Reason & Justification *</label>
                <textarea rows={2} required value={cReason} onChange={(e) => setCReason(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowCompModal(false)} className="px-4 py-2 bg-slate-100 rounded-xl font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-xl font-semibold">Save Cost Comparison</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: SIDE-BY-SIDE VIEW */}
      {selectedComp && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-2xl w-full overflow-hidden border border-slate-200">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <h3 className="font-semibold text-sm">Comparison Details: {selectedComp.comparison_number}</h3>
              <button onClick={() => setSelectedComp(null)}><X className="h-5 w-5" /></button>
            </div>
            <div className="p-5 space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div className="p-3 bg-amber-50 border border-amber-200 rounded-xl space-y-1">
                  <div className="font-bold text-amber-900">Repair Existing Equipment</div>
                  <div>Repair Quote: ₹{selectedComp.current_repair_quotation}</div>
                  <div>Spares: ₹{selectedComp.spare_parts_cost} | Service: ₹{selectedComp.service_charges}</div>
                  <div className="font-bold text-sm pt-1 border-t border-amber-200">Total Repair: ₹{selectedComp.total_repair_cost}</div>
                </div>
                <div className="p-3 bg-blue-50 border border-blue-200 rounded-xl space-y-1">
                  <div className="font-bold text-blue-900">New Equipment: {selectedComp.new_equipment_name}</div>
                  <div>Supplier: {selectedComp.new_supplier_name || 'Standard'}</div>
                  <div>Quote: ₹{selectedComp.new_quotation_amount} | Add/Install: ₹{(selectedComp.new_additional_costs || 0) + (selectedComp.new_installation_cost || 0)}</div>
                  <div className="font-bold text-sm pt-1 border-t border-blue-200">Total New: ₹{selectedComp.total_new_cost}</div>
                </div>
              </div>
              <div className="p-3 bg-cyan-50 border border-cyan-200 rounded-xl">
                <div><strong>Recommendation:</strong> {selectedComp.recommended_option}</div>
                <div className="mt-1"><strong>Justification:</strong> {selectedComp.reason_for_recommendation}</div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: CREATE FUNDING PROPOSAL */}
      {showPropModal && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full overflow-hidden border border-slate-200">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <h3 className="font-semibold text-sm">Submit Principal Funding Proposal</h3>
              <button onClick={() => setShowPropModal(false)}><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleCreateProposal} className="p-5 space-y-3 text-xs">
              <input type="text" required placeholder="Equipment Name *" value={pEquipName} onChange={(e) => setPEquipName(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              <div className="grid grid-cols-2 gap-3">
                <select value={pRecommended} onChange={(e) => setPRecommended(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-xl">
                  <option value="Repair Existing Equipment">Repair Existing Equipment</option>
                  <option value="Purchase New Equipment">Purchase New Equipment</option>
                  <option value="Replace Existing Equipment">Replace Existing Equipment</option>
                </select>
                <input type="number" min="0" required placeholder="Amount Requested (₹) *" value={pAmount} onChange={(e) => setPAmount(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-xl font-bold" />
              </div>
              <textarea rows={2} required placeholder="Reason / Condition Justification *" value={pReason} onChange={(e) => setPReason(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              <textarea rows={2} required placeholder="Store In-charge Recommendation & Remarks *" value={pStoreRec} onChange={(e) => setPStoreRec(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowPropModal(false)} className="px-4 py-2 bg-slate-100 rounded-xl font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-xl font-semibold">Send to Principal</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: PRINCIPAL FUNDING DECISION */}
      {showPrincipalModal && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full overflow-hidden border border-slate-200">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <h3 className="font-semibold text-sm">Principal Sanction: {showPrincipalModal.proposal_number}</h3>
              <button onClick={() => setShowPrincipalModal(null)}><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handlePrincipalDecide} className="p-5 space-y-3 text-xs">
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                <div><strong>Equipment:</strong> {showPrincipalModal.equipment_name}</div>
                <div><strong>Requested:</strong> ₹{(showPrincipalModal.amount_requested || 0).toLocaleString()}</div>
              </div>
              <select value={decStatus} onChange={(e) => setDecStatus(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl font-semibold">
                <option value="Approved for Repair">Approved for Repair</option>
                <option value="Approved for New Equipment Purchase">Approved for New Equipment Purchase</option>
                <option value="Approved with Modifications">Approved with Modifications</option>
                <option value="Additional Information Required">Additional Information Required</option>
                <option value="Revised Quotation Requested">Revised Quotation Requested</option>
                <option value="Rejected">Rejected</option>
              </select>
              <input type="number" min="0" placeholder="Approved Amount (₹)" value={decAmount} onChange={(e) => setDecAmount(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl font-bold" />
              <textarea rows={2} placeholder="Principal Remarks / Conditions..." value={decRemarks} onChange={(e) => setDecRemarks(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowPrincipalModal(null)} className="px-4 py-2 bg-slate-100 rounded-xl font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-indigo-700 text-white rounded-xl font-semibold">Record Decision</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: EXECUTE APPROVED PROPOSAL */}
      {showExecuteModal && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full overflow-hidden border border-slate-200">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <h3 className="font-semibold text-sm">Execute Approved Proposal: {showExecuteModal.proposal_number}</h3>
              <button onClick={() => setShowExecuteModal(null)}><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleExecuteProposal} className="p-5 space-y-3 text-xs">
              <input type="number" min="0" required placeholder="Actual Final Expenditure (₹)" value={exCost} onChange={(e) => setExCost(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl font-bold" />
              <textarea rows={2} placeholder="PO / Work Order / Final Invoice Notes" value={exNotes} onChange={(e) => setExNotes(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowExecuteModal(null)} className="px-4 py-2 bg-slate-100 rounded-xl font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-emerald-700 text-white rounded-xl font-semibold">Confirm Execution</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: CHRONOLOGICAL EQUIPMENT TIMELINE */}
      {timelineData && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-xl w-full overflow-hidden border border-slate-200 max-h-[85vh] flex flex-col">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <h3 className="font-semibold text-sm">Chronological Timeline: {timelineData.asset_code} ({timelineData.asset_name})</h3>
              <button onClick={() => setTimelineData(null)}><X className="h-5 w-5" /></button>
            </div>
            <div className="p-5 overflow-y-auto space-y-2.5 text-xs">
              {(timelineData.events || []).map((ev: any, idx: number) => (
                <div key={idx} className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                  <div className="flex justify-between font-bold text-navy-900">
                    <span>[{ev.category}] {ev.title}</span>
                    <span className="text-[10px] text-slate-400">{ev.timestamp ? new Date(ev.timestamp).toLocaleString() : ''}</span>
                  </div>
                  <div className="text-slate-700 mt-1">{ev.details}</div>
                  <div className="text-[10px] text-slate-500 mt-0.5">By {ev.actor}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
