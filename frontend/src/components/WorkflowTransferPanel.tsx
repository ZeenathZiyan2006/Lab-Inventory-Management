import React, { useEffect, useMemo, useState } from 'react';
import {
  ArrowRight,
  Building2,
  CheckCircle2,
  Clock,
  History,
  PackageCheck,
  Plus,
  QrCode,
  RefreshCw,
  Send,
  ShieldCheck,
  Truck,
  XCircle,
  AlertTriangle,
  Ban,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../services/api';

interface TransferHistoryItem {
  id: number;
  actor_name: string;
  actor_role: string;
  action: string;
  from_status?: string | null;
  to_status: string;
  remarks?: string | null;
  created_at?: string | null;
}

interface EquipmentTransfer {
  id: number;
  transfer_code: string;
  transfer_type: 'INTERNAL' | 'EXTERNAL';
  exchange_type?: 'PERMANENT_TRANSFER' | 'TEMPORARY_BORROWING';
  expected_return_date?: string | null;
  is_overdue?: boolean;
  display_status?: string;
  requires_principal_approval?: boolean;
  principal_req_source?: string | null;
  principal_req_set_by_name?: string | null;
  return_condition?: string | null;
  return_remarks?: string | null;
  returned_at?: string | null;
  remarks?: string | null;
  asset_id: number;
  equipment_name: string;
  equipment_code: string;
  qr_code?: string;
  source_department_id: number;
  source_department_name: string;
  source_lab_id: number;
  source_lab_name: string;
  destination_department_id: number;
  destination_department_name: string;
  destination_lab_id: number;
  destination_lab_name: string;
  requested_by_id: number;
  requested_by_name: string;
  reason: string;
  status: string;
  current_stage?: string;
  pending_approver?: string;
  single_instructor_mode?: boolean;
  requesting_hod_name?: string | null;
  receiving_instructor_id?: number | null;
  receiving_instructor_name?: string | null;
  receiving_hod_name?: string | null;
  principal_name?: string | null;
  rejection_reason?: string | null;
  sender_confirmed_by_name?: string | null;
  sender_confirmed_at?: string | null;
  receiver_confirmed_by_name?: string | null;
  receiver_confirmed_at?: string | null;
  completed_at?: string | null;
  created_at?: string | null;
  history: TransferHistoryItem[];
}

interface MetaDepartment {
  id: number;
  name: string;
  code: string;
}

interface MetaLab {
  id: number;
  name: string;
  code: string;
  department_id: number;
}

interface MetaInstructor {
  id: number;
  full_name: string;
  email: string;
  department_id?: number | null;
}

interface MetaAsset {
  id: number;
  asset_id: string;
  name: string;
  lab_id: number;
  condition: string;
  qr_code: string;
  eligible: boolean;
}

interface TransferMeta {
  departments: MetaDepartment[];
  labs: MetaLab[];
  instructors: MetaInstructor[];
  assets: MetaAsset[];
}

const TERMINAL_STATUSES = new Set([
  'REJECTED_BY_REQUESTING_HOD',
  'REJECTED_BY_RECEIVING_HOD',
  'REJECTED_BY_PRINCIPAL',
  'REJECTED_BY_RECEIVER',
  'COMPLETED',
  'CANCELLED',
]);

function getExternalSteps(tr: EquipmentTransfer) {
  const base = [
    { key: 'PENDING_REQUESTING_HOD_APPROVAL', label: 'Requesting HOD' },
    { key: 'PENDING_RECEIVING_HOD_APPROVAL', label: 'External / Dept HOD' },
  ];
  if (tr.requires_principal_approval) {
    base.push({ key: 'PENDING_PRINCIPAL_APPROVAL', label: 'Principal' });
  }
  base.push({ key: 'PENDING_RECEIVER_ACCEPTANCE', label: 'Lab Instructor' });
  base.push({
    key: tr.exchange_type === 'TEMPORARY_BORROWING' ? 'ACTIVE_BORROWING' : 'COMPLETED',
    label: tr.exchange_type === 'TEMPORARY_BORROWING' ? 'Active / Return' : 'Stored / Done',
  });
  return base;
}

const INTERNAL_STEPS = [
  { key: 'PENDING_REQUESTING_HOD_APPROVAL', label: 'Department HOD' },
  { key: 'APPROVED_FOR_HANDOVER', label: 'Handover & Receipt' },
  { key: 'COMPLETED', label: 'Completed' },
];

const EXTERNAL_STEPS = [
  { key: 'PENDING_REQUESTING_HOD_APPROVAL', label: 'Requesting HOD' },
  { key: 'PENDING_RECEIVING_HOD_APPROVAL', label: 'Receiving HOD' },
  { key: 'PENDING_PRINCIPAL_APPROVAL', label: 'Principal' },
  { key: 'PENDING_RECEIVER_ACCEPTANCE', label: 'Receiving Instructor' },
  { key: 'APPROVED_FOR_HANDOVER', label: 'Handover & Receipt' },
  { key: 'COMPLETED', label: 'Completed' },
];

function formatDateTime(iso?: string | null) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function getStatusBadgeClass(status: string): string {
  if (status === 'COMPLETED') {
    return 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/40';
  }
  if (status.startsWith('REJECTED_')) {
    return 'bg-rose-500/15 text-rose-300 border border-rose-500/40';
  }
  if (status === 'CANCELLED') {
    return 'bg-slate-600/20 text-slate-300 border border-slate-500/40';
  }
  if (
    status === 'APPROVED_FOR_HANDOVER' ||
    status === 'PENDING_SENDER_CONFIRMATION' ||
    status === 'PENDING_RECEIVER_CONFIRMATION'
  ) {
    return 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/40';
  }
  return 'bg-amber-500/15 text-amber-300 border border-amber-500/40';
}

function getStepIndex(tr: EquipmentTransfer): number {
  const steps = tr.transfer_type === 'INTERNAL' ? INTERNAL_STEPS : getExternalSteps(tr);
  if (tr.status === 'COMPLETED') return steps.length;
  if (
    tr.status === 'ACTIVE_BORROWING' ||
    tr.status === 'RETURN_REQUESTED' ||
    tr.status === 'PENDING_RETURN_RECEIPT'
  ) {
    return steps.length - 1;
  }
  if (
    tr.status === 'APPROVED_FOR_HANDOVER' ||
    tr.status === 'PENDING_SENDER_CONFIRMATION' ||
    tr.status === 'PENDING_RECEIVER_CONFIRMATION'
  ) {
    return steps.findIndex((s) => s.key === 'APPROVED_FOR_HANDOVER');
  }
  const idx = steps.findIndex((s) => s.key === tr.status);
  return idx >= 0 ? idx : 0;
}

interface Props {
  mode: 'INTERNAL' | 'EXTERNAL';
}

export const WorkflowTransferPanel: React.FC<Props> = ({ mode }) => {
  const { user } = useAuth();
  const role = user?.role || '';
  const isInstructor = role === 'LAB_INSTRUCTOR';
  const isHod = role === 'HOD';
  const isExternalHod = role === 'EXTERNAL_HOD';
  const isPrincipal = role === 'PRINCIPAL';
  const isServer = role === 'SERVER';
  const canCreate = isInstructor || isHod || role === 'ADMIN';

  const [tab, setTab] = useState<'pending' | 'create' | 'mine' | 'borrowing' | 'history'>('pending');
  const [transfers, setTransfers] = useState<EquipmentTransfer[]>([]);
  const [meta, setMeta] = useState<TransferMeta>({
    departments: [],
    labs: [],
    instructors: [],
    assets: [],
  });
  const [loading, setLoading] = useState(false);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [banner, setBanner] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [expandedIds, setExpandedIds] = useState<Record<number, boolean>>({});
  const [highlightedId, setHighlightedId] = useState<number | null>(null);
  const [pendingFocusCode, setPendingFocusCode] = useState<string | null>(null);

  // Reject modal state
  const [rejectTarget, setRejectTarget] = useState<{
    transfer: EquipmentTransfer;
    endpoint: string;
    title: string;
  } | null>(null);
  const [rejectReason, setRejectReason] = useState('');

  // Create form state
  const [sourceLabId, setSourceLabId] = useState<string>('');
  const [destDeptId, setDestDeptId] = useState<string>('');
  const [destLabId, setDestLabId] = useState<string>('');
  const [assetId, setAssetId] = useState<string>('');
  const [assetSearch, setAssetSearch] = useState<string>('');
  const [receivingInstructorId, setReceivingInstructorId] = useState<string>('');
  const [reason, setReason] = useState<string>('');
  const [remarks, setRemarks] = useState<string>('');
  const [exchangeType, setExchangeType] = useState<'PERMANENT_TRANSFER' | 'TEMPORARY_BORROWING'>('PERMANENT_TRANSFER');
  const [expectedReturnDate, setExpectedReturnDate] = useState<string>('');
  const [hodRequirePrincipal, setHodRequirePrincipal] = useState<Record<number, boolean>>({});
  const [returnModal, setReturnModal] = useState<EquipmentTransfer | null>(null);
  const [returnCondition, setReturnCondition] = useState<string>('Working');
  const [returnRemarks, setReturnRemarks] = useState<string>('');
  const [submitting, setSubmitting] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const [listRes, metaRes] = await Promise.all([
        apiRequest<EquipmentTransfer[]>(`/equipment-transfers?transfer_type=${mode}`),
        apiRequest<TransferMeta>('/equipment-transfers/meta'),
      ]);
      setTransfers(listRes || []);
      setMeta(metaRes || { departments: [], labs: [], instructors: [], assets: [] });
    } catch (err: any) {
      setBanner({ type: 'err', text: err?.message || 'Failed to load transfer records.' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setBanner(null);
    setSourceLabId('');
    setDestDeptId('');
    setDestLabId('');
    setAssetId('');
    setReason('');
    if (isPrincipal && mode === 'INTERNAL') {
      setTab('history');
    } else {
      setTab('pending');
    }
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode]);

  const selectedSourceLab = useMemo(
    () => meta.labs.find((l) => String(l.id) === sourceLabId),
    [meta.labs, sourceLabId]
  );

  // Automatically align destination department for INTERNAL mode
  useEffect(() => {
    if (mode === 'INTERNAL' && selectedSourceLab) {
      setDestDeptId(String(selectedSourceLab.department_id));
      if (destLabId === String(selectedSourceLab.id)) setDestLabId('');
    }
  }, [mode, selectedSourceLab, destLabId]);

  const availableDestDepts = useMemo(() => {
    if (!selectedSourceLab) return meta.departments;
    if (mode === 'INTERNAL') {
      return meta.departments.filter((d) => d.id === selectedSourceLab.department_id);
    }
    return meta.departments.filter((d) => d.id !== selectedSourceLab.department_id);
  }, [meta.departments, selectedSourceLab, mode]);

  const availableDestLabs = useMemo(() => {
    if (destDeptId) {
      return meta.labs.filter(
        (l) => String(l.department_id) === destDeptId && String(l.id) !== sourceLabId
      );
    }
    if (mode === 'EXTERNAL' && selectedSourceLab) {
      return meta.labs.filter((l) => l.department_id !== selectedSourceLab.department_id);
    }
    return [];
  }, [meta.labs, destDeptId, sourceLabId, mode, selectedSourceLab]);

  const sourceLabAssets = useMemo(
    () => (sourceLabId ? meta.assets.filter((a) => String(a.lab_id) === sourceLabId) : []),
    [meta.assets, sourceLabId]
  );

  const eligibleAssets = useMemo(() => {
    if (!sourceLabId) return [];
    const q = assetSearch.trim().toLowerCase();
    if (!q) return sourceLabAssets;

    const normalizeLoose = (s: string) =>
      s
        .toLowerCase()
        .replace(/[^a-z0-9]/g, '')
        .replace(/([a-z])0+(\d)/g, '$1$2')
        .replace(/^0+(?=\d)/, '');

    const qLoose = normalizeLoose(q);
    const qTokens = q
      .split(/[\s\-_#]+/)
      .filter(Boolean)
      .map((t) => normalizeLoose(t));

    return sourceLabAssets.filter((a) => {
      const combined = `${a.name} ${a.asset_id} ${a.qr_code} ${a.condition}`.toLowerCase();
      if (combined.includes(q)) return true;
      const loose = normalizeLoose(combined);
      if (qLoose && loose.includes(qLoose)) return true;
      if (qTokens.length > 0 && qTokens.every((tok) => !tok || loose.includes(tok))) return true;
      return false;
    });
  }, [sourceLabAssets, sourceLabId, assetSearch]);

  const selectedAsset = useMemo(
    () => meta.assets.find((a) => String(a.id) === assetId),
    [meta.assets, assetId]
  );

  const canActOn = (tr: EquipmentTransfer): boolean => {
    if (TERMINAL_STATUSES.has(tr.status) || isServer) return false;
    if (isHod && tr.status === 'PENDING_REQUESTING_HOD_APPROVAL' && tr.requested_by_id !== user?.id) return true;
    if (
      tr.status === 'PENDING_RECEIVING_HOD_APPROVAL' &&
      (isExternalHod || (isHod && (!user?.department_id || user.department_id === tr.destination_department_id)))
    ) {
      return true;
    }
    if (isPrincipal && tr.transfer_type === 'EXTERNAL' && tr.status === 'PENDING_PRINCIPAL_APPROVAL') return true;
    if (isInstructor && tr.status === 'PENDING_RECEIVER_ACCEPTANCE') return true;
    if (
      isInstructor &&
      (tr.status === 'APPROVED_FOR_HANDOVER' ||
        tr.status === 'PENDING_SENDER_CONFIRMATION' ||
        tr.status === 'PENDING_RECEIVER_CONFIRMATION')
    ) {
      if (!tr.sender_confirmed_at || !tr.receiver_confirmed_at) return true;
    }
    if (
      isInstructor &&
      (tr.status === 'ACTIVE_BORROWING' ||
        tr.status === 'RETURN_REQUESTED' ||
        tr.status === 'PENDING_RETURN_RECEIPT')
    ) {
      return true;
    }
    return false;
  };

  const pendingItems = useMemo(() => transfers.filter((t) => canActOn(t)), [transfers, role, user?.id]);
  const myItems = useMemo(() => transfers.filter((t) => t.requested_by_id === user?.id), [transfers, user?.id]);
  const borrowingItems = useMemo(
    () =>
      transfers.filter(
        (t) =>
          t.exchange_type === 'TEMPORARY_BORROWING' &&
          (t.status === 'ACTIVE_BORROWING' ||
            t.status === 'RETURN_REQUESTED' ||
            t.status === 'PENDING_RETURN_RECEIPT')
      ),
    [transfers]
  );

  const visibleList = useMemo(() => {
    if (tab === 'pending') return pendingItems;
    if (tab === 'mine') return myItems;
    if (tab === 'borrowing') return borrowingItems;
    return transfers;
  }, [tab, pendingItems, myItems, borrowingItems, transfers]);

  const runAction = async (
    tr: EquipmentTransfer,
    endpoint: string,
    body?: Record<string, any>,
    successMsg?: string
  ) => {
    setBusyId(tr.id);
    setBanner(null);
    try {
      await apiRequest(`/equipment-transfers/${tr.id}/${endpoint}`, {
        method: 'POST',
        body: body ? JSON.stringify(body) : undefined,
      });
      setBanner({ type: 'ok', text: successMsg || `Updated ${tr.transfer_code} successfully.` });
      await loadData();
    } catch (err: any) {
      setBanner({ type: 'err', text: err?.message || 'Action failed.' });
    } finally {
      setBusyId(null);
    }
  };

  const handleSubmitReject = async () => {
    if (!rejectTarget) return;
    if (!rejectReason.trim()) {
      setBanner({ type: 'err', text: 'Rejection reason is required.' });
      return;
    }
    const { transfer, endpoint } = rejectTarget;
    setRejectTarget(null);
    await runAction(
      transfer,
      endpoint,
      { decision: 'reject', reason: rejectReason.trim() },
      `Rejected ${transfer.transfer_code}.`
    );
    setRejectReason('');
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setBanner(null);
    if (!sourceLabId || !destDeptId || !destLabId || !assetId || !reason.trim()) {
      setBanner({ type: 'err', text: 'Please fill in all required fields.' });
      return;
    }
    if (mode === 'EXTERNAL' && exchangeType === 'TEMPORARY_BORROWING' && !expectedReturnDate) {
      setBanner({ type: 'err', text: 'Expected return date is required for Temporary Borrowing.' });
      return;
    }
    setSubmitting(true);
    try {
      const created = await apiRequest<EquipmentTransfer>('/equipment-transfers', {
        method: 'POST',
        body: JSON.stringify({
          transfer_type: mode,
          exchange_type: mode === 'EXTERNAL' ? exchangeType : 'PERMANENT_TRANSFER',
          expected_return_date: mode === 'EXTERNAL' && exchangeType === 'TEMPORARY_BORROWING' ? expectedReturnDate : null,
          asset_id: Number(assetId),
          source_lab_id: Number(sourceLabId),
          destination_department_id: Number(destDeptId),
          destination_lab_id: Number(destLabId),
          receiving_instructor_id: receivingInstructorId ? Number(receivingInstructorId) : null,
          reason: reason.trim(),
          remarks: remarks.trim() || null,
        }),
      });
      setBanner({
        type: 'ok',
        text: `${mode === 'INTERNAL' ? 'Internal' : 'External'} transfer ${created.transfer_code} submitted for Requesting HOD approval.`,
      });
      setAssetId('');
      setReason('');
      setRemarks('');
      setExpectedReturnDate('');
      setReceivingInstructorId('');
      setTab('mine');
      await loadData();
    } catch (err: any) {
      setBanner({ type: 'err', text: err?.message || 'Could not create transfer request.' });
    } finally {
      setSubmitting(false);
    }
  };

  useEffect(() => {
    const captureDeepLink = (detail: any) => {
      if (!detail) return;
      const code =
        detail.code ||
        (`${detail.title || ''} ${detail.message || ''}`.match(/\b((?:EXT|INT)-[A-Z0-9-]+)\b/i)?.[1] || '').toUpperCase();
      if (code && code.startsWith(mode === 'EXTERNAL' ? 'EXT-' : 'INT-')) {
        setPendingFocusCode(code);
      }
    };

    try {
      const raw = sessionStorage.getItem('smvitm_pending_open');
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed?.ts && Date.now() - parsed.ts < 10000) {
          captureDeepLink(parsed);
        }
      }
    } catch {
      // Ignore parse errors
    }

    const onOpen = (ev: Event) => captureDeepLink((ev as CustomEvent).detail || {});
    window.addEventListener('smvitm-open-item', onOpen);
    window.addEventListener('smvitm-open-transfer', onOpen);
    return () => {
      window.removeEventListener('smvitm-open-item', onOpen);
      window.removeEventListener('smvitm-open-transfer', onOpen);
    };
  }, [mode]);

  useEffect(() => {
    if (!pendingFocusCode || transfers.length === 0) return;
    const match = transfers.find((t) => t.transfer_code.toUpperCase() === pendingFocusCode.toUpperCase());
    if (!match) return;
    if (canActOn(match)) {
      setTab('pending');
    } else if (
      match.exchange_type === 'TEMPORARY_BORROWING' &&
      (match.status === 'ACTIVE_BORROWING' ||
        match.status === 'RETURN_REQUESTED' ||
        match.status === 'PENDING_RETURN_RECEIPT')
    ) {
      setTab('borrowing');
    } else {
      setTab('history');
    }
    setExpandedIds((prev) => ({ ...prev, [match.id]: true }));
    setHighlightedId(match.id);
    setPendingFocusCode(null);
    try {
      sessionStorage.removeItem('smvitm_pending_open');
    } catch {
      // Ignore storage errors
    }
    setTimeout(() => {
      const el = document.getElementById(`transfer-card-${match.id}`);
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }, 150);
    setTimeout(() => setHighlightedId((cur) => (cur === match.id ? null : cur)), 5000);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendingFocusCode, transfers]);

  const toggleExpand = (id: number) => {
    setExpandedIds((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const renderCard = (tr: EquipmentTransfer) => {
    const steps = tr.transfer_type === 'INTERNAL' ? INTERNAL_STEPS : getExternalSteps(tr);
    const stepIdx = getStepIndex(tr);
    const expanded = !!expandedIds[tr.id];
    const isBusy = busyId === tr.id;
    const canCancel =
      !TERMINAL_STATUSES.has(tr.status) &&
      (tr.requested_by_id === user?.id || role === 'ADMIN');

    return (
      <div
        id={`transfer-card-${tr.id}`}
        key={tr.id}
        className={`rounded-2xl border bg-[#0d1629] p-5 shadow-lg space-y-4 transition-all duration-300 ${
          highlightedId === tr.id
            ? 'border-cyan-400 ring-2 ring-cyan-400/60 shadow-[0_0_28px_rgba(34,211,238,0.35)]'
            : 'border-slate-700/80'
        }`}
      >
        {/* Top Row */}
        <div className="flex flex-col md:flex-row md:items-start justify-between gap-3">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs font-bold text-cyan-300 bg-cyan-500/10 border border-cyan-500/30 px-2 py-0.5 rounded-lg">
                {tr.transfer_code}
              </span>
              <span
                className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full ${
                  tr.transfer_type === 'INTERNAL'
                    ? 'bg-sky-500/15 text-sky-300 border border-sky-500/30'
                    : 'bg-purple-500/15 text-purple-300 border border-purple-500/30'
                }`}
              >
                {tr.transfer_type === 'INTERNAL' ? 'Same Dept' : 'Cross Dept'}
              </span>
              <span className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full ${getStatusBadgeClass(tr.status)}`}>
                {tr.display_status || tr.status}
              </span>
              {tr.transfer_type === 'EXTERNAL' && (
                <span
                  className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full border ${
                    tr.exchange_type === 'TEMPORARY_BORROWING'
                      ? 'bg-indigo-500/15 text-indigo-300 border-indigo-500/40'
                      : 'bg-teal-500/15 text-teal-300 border-teal-500/40'
                  }`}
                >
                  {tr.exchange_type === 'TEMPORARY_BORROWING' ? 'Temporary Borrowing' : 'Permanent Transfer'}
                </span>
              )}
              {tr.is_overdue && (
                <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-rose-600/25 text-rose-200 border border-rose-500/50">
                  OVERDUE
                </span>
              )}
            </div>
            <h3 className="text-base font-bold text-slate-100">{tr.equipment_name}</h3>
            <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400">
              <span className="font-mono text-slate-300">ID: {tr.equipment_code}</span>
              <span className="inline-flex items-center gap-1 font-mono text-slate-300">
                <QrCode className="h-3.5 w-3.5 text-cyan-400" />
                {tr.qr_code || tr.equipment_code}
              </span>
              <span>Requested by: <strong className="text-slate-200">{tr.requested_by_name}</strong></span>
              <span>{formatDateTime(tr.created_at)}</span>
            </div>
          </div>

          <button
            onClick={() => toggleExpand(tr.id)}
            className="inline-flex items-center gap-1 text-xs font-semibold text-slate-300 hover:text-cyan-300 px-3 py-1.5 rounded-lg border border-slate-700 bg-slate-800/60 transition self-start"
          >
            <History className="h-3.5 w-3.5" />
            <span>History ({tr.history?.length || 0})</span>
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
        </div>

        {/* Source -> Destination */}
        <div className="grid grid-cols-1 md:grid-cols-[1fr_auto_1fr] items-center gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-3.5">
          <div>
            <span className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">From</span>
            <p className="text-sm font-bold text-slate-100">{tr.source_lab_name}</p>
            <p className="text-xs text-slate-400 flex items-center gap-1">
              <Building2 className="h-3 w-3" /> {tr.source_department_name}
            </p>
          </div>
          <ArrowRight className="h-5 w-5 text-cyan-400 hidden md:block" />
          <div>
            <span className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">To</span>
            <p className="text-sm font-bold text-slate-100">{tr.destination_lab_name}</p>
            <p className="text-xs text-slate-400 flex items-center gap-1">
              <Building2 className="h-3 w-3" /> {tr.destination_department_name}
            </p>
          </div>
        </div>

        {/* Reason & Principal Policy Note */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
          <div className="space-y-0.5">
            <p className="text-slate-300">
              <span className="text-slate-400 font-semibold">Reason: </span>
              {tr.reason}
            </p>
            <p className="text-slate-300">
              <span className="text-slate-400 font-semibold">Current Stage: </span>
              <span className="text-cyan-300 font-semibold">{tr.current_stage || tr.status}</span>
              {tr.pending_approver && (
                <>
                  <span className="text-slate-500"> &bull; </span>
                  <span className="text-slate-400 font-semibold">Pending Approver: </span>
                  <span className="text-slate-100">{tr.pending_approver}</span>
                </>
              )}
            </p>
          </div>
          {tr.transfer_type === 'INTERNAL' ? (
            <span className="text-[11px] text-emerald-300/90 font-medium shrink-0">
              Principal approval not required
            </span>
          ) : tr.requires_principal_approval ? (
            <span className="text-[11px] text-amber-300/90 font-medium shrink-0 inline-flex items-center gap-1">
              <ShieldCheck className="h-3.5 w-3.5" />
              Principal approval required ({tr.principal_req_source || 'Policy'})
            </span>
          ) : (
            <span className="text-[11px] text-emerald-300/90 font-medium shrink-0">
              Principal approval optional (not required)
            </span>
          )}
        </div>
        {tr.transfer_type === 'EXTERNAL' && tr.exchange_type === 'TEMPORARY_BORROWING' && (
          <div className="text-xs text-indigo-200 bg-indigo-500/10 border border-indigo-500/30 rounded-lg px-3 py-1.5 flex flex-wrap gap-4">
            <span><strong>Expected Return Date:</strong> {tr.expected_return_date ? tr.expected_return_date.slice(0, 10) : '—'}</span>
            {tr.return_condition && <span><strong>Returned Condition:</strong> {tr.return_condition}</span>}
            <span><strong>Ownership:</strong> Retained by {tr.source_department_name}</span>
          </div>
        )}

        {/* Rejection Reason */}
        {tr.rejection_reason && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200 flex items-start gap-2">
            <XCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
            <div>
              <strong className="text-rose-300">Rejection Reason: </strong>
              {tr.rejection_reason}
            </div>
          </div>
        )}

        {/* Workflow Progress Bar */}
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-2">
          {steps.map((s, idx) => {
            const done = tr.status === 'COMPLETED' || idx < stepIdx;
            const current = !TERMINAL_STATUSES.has(tr.status) && idx === stepIdx;
            return (
              <div
                key={s.key}
                className={`rounded-lg px-2.5 py-2 border text-[11px] flex items-center gap-1.5 ${
                  done
                    ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                    : current
                    ? 'border-cyan-500/50 bg-cyan-500/15 text-cyan-200 font-semibold'
                    : 'border-slate-800 bg-slate-900/50 text-slate-500'
                }`}
              >
                {done ? (
                  <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
                ) : (
                  <Clock className="h-3.5 w-3.5 shrink-0" />
                )}
                <span className="truncate">{s.label}</span>
              </div>
            );
          })}
        </div>

        {/* Handover Confirmation Chips */}
        {(tr.sender_confirmed_at ||
          tr.receiver_confirmed_at ||
          tr.status === 'APPROVED_FOR_HANDOVER' ||
          tr.status === 'PENDING_SENDER_CONFIRMATION' ||
          tr.status === 'PENDING_RECEIVER_CONFIRMATION') && (
          <div className="flex flex-wrap gap-2 text-xs">
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border ${
                tr.sender_confirmed_at
                  ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                  : 'border-slate-700 bg-slate-900/60 text-slate-400'
              }`}
            >
              <Truck className="h-3.5 w-3.5" />
              Sender Handover: {tr.sender_confirmed_at ? `${tr.sender_confirmed_by_name} (${formatDateTime(tr.sender_confirmed_at)})` : 'Pending'}
            </span>
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border ${
                tr.receiver_confirmed_at
                  ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                  : 'border-slate-700 bg-slate-900/60 text-slate-400'
              }`}
            >
              <PackageCheck className="h-3.5 w-3.5" />
              Receiver Receipt: {tr.receiver_confirmed_at ? `${tr.receiver_confirmed_by_name} (${formatDateTime(tr.receiver_confirmed_at)})` : 'Pending'}
            </span>
          </div>
        )}

        {/* Action Buttons — Strictly Role & Stage Controlled */}
        <div className="flex flex-wrap items-center gap-2 pt-1">
          {isHod &&
            tr.status === 'PENDING_REQUESTING_HOD_APPROVAL' &&
            tr.requested_by_id !== user?.id &&
            (!user?.department_id || user.department_id === tr.source_department_id) && (
            <>
              {tr.transfer_type === 'EXTERNAL' && (
                <label className="inline-flex items-center gap-1.5 text-[11px] text-amber-200 bg-amber-500/10 border border-amber-500/30 px-2.5 py-1.5 rounded-lg cursor-pointer">
                  <input
                    type="checkbox"
                    checked={Boolean(tr.requires_principal_approval || hodRequirePrincipal[tr.id])}
                    disabled={Boolean(tr.requires_principal_approval)}
                    onChange={(e) => setHodRequirePrincipal((prev) => ({ ...prev, [tr.id]: e.target.checked }))}
                  />
                  Require Principal Approval
                </label>
              )}
              <button
                disabled={isBusy}
                onClick={() =>
                  runAction(
                    tr,
                    'requesting-hod',
                    {
                      decision: 'approve',
                      require_principal: tr.transfer_type === 'EXTERNAL' ? Boolean(tr.requires_principal_approval || hodRequirePrincipal[tr.id]) : undefined,
                    },
                    `Approved ${tr.transfer_code} as Department HOD.`
                  )
                }
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold disabled:opacity-50"
              >
                <CheckCircle2 className="h-3.5 w-3.5" /> {tr.transfer_type === 'INTERNAL' ? 'Approve (Department HOD)' : 'Approve & Ask External / Dept HOD'}
              </button>
              <button
                disabled={isBusy}
                onClick={() => { setRejectReason(''); setRejectTarget({ transfer: tr, endpoint: 'requesting-hod', title: 'Reject as Department HOD' }); }}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold disabled:opacity-50"
              >
                <XCircle className="h-3.5 w-3.5" /> Reject
              </button>
            </>
          )}

          {(isExternalHod ||
            (isHod && (!user?.department_id || user.department_id === tr.destination_department_id))) &&
            tr.transfer_type === 'EXTERNAL' &&
            tr.status === 'PENDING_RECEIVING_HOD_APPROVAL' && (
            <>
              <button
                disabled={isBusy}
                onClick={() =>
                  runAction(
                    tr,
                    'receiving-hod',
                    {
                      decision: 'approve',
                      require_principal: true,
                    },
                    `Approved ${tr.transfer_code} as External / Receiving HOD. Sent to Principal Dashboard.`
                  )
                }
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold disabled:opacity-50"
              >
                <CheckCircle2 className="h-3.5 w-3.5" /> Approve (External / Receiving HOD)
              </button>
              <button
                disabled={isBusy}
                onClick={() => { setRejectReason(''); setRejectTarget({ transfer: tr, endpoint: 'receiving-hod', title: 'Reject as External / Receiving HOD' }); }}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold disabled:opacity-50"
              >
                <XCircle className="h-3.5 w-3.5" /> Reject
              </button>
            </>
          )}

          {isPrincipal && tr.transfer_type === 'EXTERNAL' && tr.status === 'PENDING_PRINCIPAL_APPROVAL' && (
            <>
              <button
                disabled={isBusy}
                onClick={() => runAction(tr, 'principal', { decision: 'approve' }, `Principal approved ${tr.transfer_code}. Sent directly to Lab Instructor dashboard.`)}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold disabled:opacity-50"
              >
                <ShieldCheck className="h-3.5 w-3.5" /> Approve (Principal)
              </button>
              <button
                disabled={isBusy}
                onClick={() => { setRejectReason(''); setRejectTarget({ transfer: tr, endpoint: 'principal', title: 'Reject as Principal' }); }}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold disabled:opacity-50"
              >
                <XCircle className="h-3.5 w-3.5" /> Reject
              </button>
            </>
          )}

          {tr.transfer_type === 'EXTERNAL' && tr.status === 'PENDING_RECEIVER_ACCEPTANCE' && tr.requires_principal_approval && (
            <div className="w-full flex items-center gap-2 p-2.5 rounded-xl bg-emerald-500/10 border border-emerald-400/40 text-xs text-emerald-200 font-semibold">
              <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
              <span>Approved by Principal! Sent directly to Lab Instructor dashboard for approval &amp; storage.</span>
            </div>
          )}

          {isInstructor && tr.status === 'PENDING_RECEIVER_ACCEPTANCE' && (
            <>
              <button
                disabled={isBusy}
                onClick={() =>
                  runAction(
                    tr,
                    'receiving-instructor',
                    { decision: 'accept', complete_now: true },
                    `Approved ${tr.transfer_code} and stored updated location in database!`
                  )
                }
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold disabled:opacity-50"
              >
                <CheckCircle2 className="h-3.5 w-3.5" /> Approve & Store Data
              </button>
              <button
                disabled={isBusy}
                onClick={() => { setRejectReason(''); setRejectTarget({ transfer: tr, endpoint: 'receiving-instructor', title: 'Reject as Lab Instructor' }); }}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold disabled:opacity-50"
              >
                <XCircle className="h-3.5 w-3.5" /> Reject
              </button>
            </>
          )}

          {isInstructor &&
            (tr.status === 'APPROVED_FOR_HANDOVER' ||
              tr.status === 'PENDING_SENDER_CONFIRMATION' ||
              tr.status === 'PENDING_RECEIVER_CONFIRMATION') && (
              <>
                {tr.transfer_type === 'INTERNAL' && tr.single_instructor_mode ? (
                  <button
                    disabled={isBusy}
                    onClick={() =>
                      runAction(
                        tr,
                        'confirm-combined',
                        undefined,
                        `Combined handover & receipt confirmed for ${tr.transfer_code}. Inventory updated!`
                      )
                    }
                    className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold disabled:opacity-50"
                  >
                    <PackageCheck className="h-3.5 w-3.5" /> Confirm Handover & Receipt
                  </button>
                ) : (
                  <>
                    {!tr.sender_confirmed_at && (
                      <button
                        disabled={isBusy}
                        onClick={() => runAction(tr, 'confirm-handover', undefined, `Handover confirmed for ${tr.transfer_code}.`)}
                        className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold disabled:opacity-50"
                      >
                        <Truck className="h-3.5 w-3.5" /> Confirm Handover
                      </button>
                    )}
                    {!tr.receiver_confirmed_at && (
                      <button
                        disabled={isBusy}
                        onClick={() => runAction(tr, 'confirm-receipt', undefined, `Receipt confirmed for ${tr.transfer_code}.`)}
                        className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold disabled:opacity-50"
                      >
                        <PackageCheck className="h-3.5 w-3.5" /> Confirm Receipt
                      </button>
                    )}
                  </>
                )}
              </>
            )}

          {isInstructor && tr.transfer_type === 'EXTERNAL' && tr.status === 'ACTIVE_BORROWING' && (
            <button
              disabled={isBusy}
              onClick={() => runAction(tr, 'request-return', undefined, `Return requested for ${tr.transfer_code}.`)}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold disabled:opacity-50"
            >
              <Truck className="h-3.5 w-3.5" /> Request Return
            </button>
          )}
          {isInstructor && tr.transfer_type === 'EXTERNAL' && tr.status === 'RETURN_REQUESTED' && (
            <button
              disabled={isBusy}
              onClick={() => runAction(tr, 'confirm-return-handover', undefined, `Return handover confirmed for ${tr.transfer_code}.`)}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold disabled:opacity-50"
            >
              <Truck className="h-3.5 w-3.5" /> Confirm Return Handover
            </button>
          )}
          {isInstructor && tr.transfer_type === 'EXTERNAL' && tr.status === 'PENDING_RETURN_RECEIPT' && (
            <button
              disabled={isBusy}
              onClick={() => { setReturnCondition('Working'); setReturnRemarks(''); setReturnModal(tr); }}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold disabled:opacity-50"
            >
              <PackageCheck className="h-3.5 w-3.5" /> Confirm Return Receipt
            </button>
          )}

          {canCancel && (
            <button
              disabled={isBusy}
              onClick={() => runAction(tr, 'cancel', undefined, `Cancelled ${tr.transfer_code}.`)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-600 bg-slate-800/80 hover:bg-slate-700 text-slate-200 text-xs font-semibold disabled:opacity-50 ml-auto"
            >
              <Ban className="h-3.5 w-3.5" /> Cancel
            </button>
          )}
        </div>

        {/* Immutable Approval History */}
        {expanded && (
          <div className="border-t border-slate-800 pt-3 space-y-2">
            <h4 className="text-xs font-bold text-slate-300 uppercase tracking-wider">Approval & Audit Timeline</h4>
            {(tr.history || []).length === 0 ? (
              <p className="text-xs text-slate-500">No history entries yet.</p>
            ) : (
              <div className="space-y-2">
                {tr.history.map((h) => (
                  <div
                    key={h.id}
                    className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 rounded-lg bg-slate-900/70 border border-slate-800 px-3 py-2 text-xs"
                  >
                    <div>
                      <span className="font-semibold text-slate-100">{h.action}</span>
                      <span className="text-slate-400"> • {h.actor_name} ({h.actor_role})</span>
                      {h.remarks && <p className="text-slate-300 mt-0.5">{h.remarks}</p>}
                    </div>
                    <span className="text-[11px] text-slate-400 shrink-0">{formatDateTime(h.created_at)}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-5">
      {/* Workflow Summary Banner */}
      <div className="rounded-2xl border border-slate-700/80 bg-[#0d1629] p-4 flex flex-col md:flex-row md:items-center justify-between gap-3">
        <p className="text-xs text-slate-300">
          {mode === 'INTERNAL'
            ? 'Same-department workflow: Lab Instructor → Department HOD → Physical Handover & Receipt (combined if one instructor manages both labs). Principal approval is never required.'
            : 'Cross-department workflow: Source HOD → External / Receiving HOD → Principal Approval → Lab Instructor (Approved by Principal) → Stored / Done.'}
        </p>
        <button
          onClick={loadData}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-700 bg-slate-800/80 hover:bg-slate-700 text-slate-200 text-xs font-semibold transition self-start"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </button>
      </div>

      {/* Feedback Banner */}
      {banner && (
        <div
          className={`rounded-xl border px-4 py-3 text-xs font-medium flex items-center justify-between gap-3 ${
            banner.type === 'ok'
              ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200'
              : 'border-rose-500/40 bg-rose-500/10 text-rose-200'
          }`}
        >
          <span>{banner.text}</span>
          <button onClick={() => setBanner(null)} className="text-slate-300 hover:text-white font-bold">✕</button>
        </div>
      )}

      {/* Inner Tabs */}
      <div className="flex flex-wrap gap-2">
        <button
          onClick={() => setTab('pending')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold border transition ${
            tab === 'pending'
              ? 'bg-cyan-600/20 border-cyan-400 text-cyan-200'
              : 'bg-[#0d1629] border-slate-700/80 text-slate-300 hover:border-slate-500'
          }`}
        >
          Pending Actions ({pendingItems.length})
        </button>
        {canCreate && (
          <button
            onClick={() => setTab('create')}
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold border transition ${
              tab === 'create'
                ? 'bg-cyan-600/20 border-cyan-400 text-cyan-200'
                : 'bg-[#0d1629] border-slate-700/80 text-slate-300 hover:border-slate-500'
            }`}
          >
            <Plus className="h-3.5 w-3.5" /> Create Request
          </button>
        )}
        {!isPrincipal && (
          <button
            onClick={() => setTab('mine')}
            className={`px-4 py-2 rounded-xl text-xs font-semibold border transition ${
              tab === 'mine'
                ? 'bg-cyan-600/20 border-cyan-400 text-cyan-200'
                : 'bg-[#0d1629] border-slate-700/80 text-slate-300 hover:border-slate-500'
            }`}
          >
            My Requests ({myItems.length})
          </button>
        )}
        {mode === 'EXTERNAL' && (
          <button
            onClick={() => setTab('borrowing')}
            className={`px-4 py-2 rounded-xl text-xs font-semibold border transition ${
              tab === 'borrowing'
                ? 'bg-indigo-600/20 border-indigo-400 text-indigo-200'
                : 'bg-[#0d1629] border-slate-700/80 text-slate-300 hover:border-slate-500'
            }`}
          >
            Active Borrowings ({borrowingItems.length})
          </button>
        )}
        <button
          onClick={() => setTab('history')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold border transition ${
            tab === 'history'
              ? 'bg-cyan-600/20 border-cyan-400 text-cyan-200'
              : 'bg-[#0d1629] border-slate-700/80 text-slate-300 hover:border-slate-500'
          }`}
        >
          All / History ({transfers.length})
        </button>
      </div>

      {/* Create Form */}
      {tab === 'create' && canCreate ? (
        <form
          onSubmit={handleCreate}
          className="rounded-2xl border border-slate-700/80 bg-[#0d1629] p-5 space-y-4 text-xs"
        >
          <h3 className="text-sm font-bold text-slate-100">
            New Transfer Request
          </h3>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-slate-300 font-semibold mb-1.5">Source Laboratory *</label>
              <select
                value={sourceLabId}
                onChange={(e) => {
                  setSourceLabId(e.target.value);
                  setAssetId('');
                  setDestLabId('');
                }}
                required
                className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-slate-100"
              >
                <option value="">Select source lab...</option>
                {meta.labs.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.name} ({l.code})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-slate-300 font-semibold mb-1.5">Destination Department *</label>
              <select
                value={destDeptId}
                onChange={(e) => {
                  setDestDeptId(e.target.value);
                  setDestLabId('');
                }}
                disabled={mode === 'INTERNAL'}
                required
                className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-slate-100 disabled:opacity-70"
              >
                <option value="">Select destination department...</option>
                {availableDestDepts.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} ({d.code})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-slate-300 font-semibold mb-1.5">Destination Laboratory *</label>
              <select
                value={destLabId}
                onChange={(e) => {
                  const val = e.target.value;
                  setDestLabId(val);
                  const chosen = meta.labs.find((l) => String(l.id) === val);
                  if (chosen && !destDeptId) {
                    setDestDeptId(String(chosen.department_id));
                  }
                }}
                required
                className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-slate-100"
              >
                <option value="">Select destination lab...</option>
                {availableDestLabs.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.name} ({l.code})
                  </option>
                ))}
              </select>
              {destDeptId && availableDestLabs.length === 0 && (
                <p className="text-[11px] text-amber-300 mt-1">
                  No active laboratories are currently registered in this department.
                </p>
              )}
            </div>

            <div>
              <label className="block text-slate-300 font-semibold mb-1.5">Receiving Lab Instructor (Optional)</label>
              <select
                value={receivingInstructorId}
                onChange={(e) => setReceivingInstructorId(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-slate-100"
              >
                <option value="">Assign later / any receiving instructor</option>
                {meta.instructors.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.full_name} ({u.email})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-slate-300 font-semibold mb-1.5">
              Select Equipment from Source Lab *
              {sourceLabId && (
                <span className="ml-2 text-[11px] font-normal text-slate-400">
                  ({sourceLabAssets.length} total in this lab)
                </span>
              )}
            </label>
            <div className="relative mb-2">
              <input
                type="text"
                value={assetSearch}
                onChange={(e) => setAssetSearch(e.target.value)}
                placeholder="Filter list by name, ID, or QR (e.g. PC-09, Acer, Workstation)..."
                className="w-full pr-16 px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-slate-100 placeholder:text-slate-500"
              />
              {assetSearch && (
                <button
                  type="button"
                  onClick={() => setAssetSearch('')}
                  className="absolute right-2 top-1/2 -translate-y-1/2 px-2 py-0.5 rounded-md bg-slate-800 hover:bg-slate-700 text-[11px] text-slate-200 border border-slate-600"
                >
                  Clear
                </button>
              )}
            </div>
            <select
              value={assetId}
              onChange={(e) => setAssetId(e.target.value)}
              required
              disabled={!sourceLabId}
              className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-slate-100 disabled:opacity-60"
            >
              <option value="">
                {!sourceLabId
                  ? 'Select a source lab first...'
                  : eligibleAssets.length === 0
                  ? `No match for "${assetSearch}" (click Clear to view all ${sourceLabAssets.length})`
                  : `Select equipment (${eligibleAssets.length} found)...`}
              </option>
              {eligibleAssets.map((a) => (
                <option key={a.id} value={a.id} disabled={!a.eligible}>
                  {a.name} — {a.asset_id} ({a.condition}){a.eligible ? '' : ' [Already in active transfer]'}
                </option>
              ))}
            </select>
            {sourceLabId && eligibleAssets.length === 0 && assetSearch && (
              <div className="mt-2 p-2.5 rounded-lg bg-amber-950/40 border border-amber-500/30 flex items-center justify-between gap-2 text-xs text-amber-200">
                <span>
                  No equipment matched <strong>&ldquo;{assetSearch}&rdquo;</strong> in this lab.
                </span>
                <button
                  type="button"
                  onClick={() => setAssetSearch('')}
                  className="px-2.5 py-1 rounded-md bg-amber-500 hover:bg-amber-400 text-slate-950 font-semibold shrink-0"
                >
                  Show all {sourceLabAssets.length} items
                </button>
              </div>
            )}
            {selectedAsset && (
              <div className="mt-2 rounded-xl border border-slate-800 bg-slate-900/70 p-3 flex flex-wrap gap-4 text-[11px] text-slate-300">
                <span><strong className="text-slate-100">Name:</strong> {selectedAsset.name}</span>
                <span><strong className="text-slate-100">ID:</strong> {selectedAsset.asset_id}</span>
                <span><strong className="text-slate-100">QR:</strong> {selectedAsset.qr_code}</span>
                <span><strong className="text-slate-100">Condition:</strong> {selectedAsset.condition}</span>
              </div>
            )}
          </div>

          {mode === 'EXTERNAL' && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-slate-300 font-semibold mb-1.5">Exchange Type *</label>
                <select
                  value={exchangeType}
                  onChange={(e) => setExchangeType(e.target.value as 'PERMANENT_TRANSFER' | 'TEMPORARY_BORROWING')}
                  className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-slate-100"
                >
                  <option value="PERMANENT_TRANSFER">Permanent Transfer (Ownership Changes)</option>
                  <option value="TEMPORARY_BORROWING">Temporary Borrowing (Return Required)</option>
                </select>
              </div>
              {exchangeType === 'TEMPORARY_BORROWING' && (
                <div>
                  <label className="block text-slate-300 font-semibold mb-1.5">Expected Return Date *</label>
                  <input
                    type="date"
                    value={expectedReturnDate}
                    onChange={(e) => setExpectedReturnDate(e.target.value)}
                    required
                    className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-slate-100"
                  />
                </div>
              )}
              <div className="md:col-span-2">
                <label className="block text-slate-300 font-semibold mb-1.5">Additional Remarks (Optional)</label>
                <input
                  type="text"
                  value={remarks}
                  onChange={(e) => setRemarks(e.target.value)}
                  placeholder="Optional accessories, handling notes, or policy details..."
                  className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-slate-100 placeholder:text-slate-500"
                />
              </div>
              <div className="md:col-span-2 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3.5 py-2 text-[11px] text-amber-200">
                Principal approval is optional and policy-controlled: either the Requesting HOD or Receiving HOD can mark it required during review.
              </div>
            </div>
          )}

          <div>
            <label className="block text-slate-300 font-semibold mb-1.5">Transfer Reason *</label>
            <textarea
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              required
              rows={3}
              placeholder="Explain why this equipment needs to be transferred..."
              className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-slate-100 placeholder:text-slate-500"
            />
          </div>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5" />
              <span>{submitting ? 'Submitting...' : 'Submit Transfer Request'}</span>
            </button>
          </div>
        </form>
      ) : (
        <div className="space-y-4">
          {loading ? (
            <div className="rounded-2xl border border-slate-800 bg-[#0d1629] p-10 text-center text-xs text-slate-400">
              <RefreshCw className="h-5 w-5 animate-spin mx-auto mb-2" />
              Loading {mode.toLowerCase()} lab exchanges...
            </div>
          ) : visibleList.length === 0 ? (
            <div className="rounded-2xl border border-slate-800 bg-[#0d1629] p-10 text-center text-xs text-slate-400">
              <p className="font-semibold text-slate-200 text-sm">No transfer records found here.</p>
              <p className="mt-1">
                {tab === 'pending'
                  ? 'You have no pending actions in this queue right now.'
                  : 'Create a request or switch tabs to view history.'}
              </p>
            </div>
          ) : (
            visibleList.map(renderCard)
          )}
        </div>
      )}

      {/* Return Receipt Modal */}
      {returnModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-md rounded-2xl border border-slate-700 bg-[#0d1629] p-5 space-y-4 shadow-2xl">
            <h3 className="text-base font-bold text-slate-100">Confirm Return Receipt</h3>
            <p className="text-xs text-slate-400">
              Inspect <strong className="text-cyan-300">{returnModal.equipment_name}</strong> ({returnModal.transfer_code}) before restoring it to its owner lab.
            </p>
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">Condition on Return *</label>
              <select
                value={returnCondition}
                onChange={(e) => setReturnCondition(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-slate-100"
              >
                <option value="Working">Working</option>
                <option value="Minor Wear">Minor Wear</option>
                <option value="Needs Maintenance">Needs Maintenance</option>
                <option value="Damaged">Damaged</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">Remarks (Optional)</label>
              <textarea
                value={returnRemarks}
                onChange={(e) => setReturnRemarks(e.target.value)}
                rows={2}
                placeholder="Note any missing accessories or wear..."
                className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-slate-100 placeholder:text-slate-500"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                onClick={() => setReturnModal(null)}
                className="px-4 py-2 rounded-xl border border-slate-700 bg-slate-800 text-slate-200 text-xs font-semibold"
              >
                Cancel
              </button>
              <button
                onClick={async () => {
                  const target = returnModal;
                  setReturnModal(null);
                  await runAction(
                    target,
                    'confirm-return-receipt',
                    { condition: returnCondition, remarks: returnRemarks.trim() || null },
                    `Returned ${target.transfer_code} to owner lab (${returnCondition}).`
                  );
                }}
                className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold"
              >
                Confirm Return & Restore Location
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Reject Reason Modal */}
      {rejectTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-md rounded-2xl border border-slate-700 bg-[#0d1629] p-5 space-y-4 shadow-2xl">
            <h3 className="text-base font-bold text-slate-100">{rejectTarget.title}</h3>
            <p className="text-xs text-slate-400">
              A rejection reason is required for <strong className="text-cyan-300">{rejectTarget.transfer.transfer_code}</strong>.
            </p>
            <textarea
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              rows={3}
              placeholder="Enter clear reason for rejection..."
              className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-slate-100 placeholder:text-slate-500"
            />
            <div className="flex justify-end gap-2">
              <button
                onClick={() => setRejectTarget(null)}
                className="px-4 py-2 rounded-xl border border-slate-700 bg-slate-800 text-slate-200 text-xs font-semibold"
              >
                Cancel
              </button>
              <button
                onClick={handleSubmitReject}
                className="px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold"
              >
                Confirm Rejection
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
