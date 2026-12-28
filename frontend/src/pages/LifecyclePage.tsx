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
  RefreshCw,
  X,
  ArrowRight,
  History,
  ShieldCheck,
  Wrench,
  PackageCheck,
  Search,
  Eye,
  ShoppingCart,
  Edit2,
  MapPin,
  Clock,
  User as UserIcon,
  Calendar,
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
  const canViewTracker = ['SERVER', 'ADMIN', 'HOD', 'PRINCIPAL'].includes(user?.role || '');
  const canHandover = ['SERVER', 'ADMIN', 'LAB_INSTRUCTOR', 'TECHNICIAN'].includes(user?.role || '');
  const canConfirmReturn = ['SERVER', 'ADMIN', 'LAB_INSTRUCTOR'].includes(user?.role || '');
  const canUpdateStage = ['SERVER', 'TECHNICIAN', 'ADMIN'].includes(user?.role || '');

  const [tab, setTab] = useState<'tracker' | 'movements' | 'comparisons' | 'proposals'>(
    canViewTracker ? 'tracker' : 'movements'
  );
  const [loading, setLoading] = useState(false);

  // Server Item & Purchase Usage Tracker State
  const [trackerSummary, setTrackerSummary] = useState<any>({});
  const [trackerPurchases, setTrackerPurchases] = useState<any[]>([]);
  const [trackerItems, setTrackerItems] = useState<any[]>([]);
  const [trackerFilter, setTrackerFilter] = useState<string>('all');
  const [trackerSearch, setTrackerSearch] = useState<string>('');
  const [selectedTrackedItem, setSelectedTrackedItem] = useState<any>(null);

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
  const [editingCompId, setEditingCompId] = useState<number | null>(null);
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
  const [editingPropId, setEditingPropId] = useState<number | null>(null);
  const [showPrincipalModal, setShowPrincipalModal] = useState<any>(null);
  const [showExecuteModal, setShowExecuteModal] = useState<any>(null);

  // Tracker Quick Edit Item State
  const [editingTrackerAsset, setEditingTrackerAsset] = useState<any>(null);
  const [tBrand, setTBrand] = useState('');
  const [tSupplier, setTSupplier] = useState('');
  const [tPhone, setTPhone] = useState('');
  const [tServiceCentre, setTServiceCentre] = useState('');
  const [tCondition, setTCondition] = useState('Working');
  const [tLocationStatus, setTLocationStatus] = useState('Assigned to Laboratory');
  const [tCustodian, setTCustodian] = useState('');
  const [tWarrantyAvail, setTWarrantyAvail] = useState(false);
  const [tWarrantyDuration, setTWarrantyDuration] = useState('');
  const [tWarrantyExpiry, setTWarrantyExpiry] = useState('');
  const [tEditReason, setTEditReason] = useState('');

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

  useEffect(() => {
    if (canViewTracker) {
      loadTrackerData();
    } else if (tab === 'tracker') {
      setTab('movements');
    }
  }, [trackerFilter, canViewTracker]);

  const loadTrackerData = async (customSearch?: string) => {
    if (!canViewTracker) return;
    try {
      const params = new URLSearchParams();
      params.set('filter_mode', trackerFilter || 'all');
      const q = customSearch !== undefined ? customSearch : trackerSearch;
      if (q.trim()) params.set('search', q.trim());
      const res = await apiRequest<any>(`/lifecycle/server-item-tracker?${params.toString()}`);
      setTrackerSummary(res.summary || {});
      setTrackerPurchases(res.purchase_requests || []);
      setTrackerItems(res.items || []);
    } catch (err) {
      console.error('Failed to load server item tracker:', err);
    }
  };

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
      const requests: Promise<any>[] = [
        apiRequest<any>(`/lifecycle/movements${overdueOnly ? '?overdue_only=true' : ''}`),
        apiRequest<any[]>('/lifecycle/comparisons'),
        apiRequest<any[]>('/lifecycle/proposals'),
      ];
      if (canViewTracker) {
        const params = new URLSearchParams();
        params.set('filter_mode', trackerFilter || 'all');
        if (trackerSearch.trim()) params.set('search', trackerSearch.trim());
        requests.push(apiRequest<any>(`/lifecycle/server-item-tracker?${params.toString()}`));
      }
      const results = await Promise.all(requests);
      setMovementSummary(results[0].summary || {});
      setMovements(results[0].items || []);
      setComparisons(results[1] || []);
      setProposals(results[2] || []);
      if (canViewTracker && results[3]) {
        setTrackerSummary(results[3].summary || {});
        setTrackerPurchases(results[3].purchase_requests || []);
        setTrackerItems(results[3].items || []);
      }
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
      const payload = {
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
      };
      if (editingCompId) {
        await apiRequest(`/lifecycle/comparisons/${editingCompId}`, {
          method: 'PUT',
          body: JSON.stringify(payload),
        });
      } else {
        await apiRequest('/lifecycle/comparisons', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
      }
      setShowCompModal(false);
      setEditingCompId(null);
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
      const payload = {
        comparison_id: pComparisonId ? Number(pComparisonId) : undefined,
        asset_id: pAssetId ? Number(pAssetId) : undefined,
        equipment_name: pEquipName.trim(),
        reason: pReason.trim(),
        recommended_option: pRecommended,
        amount_requested: Number(pAmount || 0),
        store_recommendation: pStoreRec.trim(),
      };
      if (editingPropId) {
        await apiRequest(`/lifecycle/proposals/${editingPropId}`, {
          method: 'PUT',
          body: JSON.stringify(payload),
        });
      } else {
        await apiRequest('/lifecycle/proposals', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
      }
      setShowPropModal(false);
      setEditingPropId(null);
      setPEquipName('');
      setPReason('');
      setPStoreRec('');
      loadAllTabs();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const openEditTrackedAsset = (it: any) => {
    setEditingTrackerAsset(it);
    setTBrand(it.brand || it.manufacturer || '');
    setTSupplier(it.supplier_name === 'Not Recorded' ? '' : (it.supplier_name || ''));
    setTPhone(it.supplier_phone || '');
    setTServiceCentre(it.service_centre_details || '');
    setTCondition(it.condition || 'Working');
    setTLocationStatus(it.location_status || 'Assigned to Laboratory');
    setTCustodian(it.current_custodian || '');
    setTWarrantyAvail(Boolean(it.warranty_available));
    setTWarrantyDuration(it.warranty_duration || '');
    setTWarrantyExpiry(it.warranty_expiry ? String(it.warranty_expiry).slice(0, 10) : '');
    setTEditReason('');
  };

  const handleSaveTrackerAssetEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingTrackerAsset) return;
    try {
      await apiRequest(`/inventory/assets/${editingTrackerAsset.id}`, {
        method: 'PUT',
        body: JSON.stringify({
          brand: tBrand.trim() || undefined,
          manufacturer: tBrand.trim() || undefined,
          supplier_name: tSupplier.trim() || undefined,
          supplier_phone: tPhone.trim() || undefined,
          service_centre_details: tServiceCentre.trim() || undefined,
          condition: tCondition,
          location_status: tLocationStatus,
          current_custodian: tCustodian.trim() || undefined,
          warranty_available: tWarrantyAvail,
          warranty_duration: tWarrantyDuration.trim() || undefined,
          warranty_expiry: tWarrantyExpiry ? new Date(tWarrantyExpiry).toISOString() : undefined,
          reason: tEditReason.trim() || 'Store tracker item master update',
        }),
      });
      setEditingTrackerAsset(null);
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
          <h2 className="text-xl font-bold text-navy-900">Equipment Tracking, Store Item Analytics & Funding Proposals</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Monitor purchased vs pending items, used vs unused stock, company &amp; warranty status, repair counts, changed parts, non-working parts, handovers, and Principal funding proposals.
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
              onClick={() => {
                setEditingCompId(null);
                setCNewName('');
                setCReason('');
                setShowCompModal(true);
              }}
              className="flex items-center space-x-1.5 px-4 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-xl text-xs font-semibold"
            >
              <Plus className="h-4 w-4" /><span>New Cost Comparison</span>
            </button>
          )}
          {tab === 'proposals' && isStore && (
            <button
              onClick={() => {
                setEditingPropId(null);
                setPEquipName('');
                setPReason('');
                setPStoreRec('');
                setShowPropModal(true);
              }}
              className="flex items-center space-x-1.5 px-4 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-xl text-xs font-semibold"
            >
              <Plus className="h-4 w-4" /><span>Submit Funding Proposal</span>
            </button>
          )}
        </div>
      </div>

      {/* Sub-Tabs */}
      <div className={`grid grid-cols-1 ${canViewTracker ? 'md:grid-cols-4' : 'md:grid-cols-3'} gap-3`}>
        {canViewTracker && (
          <button
            onClick={() => setTab('tracker')}
            className={`p-3.5 rounded-2xl border-2 text-left flex items-center justify-between transition ${tab === 'tracker' ? 'bg-indigo-50 border-indigo-400' : 'bg-white border-slate-200'}`}
          >
            <div className="flex items-center space-x-2.5">
              <PackageCheck className="h-5 w-5 text-indigo-600" />
              <div>
                <div className="text-xs font-bold text-slate-900">Store Purchase &amp; Item Tracker</div>
                <div className="text-[11px] text-slate-500">Used vs Unused, Repaired &amp; Faulty Parts</div>
              </div>
            </div>
            <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-indigo-100 text-indigo-800">{trackerSummary.total_assets || 0}</span>
          </button>
        )}

        <button
          onClick={() => setTab('movements')}
          className={`p-3.5 rounded-2xl border-2 text-left flex items-center justify-between transition ${tab === 'movements' ? 'bg-blue-50 border-blue-400' : 'bg-white border-slate-200'}`}
        >
          <div className="flex items-center space-x-2.5">
            <Truck className="h-5 w-5 text-blue-600" />
            <div>
              <div className="text-xs font-bold text-slate-900">Equipment Movement &amp; Returns</div>
              <div className="text-[11px] text-slate-500">Handovers, Service Stages &amp; Overdue</div>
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
              <div className="text-xs font-bold text-slate-900">Repair vs New Cost Comparison</div>
              <div className="text-[11px] text-slate-500">Side-by-side Financial Justification</div>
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
              <div className="text-xs font-bold text-slate-900">Principal Funding Proposals</div>
              <div className="text-[11px] text-slate-500">Sanctions &amp; Execution</div>
            </div>
          </div>
          <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800">{proposals.length}</span>
        </button>
      </div>

      {/* ================================================================ */}
      {/* TAB 0: SERVER PURCHASE USAGE, REPAIRED PARTS & ITEM TRACKER      */}
      {/* ================================================================ */}
      {tab === 'tracker' && canViewTracker && (
        <div className="space-y-4">
          {/* Top Summary Analytics Answering Server Questions */}
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3">
            {/* Already Purchased + Out of Purchased Split */}
            <div className="bg-white p-4 rounded-2xl border border-indigo-200 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold text-indigo-800 uppercase">Already Purchased</span>
                <ShoppingCart className="h-4 w-4 text-indigo-600" />
              </div>
              <div className="text-2xl font-black text-navy-900">
                {trackerSummary.purchased_requests_count || 0} POs{' '}
                <span className="text-sm font-bold text-slate-500">
                  ({trackerSummary.purchased_units_received || 0}/{trackerSummary.purchased_units_ordered || 0} units recd)
                </span>
              </div>
              <div className="pt-1 border-t border-slate-100 flex flex-wrap gap-1.5 text-[11px]">
                <button
                  onClick={() => setTrackerFilter('purchased_used')}
                  className="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-bold hover:opacity-80"
                >
                  Purchased Used: {trackerSummary.purchased_used_count || 0}
                </button>
                <button
                  onClick={() => setTrackerFilter('purchased_unused')}
                  className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-bold hover:opacity-80"
                >
                  Purchased Not Used: {trackerSummary.purchased_unused_count || 0}
                </button>
              </div>
            </div>

            {/* Should Purchase */}
            <div className="bg-white p-4 rounded-2xl border border-amber-200 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold text-amber-800 uppercase">Should Purchase / Pending</span>
                <AlertTriangle className="h-4 w-4 text-amber-600" />
              </div>
              <div className="text-2xl font-black text-amber-800">
                {trackerSummary.to_purchase_requests_count || 0} Requests{' '}
                <span className="text-sm font-bold text-slate-500">
                  ({trackerSummary.to_purchase_units_count || 0} units)
                </span>
              </div>
              <div className="pt-1 border-t border-slate-100 flex flex-wrap gap-1.5 text-[11px] text-slate-600">
                <span>In Transit: <strong>{trackerSummary.ordered_awaiting_delivery_units || 0}</strong></span>
                <span>•</span>
                <span>Need Replacement: <strong>{trackerSummary.replacement_needed_assets_count || 0}</strong></span>
              </div>
            </div>

            {/* Used vs Not Used Overall */}
            <div className="bg-white p-4 rounded-2xl border border-cyan-200 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold text-cyan-800 uppercase">Used vs Not Used (Total Stock)</span>
                <PackageCheck className="h-4 w-4 text-cyan-600" />
              </div>
              <div className="flex items-baseline gap-3">
                <div>
                  <span className="text-2xl font-black text-emerald-700">{trackerSummary.used_assets_count || 0}</span>
                  <span className="text-[11px] text-slate-500 ml-1">Used</span>
                </div>
                <span className="text-slate-300">/</span>
                <div>
                  <span className="text-2xl font-black text-amber-700">{trackerSummary.unused_assets_count || 0}</span>
                  <span className="text-[11px] text-slate-500 ml-1">Not Used</span>
                </div>
              </div>
              <div className="pt-1 border-t border-slate-100 flex gap-1.5 text-[11px]">
                <button
                  onClick={() => setTrackerFilter('used')}
                  className="px-2 py-0.5 rounded-full bg-blue-100 text-blue-800 font-semibold hover:opacity-80"
                >
                  Filter Used
                </button>
                <button
                  onClick={() => setTrackerFilter('unused')}
                  className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-semibold hover:opacity-80"
                >
                  Filter Not Used
                </button>
              </div>
            </div>

            {/* Repaired vs Still Needs Repair */}
            <div className="bg-white p-4 rounded-2xl border border-rose-200 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold text-rose-800 uppercase">Repaired vs Need Repair</span>
                <Wrench className="h-4 w-4 text-rose-600" />
              </div>
              <div className="flex items-baseline gap-3">
                <div>
                  <span className="text-2xl font-black text-indigo-800">{trackerSummary.repaired_items_count || 0}</span>
                  <span className="text-[11px] text-slate-500 ml-1">Repaired ({trackerSummary.total_repairs_completed || 0}×)</span>
                </div>
                <span className="text-slate-300">/</span>
                <div>
                  <span className="text-2xl font-black text-rose-700">{trackerSummary.needs_repair_count || 0}</span>
                  <span className="text-[11px] text-slate-500 ml-1">Need Repair</span>
                </div>
              </div>
              <div className="pt-1 border-t border-slate-100 flex flex-wrap gap-2 text-[11px] text-slate-600">
                <span>Parts Changed: <strong>{trackerSummary.total_parts_changed || 0}</strong></span>
                <span>•</span>
                <span>Warranty Active: <strong>{trackerSummary.under_warranty_count || 0}</strong></span>
              </div>
            </div>
          </div>

          {/* Purchase Requests Usage Breakdown (Purchased Items: Used vs Not Used) */}
          {trackerPurchases.length > 0 && (
            <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
              <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
                <div className="text-xs font-bold text-navy-900">
                  Purchase Orders &amp; Store Utilization Breakdown (Purchased → Used vs Still Not Used)
                </div>
                <span className="text-[11px] text-slate-500">{trackerPurchases.length} Purchase Record(s)</span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                      <th className="py-2.5 px-4">Request / PO #</th>
                      <th className="py-2.5 px-4">Purchased Item &amp; Company</th>
                      <th className="py-2.5 px-4">Order Status</th>
                      <th className="py-2.5 px-4">Qty (Ordered / Recd / Pending)</th>
                      <th className="py-2.5 px-4">In Purchased: Used vs Not Used</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {trackerPurchases.map((pr) => (
                      <tr key={pr.id} className="hover:bg-slate-50">
                        <td className="py-2.5 px-4 font-mono">
                          <div className="font-bold text-navy-900">{pr.request_number}</div>
                          {pr.po_number && <div className="text-[10px] text-indigo-700">{pr.po_number}</div>}
                        </td>
                        <td className="py-2.5 px-4">
                          <div className="font-bold text-slate-900">{pr.item_name}</div>
                          <div className="text-[10px] text-slate-500">{pr.supplier_name} • {pr.lab_name}</div>
                        </td>
                        <td className="py-2.5 px-4">
                          <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                            ['Received', 'Procured', 'Closed'].includes(pr.status)
                              ? 'bg-emerald-100 text-emerald-800'
                              : ['Ordered', 'Partially Received'].includes(pr.status)
                              ? 'bg-blue-100 text-blue-800'
                              : 'bg-amber-100 text-amber-800'
                          }`}>
                            {pr.status}
                          </span>
                          {pr.delivery_status && (
                            <div className="text-[10px] text-slate-500 mt-0.5">{pr.delivery_status}</div>
                          )}
                        </td>
                        <td className="py-2.5 px-4 font-semibold">
                          {pr.quantity} Ord / {pr.quantity_received} Recd / {pr.quantity_outstanding} Pending
                        </td>
                        <td className="py-2.5 px-4">
                          {pr.tracked_assets_count > 0 ? (
                            <div className="flex flex-wrap gap-1.5 text-[10px] font-bold">
                              <span className="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800">
                                {pr.used_count} Used in Lab
                              </span>
                              <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800">
                                {pr.unused_count} Not Used (In Store)
                              </span>
                            </div>
                          ) : (
                            <span className="text-[10px] text-slate-500">
                              {['Received', 'Procured', 'Closed'].includes(pr.status)
                                ? 'Received — link unit asset to track deployment'
                                : 'Awaiting Receipt'}
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Filter & Search Bar for Per-Item Inspector */}
          <div className="bg-white p-3.5 rounded-2xl border border-slate-200 space-y-3">
            <div className="flex flex-col md:flex-row gap-2.5 md:items-center justify-between">
              <div className="relative flex-1 max-w-md">
                <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  value={trackerSearch}
                  onChange={(e) => setTrackerSearch(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') loadTrackerData();
                  }}
                  placeholder="Search item ID, name, company, PO#, repaired part, or faulty part..."
                  className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-xl text-xs"
                />
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => loadTrackerData()}
                  className="px-3.5 py-2 bg-navy-900 text-white rounded-xl text-xs font-semibold"
                >
                  Search
                </button>
                {(trackerFilter !== 'all' || trackerSearch.trim() !== '') && (
                  <button
                    onClick={() => {
                      setTrackerFilter('all');
                      setTrackerSearch('');
                      loadTrackerData('');
                    }}
                    className="px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold"
                  >
                    Reset Filters
                  </button>
                )}
              </div>
            </div>

            <div className="flex flex-wrap gap-1.5 text-[11px]">
              {[
                { key: 'all', label: `All Items (${trackerSummary.total_assets || 0})` },
                { key: 'purchased_unused', label: `Purchased & Not Used (${trackerSummary.purchased_unused_count || 0})` },
                { key: 'purchased_used', label: `Purchased & Used (${trackerSummary.purchased_used_count || 0})` },
                { key: 'unused', label: `All Not Used / Store (${trackerSummary.unused_assets_count || 0})` },
                { key: 'used', label: `All Used in Labs (${trackerSummary.used_assets_count || 0})` },
                { key: 'needs_repair', label: `Still Needs Repair (${trackerSummary.needs_repair_count || 0})` },
                { key: 'repaired', label: `Repaired History (${trackerSummary.repaired_items_count || 0})` },
                { key: 'under_warranty', label: `Under Warranty (${trackerSummary.under_warranty_count || 0})` },
              ].map((f) => (
                <button
                  key={f.key}
                  onClick={() => setTrackerFilter(f.key)}
                  className={`px-2.5 py-1 rounded-full font-semibold border transition ${
                    trackerFilter === f.key
                      ? 'bg-indigo-600 text-white border-indigo-600'
                      : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </div>

          {/* Per-Item Lifecycle, Company, Warranty & Parts Table */}
          <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
            {trackerItems.length === 0 ? (
              <div className="p-10 text-center text-xs text-slate-500">No items match your current filter criteria.</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                      <th className="py-3 px-4">Equipment Item</th>
                      <th className="py-3 px-4">Used / Not Used &amp; PO</th>
                      <th className="py-3 px-4">Company &amp; Warranty</th>
                      <th className="py-3 px-4">Repaired &amp; Changed Count</th>
                      <th className="py-3 px-4">Repaired Part(s)</th>
                      <th className="py-3 px-4">Which Part Is Not Working</th>
                      <th className="py-3 px-4 text-right">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {trackerItems.map((it) => (
                      <tr key={it.id} className={it.needs_repair ? 'bg-rose-50/40' : it.is_unused ? 'bg-amber-50/40' : 'hover:bg-slate-50'}>
                        <td className="py-3 px-4">
                          <div className="font-bold text-slate-900">{it.name}</div>
                          <div className="text-[10px] font-mono text-slate-500">{it.asset_id}</div>
                          <div className="text-[10px] text-slate-500">{it.lab_name}</div>
                        </td>
                        <td className="py-3 px-4 space-y-1">
                          <span className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-bold ${
                            it.is_unused ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-800'
                          }`}>
                            {it.usage_status}
                          </span>
                          {it.purchase_ref && (
                            <div className="text-[10px] font-mono text-indigo-700">{it.purchase_ref}</div>
                          )}
                          <div className="text-[10px] text-slate-500">{it.location_status}</div>
                        </td>
                        <td className="py-3 px-4 space-y-1">
                          <div className="font-bold text-slate-900">{it.company}</div>
                          <div className="text-[10px] text-slate-500">Supplier: {it.supplier_name}</div>
                          <span className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-bold ${
                            it.warranty_status === 'Active'
                              ? 'bg-emerald-100 text-emerald-800'
                              : it.warranty_status === 'Expiring Soon'
                              ? 'bg-amber-100 text-amber-800'
                              : it.warranty_status === 'Expired'
                              ? 'bg-rose-100 text-rose-800'
                              : 'bg-slate-100 text-slate-600'
                          }`}>
                            Warranty: {it.warranty_status}
                            {it.remaining_warranty_days !== null && it.remaining_warranty_days >= 0 ? ` (${it.remaining_warranty_days}d)` : ''}
                          </span>
                        </td>
                        <td className="py-3 px-4 space-y-1">
                          <div className="font-bold text-navy-900">
                            Repaired: {it.repair_count}×
                          </div>
                          <div className="text-[10px] text-slate-600">
                            Parts Changed: <strong>{it.parts_changed_count}×</strong> • Replaced: <strong>{it.replacement_count}×</strong>
                          </div>
                          {it.location_changes_count > 0 && (
                            <div className="text-[10px] text-slate-500">Relocated: {it.location_changes_count}×</div>
                          )}
                        </td>
                        <td className="py-3 px-4 max-w-[200px]">
                          {it.repaired_parts?.length > 0 ? (
                            <div className="flex flex-wrap gap-1">
                              {it.repaired_parts.map((rp: any, idx: number) => (
                                <span key={idx} className="px-2 py-0.5 bg-blue-50 border border-blue-200 text-blue-900 rounded-md text-[10px] font-semibold">
                                  {rp.part_name}
                                </span>
                              ))}
                            </div>
                          ) : (
                            <span className="text-[10px] text-slate-400">None recorded</span>
                          )}
                        </td>
                        <td className="py-3 px-4 max-w-[220px]">
                          {it.non_working_parts?.length > 0 ? (
                            <div className="space-y-1">
                              {it.non_working_parts.map((np: any, idx: number) => (
                                <div key={idx} className="p-1.5 bg-rose-50 border border-rose-200 rounded-lg text-[10px] text-rose-900">
                                  <div className="font-bold">{np.part_issue}</div>
                                  <div className="text-rose-700">{np.details}</div>
                                </div>
                              ))}
                            </div>
                          ) : (
                            <span className="inline-flex items-center text-[10px] font-bold text-emerald-700">
                              <CheckCircle2 className="h-3 w-3 mr-1" />All Parts Working
                            </span>
                          )}
                        </td>
                        <td className="py-3 px-4 text-right whitespace-nowrap space-x-1.5">
                          <button
                            onClick={() => setSelectedTrackedItem(it)}
                            className="px-2.5 py-1 bg-indigo-50 hover:bg-indigo-100 text-indigo-800 border border-indigo-200 rounded-lg text-[11px] font-semibold"
                          >
                            <Eye className="h-3 w-3 inline mr-1" />Inspect
                          </button>
                          {(isStore || user?.role === 'ADMIN') && (
                            <button
                              onClick={() => openEditTrackedAsset(it)}
                              className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-300 rounded-lg text-[11px] font-semibold"
                            >
                              <Edit2 className="h-3 w-3 inline mr-1" />Edit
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
                      <td className="py-3 px-4 text-right space-x-1.5 whitespace-nowrap">
                        <button onClick={() => setSelectedComp(c)} className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 border border-slate-300 rounded-lg text-[11px] font-medium">View Side-by-Side</button>
                        {(isStore || user?.role === 'ADMIN') && (
                          <button
                            onClick={() => {
                              setEditingCompId(c.id);
                              setCAssetId(c.asset_id ? String(c.asset_id) : '');
                              setCRepairQuote(String(c.current_repair_quotation || 0));
                              setCSpareCost(String(c.spare_parts_cost || 0));
                              setCServiceCost(String(c.service_charges || 0));
                              setCTransportCost(String(c.transport_charges || 0));
                              setCRepairDays(String(c.estimated_repair_days || 5));
                              setCNewName(c.new_equipment_name || '');
                              setCNewSupplier(c.new_supplier_name || '');
                              setCNewQuote(String(c.new_quotation_amount || 0));
                              setCNewAddCost(String(c.new_additional_costs || 0));
                              setCNewInstallCost(String(c.new_installation_cost || 0));
                              setCRecommended(c.recommended_option || 'Purchase New Equipment');
                              setCReason(c.reason_for_recommendation || '');
                              setShowCompModal(true);
                            }}
                            className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 border border-slate-300 rounded-lg text-[11px] font-semibold"
                          >
                            <Edit2 className="h-3 w-3 inline mr-1" />Edit
                          </button>
                        )}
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
                      <td className="py-3 px-4 text-right space-x-1.5 whitespace-nowrap">
                        {(isStore || user?.role === 'ADMIN') && ['Pending Principal Approval', 'Additional Information Required', 'Revised Quotation Requested'].includes(p.status) && (
                          <button
                            onClick={() => {
                              setEditingPropId(p.id);
                              setPComparisonId(p.comparison_id ? String(p.comparison_id) : '');
                              setPAssetId(p.asset_id ? String(p.asset_id) : '');
                              setPEquipName(p.equipment_name || '');
                              setPRecommended(p.recommended_option || 'Purchase New Equipment');
                              setPAmount(String(p.amount_requested || 0));
                              setPReason(p.reason || '');
                              setPStoreRec(p.store_recommendation || '');
                              setShowPropModal(true);
                            }}
                            className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 border border-slate-300 rounded-lg text-[11px] font-semibold"
                          >
                            <Edit2 className="h-3 w-3 inline mr-1" />Edit
                          </button>
                        )}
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
              <h3 className="font-semibold text-sm">{editingCompId ? 'Edit Repair vs New Cost Comparison' : 'Prepare Repair vs New Purchase Cost Comparison'}</h3>
              <button onClick={() => { setShowCompModal(false); setEditingCompId(null); }}><X className="h-5 w-5" /></button>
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
              <h3 className="font-semibold text-sm">{editingPropId ? 'Edit Principal Funding Proposal' : 'Submit Principal Funding Proposal'}</h3>
              <button onClick={() => { setShowPropModal(false); setEditingPropId(null); }}><X className="h-5 w-5" /></button>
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

      {/* MODAL: SERVER FULL ITEM TRACKER INSPECTOR */}
      {selectedTrackedItem && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-2xl w-full overflow-hidden border border-slate-200 max-h-[88vh] flex flex-col">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <div>
                <h3 className="font-semibold text-sm">{selectedTrackedItem.name}</h3>
                <div className="text-[11px] text-slate-300 font-mono">
                  {selectedTrackedItem.asset_id} • {selectedTrackedItem.lab_name}
                </div>
              </div>
              <button onClick={() => setSelectedTrackedItem(null)}><X className="h-5 w-5" /></button>
            </div>
            <div className="p-5 overflow-y-auto space-y-4 text-xs">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5">
                <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-[10px] text-slate-500">Usage Status</div>
                  <div className="font-bold text-navy-900 mt-0.5">{selectedTrackedItem.usage_status}</div>
                </div>
                <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-[10px] text-slate-500">Company / Brand</div>
                  <div className="font-bold text-navy-900 mt-0.5">{selectedTrackedItem.company}</div>
                </div>
                <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-[10px] text-slate-500">Times Repaired</div>
                  <div className="font-bold text-navy-900 mt-0.5">{selectedTrackedItem.repair_count} time(s)</div>
                </div>
                <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-[10px] text-slate-500">Changed / Replaced</div>
                  <div className="font-bold text-navy-900 mt-0.5">
                    {selectedTrackedItem.parts_changed_count} parts • {selectedTrackedItem.replacement_count} repl
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="p-3 bg-blue-50 border border-blue-200 rounded-xl space-y-1">
                  <div className="font-bold text-blue-900">Purchase, Company &amp; Service Centre</div>
                  <div>PO / Invoice Ref: <strong>{selectedTrackedItem.purchase_ref || 'Not Recorded'}</strong></div>
                  <div>Supplier: <strong>{selectedTrackedItem.supplier_name}</strong></div>
                  {selectedTrackedItem.supplier_phone && <div>Phone: {selectedTrackedItem.supplier_phone}</div>}
                  {selectedTrackedItem.purchase_cost != null && (
                    <div>Cost: <strong>₹{Number(selectedTrackedItem.purchase_cost).toLocaleString()}</strong></div>
                  )}
                  {selectedTrackedItem.service_centre_details && (
                    <div>Service Centre: {selectedTrackedItem.service_centre_details}</div>
                  )}
                </div>

                <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-xl space-y-1">
                  <div className="font-bold text-emerald-900">Warranty &amp; Guarantee Coverage</div>
                  <div>Warranty Status: <strong>{selectedTrackedItem.warranty_status}</strong></div>
                  <div>Warranty Duration: {selectedTrackedItem.warranty_duration || 'Not Recorded'}</div>
                  <div>Guarantee Status: <strong>{selectedTrackedItem.guarantee_status}</strong></div>
                  <div>Guarantee Duration: {selectedTrackedItem.guarantee_duration || 'Not Recorded'}</div>
                </div>
              </div>

              <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl space-y-1.5">
                <div className="font-bold text-rose-900">Which Part Is Not Working Currently</div>
                {selectedTrackedItem.non_working_parts?.length > 0 ? (
                  selectedTrackedItem.non_working_parts.map((np: any, idx: number) => (
                    <div key={idx} className="p-2 bg-white rounded-lg border border-rose-200">
                      <div className="font-bold text-rose-900">[{np.fault_number}] {np.part_issue} ({np.status})</div>
                      <div className="text-rose-700 mt-0.5">{np.details}</div>
                    </div>
                  ))
                ) : (
                  <div className="text-emerald-800 font-semibold">No non-working parts reported — equipment fully operational.</div>
                )}
              </div>

              <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl space-y-1.5">
                <div className="font-bold text-navy-900">Repaired &amp; Replaced Parts History</div>
                {selectedTrackedItem.repaired_parts?.length > 0 ? (
                  selectedTrackedItem.repaired_parts.map((rp: any, idx: number) => (
                    <div key={idx} className="p-2 bg-white rounded-lg border border-slate-200 flex justify-between items-center">
                      <div>
                        <div className="font-bold text-slate-900">{rp.part_name} (Qty: {rp.quantity || 1})</div>
                        <div className="text-[10px] text-slate-500">
                          Ref: {rp.source} {rp.part_number ? `• Part# ${rp.part_number}` : ''}
                        </div>
                      </div>
                      <div className="text-right">
                        <div className="font-bold text-navy-900">₹{(rp.unit_cost || 0).toLocaleString()}</div>
                        <div className="text-[10px] text-slate-400">
                          {rp.date ? new Date(rp.date).toLocaleDateString() : ''}
                        </div>
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="text-slate-500">No part replacements or repairs logged yet.</div>
                )}
              </div>

              <div className="flex justify-end gap-2 pt-1">
                <button
                  onClick={() => {
                    const id = selectedTrackedItem.id;
                    setSelectedTrackedItem(null);
                    handleViewTimeline(id);
                  }}
                  className="px-3.5 py-2 bg-slate-100 hover:bg-slate-200 text-slate-800 rounded-xl font-semibold"
                >
                  <History className="h-3.5 w-3.5 inline mr-1" />View Chronological Timeline
                </button>
                <button
                  onClick={() => setSelectedTrackedItem(null)}
                  className="px-4 py-2 bg-navy-900 text-white rounded-xl font-semibold"
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: EDIT TRACKED ITEM / WARRANTY / LOCATION */}
      {editingTrackerAsset && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-xl w-full overflow-hidden border border-slate-200 max-h-[88vh] flex flex-col">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <h3 className="font-semibold text-sm">Edit Equipment Master &amp; Usage: {editingTrackerAsset.asset_id}</h3>
              <button onClick={() => setEditingTrackerAsset(null)}><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleSaveTrackerAssetEdit} className="p-5 overflow-y-auto space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold mb-1">Company / Brand</label>
                  <input type="text" value={tBrand} onChange={(e) => setTBrand(e.target.value)} placeholder="e.g. Dell, HP, Cisco" className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
                <div>
                  <label className="block font-semibold mb-1">Supplier Name</label>
                  <input type="text" value={tSupplier} onChange={(e) => setTSupplier(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold mb-1">Usage / Location Status</label>
                  <select value={tLocationStatus} onChange={(e) => setTLocationStatus(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                    <option value="Assigned to Laboratory">Used (Assigned to Laboratory)</option>
                    <option value="Available in Store">Not Used (Available in Store)</option>
                    <option value="Installation Pending">Not Used (Installation Pending)</option>
                    <option value="At Technician / Service Centre">At Technician / Service Centre</option>
                    <option value="Sent for Repair">Sent for Repair</option>
                  </select>
                </div>
                <div>
                  <label className="block font-semibold mb-1">Condition</label>
                  <select value={tCondition} onChange={(e) => setTCondition(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                    <option value="Working">Working</option>
                    <option value="Not Working">Not Working</option>
                    <option value="Repair Required">Repair Required</option>
                    <option value="Under Maintenance">Under Maintenance</option>
                    <option value="Beyond Repair">Beyond Repair</option>
                    <option value="Recommended for E-Waste">Recommended for E-Waste</option>
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold mb-1">Current Custodian</label>
                  <input type="text" value={tCustodian} onChange={(e) => setTCustodian(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
                <div>
                  <label className="block font-semibold mb-1">Supplier Phone</label>
                  <input type="text" value={tPhone} onChange={(e) => setTPhone(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
              </div>
              <div>
                <label className="block font-semibold mb-1">Service Centre Details</label>
                <input type="text" value={tServiceCentre} onChange={(e) => setTServiceCentre(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>
              <div className="p-3 bg-blue-50 border border-blue-200 rounded-xl space-y-2">
                <label className="flex items-center space-x-2 cursor-pointer font-semibold">
                  <input type="checkbox" checked={tWarrantyAvail} onChange={(e) => setTWarrantyAvail(e.target.checked)} className="rounded" />
                  <span>Warranty Available</span>
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <input type="text" placeholder="Warranty Duration (e.g. 2 Years)" value={tWarrantyDuration} onChange={(e) => setTWarrantyDuration(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded-lg" />
                  <input type="date" value={tWarrantyExpiry} onChange={(e) => setTWarrantyExpiry(e.target.value)} className="px-2.5 py-1.5 border border-slate-300 rounded-lg" />
                </div>
              </div>
              <div>
                <label className="block font-semibold mb-1">Update Reason</label>
                <input type="text" value={tEditReason} onChange={(e) => setTEditReason(e.target.value)} placeholder="Reason for update..." className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>
              <div className="flex justify-end gap-2 pt-1">
                <button type="button" onClick={() => setEditingTrackerAsset(null)} className="px-4 py-2 bg-slate-100 rounded-xl font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-xl font-semibold">Save Item Changes</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: CHRONOLOGICAL EQUIPMENT TIMELINE */}
      {timelineData && (
        <div
          className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={() => setTimelineData(null)}
        >
          <div
            className="w-full max-w-3xl max-h-[85vh] flex flex-col rounded-2xl border border-slate-700/80 bg-[#0B1221] text-white shadow-2xl overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="bg-[#0E1729] border-b border-slate-800 px-5 py-4 flex justify-between items-center">
              <div className="flex items-center gap-2.5 min-w-0">
                <div className="p-2 rounded-xl bg-blue-500/15 border border-blue-400/30 text-sky-300 shrink-0">
                  <History className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <h3 className="font-bold text-sm text-white truncate">
                    Chronological Timeline: {timelineData.asset_code} ({timelineData.asset_name})
                  </h3>
                  <p className="text-[11px] text-slate-400">
                    Complete recorded lifecycle history ({(timelineData.events || []).length} events)
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setTimelineData(null)}
                className="text-slate-400 hover:text-white p-1 rounded-lg shrink-0"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="p-5 overflow-y-auto space-y-3.5 text-xs">
              {(timelineData.events || []).length === 0 ? (
                <div className="py-10 text-center text-slate-400">
                  No timeline events recorded yet for this asset.
                </div>
              ) : (
                (timelineData.events || []).map((ev: any, idx: number) => {
                  const cat = String(ev.category || 'Event');
                  const catLow = cat.toLowerCase();
                  const isPurchase = catLow.includes('purchase');
                  const isMovement = catLow.includes('movement') || catLow.includes('repair') || catLow.includes('service');

                  const iconWrapClass = isPurchase
                    ? 'bg-violet-500/20 border-violet-400/40 text-violet-300 shadow-[0_0_14px_rgba(167,139,250,0.3)]'
                    : isMovement
                    ? 'bg-blue-500/20 border-sky-400/45 text-sky-300 shadow-[0_0_14px_rgba(56,189,248,0.3)]'
                    : 'bg-cyan-500/20 border-cyan-400/40 text-cyan-300 shadow-[0_0_14px_rgba(34,211,238,0.25)]';

                  const badgeClass = isPurchase
                    ? 'bg-violet-500/20 border-violet-400/40 text-violet-200'
                    : isMovement
                    ? 'bg-blue-500/20 border-blue-400/40 text-sky-200'
                    : 'bg-cyan-500/20 border-cyan-400/40 text-cyan-200';

                  const detailParts = String(ev.details || '').split('|').map((s) => s.trim()).filter(Boolean);

                  return (
                    <div
                      key={idx}
                      className="rounded-2xl border border-slate-700/75 bg-[#111B30] hover:border-sky-500/40 transition p-4 flex flex-col sm:flex-row sm:items-center gap-4"
                    >
                      <div className="flex items-start gap-3.5 flex-1 min-w-0">
                        <div className={`h-11 w-11 rounded-full border flex items-center justify-center shrink-0 ${iconWrapClass}`}>
                          {isPurchase ? (
                            <ShoppingCart className="h-5 w-5" />
                          ) : isMovement ? (
                            <Wrench className="h-5 w-5" />
                          ) : (
                            <History className="h-5 w-5" />
                          )}
                        </div>
                        <div className="min-w-0 space-y-1.5 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold border ${badgeClass}`}>
                              {cat}
                            </span>
                            <span className="font-bold text-sm text-white">{ev.title}</span>
                          </div>
                          {detailParts.length > 0 && (
                            <div className="space-y-1 text-[11px] text-slate-300">
                              {detailParts.map((part, pIdx) => (
                                <div key={pIdx} className="flex items-center gap-1.5">
                                  {pIdx === 0 ? (
                                    <MapPin className="h-3.5 w-3.5 text-sky-400 shrink-0" />
                                  ) : (
                                    <Clock className="h-3.5 w-3.5 text-slate-400 shrink-0" />
                                  )}
                                  <span>{part}</span>
                                </div>
                              ))}
                            </div>
                          )}
                          <div className="flex items-center gap-1.5 text-[11px] text-slate-400 pt-0.5">
                            <UserIcon className="h-3.5 w-3.5 text-slate-400 shrink-0" />
                            <span>By: <strong className="text-slate-200">{ev.actor || 'System'}</strong></span>
                          </div>
                        </div>
                      </div>

                      <div className="sm:border-l sm:border-slate-700/70 sm:pl-4 sm:min-w-[165px] flex items-center gap-1.5 text-[11px] text-slate-300 shrink-0">
                        <Calendar className="h-3.5 w-3.5 text-sky-400 shrink-0" />
                        <span>{ev.timestamp ? new Date(ev.timestamp).toLocaleString() : '—'}</span>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
