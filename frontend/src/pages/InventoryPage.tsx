import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../services/api';
import {
  Box,
  Plus,
  Search,
  Download,
  QrCode,
  Edit2,
  AlertTriangle,
  History,
  CheckCircle,
  XCircle,
  X,
  ChevronLeft,
  ChevronRight,
  ArrowUpDown,
  Wrench,
  Clock,
  Layers,
  Archive,
  Info,
  Trash2,
  Activity,
  Cpu,
  Wifi,
  WifiOff,
  Thermometer,
  ShieldCheck,
  RefreshCw,
  Zap
} from 'lucide-react';
import { QRPrintModal } from '../components/QRPrintModal';

interface Asset {
  id: number;
  asset_id: string;
  name: string;
  category: string;
  serial_number?: string;
  manufacturer?: string;
  model?: string;
  brand?: string;
  technical_specs?: string;
  quantity?: number;
  condition?: string;
  location_status?: string;
  current_custodian?: string;
  previous_location?: string;
  last_movement_at?: string;
  expected_return_date?: string;
  po_or_invoice_number?: string;
  total_purchase_cost?: number;
  purchase_ref_number?: string;
  installation_date?: string;
  supplier_name?: string;
  supplier_address?: string;
  supplier_contact_person?: string;
  supplier_phone?: string;
  supplier_email?: string;
  supplier_website?: string;
  manufacturer_contact?: string;
  service_centre_details?: string;
  service_provider_contact?: string;
  warranty_available?: boolean;
  warranty_start_date?: string;
  warranty_duration?: string;
  warranty_terms?: string;
  warranty_covered_parts?: string;
  extended_warranty_info?: string;
  warranty_status?: string;
  remaining_warranty_days?: number;
  warranty_expiring_soon?: boolean;
  guarantee_available?: boolean;
  guarantee_start_date?: string;
  guarantee_end_date?: string;
  guarantee_duration?: string;
  guarantee_status?: string;
  remaining_guarantee_days?: number;
  guarantee_expiring_soon?: boolean;
  lab_id: number;
  lab_name?: string;
  location_in_lab?: string;
  status: string;
  qr_code: string;
  purchase_date?: string;
  purchase_cost?: number;
  warranty_expiry?: string;
  defect_count?: number;
  created_at: string;
  telemetry?: {
    is_online?: boolean;
    ip_address?: string;
    cpu_usage?: number;
    ram_usage?: number;
    disk_usage?: number;
    temperature?: number;
    hardware_status?: string;
    auto_detected_issue?: string;
    last_heartbeat_at?: string;
  };
}

interface BulkItem {
  id: number;
  name: string;
  category: string;
  lab_id: number;
  lab_name?: string;
  total_quantity: number;
  working_quantity: number;
  damaged_quantity: number;
  missing_quantity: number;
  under_repair_quantity: number;
  in_use_count?: number;
  remaining_available?: number;
  min_threshold: number;
  is_low_stock?: boolean;
  qr_code?: string;
}

interface EquipmentAllocation {
  id: number;
  equipment_id_code: string;
  equipment_name: string;
  asset_id?: number;
  bulk_id?: number;
  lab_id: number;
  lab_name?: string;
  assigned_to_person: string;
  assigned_department?: string;
  assigned_location?: string;
  quantity: number;
  allocated_date: string;
  returned_date?: string;
  condition: string;
  availability_status: string;
  notes?: string;
  allocated_by_name?: string;
}

interface Laboratory {
  id: number;
  name: string;
  code: string;
}

interface InventorySummary {
  total_active_assets: number;
  working_assets: number;
  damaged_assets: number;
  missing_assets: number;
  under_repair_assets: number;
  fault_reported_assets: number;
  retired_assets: number;
  low_stock_bulk_items: number;
}

interface AssetHistoryEvent {
  id: number;
  user_name?: string;
  action: string;
  previous_status?: string;
  new_status?: string;
  quantity_changed?: number;
  reason: string;
  timestamp: string;
}

interface AssetDetail extends Asset {
  laboratory_name?: string;
  department_name?: string;
  history: AssetHistoryEvent[];
  active_fault?: any;
  documents?: any[];
  movements?: any[];
  defect_history?: any[];
  allocations?: EquipmentAllocation[];
  components?: any[];
  component_replacements?: any[];
  tracking_type?: string;
  expected_lifespan_years?: number;
  age_years?: number;
  remaining_lifespan_years?: number;
  lifespan_status?: string;
  room_type?: string;
  previous_repair_expenses?: number;
}

// Validated transitions mapping for UI
const ALLOWED_TRANSITIONS: Record<string, string[]> = {
  'Working': ['Fault reported', 'Damaged', 'Missing', 'Retired'],
  'Fault reported': ['Under repair', 'Working', 'Damaged', 'Replacement requested', 'Retired'],
  'Under repair': ['Working', 'Damaged', 'Replacement requested', 'Retired'],
  'Damaged': ['Under repair', 'Replacement requested', 'Working', 'Retired'],
  'Missing': ['Working', 'Retired'],
  'Replacement requested': ['Working', 'Retired'],
  'Retired': []
};

export const InventoryPage: React.FC = () => {
  const { user } = useAuth();
  const [tab, setTab] = useState<'assets' | 'bulk' | 'allocations' | 'computer-sets'>('assets');
  const [computerSetsData, setComputerSetsData] = useState<{ computer_sets: any[]; spare_and_component_pool: any[]; replacement_history: any[] }>({
    computer_sets: [],
    spare_and_component_pool: [],
    replacement_history: [],
  });
  const [showCreateSetModal, setShowCreateSetModal] = useState(false);
  const [newSetCode, setNewSetCode] = useState('');
  const [newSetName, setNewSetName] = useState('');
  const [newSetLabId, setNewSetLabId] = useState(1);
  const [newSetMfg, setNewSetMfg] = useState('Dell OptiPlex');
  const [replaceModalCtx, setReplaceModalCtx] = useState<{ setObj: any; oldComp: any } | null>(null);
  const [replaceNewCompId, setReplaceNewCompId] = useState<string>('');
  const [replaceOldCondition, setReplaceOldCondition] = useState('Damaged');
  const [replaceReason, setReplaceReason] = useState('');
  const [replaceErr, setReplaceErr] = useState<string | null>(null);
  const [allocationsList, setAllocationsList] = useState<EquipmentAllocation[]>([]);
  const [usageSummary, setUsageSummary] = useState<any[]>([]);
  const [allocFilterStatus, setAllocFilterStatus] = useState<string>('');
  const [showAllocModal, setShowAllocModal] = useState(false);
  const [allocTargetBulk, setAllocTargetBulk] = useState<BulkItem | null>(null);
  const [allocTargetAsset, setAllocTargetAsset] = useState<Asset | null>(null);
  const [allocPerson, setAllocPerson] = useState('');
  const [allocDept, setAllocDept] = useState('AI & Data Science');
  const [allocLocation, setAllocLocation] = useState('');
  const [allocEquipCode, setAllocEquipCode] = useState('');
  const [allocQty, setAllocQty] = useState(1);
  const [allocCondition, setAllocCondition] = useState('Working');
  const [allocNotes, setAllocNotes] = useState('');
  const [allocError, setAllocError] = useState<string | null>(null);
  const [allocSaving, setAllocSaving] = useState(false);
  const [labs, setLabs] = useState<Laboratory[]>([]);
  const [selectedLab, setSelectedLab] = useState<string>('');
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [warrantyFilter, setWarrantyFilter] = useState('');
  const [guaranteeFilter, setGuaranteeFilter] = useState('');
  const [includeRetired, setIncludeRetired] = useState(false);

  // Asset Master Document Upload State
  const [docType, setDocType] = useState('Purchase Invoice');
  const [docTitle, setDocTitle] = useState('');
  const [docFile, setDocFile] = useState<File | null>(null);
  const [docUploading, setDocUploading] = useState(false);

  // Pagination & Sorting
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [totalPages, setTotalPages] = useState(1);
  const [totalCount, setTotalCount] = useState(0);
  const [sortBy, setSortBy] = useState('created_at');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');

  const [assets, setAssets] = useState<Asset[]>([]);
  const [bulkItems, setBulkItems] = useState<BulkItem[]>([]);
  const [summary, setSummary] = useState<InventorySummary | null>(null);
  const [loading, setLoading] = useState(false);

  // Lifecycle History Modal
  const [selectedAssetDetail, setSelectedAssetDetail] = useState<AssetDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  // Edit Asset Modal
  const [editingAsset, setEditingAsset] = useState<Asset | null>(null);
  const [editName, setEditName] = useState('');
  const [editCategory, setEditCategory] = useState('');
  const [editSerial, setEditSerial] = useState('');
  const [editMfg, setEditMfg] = useState('');
  const [editModel, setEditModel] = useState('');
  const [editLocation, setEditLocation] = useState('');
  const [editCost, setEditCost] = useState<number | ''>('');
  const [editBrand, setEditBrand] = useState('');
  const [editSupplier, setEditSupplier] = useState('');
  const [editCondition, setEditCondition] = useState('Working');
  const [editLocStatus, setEditLocStatus] = useState('Assigned to Laboratory');
  const [editWarDuration, setEditWarDuration] = useState('');

  // Inline Edit Guarantee State (inside Asset Master Record modal)
  const [editingGuarantee, setEditingGuarantee] = useState(false);
  const [gAvailable, setGAvailable] = useState(false);
  const [gDuration, setGDuration] = useState('');
  const [gStartDate, setGStartDate] = useState('');
  const [gEndDate, setGEndDate] = useState('');
  const [gSaving, setGSaving] = useState(false);
  const [editWarExpiry, setEditWarExpiry] = useState('');
  const [editReason, setEditReason] = useState('');
  const [editError, setEditError] = useState<string | null>(null);

  // Edit Bulk Modal
  const [editingBulk, setEditingBulk] = useState<BulkItem | null>(null);
  const [bEditName, setBEditName] = useState('');
  const [bEditCategory, setBEditCategory] = useState('');
  const [bEditMinThreshold, setBEditMinThreshold] = useState(5);

  // Register Asset Modal
  const [showAddAsset, setShowAddAsset] = useState(false);
  const [newAssetId, setNewAssetId] = useState('');
  const [newName, setNewName] = useState('');
  const [newCategory, setNewCategory] = useState('Computing');
  const [newSerial, setNewSerial] = useState('');
  const [newMfg, setNewMfg] = useState('');
  const [newModel, setNewModel] = useState('');
  const [newLabId, setNewLabId] = useState<number>(1);
  const [newLocation, setNewLocation] = useState('');
  const [newCost, setNewCost] = useState<number | ''>('');
  const [newTrackingType, setNewTrackingType] = useState('Individual Asset');
  const [newLifespan, setNewLifespan] = useState<number | ''>(5);
  const [aiClassifyResult, setAiClassifyResult] = useState<any>(null);
  const [aiClassifying, setAiClassifying] = useState(false);
  const [addError, setAddError] = useState<string | null>(null);

  // Status Modal
  const [showStatusModal, setShowStatusModal] = useState<Asset | null>(null);
  const [newStatus, setNewStatus] = useState('Working');
  const [statusReason, setStatusReason] = useState('');
  const [statusError, setStatusError] = useState<string | null>(null);

  // Adjust Bulk Modal
  const [showAdjustBulk, setShowAdjustBulk] = useState<BulkItem | null>(null);
  const [bulkWorking, setBulkWorking] = useState(0);
  const [bulkDamaged, setBulkDamaged] = useState(0);
  const [bulkMissing, setBulkMissing] = useState(0);
  const [bulkRepair, setBulkRepair] = useState(0);
  const [bulkReason, setBulkReason] = useState('');
  const [bulkError, setBulkError] = useState<string | null>(null);

  // Print Label state
  const [printLabelData, setPrintLabelData] = useState<any>(null);

  // Remove Equipment Modal State
  const [assetToDelete, setAssetToDelete] = useState<Asset | null>(null);
  const [deleteReason, setDeleteReason] = useState('');
  const [permanentDelete, setPermanentDelete] = useState(false);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  // Remove Bulk Item Modal State
  const [bulkToDelete, setBulkToDelete] = useState<BulkItem | null>(null);
  const [deleteBulkReason, setDeleteBulkReason] = useState('');
  const [deleteBulkLoading, setDeleteBulkLoading] = useState(false);
  const [deleteBulkError, setDeleteBulkError] = useState<string | null>(null);

  // IoT Telemetry State
  const [showTelemetryModal, setShowTelemetryModal] = useState(false);
  const [telemetryData, setTelemetryData] = useState<any>(null);
  const [telemetryLoading, setTelemetryLoading] = useState(false);
  const [telemetryActionMsg, setTelemetryActionMsg] = useState<string | null>(null);
  const [simulatingAssetId, setSimulatingAssetId] = useState<string>('SMVITM-AIDS-F106-PC-01');
  const [simulatingEventType, setSimulatingEventType] = useState<'overheating' | 'ram_fail' | 'healthy'>('overheating');

  const canEdit = user?.role === 'LAB_INSTRUCTOR' || user?.role === 'ADMIN' || user?.role === 'SERVER';

  useEffect(() => {
    loadLabs();
  }, []);

  useEffect(() => {
    loadSummary();
    loadInventory();
  }, [selectedLab, statusFilter, categoryFilter, warrantyFilter, guaranteeFilter, search, tab, page, pageSize, sortBy, sortOrder, includeRetired]);

  useEffect(() => {
    if (showTelemetryModal) {
      loadTelemetryOverview();
    }
  }, [showTelemetryModal, selectedLab]);

  // Global Escape key listener to close any active modal
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setSelectedAssetDetail(null);
        setEditingAsset(null);
        setShowStatusModal(null);
        setShowAdjustBulk(null);
        setShowTelemetryModal(false);
        setShowAllocModal(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const loadTelemetryOverview = async () => {
    setTelemetryLoading(true);
    try {
      const data = await apiRequest(`/telemetry/overview${selectedLab ? `?lab_id=${selectedLab}` : ''}`);
      setTelemetryData(data);
    } catch (err) {
      console.error('Failed to load telemetry overview', err);
    } finally {
      setTelemetryLoading(false);
    }
  };

  const handleRunDiagnosticScan = async () => {
    setTelemetryLoading(true);
    setTelemetryActionMsg(null);
    try {
      const res: any = await apiRequest(`/telemetry/scan-and-diagnose${selectedLab ? `?lab_id=${selectedLab}` : ''}`, {
        method: 'POST'
      });
      setTelemetryActionMsg(res.message);
      await loadTelemetryOverview();
      await loadInventory();
      await loadSummary();
    } catch (err: any) {
      setTelemetryActionMsg(`Scan failed: ${err.message}`);
    } finally {
      setTelemetryLoading(false);
    }
  };

  const handleSimulateIoTEvent = async () => {
    setTelemetryLoading(true);
    setTelemetryActionMsg(null);
    try {
      const res: any = await apiRequest(
        `/telemetry/simulate-iot?asset_id=${encodeURIComponent(simulatingAssetId)}&event_type=${simulatingEventType}`,
        { method: 'POST' }
      );
      setTelemetryActionMsg(res.auto_action_taken || res.message || 'Telemetry event processed successfully.');
      await loadTelemetryOverview();
      await loadInventory();
      await loadSummary();
    } catch (err: any) {
      setTelemetryActionMsg(`Simulation failed: ${err.message}`);
    } finally {
      setTelemetryLoading(false);
    }
  };

  const loadLabs = async () => {
    try {
      const data = await apiRequest<Laboratory[]>('/labs');
      setLabs(data);
      if (data.length > 0) {
        setNewLabId(prev => (prev && data.some(l => l.id === prev) ? prev : data[0].id));
      }
    } catch (err) {
      console.error(err);
    }
  };

  const loadSummary = async () => {
    try {
      let endpoint = `/inventory/summary`;
      if (selectedLab) endpoint += `?lab_id=${selectedLab}`;
      const data = await apiRequest<InventorySummary>(endpoint);
      setSummary(data);
    } catch (err) {
      console.error('Failed to load inventory summary:', err);
    }
  };

  const loadInventory = async () => {
    setLoading(true);
    try {
      if (tab === 'assets') {
        let endpoint = `/inventory/assets?page=${page}&page_size=${pageSize}&sort_by=${sortBy}&sort_order=${sortOrder}`;
        if (selectedLab) endpoint += `&lab_id=${selectedLab}`;
        if (statusFilter) endpoint += `&status=${encodeURIComponent(statusFilter)}`;
        if (categoryFilter) endpoint += `&category=${encodeURIComponent(categoryFilter)}`;
        if (warrantyFilter) endpoint += `&warranty_status=${encodeURIComponent(warrantyFilter)}`;
        if (guaranteeFilter) endpoint += `&guarantee_status=${encodeURIComponent(guaranteeFilter)}`;
        if (search) endpoint += `&search=${encodeURIComponent(search)}`;
        if (includeRetired) endpoint += `&include_retired=true`;

        const res = await apiRequest<any>(endpoint);
        if (res && res.items) {
          setAssets(res.items);
          setTotalCount(res.total);
          setTotalPages(res.total_pages);
        } else if (Array.isArray(res)) {
          setAssets(res);
          setTotalCount(res.length);
          setTotalPages(1);
        }
      } else if (tab === 'bulk') {
        let endpoint = `/inventory/bulk?`;
        if (selectedLab) endpoint += `lab_id=${selectedLab}&`;
        const data = await apiRequest<BulkItem[]>(endpoint);
        setBulkItems(data);
      } else if (tab === 'allocations') {
        await loadAllocationsData();
      } else {
        await loadComputerSets();
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const loadComputerSets = async () => {
    try {
      let url = `/inventory/computer-sets`;
      if (selectedLab) url += `?lab_id=${selectedLab}`;
      const res = await apiRequest<any>(url);
      setComputerSetsData(res);
    } catch (err) {
      console.error('Failed to load computer sets', err);
    }
  };

  const handleCreateComputerSet = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSetCode.trim()) return;
    try {
      await apiRequest('/inventory/computer-sets/create', {
        method: 'POST',
        body: JSON.stringify({
          computer_set_code: newSetCode.trim(),
          set_name: newSetName.trim() || `Computer Set ${newSetCode.trim().toUpperCase()}`,
          lab_id: Number(newSetLabId),
          manufacturer: newSetMfg.trim() || 'Dell',
        }),
      });
      setShowCreateSetModal(false);
      setNewSetCode('');
      setNewSetName('');
      await loadComputerSets();
      await loadSummary();
    } catch (err: any) {
      alert(err.message || 'Failed to register computer set');
    }
  };

  const handleReplaceComponent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!replaceModalCtx || !replaceNewCompId || !replaceReason.trim()) {
      setReplaceErr('Please select a replacement component and provide a reason.');
      return;
    }
    setReplaceErr(null);
    try {
      await apiRequest('/inventory/computer-sets/replace-component', {
        method: 'POST',
        body: JSON.stringify({
          computer_set_id: replaceModalCtx.setObj.id,
          old_component_id: replaceModalCtx.oldComp.id,
          new_component_id: Number(replaceNewCompId),
          old_component_condition: replaceOldCondition,
          reason: replaceReason.trim(),
        }),
      });
      setReplaceModalCtx(null);
      setReplaceNewCompId('');
      setReplaceReason('');
      await loadComputerSets();
    } catch (err: any) {
      setReplaceErr(err.message || 'Failed to replace component');
    }
  };

  const handleAiClassifyNewItem = async () => {
    if (!newName.trim()) return;
    setAiClassifying(true);
    try {
      const res = await apiRequest<any>('/ai/classify-item', {
        method: 'POST',
        body: JSON.stringify({
          item_name: newName.trim(),
          description: `${newMfg} ${newModel}`.trim() || undefined,
          lab_id: Number(newLabId),
          quantity: 1,
        }),
      });
      setAiClassifyResult(res);
      if (res.suggested_category) setNewCategory(res.suggested_category);
      if (res.suggested_tracking_type) setNewTrackingType(res.suggested_tracking_type);
    } catch (err) {
      console.error('AI classification failed', err);
    } finally {
      setAiClassifying(false);
    }
  };

  const loadAllocationsData = async () => {
    try {
      let allocUrl = `/inventory/allocations?`;
      if (selectedLab) allocUrl += `lab_id=${selectedLab}&`;
      if (allocFilterStatus) allocUrl += `availability_status=${encodeURIComponent(allocFilterStatus)}&`;
      let usageUrl = `/inventory/usage-summary`;
      if (selectedLab) usageUrl += `?lab_id=${selectedLab}`;
      const [allocRes, usageRes] = await Promise.all([
        apiRequest<EquipmentAllocation[]>(allocUrl),
        apiRequest<any[]>(usageUrl),
      ]);
      setAllocationsList(allocRes);
      setUsageSummary(usageRes);
    } catch (err) {
      console.error('Failed to load allocations', err);
    }
  };

  const handleOpenAllocForBulk = async (bulk: BulkItem) => {
    setAllocTargetBulk(bulk);
    setAllocTargetAsset(null);
    setAllocPerson('');
    setAllocDept('AI & Data Science');
    setAllocLocation(bulk.lab_name ? `${bulk.lab_name} Workstation` : 'Workstation');
    setAllocEquipCode(`${bulk.name.slice(0, 3).toUpperCase()}-UNIT-${String((bulk.in_use_count || 0) + 1).padStart(2, '0')}`);
    setAllocQty(1);
    setAllocCondition('Working');
    setAllocNotes('');
    setAllocError(null);
    setShowAllocModal(true);
    await loadAllocationsData();
  };

  const handleOpenAllocForAsset = (asset: Asset) => {
    setAllocTargetAsset(asset);
    setAllocTargetBulk(null);
    setAllocPerson('');
    setAllocDept('AI & Data Science');
    setAllocLocation(asset.location_in_lab || asset.lab_name || 'Lab Bench');
    setAllocEquipCode(asset.asset_id);
    setAllocQty(1);
    setAllocCondition(asset.condition || 'Working');
    setAllocNotes('');
    setAllocError(null);
    setShowAllocModal(true);
  };

  const handleCreateAllocation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!allocPerson.trim()) {
      setAllocError('Please enter the assigned person or lab user name.');
      return;
    }
    setAllocSaving(true);
    setAllocError(null);
    try {
      await apiRequest('/inventory/allocations', {
        method: 'POST',
        body: JSON.stringify({
          asset_id: allocTargetAsset ? allocTargetAsset.id : null,
          bulk_id: allocTargetBulk ? allocTargetBulk.id : null,
          lab_id: allocTargetAsset ? allocTargetAsset.lab_id : allocTargetBulk?.lab_id,
          equipment_id_prefix: allocEquipCode.trim() || undefined,
          assigned_to_person: allocPerson.trim(),
          assigned_department: allocDept.trim() || 'AI & Data Science',
          assigned_location: allocLocation.trim() || 'Lab Workstation',
          quantity: allocTargetAsset ? 1 : Number(allocQty) || 1,
          condition: allocCondition,
          notes: allocNotes.trim() || undefined,
        }),
      });
      setShowAllocModal(false);
      await loadAllocationsData();
      await loadInventory();
      await loadSummary();
    } catch (err: any) {
      setAllocError(err.message || 'Failed to allocate equipment');
    } finally {
      setAllocSaving(false);
    }
  };

  const handleReturnAllocation = async (allocId: number) => {
    try {
      await apiRequest(`/inventory/allocations/${allocId}/return`, {
        method: 'POST',
        body: JSON.stringify({ condition: 'Working', notes: 'Returned to available stock' }),
      });
      await loadAllocationsData();
      await loadInventory();
      await loadSummary();
    } catch (err: any) {
      alert(err.message || 'Failed to mark allocation as returned');
    }
  };

  const handleViewDetails = async (assetId: number) => {
    setLoadingDetail(true);
    try {
      const data = await apiRequest<AssetDetail>(`/inventory/assets/${assetId}/details`);
      setSelectedAssetDetail(data);
    } catch (err: any) {
      alert(`Could not load asset details: ${err.message}`);
    } finally {
      setLoadingDetail(false);
    }
  };

  const handleUploadAssetDoc = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedAssetDetail || !docFile || !docTitle.trim()) return;
    setDocUploading(true);
    try {
      const fd = new FormData();
      fd.append('document_type', docType);
      fd.append('title', docTitle.trim());
      fd.append('file', docFile);
      await apiRequest(`/inventory/assets/${selectedAssetDetail.id}/documents`, {
        method: 'POST',
        body: fd
      });
      setDocTitle('');
      setDocFile(null);
      await handleViewDetails(selectedAssetDetail.id);
    } catch (err: any) {
      alert(`Document upload failed: ${err.message}`);
    } finally {
      setDocUploading(false);
    }
  };

  const handleOpenEdit = (asset: Asset) => {
    setEditingAsset(asset);
    setEditName(asset.name);
    setEditCategory(asset.category);
    setEditSerial(asset.serial_number || '');
    setEditMfg(asset.manufacturer || '');
    setEditModel(asset.model || '');
    setEditLocation(asset.location_in_lab || '');
    setEditCost(asset.purchase_cost ?? '');
    setEditBrand(asset.brand || asset.manufacturer || '');
    setEditSupplier(asset.supplier_name || '');
    setEditCondition(asset.condition || asset.status || 'Working');
    setEditLocStatus(asset.location_status || 'Assigned to Laboratory');
    setEditWarDuration(asset.warranty_duration || '');
    setEditWarExpiry(asset.warranty_expiry ? String(asset.warranty_expiry).slice(0, 10) : '');
    setEditReason('');
    setEditError(null);
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingAsset) return;
    setEditError(null);

    try {
      await apiRequest(`/inventory/assets/${editingAsset.id}`, {
        method: 'PUT',
        body: JSON.stringify({
          name: editName.trim(),
          category: editCategory.trim(),
          serial_number: editSerial.trim() || undefined,
          manufacturer: editMfg.trim() || undefined,
          model: editModel.trim() || undefined,
          location_in_lab: editLocation.trim() || undefined,
          purchase_cost: editCost !== '' ? Number(editCost) : undefined,
          brand: editBrand.trim() || undefined,
          supplier_name: editSupplier.trim() || undefined,
          condition: editCondition,
          location_status: editLocStatus,
          warranty_duration: editWarDuration.trim() || undefined,
          warranty_expiry: editWarExpiry ? new Date(editWarExpiry).toISOString() : undefined,
          reason: editReason.trim() || 'Specification metadata update'
        })
      });
      setEditingAsset(null);
      loadInventory();
      loadSummary();
    } catch (err: any) {
      setEditError(err.message || 'Failed to update asset');
    }
  };

  const handleSaveBulkEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingBulk) return;
    try {
      await apiRequest(`/inventory/bulk/${editingBulk.id}`, {
        method: 'PUT',
        body: JSON.stringify({
          name: bEditName.trim(),
          category: bEditCategory.trim(),
          min_threshold: Number(bEditMinThreshold),
        })
      });
      setEditingBulk(null);
      loadInventory();
      loadSummary();
    } catch (err: any) {
      alert(err.message || 'Failed to update bulk item');
    }
  };

  const handleCreateAsset = async (e: React.FormEvent) => {
    e.preventDefault();
    setAddError(null);
    try {
      await apiRequest('/inventory/assets', {
        method: 'POST',
        body: JSON.stringify({
          asset_id: newAssetId.trim(),
          name: newName.trim(),
          category: newCategory.trim(),
          serial_number: newSerial.trim() || undefined,
          manufacturer: newMfg.trim() || undefined,
          model: newModel.trim() || undefined,
          department_id: 1,
          lab_id: Number(newLabId),
          location_in_lab: newLocation.trim() || undefined,
          purchase_cost: newCost !== '' ? Number(newCost) : undefined,
          tracking_type: newTrackingType,
          expected_lifespan_years: newLifespan !== '' ? Number(newLifespan) : undefined,
          status: 'Working'
        })
      });
      setShowAddAsset(false);
      resetAddForm();
      loadInventory();
      loadSummary();
    } catch (err: any) {
      setAddError(err.message || 'Error creating asset');
    }
  };

  const resetAddForm = () => {
    setNewAssetId('');
    setNewName('');
    setNewSerial('');
    setNewMfg('');
    setNewModel('');
    setNewLocation('');
    setNewCost('');
    setNewTrackingType('Individual Asset');
    setNewLifespan(5);
    setAiClassifyResult(null);
    setAddError(null);
  };

  const handleUpdateStatus = async () => {
    if (!showStatusModal) return;
    if (!statusReason.trim() || statusReason.trim().length < 3) {
      setStatusError('Please provide a descriptive reason (at least 3 characters).');
      return;
    }
    setStatusError(null);

    try {
      await apiRequest(`/inventory/assets/${showStatusModal.id}/status`, {
        method: 'PUT',
        body: JSON.stringify({
          status: newStatus,
          reason: statusReason.trim()
        })
      });
      setShowStatusModal(null);
      setStatusReason('');
      loadInventory();
      loadSummary();
    } catch (err: any) {
      setStatusError(err.message || 'Failed to update status');
    }
  };

  const handleAdjustBulk = async () => {
    if (!showAdjustBulk) return;
    if (!bulkReason.trim() || bulkReason.trim().length < 3) {
      setBulkError('Please provide a reason for bulk adjustment.');
      return;
    }
    setBulkError(null);

    try {
      await apiRequest(`/inventory/bulk/${showAdjustBulk.id}/adjust`, {
        method: 'PUT',
        body: JSON.stringify({
          working_quantity: Number(bulkWorking),
          damaged_quantity: Number(bulkDamaged),
          missing_quantity: Number(bulkMissing),
          under_repair_quantity: Number(bulkRepair),
          reason: bulkReason.trim()
        })
      });
      setShowAdjustBulk(null);
      setBulkReason('');
      loadInventory();
      loadSummary();
    } catch (err: any) {
      setBulkError(err.message || 'Failed to adjust bulk inventory');
    }
  };

  const handlePrintLabel = async (assetId: number) => {
    try {
      const data = await apiRequest(`/qr/label/${assetId}`);
      setPrintLabelData(data);
    } catch (err: any) {
      alert(`Could not fetch label: ${err.message}`);
    }
  };

  const handlePrintBulkLabel = async (bulkId: number) => {
    try {
      const data = await apiRequest(`/qr/bulk-label/${bulkId}`);
      setPrintLabelData(data);
    } catch (err: any) {
      alert(`Could not fetch bulk label: ${err.message}`);
    }
  };

  const handleExportCSV = async () => {
    try {
      let endpoint = `/inventory/export-csv`;
      if (selectedLab) endpoint += `?lab_id=${selectedLab}`;
      const blob = await apiRequest<Blob>(endpoint);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `SMVITM_Lab_Inventory_${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (err: any) {
      alert(`Failed to export CSV: ${err.message}`);
    }
  };

  const handleOpenDelete = (asset: Asset) => {
    setAssetToDelete(asset);
    setDeleteReason('');
    setPermanentDelete(false);
    setDeleteError(null);
  };

  const handleConfirmDelete = async () => {
    if (!assetToDelete) return;
    if (!deleteReason.trim() || deleteReason.trim().length < 3) {
      setDeleteError('Please provide a brief reason for removing this equipment (at least 3 characters).');
      return;
    }
    setDeleteLoading(true);
    setDeleteError(null);
    try {
      await apiRequest(
        `/inventory/assets/${assetToDelete.id}?reason=${encodeURIComponent(deleteReason.trim())}&permanent=${permanentDelete}`,
        { method: 'DELETE' }
      );
      setAssetToDelete(null);
      loadInventory();
      loadSummary();
    } catch (err: any) {
      setDeleteError(err.message || 'Failed to remove equipment');
    } finally {
      setDeleteLoading(false);
    }
  };

  const handleOpenDeleteBulk = (item: BulkItem) => {
    setBulkToDelete(item);
    setDeleteBulkReason('');
    setDeleteBulkError(null);
  };

  const handleConfirmDeleteBulk = async () => {
    if (!bulkToDelete) return;
    setDeleteBulkLoading(true);
    setDeleteBulkError(null);
    try {
      await apiRequest(
        `/inventory/bulk/${bulkToDelete.id}?reason=${encodeURIComponent(deleteBulkReason.trim() || 'Removed from laboratory stock')}`,
        { method: 'DELETE' }
      );
      setBulkToDelete(null);
      loadInventory();
      loadSummary();
    } catch (err: any) {
      setDeleteBulkError(err.message || 'Failed to remove bulk stock');
    } finally {
      setDeleteBulkLoading(false);
    }
  };

  const getStatusBadge = (status: string) => {
    const s = status.toLowerCase();
    if (s.includes('working')) {
      return <span className="bg-emerald-50 text-emerald-900 text-xs px-2.5 py-0.5 rounded-full font-bold border border-emerald-300 shadow-xs">Working</span>;
    } else if (s.includes('fault')) {
      return <span className="bg-amber-50 text-amber-950 text-xs px-2.5 py-0.5 rounded-full font-bold border border-amber-300 shadow-xs">Fault Reported</span>;
    } else if (s.includes('repair')) {
      return <span className="bg-blue-50 text-blue-900 text-xs px-2.5 py-0.5 rounded-full font-bold border border-blue-300 shadow-xs">Under Repair</span>;
    } else if (s.includes('damaged')) {
      return <span className="bg-rose-50 text-rose-900 text-xs px-2.5 py-0.5 rounded-full font-bold border border-rose-300 shadow-xs">Damaged</span>;
    } else if (s.includes('missing')) {
      return <span className="bg-slate-100 text-slate-900 text-xs px-2.5 py-0.5 rounded-full font-bold border border-slate-300 shadow-xs">Missing</span>;
    } else if (s.includes('replacement')) {
      return <span className="bg-purple-50 text-purple-900 text-xs px-2.5 py-0.5 rounded-full font-bold border border-purple-300 shadow-xs">Replacement Requested</span>;
    } else if (s.includes('retired')) {
      return <span className="bg-gray-100 text-gray-700 text-xs px-2.5 py-0.5 rounded-full font-bold border border-gray-300 shadow-xs">Retired (Archived)</span>;
    }
    return <span className="bg-slate-100 text-slate-800 text-xs px-2.5 py-0.5 rounded-full font-bold border border-slate-200">{status}</span>;
  };

  return (
    <div className="space-y-6">
      
      {/* Top Action Bar */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 bg-white p-5 rounded-2xl border border-slate-200 shadow-xs">
        <div>
          <div className="text-[11px] font-bold text-cyan-800 uppercase tracking-wider mb-1">
            Department of AI & Data Science
          </div>
          <h2 className="text-xl font-bold text-navy-900 tracking-tight">
            Laboratory Inventory Records
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Manage individual workstations, lab apparatus, and bulk accessory stocks across campus laboratories.
          </p>
        </div>

        <div className="flex items-center space-x-2.5">
          <button
            onClick={() => setShowTelemetryModal(true)}
            className="flex items-center space-x-1.5 bg-gradient-to-r from-emerald-600 to-teal-700 hover:from-emerald-500 hover:to-teal-600 text-white px-3.5 py-2 rounded-xl text-xs font-semibold transition shadow-sm hover:shadow active:scale-95"
            title="Open Automated IoT Telemetry & Health Monitor"
          >
            <Activity className="h-4 w-4 text-emerald-200 animate-pulse" />
            <span>IoT Auto-Telemetry</span>
          </button>

          <button
            onClick={handleExportCSV}
            className="flex items-center space-x-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 px-3.5 py-2 rounded-xl text-xs font-semibold transition"
          >
            <Download className="h-4 w-4" />
            <span>Export CSV</span>
          </button>

          {canEdit && tab === 'assets' && (
            <button
              onClick={() => {
                resetAddForm();
                setShowAddAsset(true);
              }}
              className="flex items-center space-x-1.5 bg-navy-900 hover:bg-navy-800 text-white px-4 py-2 rounded-xl text-xs font-semibold transition shadow-sm hover:shadow"
            >
              <Plus className="h-4 w-4 text-cyan-400" />
              <span>Register Asset</span>
            </button>
          )}
        </div>
      </div>

      {/* Summary Metric Cards */}
      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          <div className="bg-white p-3.5 rounded-xl border border-slate-200 shadow-2xs">
            <span className="text-[11px] font-medium text-slate-500 block">Active Equipment</span>
            <span className="text-xl font-bold text-navy-900 mt-1 block">{summary.total_active_assets}</span>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-emerald-100 shadow-2xs">
            <span className="text-[11px] font-medium text-emerald-700 block">Working State</span>
            <span className="text-xl font-bold text-emerald-600 mt-1 block">{summary.working_assets}</span>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-amber-100 shadow-2xs">
            <span className="text-[11px] font-medium text-amber-700 block">Faults Reported</span>
            <span className="text-xl font-bold text-amber-600 mt-1 block">{summary.fault_reported_assets}</span>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-blue-100 shadow-2xs">
            <span className="text-[11px] font-medium text-blue-700 block">Under Repair</span>
            <span className="text-xl font-bold text-blue-600 mt-1 block">{summary.under_repair_assets}</span>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-rose-100 shadow-2xs">
            <span className="text-[11px] font-medium text-rose-700 block">Damaged</span>
            <span className="text-xl font-bold text-rose-600 mt-1 block">{summary.damaged_assets}</span>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-orange-100 shadow-2xs">
            <span className="text-[11px] font-medium text-orange-700 block">Low Stock Bulk</span>
            <span className="text-xl font-bold text-orange-600 mt-1 block">{summary.low_stock_bulk_items}</span>
          </div>
        </div>
      )}

      {/* Tabs and Filters */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs space-y-4">
        
        {/* Toggle between Tracked Assets and Bulk Items with High-Contrast Aesthetics */}
        <div className="flex border-b border-slate-200 pb-3 justify-between items-center flex-wrap gap-2">
          <div className="flex space-x-2">
            <button
              onClick={() => {
                setTab('assets');
                setPage(1);
              }}
              className={`px-4 py-2 rounded-xl text-xs font-bold transition duration-150 ${
                tab === 'assets'
                  ? 'bg-[#800B35] text-white shadow-sm'
                  : 'text-slate-700 hover:bg-slate-100 hover:text-slate-900'
              }`}
            >
              Individually Tracked Assets ({summary?.total_active_assets ?? assets.length})
            </button>
            <button
              onClick={() => {
                setTab('bulk');
                setPage(1);
              }}
              className={`px-4 py-2 rounded-xl text-xs font-bold transition duration-150 ${
                tab === 'bulk'
                  ? 'bg-[#800B35] text-white shadow-sm'
                  : 'text-slate-700 hover:bg-slate-100 hover:text-slate-900'
              }`}
            >
              Bulk Equipment Stocks ({bulkItems.length})
            </button>
            <button
              onClick={() => {
                setTab('allocations');
                setPage(1);
              }}
              className={`px-4 py-2 rounded-xl text-xs font-bold transition duration-150 ${
                tab === 'allocations'
                  ? 'bg-[#800B35] text-white shadow-sm'
                  : 'text-slate-700 hover:bg-slate-100 hover:text-slate-900'
              }`}
            >
              Usage & Allocations ({allocationsList.filter(a => a.availability_status === 'In Use').length})
            </button>
            <button
              onClick={() => {
                setTab('computer-sets');
                setPage(1);
              }}
              className={`px-4 py-2 rounded-xl text-xs font-bold transition duration-150 ${
                tab === 'computer-sets'
                  ? 'bg-[#800B35] text-white shadow-sm'
                  : 'text-slate-700 hover:bg-slate-100 hover:text-slate-900'
              }`}
            >
              Computer Sets ({computerSetsData.computer_sets.length})
            </button>
          </div>

          {/* Laboratory Selector */}
          <div className="flex items-center space-x-2 text-xs">
            <span className="text-slate-500 font-medium">Laboratory:</span>
            <select
              value={selectedLab}
              onChange={(e) => {
                setSelectedLab(e.target.value);
                setPage(1);
              }}
              className="bg-slate-50 border border-slate-300 rounded-lg px-3 py-1.5 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-navy-600 font-medium"
            >
              <option value="">All Authorized Labs</option>
              {labs.map(l => (
                <option key={l.id} value={l.id}>{l.name} ({l.code})</option>
              ))}
            </select>
          </div>
        </div>

        {/* Search & Multi-Filters (for Assets) */}
        {tab === 'assets' && (
          <div className="grid grid-cols-1 sm:grid-cols-12 gap-3">
            <div className="sm:col-span-5 relative">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Search by name, Asset ID (e.g. SMVITM-AIDS-LAB1-WS-01), or serial number..."
                className="w-full pl-9 pr-3 py-2 bg-slate-50 border border-slate-300 rounded-xl text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-navy-600"
              />
            </div>

            <div className="sm:col-span-3">
              <select
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(1);
                }}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-navy-600"
              >
                <option value="">All Statuses</option>
                <option value="Working">Working</option>
                <option value="Fault reported">Fault reported</option>
                <option value="Under repair">Under repair</option>
                <option value="Damaged">Damaged</option>
                <option value="Missing">Missing</option>
                <option value="Replacement requested">Replacement requested</option>
                <option value="Retired">Retired</option>
              </select>
            </div>

            <div className="sm:col-span-2">
              <select
                value={categoryFilter}
                onChange={(e) => {
                  setCategoryFilter(e.target.value);
                  setPage(1);
                }}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-navy-600"
              >
                <option value="">All Categories</option>
                <option value="Computing">Computing</option>
                <option value="Electrical">Electrical</option>
                <option value="Network">Network</option>
                <option value="Peripherals">Peripherals</option>
                <option value="Furniture">Furniture</option>
              </select>
            </div>

            <div className="sm:col-span-2 flex items-center justify-end">
              <label className="flex items-center space-x-1.5 text-xs text-slate-600 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={includeRetired}
                  onChange={(e) => {
                    setIncludeRetired(e.target.checked);
                    setPage(1);
                  }}
                  className="rounded border-slate-300 text-navy-900 focus:ring-navy-600 h-3.5 w-3.5"
                />
                <span>Include Retired</span>
              </label>
            </div>

            <div className="sm:col-span-3">
              <select
                value={warrantyFilter}
                onChange={(e) => {
                  setWarrantyFilter(e.target.value);
                  setPage(1);
                }}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-navy-600"
              >
                <option value="">All Warranty Statuses</option>
                <option value="Active">Warranty: Active</option>
                <option value="Expiring Soon">Warranty: Expiring Soon</option>
                <option value="Expired">Warranty: Expired</option>
                <option value="Not Recorded">Warranty: Not Recorded</option>
              </select>
            </div>

            <div className="sm:col-span-3">
              <select
                value={guaranteeFilter}
                onChange={(e) => {
                  setGuaranteeFilter(e.target.value);
                  setPage(1);
                }}
                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-navy-600"
              >
                <option value="">All Guarantee Statuses</option>
                <option value="Active">Guarantee: Active</option>
                <option value="Expiring Soon">Guarantee: Expiring Soon</option>
                <option value="Expired">Guarantee: Expired</option>
                <option value="Not Recorded">Guarantee: Not Recorded</option>
              </select>
            </div>
          </div>
        )}

      </div>

      {/* Main Table Content */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-slate-400 text-xs">
            Loading laboratory inventory records...
          </div>
        ) : tab === 'assets' ? (
          assets.length === 0 ? (
            <div className="p-12 text-center text-slate-400 text-xs">
              No matching assets found in the selected laboratory.
            </div>
          ) : (
            <div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="bg-slate-100/95 text-slate-800 font-bold border-b-2 border-slate-300 text-xs tracking-wider">
                      <th
                        className="py-3 px-4 cursor-pointer hover:text-navy-900"
                        onClick={() => {
                          if (sortBy === 'asset_id') {
                            setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc');
                          } else {
                            setSortBy('asset_id');
                            setSortOrder('asc');
                          }
                        }}
                      >
                        <div className="flex items-center space-x-1">
                          <span>Asset ID</span>
                          <ArrowUpDown className="h-3 w-3 opacity-60" />
                        </div>
                      </th>
                      <th
                        className="py-3 px-4 cursor-pointer hover:text-navy-900"
                        onClick={() => {
                          if (sortBy === 'name') {
                            setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc');
                          } else {
                            setSortBy('name');
                            setSortOrder('asc');
                          }
                        }}
                      >
                        <div className="flex items-center space-x-1">
                          <span>Equipment Name</span>
                          <ArrowUpDown className="h-3 w-3 opacity-60" />
                        </div>
                      </th>
                      <th className="py-3 px-4">Category</th>
                      <th className="py-3 px-4">Laboratory & Location</th>
                      <th className="py-3 px-4">Status</th>
                      <th className="py-3 px-4 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {assets.map((asset) => (
                      <tr key={asset.id} className="hover:bg-slate-50/70 transition">
                        <td className="py-3 px-4 font-mono font-bold text-navy-900 whitespace-nowrap">
                          {asset.asset_id}
                        </td>
                        <td className="py-3 px-4">
                          <div className="flex items-center space-x-2">
                            <button
                              onClick={() => handleViewDetails(asset.id)}
                              className="font-semibold text-slate-900 hover:text-cyan-700 text-left block"
                            >
                              {asset.name}
                            </button>
                            {asset.category.toLowerCase().includes('computing') && (
                              <span 
                                className={`inline-flex items-center px-1.5 py-0.5 rounded-full text-[9px] font-bold ${
                                  asset.telemetry?.is_online !== false && !asset.status.toLowerCase().includes('fault') && !asset.status.toLowerCase().includes('repair')
                                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                    : 'bg-rose-50 text-rose-700 border border-rose-200'
                                }`}
                                title={asset.telemetry?.auto_detected_issue || (asset.telemetry?.is_online !== false ? 'Live Telemetry Active' : 'Offline / Alert')}
                              >
                                <span className={`h-1.5 w-1.5 rounded-full mr-1 ${
                                  asset.telemetry?.is_online !== false && !asset.status.toLowerCase().includes('fault') && !asset.status.toLowerCase().includes('repair')
                                    ? 'bg-emerald-500 animate-pulse'
                                    : 'bg-rose-500'
                                }`} />
                                {asset.telemetry?.is_online !== false && !asset.status.toLowerCase().includes('fault') && !asset.status.toLowerCase().includes('repair') ? 'IoT Active' : 'IoT Alert'}
                              </span>
                            )}
                          </div>
                          <div className="text-[10px] text-slate-400">
                            {asset.manufacturer} {asset.model} {asset.serial_number ? `• S/N: ${asset.serial_number}` : ''}
                          </div>
                        </td>
                        <td className="py-3 px-4 text-slate-600">
                          {asset.category}
                        </td>
                        <td className="py-3 px-4">
                          <div className="font-medium text-slate-800">{asset.lab_name || `Lab ${asset.lab_id}`}</div>
                          <div className="text-[10px] text-slate-400">{asset.location_in_lab || 'POD Bench'}</div>
                        </td>
                        <td className="py-3 px-4 whitespace-nowrap">
                          {getStatusBadge(asset.status)}
                          {(asset.defect_count ?? 0) > 0 && (
                            <span className={`ml-1.5 inline-block px-1.5 py-0.5 rounded-full text-[10px] font-bold ${
                              (asset.defect_count ?? 0) >= 3
                                ? 'bg-rose-100 text-rose-800 border border-rose-300'
                                : 'bg-amber-100 text-amber-800 border border-amber-300'
                            }`}>
                              Defects: {asset.defect_count}/3
                            </span>
                          )}
                        </td>
                        <td className="py-3 px-4 text-right space-x-1.5 whitespace-nowrap">
                          <button
                            onClick={() => handleViewDetails(asset.id)}
                            className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-300 rounded-lg text-[11px] font-semibold transition"
                            title="View history & technical details"
                          >
                            <History className="h-3.5 w-3.5 inline mr-1 text-slate-500" />
                            History
                          </button>
                          {canEdit && asset.status !== 'Retired' && (asset.defect_count ?? 0) < 3 && (
                            <button
                              onClick={() => handleOpenAllocForAsset(asset)}
                              className="px-2.5 py-1 bg-indigo-50 hover:bg-indigo-100 text-indigo-800 border border-indigo-200 rounded-lg text-[11px] font-semibold transition"
                              title="Allocate unit to person / workstation"
                            >
                              Allocate
                            </button>
                          )}
                          <button
                            onClick={() => handlePrintLabel(asset.id)}
                            className="px-2.5 py-1 bg-cyan-50 hover:bg-cyan-100 text-cyan-800 border border-cyan-200 rounded-lg text-[11px] font-semibold transition"
                            title="View, download & print QR code for this asset"
                          >
                            <QrCode className="h-3.5 w-3.5 inline mr-1 text-cyan-700" />
                            Asset QR
                          </button>
                          {canEdit && (
                            <>
                              <button
                                onClick={() => handleOpenEdit(asset)}
                                className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-300 rounded-lg text-[11px] font-semibold transition"
                                title="Edit asset metadata"
                              >
                                <Edit2 className="h-3.5 w-3.5 inline mr-1 text-slate-500" />
                                Edit
                              </button>
                              <button
                                onClick={() => {
                                  setShowStatusModal(asset);
                                  setNewStatus(asset.status);
                                  setStatusReason('');
                                  setStatusError(null);
                                }}
                                className="px-2.5 py-1 bg-blue-50 hover:bg-blue-100 text-blue-800 border border-blue-200 rounded-lg text-[11px] font-semibold transition"
                              >
                                Status
                              </button>
                              <button
                                onClick={() => handleOpenDelete(asset)}
                                className="px-2 py-1 bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 rounded-lg text-[11px] font-semibold transition inline-flex items-center"
                                title="Remove or decommission this equipment"
                              >
                                <Trash2 className="h-3 w-3 mr-1 text-rose-600" />
                                Remove
                              </button>
                            </>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Pagination Footer */}
              <div className="p-3 bg-slate-50 border-t border-slate-200 flex flex-col sm:flex-row justify-between items-center gap-2 text-xs text-slate-600">
                <div className="flex items-center space-x-2">
                  <span>Showing {((page - 1) * pageSize) + 1} to {Math.min(page * pageSize, totalCount)} of {totalCount} assets</span>
                  <select
                    value={pageSize}
                    onChange={(e) => {
                      setPageSize(Number(e.target.value));
                      setPage(1);
                    }}
                    className="bg-white border border-slate-200 rounded px-1.5 py-0.5 text-xs text-slate-700"
                  >
                    <option value={10}>10 per page</option>
                    <option value={20}>20 per page</option>
                    <option value={50}>50 per page</option>
                  </select>
                </div>

                <div className="flex items-center space-x-1">
                  <button
                    onClick={() => setPage(p => Math.max(1, p - 1))}
                    disabled={page <= 1}
                    className="p-1 rounded bg-white border border-slate-200 disabled:opacity-40 hover:bg-slate-100"
                  >
                    <ChevronLeft className="h-4 w-4" />
                  </button>
                  <span className="px-2 font-medium">Page {page} of {totalPages}</span>
                  <button
                    onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                    disabled={page >= totalPages}
                    className="p-1 rounded bg-white border border-slate-200 disabled:opacity-40 hover:bg-slate-100"
                  >
                    <ChevronRight className="h-4 w-4" />
                  </button>
                </div>
              </div>
            </div>
          )
        ) : tab === 'bulk' ? (
          /* Bulk Inventory Table */
          bulkItems.length === 0 ? (
            <div className="p-12 text-center text-slate-400 text-xs">
              No bulk items registered for this laboratory.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="bg-slate-100/95 text-slate-800 font-bold border-b-2 border-slate-300 text-xs tracking-wider">
                    <th className="py-3 px-4">Item Name</th>
                    <th className="py-3 px-4">Category</th>
                    <th className="py-3 px-4 text-center">Total Qty</th>
                    <th className="py-3 px-4 text-center">Working</th>
                    <th className="py-3 px-4 text-center">Currently Used</th>
                    <th className="py-3 px-4 text-center">Remaining</th>
                    <th className="py-3 px-4 text-center">Damaged</th>
                    <th className="py-3 px-4 text-center">Under Repair</th>
                    <th className="py-3 px-4 text-center">Min Threshold</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {bulkItems.map((item) => {
                    const isLow = item.working_quantity < item.min_threshold;
                    const usedQty = item.in_use_count ?? 0;
                    const remQty = item.remaining_available ?? Math.max(0, item.working_quantity - usedQty);
                    return (
                      <tr key={item.id} className="hover:bg-slate-50/70 transition">
                        <td className="py-3 px-4 font-semibold text-slate-800">
                          {item.name}
                          {isLow && (
                            <span className="ml-2 inline-block px-1.5 py-0.5 bg-rose-100 text-rose-700 text-[10px] rounded font-bold">
                              Low Stock
                            </span>
                          )}
                        </td>
                        <td className="py-3 px-4 text-slate-600">{item.category}</td>
                        <td className="py-3 px-4 text-center font-bold text-slate-900">{item.total_quantity}</td>
                        <td className="py-3 px-4 text-center text-emerald-700 font-bold">{item.working_quantity}</td>
                        <td className="py-3 px-4 text-center text-indigo-700 font-bold">{usedQty}</td>
                        <td className="py-3 px-4 text-center">
                          <span className={`px-2 py-0.5 rounded-full font-bold ${remQty > 0 ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-800'}`}>
                            {remQty}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-center text-rose-600 font-medium">{item.damaged_quantity}</td>
                        <td className="py-3 px-4 text-center text-blue-600">{item.under_repair_quantity}</td>
                        <td className="py-3 px-4 text-center text-slate-400 font-mono">{item.min_threshold}</td>
                        <td className="py-3 px-4 text-right space-x-1.5 whitespace-nowrap">
                          {canEdit && remQty > 0 && (
                            <button
                              onClick={() => handleOpenAllocForBulk(item)}
                              className="px-2.5 py-1 bg-indigo-50 hover:bg-indigo-100 text-indigo-800 border border-indigo-200 rounded-lg text-[11px] font-semibold transition"
                              title="Allocate unit or view individual unit records"
                            >
                              Allocate ({remQty})
                            </button>
                          )}
                          <button
                            onClick={() => handlePrintBulkLabel(item.id)}
                            className="px-2 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-[11px] font-medium transition"
                            title="Print storage bin label"
                          >
                            <QrCode className="h-3.5 w-3.5 inline mr-1 text-indigo-700" />
                            Bin QR
                          </button>
                          {canEdit && (
                            <>
                              <button
                                onClick={() => {
                                  setEditingBulk(item);
                                  setBEditName(item.name);
                                  setBEditCategory(item.category);
                                  setBEditMinThreshold(item.min_threshold);
                                }}
                                className="px-2 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-300 rounded-lg text-[11px] font-semibold transition"
                                title="Edit bulk item name, category or threshold"
                              >
                                <Edit2 className="h-3.5 w-3.5 inline mr-1 text-slate-500" />
                                Edit
                              </button>
                              <button
                                onClick={() => {
                                  setShowAdjustBulk(item);
                                  setBulkWorking(item.working_quantity);
                                  setBulkDamaged(item.damaged_quantity);
                                  setBulkMissing(item.missing_quantity);
                                  setBulkRepair(item.under_repair_quantity);
                                  setBulkReason('');
                                  setBulkError(null);
                                }}
                                className="px-2.5 py-1 bg-blue-50 hover:bg-blue-100 text-blue-800 border border-blue-200 rounded-lg text-[11px] font-semibold transition"
                              >
                                Adjust Stock
                              </button>
                              <button
                                onClick={() => handleOpenDeleteBulk(item)}
                                className="px-2 py-1 bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 rounded-lg text-[11px] font-semibold transition inline-flex items-center"
                                title="Remove bulk inventory item"
                              >
                                <Trash2 className="h-3 w-3 mr-1 text-rose-600" />
                                Remove
                              </button>
                            </>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )
        ) : tab === 'allocations' ? (
          /* Equipment Usage & Individual Allocation Records Tab */
          <div className="space-y-5">
            {usageSummary.length > 0 && (
              <div>
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-2.5">
                  Equipment Usage & Remaining Available Stock Summary
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                  {usageSummary.map((u, idx) => (
                    <div key={idx} className="p-3.5 rounded-xl border border-slate-200 bg-slate-50/70 space-y-2">
                      <div className="flex justify-between items-start gap-2">
                        <div>
                          <div className="font-bold text-slate-900 text-xs">{u.equipment_name}</div>
                          <div className="text-[10px] text-slate-500">{u.category} • {u.lab_name} ({u.item_type})</div>
                        </div>
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${u.remaining_available > 0 ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-800'}`}>
                          {u.remaining_available} Available
                        </span>
                      </div>
                      <div className="grid grid-cols-3 gap-2 text-center text-[11px] pt-1 border-t border-slate-200">
                        <div>
                          <div className="text-slate-500 text-[10px]">Total</div>
                          <div className="font-bold text-slate-900">{u.total_quantity}</div>
                        </div>
                        <div>
                          <div className="text-slate-500 text-[10px]">Used</div>
                          <div className="font-bold text-indigo-700">{u.currently_used}</div>
                        </div>
                        <div>
                          <div className="text-slate-500 text-[10px]">Remaining</div>
                          <div className="font-bold text-emerald-700">{u.remaining_available}</div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="flex flex-wrap justify-between items-center gap-2 pt-2 border-t border-slate-200">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700">
                Individual Allocated Unit Records ({allocationsList.length})
              </h4>
              <select
                value={allocFilterStatus}
                onChange={(e) => {
                  setAllocFilterStatus(e.target.value);
                  setTimeout(() => loadAllocationsData(), 0);
                }}
                className="px-2.5 py-1.5 border border-slate-300 rounded-lg text-xs"
              >
                <option value="">All Statuses (Active + Returned)</option>
                <option value="In Use">Currently In Use</option>
                <option value="Returned">Returned</option>
              </select>
            </div>

            {allocationsList.length === 0 ? (
              <div className="p-10 text-center text-slate-400 text-xs">
                No individual unit allocation records found. Click &quot;Allocate&quot; on any asset or bulk stock item to assign units.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="bg-slate-100/95 text-slate-800 font-bold border-b-2 border-slate-300 text-xs">
                      <th className="py-2.5 px-3">Equipment ID</th>
                      <th className="py-2.5 px-3">Equipment Name</th>
                      <th className="py-2.5 px-3">Assigned Person / Dept</th>
                      <th className="py-2.5 px-3">Lab & Location</th>
                      <th className="py-2.5 px-3">Allocated Date</th>
                      <th className="py-2.5 px-3">Condition</th>
                      <th className="py-2.5 px-3">Availability</th>
                      <th className="py-2.5 px-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {allocationsList.map((al) => (
                      <tr key={al.id} className="hover:bg-slate-50/70 transition">
                        <td className="py-2.5 px-3 font-mono font-bold text-navy-900">{al.equipment_id_code}</td>
                        <td className="py-2.5 px-3 font-semibold text-slate-800">
                          {al.equipment_name} {al.quantity > 1 ? `(x${al.quantity})` : ''}
                        </td>
                        <td className="py-2.5 px-3">
                          <div className="font-medium text-slate-800">{al.assigned_to_person}</div>
                          <div className="text-[10px] text-slate-500">{al.assigned_department || 'Department'}</div>
                        </td>
                        <td className="py-2.5 px-3">
                          <div className="text-slate-800">{al.lab_name || `Lab ${al.lab_id}`}</div>
                          <div className="text-[10px] text-slate-500">{al.assigned_location || 'Station'}</div>
                        </td>
                        <td className="py-2.5 px-3 text-slate-600">
                          <div>{new Date(al.allocated_date).toLocaleDateString()}</div>
                          {al.returned_date && (
                            <div className="text-[10px] text-emerald-700">
                              Returned: {new Date(al.returned_date).toLocaleDateString()}
                            </div>
                          )}
                        </td>
                        <td className="py-2.5 px-3 text-slate-700">{al.condition}</td>
                        <td className="py-2.5 px-3">
                          <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                            al.availability_status === 'In Use'
                              ? 'bg-indigo-100 text-indigo-800'
                              : 'bg-emerald-100 text-emerald-800'
                          }`}>
                            {al.availability_status}
                          </span>
                        </td>
                        <td className="py-2.5 px-3 text-right">
                          {canEdit && al.availability_status === 'In Use' ? (
                            <button
                              onClick={() => handleReturnAllocation(al.id)}
                              className="px-2.5 py-1 bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200 rounded-lg text-[11px] font-semibold transition"
                            >
                              Return Item
                            </button>
                          ) : (
                            <span className="text-[11px] text-slate-400">Closed</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        ) : (
          /* Computer Sets & Component Replacement Tab (Point 3) */
          <div className="space-y-5">
            <div className="flex flex-wrap justify-between items-center gap-3">
              <div>
                <h4 className="text-sm font-bold text-slate-900">Computer Sets &amp; Linked Components</h4>
                <p className="text-xs text-slate-500">
                  Manage parent Computer Sets (PC/CPU, Monitor, Keyboard, Mouse, Power Cable) and track component swaps without losing history.
                </p>
              </div>
              {canEdit && (
                <button
                  onClick={() => {
                    setNewSetCode(`PC-${String(computerSetsData.computer_sets.length + 1).padStart(3, '0')}`);
                    setNewSetName('');
                    setNewSetLabId(labs[0]?.id || 1);
                    setShowCreateSetModal(true);
                  }}
                  className="px-3.5 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-xl text-xs font-semibold flex items-center space-x-1.5"
                >
                  <Plus className="h-3.5 w-3.5 text-cyan-400" />
                  <span>Register Computer Set</span>
                </button>
              )}
            </div>

            {computerSetsData.computer_sets.length === 0 ? (
              <div className="p-8 text-center text-xs text-slate-400">
                No Computer Sets registered yet for this laboratory filter.
              </div>
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {computerSetsData.computer_sets.map((cs: any) => (
                  <div key={cs.id} className="p-4 rounded-xl border border-slate-200 bg-slate-50 space-y-3">
                    <div className="flex justify-between items-start gap-2 border-b border-slate-200 pb-2">
                      <div>
                        <div className="font-mono font-bold text-cyan-700 text-xs">{cs.computer_set_code || cs.asset_id}</div>
                        <div className="font-bold text-slate-900 text-sm">{cs.name}</div>
                        <div className="text-[11px] text-slate-500">{cs.lab_name} &bull; {cs.location_in_lab || 'Station'}</div>
                      </div>
                      {getStatusBadge(cs.status)}
                    </div>

                    <div className="space-y-1.5">
                      <div className="text-[11px] font-bold text-slate-700">Linked Components ({(cs.components || []).length}):</div>
                      {(cs.components || []).map((comp: any) => (
                        <div key={comp.id} className="flex flex-wrap justify-between items-center gap-2 bg-white p-2 rounded-lg border border-slate-200 text-xs">
                          <div>
                            <span className="font-bold text-slate-900">{comp.component_role || 'Component'}:</span>{' '}
                            <span className="font-mono text-cyan-700">{comp.asset_id}</span>
                            <span className="text-[10px] text-slate-500 ml-1.5">({comp.condition || comp.status})</span>
                          </div>
                          {canEdit && (
                            <button
                              onClick={() => {
                                setReplaceModalCtx({ setObj: cs, oldComp: comp });
                                setReplaceNewCompId('');
                                setReplaceOldCondition('Damaged');
                                setReplaceReason('');
                                setReplaceErr(null);
                              }}
                              className="px-2 py-1 bg-amber-50 hover:bg-amber-100 text-amber-800 border border-amber-300 rounded text-[10px] font-bold"
                            >
                              Replace Component
                            </button>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* Complete Component Replacement History Table */}
            <div className="pt-3 border-t border-slate-200 space-y-2">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700">
                Complete Component Replacement History ({computerSetsData.replacement_history.length})
              </h4>
              {computerSetsData.replacement_history.length === 0 ? (
                <div className="p-6 text-center text-xs text-slate-400">No component replacements recorded yet.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="border-b border-slate-200">
                        <th className="py-2 px-3">Date</th>
                        <th className="py-2 px-3">Computer Set &amp; Role</th>
                        <th className="py-2 px-3">Old Component</th>
                        <th className="py-2 px-3">Replacement Component</th>
                        <th className="py-2 px-3">Reason &amp; Staff</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {computerSetsData.replacement_history.map((r: any) => (
                        <tr key={r.id}>
                          <td className="py-2 px-3 text-[11px] text-slate-500">{r.replaced_at ? new Date(r.replaced_at).toLocaleString() : ''}</td>
                          <td className="py-2 px-3 font-bold text-slate-900">{r.computer_set_code} &bull; {r.component_role}</td>
                          <td className="py-2 px-3 font-mono text-[11px] text-rose-700">{r.old_component_code} ({r.old_component_new_condition})</td>
                          <td className="py-2 px-3 font-mono text-[11px] text-emerald-700">{r.new_component_code} (from {r.source_set_code})</td>
                          <td className="py-2 px-3 text-[11px]">{r.reason} <span className="text-slate-400">({r.replaced_by_name})</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Asset Lifecycle Details Modal */}
      {selectedAssetDetail && (
        <div
          className="fixed inset-0 z-50 flex items-start sm:items-center justify-center bg-black/80 backdrop-blur-md p-2 sm:p-4 overflow-y-auto"
          onClick={(e) => {
            if (e.target === e.currentTarget) setSelectedAssetDetail(null);
          }}
        >
          {/* Floating Close Badge */}
          <button
            onClick={() => setSelectedAssetDetail(null)}
            className="fixed top-3 right-3 sm:top-4 sm:right-4 z-[80] px-3.5 py-1.5 bg-rose-600 hover:bg-rose-500 text-white rounded-full text-xs font-bold shadow-2xl transition flex items-center space-x-1.5 border border-white/20 active:scale-95"
            title="Close (Esc)"
          >
            <X className="h-4 w-4" />
            <span>Close (Esc)</span>
          </button>

          <div className="bg-white rounded-2xl shadow-2xl max-w-2xl w-full max-h-[92vh] flex flex-col my-auto overflow-hidden border border-slate-200 animate-in fade-in zoom-in duration-150 relative">
            <div className="bg-navy-900 text-white p-4 sm:p-5 flex justify-between items-center shrink-0 sticky top-0 z-10">
              <div>
                <span className="text-[11px] font-bold text-cyan-400 uppercase tracking-wider block">Equipment Lifecycle & History</span>
                <h3 className="font-bold text-base mt-0.5">{selectedAssetDetail.name}</h3>
                <span className="font-mono text-xs text-slate-300">{selectedAssetDetail.asset_id}</span>
              </div>
              <button
                onClick={() => setSelectedAssetDetail(null)}
                className="p-1 rounded-lg text-slate-400 hover:text-white hover:bg-navy-800 transition"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="p-4 sm:p-6 space-y-4 overflow-y-auto flex-1 min-h-0 text-xs">
              {/* Specification Grid */}
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 bg-slate-50 p-3.5 rounded-xl border border-slate-200">
                <div>
                  <span className="text-slate-400 block text-[10px]">Status:</span>
                  <div className="mt-0.5">{getStatusBadge(selectedAssetDetail.status)}</div>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Laboratory:</span>
                  <span className="font-semibold text-slate-900">{selectedAssetDetail.laboratory_name || `Lab ${selectedAssetDetail.lab_id}`}</span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Location:</span>
                  <span className="font-semibold text-slate-900">{selectedAssetDetail.location_in_lab || 'Standard Desk'}</span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Serial Number:</span>
                  <span className="font-mono font-semibold text-slate-900">{selectedAssetDetail.serial_number || 'N/A'}</span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Manufacturer & Model:</span>
                  <span className="font-semibold text-slate-900">{selectedAssetDetail.manufacturer || 'Generic'} {selectedAssetDetail.model || ''}</span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Purchase Cost:</span>
                  <span className="font-semibold text-slate-900">
                    {selectedAssetDetail.purchase_cost != null ? `₹${selectedAssetDetail.purchase_cost.toLocaleString()}` : 'N/A'}
                  </span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Condition:</span>
                  <span className="font-semibold text-slate-900">{selectedAssetDetail.condition || selectedAssetDetail.status}</span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Location Status:</span>
                  <span className="font-semibold text-cyan-700">{selectedAssetDetail.location_status || 'Assigned to Laboratory'}</span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Previous Repair Expenses:</span>
                  <span className="font-semibold text-rose-700">₹{(selectedAssetDetail.previous_repair_expenses || 0).toLocaleString()}</span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Tracking Type &amp; Room:</span>
                  <span className="font-semibold text-slate-900">{selectedAssetDetail.tracking_type || 'Individual Asset'} ({selectedAssetDetail.room_type || 'Lab'})</span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Expected Lifespan &amp; Age:</span>
                  <span className="font-semibold text-slate-900">
                    {selectedAssetDetail.expected_lifespan_years != null
                      ? `${selectedAssetDetail.expected_lifespan_years} yrs (Age: ${selectedAssetDetail.age_years ?? 0} yrs • ${selectedAssetDetail.lifespan_status || 'Healthy'})`
                      : 'Not Recorded'}
                  </span>
                </div>
              </div>

              {/* Separate Warranty & Guarantee Cards (Part 5) */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="p-3 rounded-xl border border-blue-200 bg-blue-50 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-navy-900">Warranty Details</span>
                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${selectedAssetDetail.warranty_status === 'Active' ? 'bg-emerald-100 text-emerald-800' : selectedAssetDetail.warranty_status === 'Expiring Soon' ? 'bg-amber-100 text-amber-800' : 'bg-slate-200 text-slate-700'}`}>
                      {selectedAssetDetail.warranty_status || 'Not Recorded'}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-700">Duration: <strong>{selectedAssetDetail.warranty_duration || 'Not Recorded'}</strong></div>
                  <div className="text-[11px] text-slate-700">Expiry: <strong>{selectedAssetDetail.warranty_expiry ? new Date(selectedAssetDetail.warranty_expiry).toLocaleDateString() : 'Not Recorded'}</strong></div>
                  {selectedAssetDetail.remaining_warranty_days != null && (
                    <div className="text-[11px] text-navy-800">Remaining: <strong>{selectedAssetDetail.remaining_warranty_days} days</strong></div>
                  )}
                  {selectedAssetDetail.warranty_terms && <div className="text-[10px] text-slate-600">{selectedAssetDetail.warranty_terms}</div>}
                </div>

                <div className="p-3 rounded-xl border border-cyan-200 bg-cyan-50 space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-navy-900">Guarantee Details</span>
                    <div className="flex items-center gap-1.5">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${selectedAssetDetail.guarantee_status === 'Active' ? 'bg-emerald-100 text-emerald-800' : selectedAssetDetail.guarantee_status === 'Expiring Soon' ? 'bg-amber-100 text-amber-800' : 'bg-slate-200 text-slate-700'}`}>
                        {selectedAssetDetail.guarantee_status || 'Not Recorded'}
                      </span>
                      {['ADMIN', 'SERVER', 'LAB_INSTRUCTOR'].includes(user?.role || '') && !editingGuarantee && (
                        <button
                          type="button"
                          onClick={() => {
                            setGAvailable(Boolean(selectedAssetDetail.guarantee_available));
                            setGDuration(selectedAssetDetail.guarantee_duration || '');
                            setGStartDate(selectedAssetDetail.guarantee_start_date ? String(selectedAssetDetail.guarantee_start_date).slice(0, 10) : '');
                            setGEndDate(selectedAssetDetail.guarantee_end_date ? String(selectedAssetDetail.guarantee_end_date).slice(0, 10) : '');
                            setEditingGuarantee(true);
                          }}
                          className="px-2 py-0.5 rounded-lg bg-cyan-700 hover:bg-cyan-800 text-white text-[10px] font-bold"
                        >
                          Edit
                        </button>
                      )}
                    </div>
                  </div>
                  {!editingGuarantee ? (
                    <>
                      <div className="text-[11px] text-slate-700">Duration: <strong>{selectedAssetDetail.guarantee_duration || 'Not Recorded'}</strong></div>
                      <div className="text-[11px] text-slate-700">End Date: <strong>{selectedAssetDetail.guarantee_end_date ? new Date(selectedAssetDetail.guarantee_end_date).toLocaleDateString() : 'Not Recorded'}</strong></div>
                      {selectedAssetDetail.remaining_guarantee_days != null && (
                        <div className="text-[11px] text-navy-800">Remaining: <strong>{selectedAssetDetail.remaining_guarantee_days} days</strong></div>
                      )}
                    </>
                  ) : (
                    <div className="space-y-2 pt-1 text-[11px]">
                      <label className="flex items-center gap-1.5 font-semibold text-slate-800">
                        <input type="checkbox" checked={gAvailable} onChange={(e) => setGAvailable(e.target.checked)} />
                        Guarantee Available
                      </label>
                      <div>
                        <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">Duration</label>
                        <input
                          type="text"
                          placeholder="e.g., 1 Year, 2 Years"
                          value={gDuration}
                          onChange={(e) => setGDuration(e.target.value)}
                          className="w-full px-2 py-1 border border-slate-300 rounded-lg bg-white text-slate-900"
                        />
                      </div>
                      <div className="grid grid-cols-2 gap-1.5">
                        <div>
                          <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">Start Date</label>
                          <input type="date" value={gStartDate} onChange={(e) => setGStartDate(e.target.value)} className="w-full px-2 py-1 border border-slate-300 rounded-lg bg-white text-slate-900" />
                        </div>
                        <div>
                          <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">End Date</label>
                          <input type="date" value={gEndDate} onChange={(e) => setGEndDate(e.target.value)} className="w-full px-2 py-1 border border-slate-300 rounded-lg bg-white text-slate-900" />
                        </div>
                      </div>
                      <div className="flex justify-end gap-1.5 pt-1">
                        <button
                          type="button"
                          onClick={() => setEditingGuarantee(false)}
                          className="px-2.5 py-1 rounded-lg border border-slate-300 bg-white text-slate-700 font-semibold"
                        >
                          Cancel
                        </button>
                        <button
                          type="button"
                          disabled={gSaving}
                          onClick={async () => {
                            setGSaving(true);
                            try {
                              await apiRequest(`/inventory/assets/${selectedAssetDetail.id}`, {
                                method: 'PUT',
                                body: JSON.stringify({
                                  guarantee_available: gAvailable,
                                  guarantee_duration: gDuration.trim() || null,
                                  guarantee_start_date: gStartDate ? `${gStartDate}T00:00:00` : null,
                                  guarantee_end_date: gEndDate ? `${gEndDate}T00:00:00` : null,
                                }),
                              });
                              const refreshed = await apiRequest<AssetDetail>(`/inventory/assets/${selectedAssetDetail.id}`);
                              setSelectedAssetDetail(refreshed);
                              setEditingGuarantee(false);
                              loadInventory();
                            } catch (err: any) {
                              alert(err.message || 'Failed to update guarantee details');
                            } finally {
                              setGSaving(false);
                            }
                          }}
                          className="px-2.5 py-1 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white font-bold"
                        >
                          {gSaving ? 'Saving...' : 'Save'}
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>

              {/* Supplier, Purchase & Service Centre Info */}
              <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-200 space-y-1.5">
                <div className="font-bold text-slate-800">Purchase, Supplier & Service Centre Master Info</div>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-[11px]">
                  <div><span className="text-slate-500 block">Supplier Name:</span><strong>{selectedAssetDetail.supplier_name || 'Not Recorded'}</strong></div>
                  <div><span className="text-slate-500 block">Contact Person:</span><strong>{selectedAssetDetail.supplier_contact_person || 'Not Recorded'}</strong></div>
                  <div><span className="text-slate-500 block">Phone / Email:</span><strong>{selectedAssetDetail.supplier_phone || selectedAssetDetail.supplier_email || 'Not Recorded'}</strong></div>
                  <div><span className="text-slate-500 block">PO / Invoice #:</span><strong>{selectedAssetDetail.po_or_invoice_number || 'Not Recorded'}</strong></div>
                  <div><span className="text-slate-500 block">Custodian:</span><strong>{selectedAssetDetail.current_custodian || 'Lab Staff'}</strong></div>
                  <div><span className="text-slate-500 block">Service Centre:</span><strong>{selectedAssetDetail.service_centre_details || 'Authorized Partner'}</strong></div>
                </div>
                {selectedAssetDetail.technical_specs && (
                  <div className="text-[11px] text-slate-700 pt-1 border-t border-slate-200">
                    <strong>Technical Specs:</strong> {selectedAssetDetail.technical_specs}
                  </div>
                )}
              </div>

              {/* Linked Documents & Uploads (Invoices, Warranty Certificates, Service Reports) */}
              <div className="p-3.5 bg-white rounded-xl border border-slate-200 space-y-2.5">
                <div className="font-bold text-slate-800 flex items-center justify-between">
                  <span>Equipment Document Repository ({selectedAssetDetail.documents?.length || 0})</span>
                </div>
                {selectedAssetDetail.documents && selectedAssetDetail.documents.length > 0 ? (
                  <div className="space-y-1.5">
                    {selectedAssetDetail.documents.map((doc: any) => (
                      <div key={doc.id} className="flex items-center justify-between p-2 rounded-lg bg-slate-50 border border-slate-200 text-[11px]">
                        <div>
                          <span className="font-bold text-navy-900">{doc.title}</span>
                          <span className="ml-2 px-1.5 py-0.5 rounded bg-blue-100 text-blue-800 text-[10px] font-semibold">{doc.document_type}</span>
                          <span className="text-slate-400 block text-[10px]">Uploaded by {doc.uploaded_by_name} • {new Date(doc.uploaded_at).toLocaleDateString()}</span>
                        </div>
                        <a href={doc.file_url} target="_blank" rel="noreferrer" className="text-blue-600 font-semibold hover:underline">View</a>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-[11px] text-slate-400 italic">No purchase/warranty documents uploaded yet.</div>
                )}
                {canEdit && (
                  <form onSubmit={handleUploadAssetDoc} className="grid grid-cols-1 sm:grid-cols-12 gap-2 pt-2 border-t border-slate-100">
                    <select value={docType} onChange={(e) => setDocType(e.target.value)} className="sm:col-span-3 px-2 py-1.5 border border-slate-300 rounded-lg text-[11px]">
                      <option value="Purchase Invoice">Purchase Invoice</option>
                      <option value="Warranty Certificate">Warranty Cert</option>
                      <option value="Guarantee Certificate">Guarantee Cert</option>
                      <option value="Supplier Quotation">Quotation</option>
                      <option value="Service Report">Service Report</option>
                    </select>
                    <input type="text" required placeholder="Document Title *" value={docTitle} onChange={(e) => setDocTitle(e.target.value)} className="sm:col-span-4 px-2 py-1.5 border border-slate-300 rounded-lg text-[11px]" />
                    <input type="file" required onChange={(e) => setDocFile(e.target.files?.[0] || null)} className="sm:col-span-3 text-[10px]" />
                    <button type="submit" disabled={docUploading} className="sm:col-span-2 px-2 py-1.5 bg-navy-900 text-white rounded-lg text-[11px] font-semibold">
                      {docUploading ? 'Saving...' : 'Upload'}
                    </button>
                  </form>
                )}
              </div>

              {/* Active Fault / Ongoing Repair Alert */}
              {selectedAssetDetail.active_fault && (
                <div className="p-3.5 bg-rose-50 rounded-xl border border-rose-200 space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-rose-900 flex items-center space-x-1.5">
                      <AlertTriangle className="h-4 w-4 text-rose-600" />
                      <span>Active Fault: {selectedAssetDetail.active_fault.report_number}</span>
                    </span>
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-100 text-rose-800 border border-rose-300">
                      {selectedAssetDetail.active_fault.status}
                    </span>
                  </div>
                  <div className="font-semibold text-slate-900 text-xs">{selectedAssetDetail.active_fault.title}</div>
                  {selectedAssetDetail.active_fault.description && (
                    <div className="text-[11px] text-slate-700">{selectedAssetDetail.active_fault.description}</div>
                  )}
                  {selectedAssetDetail.active_fault.parts_requested && (
                    <div className="text-[11px] text-amber-800 font-semibold">
                      Part Needed / Not Working: {selectedAssetDetail.active_fault.parts_requested}
                    </div>
                  )}
                </div>
              )}

              {/* IoT Automated Health Telemetry Section */}
              {selectedAssetDetail.telemetry && (
                <div className="bg-gradient-to-br from-slate-900 to-navy-950 text-white p-4 rounded-xl border border-cyan-500/30 shadow-md space-y-3">
                  <div className="flex justify-between items-center">
                    <div className="flex items-center space-x-2">
                      <Activity className="h-4 w-4 text-cyan-400 animate-pulse" />
                      <span className="font-bold text-xs text-cyan-300">IoT Telemetry & Health Monitoring</span>
                    </div>
                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                      selectedAssetDetail.telemetry.is_online 
                        ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40' 
                        : 'bg-rose-500/20 text-rose-300 border border-rose-500/40'
                    }`}>
                      {selectedAssetDetail.telemetry.is_online ? '● Online & Grounded' : '● Signal Lost / Offline'}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-center">
                    <div className="bg-white/5 p-2 rounded-lg border border-white/10">
                      <div className="text-[10px] text-slate-400 flex items-center justify-center space-x-1">
                        <Cpu className="h-3 w-3 text-cyan-400" />
                        <span>CPU Load</span>
                      </div>
                      <div className="font-mono font-bold text-sm text-cyan-200 mt-0.5">
                        {selectedAssetDetail.telemetry.cpu_usage != null ? `${selectedAssetDetail.telemetry.cpu_usage}%` : 'N/A'}
                      </div>
                    </div>

                    <div className="bg-white/5 p-2 rounded-lg border border-white/10">
                      <div className="text-[10px] text-slate-400 flex items-center justify-center space-x-1">
                        <Zap className="h-3 w-3 text-purple-400" />
                        <span>RAM Memory</span>
                      </div>
                      <div className="font-mono font-bold text-sm text-purple-200 mt-0.5">
                        {selectedAssetDetail.telemetry.ram_usage != null ? `${selectedAssetDetail.telemetry.ram_usage}%` : 'N/A'}
                      </div>
                    </div>

                    <div className="bg-white/5 p-2 rounded-lg border border-white/10">
                      <div className="text-[10px] text-slate-400 flex items-center justify-center space-x-1">
                        <Thermometer className="h-3 w-3 text-amber-400" />
                        <span>Temperature</span>
                      </div>
                      <div className="font-mono font-bold text-sm text-amber-200 mt-0.5">
                        {selectedAssetDetail.telemetry.temperature != null ? `${selectedAssetDetail.telemetry.temperature}°C` : 'N/A'}
                      </div>
                    </div>

                    <div className="bg-white/5 p-2 rounded-lg border border-white/10">
                      <div className="text-[10px] text-slate-400 flex items-center justify-center space-x-1">
                        <Wifi className="h-3 w-3 text-emerald-400" />
                        <span>IP Address</span>
                      </div>
                      <div className="font-mono font-bold text-[11px] text-emerald-200 mt-1 truncate">
                        {selectedAssetDetail.telemetry.ip_address || '192.168.1.100'}
                      </div>
                    </div>
                  </div>

                  {selectedAssetDetail.telemetry.auto_detected_issue && (
                    <div className="bg-rose-950/60 border border-rose-500/50 p-2.5 rounded-lg text-rose-200 text-[11px] flex items-start space-x-2">
                      <AlertTriangle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
                      <div>
                        <strong>Autonomous Sensor Alert:</strong> {selectedAssetDetail.telemetry.auto_detected_issue}
                      </div>
                    </div>
                  )}

                  <div className="flex justify-between items-center text-[10px] text-slate-400 pt-1 border-t border-white/10">
                    <span>Hardware Status: <strong className="text-white">{selectedAssetDetail.telemetry.hardware_status || 'Healthy'}</strong></span>
                    <span>Last Heartbeat: {selectedAssetDetail.telemetry.last_heartbeat_at ? new Date(selectedAssetDetail.telemetry.last_heartbeat_at).toLocaleTimeString() : 'Recent'}</span>
                  </div>
                </div>
              )}

              {/* Chronological Defect History & 3-Strike E-Waste Monitor */}
              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 space-y-2">
                <div className="flex justify-between items-center">
                  <span className="font-bold text-slate-800 text-xs flex items-center gap-1.5">
                    <AlertTriangle className="h-3.5 w-3.5 text-amber-600" />
                    <span>Individual Defect History & E-Waste Counter</span>
                  </span>
                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                    (selectedAssetDetail.defect_count ?? 0) >= 3
                      ? 'bg-rose-100 text-rose-800 border border-rose-300'
                      : 'bg-amber-100 text-amber-800'
                  }`}>
                    Defects Recorded: {selectedAssetDetail.defect_count ?? 0} / 3 {(selectedAssetDetail.defect_count ?? 0) >= 3 ? '(Auto E-Waste Classified)' : ''}
                  </span>
                </div>
                {selectedAssetDetail.defect_history && selectedAssetDetail.defect_history.length > 0 ? (
                  <div className="space-y-1.5 max-h-40 overflow-y-auto">
                    {selectedAssetDetail.defect_history.map((dh: any) => (
                      <div key={dh.fault_id} className="bg-white p-2 rounded-lg border border-slate-200 text-[11px] flex justify-between items-start gap-2">
                        <div>
                          <div className="font-bold text-navy-900">
                            Defect #{dh.defect_occurrence_number}: {dh.report_number} — {dh.title}
                          </div>
                          <div className="text-slate-600">
                            Warranty: {dh.auto_warranty_status || 'N/A'} • Repair Status: {dh.status}
                            {dh.repair_work_performed ? ` • Work: ${dh.repair_work_performed}` : ''}
                            {dh.repair_cost ? ` (₹${dh.repair_cost})` : ''}
                          </div>
                        </div>
                        <span className="text-[10px] text-slate-500 whitespace-nowrap">
                          {dh.reported_at ? new Date(dh.reported_at).toLocaleDateString() : ''}
                        </span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-[11px] text-slate-400 italic">No previous defect incidents recorded on this equipment ID.</div>
                )}
              </div>

              {/* Chronological Event History */}
              <div className="space-y-2 pt-2">
                <div className="flex items-center space-x-1.5 font-bold text-slate-800 text-sm">
                  <Clock className="h-4 w-4 text-cyan-600" />
                  <span>Audit & Lifecycle History</span>
                </div>

                {selectedAssetDetail.history && selectedAssetDetail.history.length > 0 ? (
                  <div className="relative border-l-2 border-slate-200 ml-3 pl-4 space-y-3 py-1">
                    {selectedAssetDetail.history.map((h, i) => (
                      <div key={i} className="relative">
                        <div className="absolute -left-[23px] top-1.5 h-3 w-3 rounded-full bg-cyan-600 border-2 border-white shadow-2xs" />
                        <div className="bg-slate-50 border border-slate-200 rounded-lg p-2.5">
                          <div className="flex justify-between items-center text-slate-500 text-[10px] mb-1">
                            <span className="font-semibold text-navy-900">{h.action}</span>
                            <span>{new Date(h.timestamp).toLocaleString()}</span>
                          </div>
                          {h.new_status && (
                            <div className="text-slate-700 mb-1">
                              Status changed {h.previous_status ? `from "${h.previous_status}" ` : ''}to <strong className="text-navy-900">"{h.new_status}"</strong>
                            </div>
                          )}
                          <div className="text-slate-600">
                            <strong>Reason:</strong> {h.reason}
                          </div>
                          {h.user_name && (
                            <div className="text-[10px] text-slate-400 mt-1">
                              Recorded by: {h.user_name}
                            </div>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="p-4 text-center text-slate-400 italic bg-slate-50 rounded-lg">
                    No historical modifications recorded for this equipment.
                  </div>
                )}
              </div>
            </div>

            <div className="bg-slate-50 px-6 py-3 border-t border-slate-200 flex justify-between items-center shrink-0 sticky bottom-0 z-10">
              <button
                onClick={() => handlePrintLabel(selectedAssetDetail.id)}
                className="flex items-center space-x-1 text-slate-700 hover:text-navy-900 font-semibold text-xs"
              >
                <QrCode className="h-4 w-4 text-cyan-600" />
                <span>Print QR Sticker</span>
              </button>
              <button
                onClick={() => setSelectedAssetDetail(null)}
                className="px-4 py-1.5 bg-slate-200 hover:bg-slate-300 text-slate-700 rounded-lg text-xs font-semibold transition"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Edit Asset Metadata Modal */}
      {editingAsset && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl shadow-2xl max-w-lg w-full overflow-hidden border border-slate-200 animate-in fade-in zoom-in duration-150">
            <div className="bg-navy-900 text-white p-5 flex justify-between items-center">
              <div>
                <span className="text-[10px] font-bold text-cyan-400 uppercase tracking-wider block">Metadata Editor</span>
                <h3 className="font-bold text-base">{editingAsset.asset_id}</h3>
              </div>
              <button
                onClick={() => setEditingAsset(null)}
                className="p-1 rounded-lg text-slate-400 hover:text-white hover:bg-navy-800 transition"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSaveEdit} className="p-6 space-y-4">
              {editError && (
                <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 text-xs rounded-lg">
                  {editError}
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Equipment Name *
                </label>
                <input
                  type="text"
                  required
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                  className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Category *</label>
                  <input
                    type="text"
                    required
                    value={editCategory}
                    onChange={(e) => setEditCategory(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Serial Number</label>
                  <input
                    type="text"
                    value={editSerial}
                    onChange={(e) => setEditSerial(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs font-mono focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Manufacturer</label>
                  <input
                    type="text"
                    value={editMfg}
                    onChange={(e) => setEditMfg(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Model</label>
                  <input
                    type="text"
                    value={editModel}
                    onChange={(e) => setEditModel(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Location in Lab</label>
                  <input
                    type="text"
                    placeholder="e.g. Row 2, Bench 4"
                    value={editLocation}
                    onChange={(e) => setEditLocation(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Purchase Cost (INR)</label>
                  <input
                    type="number"
                    value={editCost}
                    onChange={(e) => setEditCost(e.target.value ? Number(e.target.value) : '')}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Company / Brand</label>
                  <input
                    type="text"
                    value={editBrand}
                    onChange={(e) => setEditBrand(e.target.value)}
                    placeholder="e.g. Dell, HP, Cisco"
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Supplier Name</label>
                  <input
                    type="text"
                    value={editSupplier}
                    onChange={(e) => setEditSupplier(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Usage / Location Status</label>
                  <select
                    value={editLocStatus}
                    onChange={(e) => setEditLocStatus(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  >
                    <option value="Assigned to Laboratory">Used (Assigned to Laboratory)</option>
                    <option value="Available in Store">Not Used (Available in Store)</option>
                    <option value="Installation Pending">Not Used (Installation Pending)</option>
                    <option value="At Technician / Service Centre">At Technician / Service Centre</option>
                    <option value="Sent for Repair">Sent for Repair</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Condition</label>
                  <select
                    value={editCondition}
                    onChange={(e) => setEditCondition(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  >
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
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Warranty Duration</label>
                  <input
                    type="text"
                    placeholder="e.g. 2 Years Onsite"
                    value={editWarDuration}
                    onChange={(e) => setEditWarDuration(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Warranty Expiry</label>
                  <input
                    type="date"
                    value={editWarExpiry}
                    onChange={(e) => setEditWarExpiry(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Change Reason *</label>
                <input
                  type="text"
                  placeholder="Reason for editing equipment details"
                  value={editReason}
                  onChange={(e) => setEditReason(e.target.value)}
                  className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                />
              </div>

              <div className="flex justify-end space-x-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setEditingAsset(null)}
                  className="px-4 py-2 border border-slate-300 rounded-lg text-xs font-semibold text-slate-700 hover:bg-slate-50 transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-lg text-xs font-semibold transition"
                >
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Edit Bulk Item Modal */}
      {editingBulk && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-md w-full overflow-hidden border border-slate-200">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <h3 className="font-semibold text-sm">Edit Bulk Item: {editingBulk.name}</h3>
              <button onClick={() => setEditingBulk(null)} className="text-slate-400 hover:text-white"><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleSaveBulkEdit} className="p-5 space-y-3 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Item Name *</label>
                <input type="text" required value={bEditName} onChange={(e) => setBEditName(e.target.value)} className="w-full border border-slate-300 rounded-lg px-3 py-2" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Category *</label>
                  <input type="text" required value={bEditCategory} onChange={(e) => setBEditCategory(e.target.value)} className="w-full border border-slate-300 rounded-lg px-3 py-2" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Min Safety Threshold *</label>
                  <input type="number" min="0" required value={bEditMinThreshold} onChange={(e) => setBEditMinThreshold(Number(e.target.value))} className="w-full border border-slate-300 rounded-lg px-3 py-2" />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setEditingBulk(null)} className="px-4 py-2 bg-slate-100 rounded-lg font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-lg font-semibold">Save Bulk Item</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Validated Status Modal */}
      {showStatusModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl shadow-2xl max-w-md w-full overflow-hidden border border-slate-200 animate-in fade-in zoom-in duration-150">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <div>
                <h3 className="font-semibold text-sm">Update Equipment Status</h3>
                <span className="font-mono text-xs text-slate-300">{showStatusModal.asset_id}</span>
              </div>
              <button
                onClick={() => setShowStatusModal(null)}
                className="p-1 rounded-lg text-slate-400 hover:text-white hover:bg-navy-800 transition"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="p-6 space-y-4">
              {statusError && (
                <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 text-xs rounded-lg">
                  {statusError}
                </div>
              )}

              <div className="bg-slate-50 p-3 rounded-lg border border-slate-200 text-xs text-slate-700">
                <div className="font-medium text-slate-900">{showStatusModal.name}</div>
                <div className="text-[11px] text-slate-500 mt-0.5">
                  Current Status: <strong className="text-navy-900">{showStatusModal.status}</strong>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  New Status (Governed by lifecycle transition policy):
                </label>
                <select
                  value={newStatus}
                  onChange={(e) => setNewStatus(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-navy-600"
                >
                  <option value={showStatusModal.status}>No Change ({showStatusModal.status})</option>
                  {(ALLOWED_TRANSITIONS[showStatusModal.status] || ['Working', 'Fault reported', 'Under repair', 'Damaged', 'Missing', 'Retired']).map(st => (
                    <option key={st} value={st}>{st}</option>
                  ))}
                  {(user?.role === 'ADMIN' || user?.role === 'SERVER') && (
                    <option value="Working">Working (Admin Override)</option>
                  )}
                </select>
                {newStatus === 'Retired' && (
                  <p className="text-[11px] text-amber-700 mt-1.5 flex items-center space-x-1">
                    <Info className="h-3.5 w-3.5 inline shrink-0" />
                    <span>Retirement will soft-archive this equipment while preserving complete audit history.</span>
                  </p>
                )}
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Mandatory Status Change Reason *
                </label>
                <textarea
                  rows={3}
                  required
                  placeholder="Detail the technical reasoning, fault symptoms, or inspection findings (minimum 3 characters)..."
                  value={statusReason}
                  onChange={(e) => setStatusReason(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2.5 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-navy-600"
                />
              </div>

              <div className="flex justify-end space-x-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowStatusModal(null)}
                  className="px-3.5 py-1.5 border border-slate-300 text-slate-700 rounded-lg text-xs font-semibold hover:bg-slate-50 transition"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleUpdateStatus}
                  className="px-4 py-1.5 bg-navy-900 hover:bg-navy-800 text-white rounded-lg text-xs font-semibold transition"
                >
                  Confirm Transition
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Adjust Bulk Inventory Modal */}
      {showAdjustBulk && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl shadow-2xl max-w-md w-full overflow-hidden border border-slate-200 animate-in fade-in zoom-in duration-150">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <div>
                <h3 className="font-semibold text-sm">Bulk Stock Adjustment</h3>
                <span className="text-xs text-slate-300">{showAdjustBulk.name}</span>
              </div>
              <button
                onClick={() => setShowAdjustBulk(null)}
                className="p-1 rounded-lg text-slate-400 hover:text-white hover:bg-navy-800 transition"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="p-6 space-y-4">
              {bulkError && (
                <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 text-xs rounded-lg">
                  {bulkError}
                </div>
              )}

              <div className="grid grid-cols-2 gap-3 text-xs">
                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Working Units *</label>
                  <input
                    type="number"
                    min="0"
                    value={bulkWorking}
                    onChange={(e) => setBulkWorking(Math.max(0, parseInt(e.target.value) || 0))}
                    className="w-full border border-slate-300 rounded-lg p-2 text-xs font-mono"
                  />
                </div>
                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Damaged Units *</label>
                  <input
                    type="number"
                    min="0"
                    value={bulkDamaged}
                    onChange={(e) => setBulkDamaged(Math.max(0, parseInt(e.target.value) || 0))}
                    className="w-full border border-slate-300 rounded-lg p-2 text-xs font-mono"
                  />
                </div>
                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Missing Units *</label>
                  <input
                    type="number"
                    min="0"
                    value={bulkMissing}
                    onChange={(e) => setBulkMissing(Math.max(0, parseInt(e.target.value) || 0))}
                    className="w-full border border-slate-300 rounded-lg p-2 text-xs font-mono"
                  />
                </div>
                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Under Repair Units *</label>
                  <input
                    type="number"
                    min="0"
                    value={bulkRepair}
                    onChange={(e) => setBulkRepair(Math.max(0, parseInt(e.target.value) || 0))}
                    className="w-full border border-slate-300 rounded-lg p-2 text-xs font-mono"
                  />
                </div>
              </div>

              <div className="bg-slate-50 p-2.5 rounded-lg border border-slate-200 text-xs flex justify-between font-medium">
                <span className="text-slate-500">Calculated Total Quantity:</span>
                <span className="font-mono font-bold text-navy-900">
                  {bulkWorking + bulkDamaged + bulkMissing + bulkRepair} units
                </span>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Adjustment Reason *
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Physical inventory verification or stock arrival"
                  value={bulkReason}
                  onChange={(e) => setBulkReason(e.target.value)}
                  className="w-full border border-slate-300 rounded-lg p-2 text-xs"
                />
              </div>

              <div className="flex justify-end space-x-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowAdjustBulk(null)}
                  className="px-3.5 py-1.5 border border-slate-300 text-slate-700 rounded-lg text-xs font-semibold hover:bg-slate-50 transition"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleAdjustBulk}
                  className="px-4 py-1.5 bg-navy-900 hover:bg-navy-800 text-white rounded-lg text-xs font-semibold transition"
                >
                  Save Adjustment
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Register New Asset Modal */}
      {showAddAsset && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl shadow-2xl max-w-lg w-full overflow-hidden border border-slate-200 animate-in fade-in zoom-in duration-150">
            <div className="bg-navy-900 text-white p-5 flex justify-between items-center">
              <div>
                <span className="text-[10px] font-bold text-cyan-400 uppercase tracking-wider block">SMVITM AI & DS Department</span>
                <h3 className="font-bold text-base">Register Tracked Equipment</h3>
              </div>
              <button
                onClick={() => setShowAddAsset(false)}
                className="p-1 rounded-lg text-slate-400 hover:text-white hover:bg-navy-800 transition"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleCreateAsset} className="p-6 space-y-4">
              {addError && (
                <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 text-xs rounded-lg">
                  {addError}
                </div>
              )}

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Unique Asset ID *
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. SMVITM-AIDS-LAB1-PC-15"
                    value={newAssetId}
                    onChange={(e) => setNewAssetId(e.target.value.toUpperCase())}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs font-mono uppercase focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Category *
                  </label>
                  <select
                    value={newCategory}
                    onChange={(e) => setNewCategory(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  >
                    <option value="IT and Computing Assets">IT and Computing Assets</option>
                    <option value="Furniture and Fixtures">Furniture and Fixtures</option>
                    <option value="Electrical and Electronic Assets">Electrical and Electronic Assets</option>
                    <option value="Laboratory Equipment">Laboratory Equipment</option>
                    <option value="Consumables and Supplies">Consumables and Supplies</option>
                    <option value="Maintenance and Utility Items">Maintenance and Utility Items</option>
                    <option value="Computing">Computing (Legacy)</option>
                    <option value="Electrical">Electrical (Legacy)</option>
                    <option value="Network">Networking (Legacy)</option>
                    <option value="Peripherals">Peripherals (Legacy)</option>
                    <option value="Furniture">Furniture (Legacy)</option>
                  </select>
                </div>
              </div>

              <div>
                <div className="flex justify-between items-center mb-1">
                  <label className="block text-xs font-semibold text-slate-700">
                    Equipment Name *
                  </label>
                  <button
                    type="button"
                    onClick={handleAiClassifyNewItem}
                    disabled={aiClassifying || !newName.trim()}
                    className="px-2.5 py-0.5 bg-purple-700 hover:bg-purple-800 disabled:opacity-50 text-white rounded-md text-[10px] font-bold flex items-center space-x-1"
                  >
                    <Zap className="h-3 w-3" />
                    <span>{aiClassifying ? 'Classifying...' : 'AI Auto-Classify'}</span>
                  </button>
                </div>
                <input
                  type="text"
                  required
                  placeholder="e.g. Dell Precision 3660 AI Workstation or Wooden Chair"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                />
                {aiClassifyResult && (
                  <div className="mt-1.5 p-2 bg-slate-50 border border-slate-200 rounded-lg text-[11px] text-slate-700">
                    <strong>AI Suggestion:</strong> {aiClassifyResult.suggested_category} &bull; {aiClassifyResult.suggested_tracking_type} &bull; {aiClassifyResult.suggested_location_type}
                    <div className="text-[10px] text-slate-500">{aiClassifyResult.explanation}</div>
                  </div>
                )}
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Tracking Type</label>
                  <select
                    value={newTrackingType}
                    onChange={(e) => setNewTrackingType(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs"
                  >
                    <option value="Individual Asset">Individual Asset</option>
                    <option value="Equipment">Equipment</option>
                    <option value="Bulk Item">Bulk Item</option>
                    <option value="Consumable">Consumable</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Expected Lifespan (Years)</label>
                  <input
                    type="number"
                    step="0.5"
                    min="0.5"
                    value={newLifespan}
                    onChange={(e) => setNewLifespan(e.target.value ? Number(e.target.value) : '')}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Target Laboratory *</label>
                  {labs.length === 0 ? (
                    <div className="text-[11px] text-amber-600 bg-amber-50 border border-amber-200 rounded-lg p-2 font-medium">
                      Loading laboratories or no assigned labs found.
                    </div>
                  ) : (
                    <select
                      value={newLabId}
                      onChange={(e) => setNewLabId(Number(e.target.value))}
                      className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                    >
                      {labs.map(l => (
                        <option key={l.id} value={l.id}>{l.name} ({l.code})</option>
                      ))}
                    </select>
                  )}
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Bench / Location</label>
                  <input
                    type="text"
                    placeholder="e.g. Row 3, Bench 2"
                    value={newLocation}
                    onChange={(e) => setNewLocation(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Manufacturer</label>
                  <input
                    type="text"
                    placeholder="e.g. Dell, HP, Cisco"
                    value={newMfg}
                    onChange={(e) => setNewMfg(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Model Spec</label>
                  <input
                    type="text"
                    placeholder="e.g. Core i7, 32GB, RTX 3080"
                    value={newModel}
                    onChange={(e) => setNewModel(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Hardware Serial Number</label>
                  <input
                    type="text"
                    placeholder="e.g. 8FC9412L8A"
                    value={newSerial}
                    onChange={(e) => setNewSerial(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs font-mono focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Purchase Cost (INR)</label>
                  <input
                    type="number"
                    placeholder="e.g. 75000"
                    value={newCost}
                    onChange={(e) => setNewCost(e.target.value ? Number(e.target.value) : '')}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:ring-2 focus:ring-cyan-500 focus:outline-none"
                  />
                </div>
              </div>

              <div className="flex justify-end space-x-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowAddAsset(false)}
                  className="px-4 py-2 border border-slate-300 rounded-lg text-xs font-semibold text-slate-700 hover:bg-slate-50 transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-lg text-xs font-semibold transition"
                >
                  Register Asset
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Remove Equipment Confirmation Modal */}
      {assetToDelete && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-xs p-4 animate-in fade-in">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-rose-200 animate-in zoom-in duration-150">
            <div className="flex justify-between items-center pb-3 border-b border-rose-100">
              <div className="flex items-center space-x-2.5">
                <div className="p-2 bg-rose-50 rounded-xl text-rose-600 border border-rose-100">
                  <Trash2 className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="font-bold text-base text-slate-900 leading-tight">Remove Equipment</h3>
                  <p className="text-[11px] text-slate-500">Decommission or archive asset from laboratory</p>
                </div>
              </div>
              <button
                onClick={() => setAssetToDelete(null)}
                className="text-slate-400 hover:text-slate-600 p-1.5 rounded-lg hover:bg-slate-100 transition"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-4 space-y-3.5">
              <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-200 text-xs space-y-1.5">
                <div className="flex justify-between">
                  <span className="text-slate-500 font-medium">Asset Tag:</span>
                  <span className="font-mono font-bold text-slate-900">{assetToDelete.asset_id}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500 font-medium">Equipment Name:</span>
                  <span className="font-semibold text-slate-800">{assetToDelete.name}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500 font-medium">Category:</span>
                  <span className="text-slate-700">{assetToDelete.category}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500 font-medium">Laboratory:</span>
                  <span className="font-medium text-slate-800">{assetToDelete.lab_name || labs.find(l => l.id === assetToDelete.lab_id)?.name || `Lab ${assetToDelete.lab_id}`}</span>
                </div>
                {assetToDelete.serial_number && (
                  <div className="flex justify-between font-mono text-[11px] pt-1 border-t border-slate-200/60">
                    <span className="text-slate-500">Serial Number:</span>
                    <span className="text-slate-700 font-semibold">{assetToDelete.serial_number}</span>
                  </div>
                )}
              </div>

              <div className="p-3 bg-amber-50 border border-amber-200 rounded-xl text-xs text-amber-900 flex items-start space-x-2">
                <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
                <div className="text-[11px] leading-relaxed">
                  Removing this equipment takes it out of active laboratory service and archives its status to <strong>Retired</strong>. All past repair records and audit logs remain permanently preserved for VTU/NAAC compliance.
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">
                  Reason for Removal <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Obsolete hardware, damaged beyond repair, salvage/scrap"
                  value={deleteReason}
                  onChange={(e) => setDeleteReason(e.target.value)}
                  className="w-full border border-slate-300 rounded-xl px-3 py-2 text-xs focus:ring-2 focus:ring-rose-500 focus:outline-none"
                />
              </div>

              {(user?.role === 'ADMIN' || user?.role === 'SERVER') && (
                <label className="flex items-start space-x-2 text-xs text-slate-600 bg-slate-50 p-2.5 rounded-xl border border-slate-200 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={permanentDelete}
                    onChange={(e) => setPermanentDelete(e.target.checked)}
                    className="mt-0.5 rounded text-rose-600 focus:ring-rose-500"
                  />
                  <span className="text-[11px]">
                    <strong>Permanently purge record from database</strong> (Administrator only; allowed if no past repair or transfer history exists).
                  </span>
                </label>
              )}

              {deleteError && (
                <div className="p-2.5 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-700 font-medium">
                  {deleteError}
                </div>
              )}
            </div>

            <div className="mt-5 flex justify-end space-x-2 pt-3 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setAssetToDelete(null)}
                className="px-4 py-2 border border-slate-300 rounded-xl text-xs font-semibold text-slate-700 hover:bg-slate-50 transition"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={deleteLoading}
                onClick={handleConfirmDelete}
                className="px-4 py-2 bg-rose-600 hover:bg-rose-700 disabled:opacity-50 text-white rounded-xl text-xs font-semibold transition shadow-sm flex items-center space-x-1.5"
              >
                {deleteLoading ? <Clock className="h-3.5 w-3.5 animate-spin" /> : <Trash2 className="h-3.5 w-3.5" />}
                <span>{permanentDelete ? 'Permanently Delete' : 'Confirm Removal'}</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Remove Bulk Item Confirmation Modal */}
      {bulkToDelete && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-xs p-4 animate-in fade-in">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-rose-200 animate-in zoom-in duration-150">
            <div className="flex justify-between items-center pb-3 border-b border-rose-100">
              <div className="flex items-center space-x-2.5">
                <div className="p-2 bg-rose-50 rounded-xl text-rose-600 border border-rose-100">
                  <Trash2 className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="font-bold text-base text-slate-900 leading-tight">Remove Bulk Stock Category</h3>
                  <p className="text-[11px] text-slate-500">Delete consumable supply item from laboratory</p>
                </div>
              </div>
              <button
                onClick={() => setBulkToDelete(null)}
                className="text-slate-400 hover:text-slate-600 p-1.5 rounded-lg hover:bg-slate-100 transition"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-4 space-y-3.5">
              <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-200 text-xs space-y-1.5">
                <div className="flex justify-between">
                  <span className="text-slate-500 font-medium">Category Name:</span>
                  <span className="font-bold text-slate-900">{bulkToDelete.name}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500 font-medium">Category Group:</span>
                  <span className="font-medium text-slate-700">{bulkToDelete.category}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500 font-medium">Current Stock Balance:</span>
                  <span className="font-bold text-slate-800">{bulkToDelete.total_quantity} units</span>
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">Reason for Removal</label>
                <input
                  type="text"
                  placeholder="e.g. Discontinued component, depleted and retired"
                  value={deleteBulkReason}
                  onChange={(e) => setDeleteBulkReason(e.target.value)}
                  className="w-full border border-slate-300 rounded-xl px-3 py-2 text-xs focus:ring-2 focus:ring-rose-500 focus:outline-none"
                />
              </div>

              {deleteBulkError && (
                <div className="p-2.5 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-700 font-medium">
                  {deleteBulkError}
                </div>
              )}
            </div>

            <div className="mt-5 flex justify-end space-x-2 pt-3 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setBulkToDelete(null)}
                className="px-4 py-2 border border-slate-300 rounded-xl text-xs font-semibold text-slate-700 hover:bg-slate-50 transition"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={deleteBulkLoading}
                onClick={handleConfirmDeleteBulk}
                className="px-4 py-2 bg-rose-600 hover:bg-rose-700 disabled:opacity-50 text-white rounded-xl text-xs font-semibold transition shadow-sm flex items-center space-x-1.5"
              >
                {deleteBulkLoading ? <Clock className="h-3.5 w-3.5 animate-spin" /> : <Trash2 className="h-3.5 w-3.5" />}
                <span>Confirm Removal</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* IoT Automated Telemetry & Diagnostics Modal */}
      {showTelemetryModal && (
        <div
          className="fixed inset-0 z-50 flex items-start sm:items-center justify-center bg-black/80 backdrop-blur-md p-2 sm:p-4 overflow-y-auto"
          onClick={(e) => {
            if (e.target === e.currentTarget) setShowTelemetryModal(false);
          }}
        >
          {/* Floating Close Badge */}
          <button
            onClick={() => setShowTelemetryModal(false)}
            className="fixed top-3 right-3 sm:top-4 sm:right-4 z-[80] px-3.5 py-1.5 bg-rose-600 hover:bg-rose-500 text-white rounded-full text-xs font-bold shadow-2xl transition flex items-center space-x-1.5 border border-white/20 active:scale-95"
            title="Close (Esc)"
          >
            <X className="h-4 w-4" />
            <span>Close (Esc)</span>
          </button>

          <div className="bg-white rounded-2xl shadow-2xl max-w-4xl w-full max-h-[92vh] flex flex-col my-auto overflow-hidden border border-slate-200 animate-in fade-in zoom-in duration-150 relative">
            {/* Modal Header */}
            <div className="bg-gradient-to-r from-slate-900 via-navy-900 to-slate-950 text-white p-5 flex justify-between items-center shrink-0 sticky top-0 z-10 border-b border-cyan-500/20">
              <div className="flex items-center space-x-3">
                <div className="p-2.5 bg-cyan-500/10 rounded-xl border border-cyan-500/30 text-cyan-300">
                  <Activity className="h-6 w-6 animate-pulse" />
                </div>
                <div>
                  <div className="flex items-center space-x-2">
                    <h3 className="font-bold text-base text-white">IoT Telemetry & Autonomous Equipment Diagnostics</h3>
                    <span className="bg-cyan-500/20 text-cyan-300 text-[10px] px-2 py-0.5 rounded-full font-bold border border-cyan-500/30">
                      Real-Time Synced
                    </span>
                  </div>
                  <p className="text-xs text-slate-300 mt-0.5">
                    Live client daemon heartbeats, hardware temperature tracking, and automatic fault synchronization
                  </p>
                </div>
              </div>

              <div className="flex items-center space-x-2">
                <button
                  onClick={loadTelemetryOverview}
                  disabled={telemetryLoading}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 transition"
                  title="Refresh Telemetry"
                >
                  <RefreshCw className={`h-4 w-4 ${telemetryLoading ? 'animate-spin' : ''}`} />
                </button>
                <button
                  onClick={() => setShowTelemetryModal(false)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 transition"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
            </div>

            <div className="p-5 sm:p-6 space-y-5 overflow-y-auto flex-1 min-h-0 text-xs">
              
              {/* Telemetry Action Alert Notification */}
              {telemetryActionMsg && (
                <div className="p-3.5 bg-cyan-50 border border-cyan-300 rounded-xl text-cyan-950 font-medium flex items-start space-x-2.5 shadow-xs">
                  <CheckCircle className="h-4 w-4 text-cyan-600 shrink-0 mt-0.5" />
                  <div>
                    <strong className="block text-cyan-900">Autonomous Telemetry Action Executed:</strong>
                    <span>{telemetryActionMsg}</span>
                  </div>
                </div>
              )}

              {/* Real-time Telemetry Metric Cards */}
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
                <div className="bg-slate-900/90 p-3 rounded-xl border border-cyan-500/35">
                  <span className="text-[10px] text-slate-300 font-semibold block">Monitored Devices</span>
                  <div className="text-lg font-bold text-white mt-0.5 flex items-center space-x-1.5">
                    <Cpu className="h-4 w-4 text-cyan-400" />
                    <span>{telemetryData?.total_monitored ?? 0}</span>
                  </div>
                </div>

                <div className="bg-slate-900/90 p-3 rounded-xl border border-emerald-500/40">
                  <span className="text-[10px] text-emerald-300 font-semibold block">Online &amp; Healthy</span>
                  <div className="text-lg font-bold text-emerald-300 mt-0.5 flex items-center space-x-1.5">
                    <Wifi className="h-4 w-4 text-emerald-400" />
                    <span>{telemetryData?.online_count ?? 0}</span>
                  </div>
                </div>

                <div className="bg-slate-900/90 p-3 rounded-xl border border-rose-500/40">
                  <span className="text-[10px] text-rose-300 font-semibold block">Offline / Faults</span>
                  <div className="text-lg font-bold text-rose-300 mt-0.5 flex items-center space-x-1.5">
                    <WifiOff className="h-4 w-4 text-rose-400" />
                    <span>{telemetryData?.offline_count ?? 0}</span>
                  </div>
                </div>

                <div className="bg-slate-900/90 p-3 rounded-xl border border-sky-500/40">
                  <span className="text-[10px] text-sky-300 font-semibold block">Avg Lab CPU Load</span>
                  <div className="text-lg font-bold text-sky-300 mt-0.5 flex items-center space-x-1.5">
                    <Activity className="h-4 w-4 text-sky-400" />
                    <span>{telemetryData?.avg_cpu_usage ?? 0}%</span>
                  </div>
                </div>

                <div className="bg-slate-900/90 p-3 rounded-xl border border-purple-500/40 col-span-2 sm:col-span-1">
                  <span className="text-[10px] text-purple-300 font-semibold block">Avg Lab RAM Load</span>
                  <div className="text-lg font-bold text-purple-300 mt-0.5 flex items-center space-x-1.5">
                    <Zap className="h-4 w-4 text-purple-400" />
                    <span>{telemetryData?.avg_ram_usage ?? 0}%</span>
                  </div>
                </div>
              </div>

              {/* Action Controls & Interactive Demonstration Console */}
              <div className="bg-slate-900 text-white p-4 sm:p-5 rounded-2xl border border-slate-800 shadow-md space-y-4">
                <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 border-b border-white/10 pb-3">
                  <div>
                    <h4 className="font-bold text-sm text-cyan-300 flex items-center space-x-1.5">
                      <ShieldCheck className="h-4 w-4 text-cyan-400" />
                      <span>Live Diagnostic Probe & Anomaly Simulation Console</span>
                    </h4>
                    <p className="text-[11px] text-slate-400 mt-0.5">
                      Demonstrate to project evaluators how client telemetry automatically updates database records in real time without human input.
                    </p>
                  </div>

                  <button
                    onClick={handleRunDiagnosticScan}
                    disabled={telemetryLoading}
                    className="flex items-center space-x-1.5 bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white px-3.5 py-2 rounded-xl text-xs font-bold transition shadow-xs shrink-0 active:scale-95"
                  >
                    <RefreshCw className={`h-3.5 w-3.5 ${telemetryLoading ? 'animate-spin' : ''}`} />
                    <span>Run Full Lab Diagnostic Scan</span>
                  </button>
                </div>

                {/* Interactive Fault Injection Form */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
                  <div>
                    <label className="block text-[11px] text-slate-300 font-semibold mb-1">
                      Target Equipment
                    </label>
                    <select
                      value={simulatingAssetId}
                      onChange={(e) => setSimulatingAssetId(e.target.value)}
                      className="w-full bg-slate-800 border border-slate-700 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:ring-1 focus:ring-cyan-400"
                    >
                      {telemetryData?.items?.filter((it: any) => it.category.toLowerCase().includes('computing')).map((it: any) => (
                        <option key={it.id} value={it.asset_id}>
                          {it.asset_id} — {it.name.slice(0, 32)}
                        </option>
                      )) || (
                        <option value="SMVITM-AIDS-F106-PC-01">SMVITM-AIDS-F106-PC-01</option>
                      )}
                    </select>
                  </div>

                  <div>
                    <label className="block text-[11px] text-slate-300 font-semibold mb-1">
                      Simulated Telemetry Event
                    </label>
                    <select
                      value={simulatingEventType}
                      onChange={(e) => setSimulatingEventType(e.target.value as any)}
                      className="w-full bg-slate-800 border border-slate-700 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:ring-1 focus:ring-cyan-400"
                    >
                      <option value="overheating">Critical Overheating (89.5°C) &bull; Auto-Flags Fault</option>
                      <option value="ram_fail">RAM Parity Hardware Anomaly &bull; Auto-Flags Warning</option>
                      <option value="healthy">Normal Heartbeat (48°C) &bull; Restores to Working</option>
                    </select>
                  </div>

                  <div>
                    <button
                      onClick={handleSimulateIoTEvent}
                      disabled={telemetryLoading}
                      className="w-full flex items-center justify-center space-x-1.5 bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 disabled:opacity-50 text-white px-4 py-2 rounded-xl text-xs font-bold transition shadow-md active:scale-95"
                    >
                      <Zap className="h-3.5 w-3.5 text-amber-300" />
                      <span>Inject Telemetry Event</span>
                    </button>
                  </div>
                </div>
              </div>

              {/* Monitored Devices Live Table */}
              <div>
                <div className="flex justify-between items-center mb-2.5">
                  <h4 className="font-bold text-slate-800 text-xs flex items-center space-x-1.5">
                    <Activity className="h-3.5 w-3.5 text-cyan-600" />
                    <span>Real-time Connected Devices Telemetry</span>
                  </h4>
                  <span className="text-[10px] text-slate-400">
                    Background Agent Script: <code className="bg-slate-100 text-slate-700 px-1 py-0.5 rounded">scripts/smvitm_lab_pc_agent.py</code>
                  </span>
                </div>

                <div className="border border-slate-200 rounded-xl overflow-hidden shadow-2xs">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 text-slate-700 font-bold border-b border-slate-200">
                      <tr>
                        <th className="py-2.5 px-3">Equipment</th>
                        <th className="py-2.5 px-3">IP Address</th>
                        <th className="py-2.5 px-3">CPU</th>
                        <th className="py-2.5 px-3">RAM</th>
                        <th className="py-2.5 px-3">Temp</th>
                        <th className="py-2.5 px-3">IoT Health</th>
                        <th className="py-2.5 px-3">Inventory Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {telemetryData?.items && telemetryData.items.length > 0 ? (
                        telemetryData.items.map((item: any) => (
                          <tr key={item.id} className="hover:bg-slate-50/80 transition">
                            <td className="py-2.5 px-3">
                              <span className="font-mono font-bold text-slate-900 block">{item.asset_id}</span>
                              <span className="text-[10px] text-slate-500 truncate max-w-[200px] block">{item.name}</span>
                            </td>
                            <td className="py-2.5 px-3 font-mono text-[11px] text-slate-600">
                              {item.is_online ? <Wifi className="h-3 w-3 text-emerald-500 inline mr-1" /> : <WifiOff className="h-3 w-3 text-rose-500 inline mr-1" />}
                              {item.ip_address || '192.168.1.100'}
                            </td>
                            <td className="py-2.5 px-3 font-mono font-semibold text-slate-800">
                              {item.cpu_usage != null ? `${item.cpu_usage}%` : '-'}
                            </td>
                            <td className="py-2.5 px-3 font-mono font-semibold text-slate-800">
                              {item.ram_usage != null ? `${item.ram_usage}%` : '-'}
                            </td>
                            <td className="py-2.5 px-3 font-mono font-semibold">
                              <span className={item.temperature && item.temperature > 80 ? 'text-rose-600 font-bold' : 'text-slate-800'}>
                                {item.temperature != null ? `${item.temperature}°C` : '-'}
                              </span>
                            </td>
                            <td className="py-2.5 px-3">
                              <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold ${
                                item.is_online && item.hardware_status === 'Healthy'
                                  ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                                  : item.hardware_status === 'Warning'
                                  ? 'bg-amber-50 text-amber-800 border border-amber-200'
                                  : 'bg-rose-50 text-rose-800 border border-rose-200'
                              }`}>
                                <span className={`h-1.5 w-1.5 rounded-full mr-1.5 ${
                                  item.is_online && item.hardware_status === 'Healthy' ? 'bg-emerald-500 animate-pulse' : 'bg-rose-500'
                                }`} />
                                {item.hardware_status}
                              </span>
                            </td>
                            <td className="py-2.5 px-3">
                              {getStatusBadge(item.current_asset_status)}
                            </td>
                          </tr>
                        ))
                      ) : (
                        <tr>
                          <td colSpan={7} className="text-center py-6 text-slate-400 italic">
                            No laboratory equipment telemetry registered yet.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

            </div>

            {/* Modal Footer */}
            <div className="bg-slate-50 px-6 py-3 border-t border-slate-200 flex justify-end shrink-0 sticky bottom-0 z-10">
              <button
                onClick={() => setShowTelemetryModal(false)}
                className="px-4 py-2 bg-slate-200 hover:bg-slate-300 text-slate-700 rounded-xl text-xs font-semibold transition"
              >
                Close (Esc)
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Allocate Equipment Unit Modal */}
      {showAllocModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl shadow-2xl max-w-md w-full overflow-hidden border border-slate-200">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <div>
                <span className="text-[10px] font-bold text-cyan-400 uppercase tracking-wider block">
                  Equipment Usage & Individual Allocation
                </span>
                <h3 className="font-bold text-sm">
                  {allocTargetBulk ? `${allocTargetBulk.name} (${allocTargetBulk.remaining_available ?? allocTargetBulk.working_quantity} remaining)` : allocTargetAsset?.name}
                </h3>
              </div>
              <button onClick={() => setShowAllocModal(false)} className="text-slate-400 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleCreateAllocation} className="p-5 space-y-3 text-xs">
              {allocError && (
                <div className="p-2.5 bg-rose-50 border border-rose-200 text-rose-700 rounded-lg">{allocError}</div>
              )}
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Individual Equipment / Unit ID Code</label>
                <input
                  type="text"
                  value={allocEquipCode}
                  onChange={(e) => setAllocEquipCode(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-xl font-mono"
                  placeholder="e.g. KB-UNIT-06"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Assigned Person / Terminal *</label>
                <input
                  type="text"
                  required
                  value={allocPerson}
                  onChange={(e) => setAllocPerson(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-xl"
                  placeholder="e.g. Student Terminal 06 / Mr. Ramesh"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Department</label>
                  <input
                    type="text"
                    value={allocDept}
                    onChange={(e) => setAllocDept(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-300 rounded-xl"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Location / Bench</label>
                  <input
                    type="text"
                    value={allocLocation}
                    onChange={(e) => setAllocLocation(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-300 rounded-xl"
                  />
                </div>
              </div>
              {allocTargetBulk && (
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block font-semibold text-slate-700 mb-1">Quantity (Max {allocTargetBulk.remaining_available ?? allocTargetBulk.working_quantity})</label>
                    <input
                      type="number"
                      min={1}
                      max={allocTargetBulk.remaining_available ?? allocTargetBulk.working_quantity}
                      value={allocQty}
                      onChange={(e) => setAllocQty(Number(e.target.value))}
                      className="w-full px-3 py-2 border border-slate-300 rounded-xl"
                    />
                  </div>
                  <div>
                    <label className="block font-semibold text-slate-700 mb-1">Condition</label>
                    <input
                      type="text"
                      value={allocCondition}
                      onChange={(e) => setAllocCondition(e.target.value)}
                      className="w-full px-3 py-2 border border-slate-300 rounded-xl"
                    />
                  </div>
                </div>
              )}
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Allocation Notes</label>
                <input
                  type="text"
                  value={allocNotes}
                  onChange={(e) => setAllocNotes(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-xl"
                  placeholder="Optional handover remarks"
                />
              </div>
              <div className="flex justify-end space-x-2 pt-2 border-t border-slate-200">
                <button
                  type="button"
                  onClick={() => setShowAllocModal(false)}
                  className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl font-medium"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={allocSaving}
                  className="px-4 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-xl font-semibold"
                >
                  {allocSaving ? 'Allocating...' : 'Confirm Allocation'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Register Computer Set Modal */}
      {showCreateSetModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="bg-white rounded-2xl max-w-md w-full overflow-hidden border border-slate-200">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <h3 className="font-semibold text-sm">Register New Computer Set</h3>
              <button onClick={() => setShowCreateSetModal(false)} className="text-slate-300 hover:text-white"><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleCreateComputerSet} className="p-5 space-y-3 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Computer Set Code *</label>
                <input type="text" required value={newSetCode} onChange={(e) => setNewSetCode(e.target.value.toUpperCase())} placeholder="e.g. PC-003" className="w-full px-3 py-2 border border-slate-300 rounded-xl font-mono" />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Set Display Name</label>
                <input type="text" value={newSetName} onChange={(e) => setNewSetName(e.target.value)} placeholder="e.g. Student Terminal PC-003" className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Laboratory *</label>
                  <select value={newSetLabId} onChange={(e) => setNewSetLabId(Number(e.target.value))} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                    {labs.map(l => <option key={l.id} value={l.id}>{l.name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Manufacturer</label>
                  <input type="text" value={newSetMfg} onChange={(e) => setNewSetMfg(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
              </div>
              <p className="text-[11px] text-slate-500">
                Automatically generates uniquely tagged PC/CPU, Monitor, Keyboard, Mouse &amp; Power Cable child assets linked to this Computer Set.
              </p>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowCreateSetModal(false)} className="px-4 py-2 bg-slate-100 rounded-xl font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-xl font-semibold">Create Set</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Replace Computer Set Component Modal */}
      {replaceModalCtx && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="bg-white rounded-2xl max-w-md w-full overflow-hidden border border-slate-200">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <div>
                <h3 className="font-semibold text-sm">Replace Component on {replaceModalCtx.setObj.computer_set_code}</h3>
                <span className="text-[10px] text-slate-300 font-mono">Old: {replaceModalCtx.oldComp.asset_id} ({replaceModalCtx.oldComp.component_role})</span>
              </div>
              <button onClick={() => setReplaceModalCtx(null)} className="text-slate-300 hover:text-white"><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleReplaceComponent} className="p-5 space-y-3 text-xs">
              {replaceErr && <div className="p-2.5 bg-rose-50 border border-rose-200 text-rose-700 rounded-xl">{replaceErr}</div>}
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Mark Old Component Status *</label>
                <select value={replaceOldCondition} onChange={(e) => setReplaceOldCondition(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                  <option value="Damaged">Damaged</option>
                  <option value="Under Repair">Under Repair</option>
                  <option value="Needs Maintenance">Needs Maintenance</option>
                </select>
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Select Replacement Component *</label>
                <select required value={replaceNewCompId} onChange={(e) => setReplaceNewCompId(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                  <option value="">-- Choose available component from store or another set --</option>
                  {(computerSetsData.spare_and_component_pool || [])
                    .filter((c: any) => c.id !== replaceModalCtx.oldComp.id && (c.condition || '').toLowerCase() !== 'damaged' && c.status !== 'Retired')
                    .map((c: any) => (
                      <option key={c.id} value={c.id}>
                        {c.asset_id} — {c.name} ({c.computer_set_code || 'Spare/Pool'})
                      </option>
                    ))}
                </select>
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Replacement Reason *</label>
                <input type="text" required value={replaceReason} onChange={(e) => setReplaceReason(e.target.value)} placeholder="e.g. Damaged optical sensor replaced with spare unit" className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setReplaceModalCtx(null)} className="px-4 py-2 bg-slate-100 rounded-xl font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-xl font-semibold">Confirm Replacement</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Printable QR Sticker Modal */}
      <QRPrintModal
        isOpen={!!printLabelData}
        onClose={() => setPrintLabelData(null)}
        labelData={printLabelData}
      />

    </div>
  );
};
