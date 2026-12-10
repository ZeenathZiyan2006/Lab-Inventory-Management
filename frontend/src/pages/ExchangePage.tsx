import React, { useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../services/api';
import {
  Repeat,
  Building2,
  Globe,
  Plus,
  Send,
  CheckCircle2,
  XCircle,
  AlertCircle,
  Clock,
  MessageSquare,
  History,
  ArrowRight,
  UserCheck,
  ShieldCheck,
  Wrench,
  X,
  Search,
  RefreshCw,
  Edit2,
} from 'lucide-react';

export interface ExchangeMessageItem {
  id: number;
  exchange_id: number;
  sender_id: number;
  sender_name: string;
  sender_role: string;
  recipient_role?: string;
  action_tag?: string;
  message: string;
  created_at: string;
}

export interface ExchangeStatusHistoryItem {
  id: number;
  exchange_id: number;
  user_id?: number;
  user_name?: string;
  user_role?: string;
  previous_status?: string;
  new_status: string;
  action: string;
  remarks?: string;
  created_at: string;
}

export interface LabExchangeItem {
  id: number;
  request_number: string;
  exchange_type: 'INTERNAL' | 'EXTERNAL';
  sender_hod_id: number;
  sender_hod_name: string;

  sending_lab_id?: number;
  sending_lab_name?: string;
  receiving_lab_id?: number;
  receiving_lab_name?: string;
  receiving_hod_id?: number;
  receiving_hod_name?: string;
  receiving_hod_decision?: string;
  receiving_hod_remarks?: string;
  requires_principal_approval: boolean;

  external_institution_name?: string;
  external_department_or_lab?: string;
  external_hod_name?: string;
  external_contact_info?: string;
  our_hod_id?: number;
  our_hod_name?: string;
  purpose?: string;
  origin_scope?: string;

  equipment_name: string;
  quantity: number;
  reason: string;
  additional_message?: string;
  required_date: string;
  status: string;

  forwarded_to_principal_by_id?: number;
  forwarded_to_principal_by_name?: string;
  forwarded_to_principal_at?: string;
  hod_recommendation?: string;

  principal_id?: number;
  principal_name?: string;
  principal_decision?: string;
  principal_decision_message?: string;
  principal_decided_at?: string;
  decision_communicated_at?: string;

  assigned_instructor_id?: number;
  assigned_instructor_name?: string;
  forwarded_to_instructor_at?: string;
  hod_instructions?: string;

  instructor_availability?: string;
  instructor_notes?: string;
  instructor_confirmed_at?: string;
  completed_at?: string;

  rejection_reason?: string;
  cancellation_reason?: string;
  created_at: string;
  updated_at: string;

  messages: ExchangeMessageItem[];
  status_history: ExchangeStatusHistoryItem[];
}

interface DirectoryData {
  labs: { id: number; name: string; code: string; room_number?: string }[];
  hods: { id: number; full_name: string; email: string }[];
  instructors: { id: number; full_name: string; email: string }[];
}

interface ExchangePageProps {
  initialTab?: 'INTERNAL' | 'EXTERNAL';
}

export const ExchangePage: React.FC<ExchangePageProps> = ({ initialTab }) => {
  const { user } = useAuth();
  const isExternalHod = user?.role === 'EXTERNAL_HOD';
  const isHod = user?.role === 'HOD';
  const isPrincipal = user?.role === 'PRINCIPAL';
  const isInstructor = user?.role === 'LAB_INSTRUCTOR';
  const isController = user?.role === 'ADMIN' || user?.role === 'SERVER';

  const [activeOption, setActiveOption] = useState<'INTERNAL' | 'EXTERNAL'>(
    isExternalHod ? 'EXTERNAL' : initialTab || 'INTERNAL'
  );
  const [exchanges, setExchanges] = useState<LabExchangeItem[]>([]);
  const [directory, setDirectory] = useState<DirectoryData>({ labs: [], hods: [], instructors: [] });
  const [loading, setLoading] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  const [selectedExchange, setSelectedExchange] = useState<LabExchangeItem | null>(null);
  const [showInternalModal, setShowInternalModal] = useState(false);
  const [showExternalModal, setShowExternalModal] = useState(false);

  // Internal Exchange Create Form
  const [sendingLabId, setSendingLabId] = useState<number>(1);
  const [receivingLabId, setReceivingLabId] = useState<number>(2);
  const [receivingHodId, setReceivingHodId] = useState<number>(0);
  const [intEquipment, setIntEquipment] = useState('');
  const [intQty, setIntQty] = useState(1);
  const [intReason, setIntReason] = useState('');
  const [intMessage, setIntMessage] = useState('');
  const [intDate, setIntDate] = useState('');
  const [intRequirePrincipal, setIntRequirePrincipal] = useState(false);

  // External Exchange Create Form
  const [extInstitution, setExtInstitution] = useState('');
  const [extDeptLab, setExtDeptLab] = useState('');
  const [extHodName, setExtHodName] = useState(user?.full_name || '');
  const [extContact, setExtContact] = useState(user?.email || '');
  const [ourHodId, setOurHodId] = useState<number>(0);
  const [extEquipment, setExtEquipment] = useState('');
  const [extQty, setExtQty] = useState(1);
  const [extPurpose, setExtPurpose] = useState('');
  const [extReason, setExtReason] = useState('');
  const [extDate, setExtDate] = useState('');
  const [extMessage, setExtMessage] = useState('');
  const [extOriginScope, setExtOriginScope] = useState<'External Institution' | 'Other Dept Within College'>('External Institution');
  const [extRequirePrincipal, setExtRequirePrincipal] = useState<boolean>(true);

  const [formError, setFormError] = useState<string | null>(null);

  // Action Inputs in Detail Panel
  const [actionText, setActionText] = useState('');
  const [selectedInstructorId, setSelectedInstructorId] = useState<number>(0);

  // Edit Exchange Modal
  const [editingExchange, setEditingExchange] = useState<LabExchangeItem | null>(null);
  const [edExEquip, setEdExEquip] = useState('');
  const [edExQty, setEdExQty] = useState(1);
  const [edExDate, setEdExDate] = useState('');
  const [edExPurpose, setEdExPurpose] = useState('');
  const [edExReason, setEdExReason] = useState('');
  const [edExMessage, setEdExMessage] = useState('');

  const handleSaveExchangeEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingExchange) return;
    try {
      const updated = await apiRequest<LabExchangeItem>(`/exchanges/${editingExchange.id}`, {
        method: 'PUT',
        body: JSON.stringify({
          equipment_name: edExEquip.trim(),
          quantity: Number(edExQty),
          required_date: edExDate.trim(),
          purpose: edExPurpose.trim() || undefined,
          reason: edExReason.trim(),
          additional_message: edExMessage.trim() || undefined,
        }),
      });
      setEditingExchange(null);
      setSelectedExchange(updated);
      loadExchanges();
    } catch (err: any) {
      alert(err.message);
    }
  };
  const [chatText, setChatText] = useState('');
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  useEffect(() => {
    if (initialTab && !isExternalHod) {
      setActiveOption(initialTab);
    }
  }, [initialTab, isExternalHod]);

  useEffect(() => {
    loadDirectory();
    loadExchanges();
    const timer = setInterval(() => loadExchanges(true), 4000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setShowInternalModal(false);
        setShowExternalModal(false);
        setSelectedExchange(null);
      }
    };
    window.addEventListener('keydown', onEsc);
    return () => window.removeEventListener('keydown', onEsc);
  }, []);

  const loadDirectory = async () => {
    try {
      const data = await apiRequest<DirectoryData>('/exchanges/directory');
      setDirectory(data);
      if (data.labs.length >= 2) {
        setSendingLabId(data.labs[0].id);
        setReceivingLabId(data.labs[1].id);
      }
      if (data.hods.length > 0) {
        const otherHod = data.hods.find((h) => h.id !== user?.id) || data.hods[0];
        setReceivingHodId(otherHod.id);
        setOurHodId(data.hods[0].id);
      }
      if (data.instructors.length > 0) {
        setSelectedInstructorId(data.instructors[0].id);
      }
    } catch (err) {
      console.warn('Could not load exchange directory:', err);
    }
  };

  const loadExchanges = async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      const data = await apiRequest<LabExchangeItem[]>('/exchanges');
      setExchanges(data);
      setSelectedExchange((prev) => {
        if (!prev) return null;
        return data.find((d) => d.id === prev.id) || prev;
      });
    } catch (err) {
      if (!silent) console.error(err);
    } finally {
      if (!silent) setLoading(false);
    }
  };

  const handleCreateInternal = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (sendingLabId === receivingLabId) {
      setFormError('Sending and receiving laboratories cannot be the same.');
      return;
    }
    try {
      const created = await apiRequest<LabExchangeItem>('/exchanges/internal', {
        method: 'POST',
        body: JSON.stringify({
          sending_lab_id: Number(sendingLabId),
          receiving_lab_id: Number(receivingLabId),
          receiving_hod_id: Number(receivingHodId),
          equipment_name: intEquipment.trim(),
          quantity: Number(intQty),
          reason: intReason.trim(),
          additional_message: intMessage.trim() || undefined,
          required_date: intDate,
          requires_principal_approval: intRequirePrincipal,
        }),
      });
      setShowInternalModal(false);
      setIntEquipment('');
      setIntQty(1);
      setIntReason('');
      setIntMessage('');
      setIntDate('');
      setIntRequirePrincipal(false);
      await loadExchanges();
      setSelectedExchange(created);
    } catch (err: any) {
      setFormError(err.message || 'Failed to submit internal exchange request');
    }
  };

  const handleCreateExternal = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    try {
      const created = await apiRequest<LabExchangeItem>('/exchanges/external', {
        method: 'POST',
        body: JSON.stringify({
          external_institution_name: extInstitution.trim(),
          external_department_or_lab: extDeptLab.trim(),
          external_hod_name: extHodName.trim(),
          external_contact_info: extContact.trim(),
          our_hod_id: ourHodId ? Number(ourHodId) : undefined,
          equipment_name: extEquipment.trim(),
          quantity: Number(extQty),
          purpose: extPurpose.trim(),
          reason: extReason.trim(),
          required_date: extDate,
          additional_message: extMessage.trim() || undefined,
          origin_scope: extOriginScope,
          requires_principal_approval: extRequirePrincipal,
        }),
      });
      setShowExternalModal(false);
      setExtRequirePrincipal(true);
      setExtInstitution('');
      setExtDeptLab('');
      setExtEquipment('');
      setExtQty(1);
      setExtPurpose('');
      setExtReason('');
      setExtDate('');
      setExtMessage('');
      await loadExchanges();
      setSelectedExchange(created);
    } catch (err: any) {
      setFormError(err.message || 'Failed to submit external exchange request');
    }
  };

  const runAction = async (endpoint: string, body: any, successMsg: string) => {
    setActionError(null);
    setActionSuccess(null);
    try {
      const updated = await apiRequest<LabExchangeItem>(endpoint, {
        method: 'POST',
        body: JSON.stringify(body),
      });
      setActionText('');
      setActionSuccess(successMsg);
      setSelectedExchange(updated);
      await loadExchanges(true);
    } catch (err: any) {
      setActionError(err.message || 'Action failed');
    }
  };

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedExchange || !chatText.trim()) return;
    setActionError(null);
    try {
      const updated = await apiRequest<LabExchangeItem>(`/exchanges/${selectedExchange.id}/messages`, {
        method: 'POST',
        body: JSON.stringify({ message: chatText.trim() }),
      });
      setChatText('');
      setSelectedExchange(updated);
      await loadExchanges(true);
    } catch (err: any) {
      setActionError(err.message || 'Failed to send message');
    }
  };

  const getStatusBadge = (s: string) => {
    const map: Record<string, string> = {
      'New Request': 'bg-sky-100 text-sky-800 border-sky-200',
      'Under HOD Review': 'bg-amber-100 text-amber-800 border-amber-200',
      'Forwarded to Principal': 'bg-indigo-100 text-indigo-800 border-indigo-200',
      'Pending Principal Approval': 'bg-purple-100 text-purple-800 border-purple-200',
      'Additional Information Required': 'bg-orange-100 text-orange-800 border-orange-200',
      'Approved by Principal': 'bg-emerald-100 text-emerald-800 border-emerald-200',
      'Rejected by Principal': 'bg-rose-100 text-rose-800 border-rose-200',
      'Rejected by HOD': 'bg-rose-100 text-rose-800 border-rose-200',
      'Forwarded to Lab Instructor': 'bg-cyan-100 text-cyan-800 border-cyan-200',
      'Instructor Confirmation Pending': 'bg-teal-100 text-teal-800 border-teal-200',
      'Exchange Confirmed': 'bg-emerald-100 text-emerald-800 border-emerald-200',
      'Exchange In Progress': 'bg-blue-100 text-blue-800 border-blue-200',
      'Completed': 'bg-emerald-200 text-emerald-900 border-emerald-300',
      'Cancelled': 'bg-slate-200 text-slate-700 border-slate-300',
    };
    const cls = map[s] || 'bg-slate-100 text-slate-700 border-slate-200';
    return <span className={`text-[10px] px-2.5 py-0.5 rounded-full font-bold border ${cls}`}>{s}</span>;
  };

  const filteredList = exchanges.filter((ex) => {
    if (ex.exchange_type !== activeOption) return false;
    if (statusFilter && ex.status !== statusFilter) return false;
    if (searchTerm.trim()) {
      const q = searchTerm.trim().toLowerCase();
      return (
        ex.request_number.toLowerCase().includes(q) ||
        ex.equipment_name.toLowerCase().includes(q) ||
        ex.sender_hod_name.toLowerCase().includes(q) ||
        (ex.external_institution_name || '').toLowerCase().includes(q) ||
        (ex.external_department_or_lab || '').toLowerCase().includes(q)
      );
    }
    return true;
  });

  const internalCount = exchanges.filter((e) => e.exchange_type === 'INTERNAL').length;
  const externalCount = exchanges.filter((e) => e.exchange_type === 'EXTERNAL').length;

  const isTerminal = (s: string) =>
    ['Completed', 'Cancelled', 'Rejected by Principal', 'Rejected by HOD'].includes(s);

  return (
    <div className="space-y-5">
      {/* Header Banner */}
      <div className="flex flex-col lg:flex-row justify-between items-start lg:items-center gap-4 bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center space-x-2">
            <Repeat className="h-5 w-5 text-navy-900" />
            <h2 className="text-xl font-bold text-navy-900 tracking-tight">
              Lab Equipment Exchange & Approval Management
            </h2>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Dedicated HOD-to-HOD Internal & External Lab Equipment Exchange with Principal Approval, Lab Instructor Coordination, and Unified Messaging.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => loadExchanges()}
            className="flex items-center space-x-1 px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold transition"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>

          {(isHod || isController) && !isExternalHod && (
            <button
              onClick={() => {
                setFormError(null);
                setActiveOption('INTERNAL');
                setShowInternalModal(true);
              }}
              className="flex items-center space-x-1.5 bg-navy-900 hover:bg-navy-800 text-white px-4 py-2 rounded-xl text-xs font-semibold transition shadow-md"
            >
              <Plus className="h-4 w-4" />
              <span>New Internal Lab Exchange</span>
            </button>
          )}

          {(isExternalHod || isHod || isController) && (
            <button
              onClick={() => {
                setFormError(null);
                setActiveOption('EXTERNAL');
                setExtHodName(user?.full_name || '');
                setExtContact(user?.email || '');
                setShowExternalModal(true);
              }}
              className="flex items-center space-x-1.5 bg-teal-700 hover:bg-teal-800 text-white px-4 py-2 rounded-xl text-xs font-semibold transition shadow-md"
            >
              <Globe className="h-4 w-4" />
              <span>New External / Other-Dept Exchange</span>
            </button>
          )}
        </div>
      </div>

      {/* TWO CLEARLY DISTINGUISHABLE OPTIONS */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {!isExternalHod && (
          <button
            onClick={() => {
              setActiveOption('INTERNAL');
              setSelectedExchange(null);
            }}
            className={`p-4 rounded-2xl border-2 text-left transition flex items-center justify-between ${
              activeOption === 'INTERNAL'
                ? 'bg-blue-50 border-blue-400 shadow-sm'
                : 'bg-white border-slate-200 hover:border-blue-300'
            }`}
          >
            <div className="flex items-center space-x-3">
              <div className={`p-2.5 rounded-xl ${activeOption === 'INTERNAL' ? 'bg-blue-600 text-white' : 'bg-blue-100 text-blue-700'}`}>
                <Building2 className="h-5 w-5" />
              </div>
              <div>
                <div className="text-sm font-bold text-slate-900">Option 1: Internal Lab Exchange</div>
                <div className="text-[11px] text-slate-500">
                  HOD-to-HOD within our institution • Direct to Lab Instructor or optional Principal approval
                </div>
              </div>
            </div>
            <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-blue-100 text-blue-800">{internalCount}</span>
          </button>
        )}

        <button
          onClick={() => {
            setActiveOption('EXTERNAL');
            setSelectedExchange(null);
          }}
          className={`p-4 rounded-2xl border-2 text-left transition flex items-center justify-between ${
            activeOption === 'EXTERNAL'
              ? 'bg-cyan-50 border-cyan-400 shadow-sm'
              : 'bg-white border-slate-200 hover:border-cyan-300'
          } ${isExternalHod ? 'md:col-span-2' : ''}`}
        >
          <div className="flex items-center space-x-3">
            <div className={`p-2.5 rounded-xl ${activeOption === 'EXTERNAL' ? 'bg-teal-600 text-white' : 'bg-cyan-50 text-cyan-300'}`}>
              <Globe className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold text-slate-900">Option 2: External Lab Exchange</div>
              <div className="text-[11px] text-slate-500">
                External HOD → Our HOD → Mandatory Principal Approval → Our HOD → Concerned Lab Instructor
              </div>
            </div>
          </div>
          <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-cyan-50 text-cyan-300">{externalCount}</span>
        </button>
      </div>

      {/* Filters Bar */}
      <div className="bg-white p-3.5 rounded-2xl border border-slate-200 flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search by request #, equipment, institution, or HOD name..."
            className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-navy-600"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 border border-slate-300 rounded-xl text-xs bg-white focus:outline-none focus:ring-2 focus:ring-navy-600"
        >
          <option value="">All Statuses</option>
          <option value="New Request">New Request</option>
          <option value="Under HOD Review">Under HOD Review</option>
          <option value="Pending Principal Approval">Pending Principal Approval</option>
          <option value="Additional Information Required">Additional Information Required</option>
          <option value="Approved by Principal">Approved by Principal</option>
          <option value="Rejected by Principal">Rejected by Principal</option>
          <option value="Rejected by HOD">Rejected by HOD</option>
          <option value="Instructor Confirmation Pending">Instructor Confirmation Pending</option>
          <option value="Exchange Confirmed">Exchange Confirmed</option>
          <option value="Exchange In Progress">Exchange In Progress</option>
          <option value="Completed">Completed</option>
          <option value="Cancelled">Cancelled</option>
        </select>
      </div>

      {/* Split View: Request Queue + Full Conversation / Workflow Panel */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Left: Requests List */}
        <div className="xl:col-span-5 space-y-3">
          {filteredList.length === 0 ? (
            <div className="bg-white p-8 rounded-2xl border border-slate-200 text-center text-xs text-slate-500">
              No {activeOption === 'INTERNAL' ? 'Internal' : 'External'} Lab Exchange requests found.
            </div>
          ) : (
            filteredList.map((ex) => {
              const isSelected = selectedExchange?.id === ex.id;
              return (
                <div
                  key={ex.id}
                  onClick={() => {
                    setSelectedExchange(ex);
                    setActionError(null);
                    setActionSuccess(null);
                  }}
                  className={`p-4 rounded-2xl border cursor-pointer transition bg-white ${
                    isSelected
                      ? 'border-navy-700 ring-2 ring-navy-600/20 shadow-md'
                      : 'border-slate-200 hover:border-slate-300 shadow-xs'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="text-[11px] font-mono font-bold text-slate-500">{ex.request_number}</span>
                      <h4 className="text-sm font-bold text-slate-900 mt-0.5">
                        {ex.equipment_name} <span className="text-navy-700">× {ex.quantity}</span>
                      </h4>
                    </div>
                    {getStatusBadge(ex.status)}
                  </div>

                  {ex.exchange_type === 'INTERNAL' ? (
                    <div className="mt-2 text-xs text-slate-600 space-y-0.5">
                      <div className="flex items-center space-x-1 font-medium">
                        <span>{ex.sending_lab_name || `Lab ${ex.sending_lab_id}`}</span>
                        <ArrowRight className="h-3 w-3 text-slate-400" />
                        <span>{ex.receiving_lab_name || `Lab ${ex.receiving_lab_id}`}</span>
                      </div>
                      <div className="text-[11px] text-slate-500">
                        From HOD: <strong>{ex.sender_hod_name}</strong> → To HOD: <strong>{ex.receiving_hod_name || 'Assigned'}</strong>
                      </div>
                    </div>
                  ) : (
                    <div className="mt-2 text-xs text-slate-600 space-y-0.5">
                      <div className="font-semibold text-teal-800">
                        {ex.external_institution_name} — {ex.external_department_or_lab}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        External HOD: <strong>{ex.external_hod_name}</strong> • Reviewing HOD: <strong>{ex.our_hod_name || 'Our HOD'}</strong>
                      </div>
                    </div>
                  )}

                  <div className="mt-2.5 pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-500">
                    <span>Required: <strong>{ex.required_date}</strong></span>
                    <span className="flex items-center space-x-1">
                      <MessageSquare className="h-3 w-3" />
                      <span>{ex.messages?.length || 0} msgs</span>
                    </span>
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Right: Detailed Workflow Actions + Conversation + History */}
        <div className="xl:col-span-7">
          {!selectedExchange ? (
            <div className="bg-white p-10 rounded-2xl border border-slate-200 text-center text-xs text-slate-500">
              Select a request from the left panel to view complete details, approval controls, status history, and conversation thread.
            </div>
          ) : (
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
              {/* Top Summary */}
              <div className="p-5 border-b border-slate-200 bg-slate-50/70 space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center space-x-2">
                      <span className="text-xs font-mono font-bold text-navy-800">{selectedExchange.request_number}</span>
                      <span className={`text-[10px] font-bold px-2 py-0.5 rounded-md ${
                        selectedExchange.exchange_type === 'INTERNAL' ? 'bg-blue-100 text-blue-800' : 'bg-teal-100 text-teal-800'
                      }`}>
                        {selectedExchange.exchange_type === 'INTERNAL' ? 'Internal Lab Exchange' : 'External Lab Exchange'}
                      </span>
                    </div>
                    <h3 className="text-lg font-bold text-slate-900 mt-1">
                      {selectedExchange.equipment_name} (Quantity: {selectedExchange.quantity})
                    </h3>
                  </div>
                  <div className="flex items-center space-x-2">
                    {['New Request Received', 'Under HOD Review', 'Additional Information Required', 'Forwarded to Principal / Awaiting Decision'].includes(selectedExchange.status) &&
                      (selectedExchange.sender_hod_id === user?.id || selectedExchange.our_hod_id === user?.id || selectedExchange.receiving_hod_id === user?.id || isController) && (
                        <button
                          onClick={() => {
                            setEditingExchange(selectedExchange);
                            setEdExEquip(selectedExchange.equipment_name || '');
                            setEdExQty(selectedExchange.quantity || 1);
                            setEdExDate(selectedExchange.required_date || '');
                            setEdExPurpose(selectedExchange.purpose || '');
                            setEdExReason(selectedExchange.reason || '');
                            setEdExMessage(selectedExchange.additional_message || '');
                          }}
                          className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 border border-slate-300 rounded-lg text-[11px] font-semibold"
                        >
                          <Edit2 className="h-3 w-3 inline mr-1" />Edit Request
                        </button>
                      )}
                    {getStatusBadge(selectedExchange.status)}
                  </div>
                </div>

                {/* Full Origin & Routing Details (Preserved across all forwards!) */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs bg-white p-3.5 rounded-xl border border-slate-200">
                  {selectedExchange.exchange_type === 'INTERNAL' ? (
                    <>
                      <div><span className="text-slate-500">Sender HOD:</span> <strong>{selectedExchange.sender_hod_name}</strong></div>
                      <div><span className="text-slate-500">Receiving HOD:</span> <strong>{selectedExchange.receiving_hod_name}</strong></div>
                      <div><span className="text-slate-500">Sending Lab:</span> <strong>{selectedExchange.sending_lab_name}</strong></div>
                      <div><span className="text-slate-500">Receiving Lab:</span> <strong>{selectedExchange.receiving_lab_name}</strong></div>
                      <div><span className="text-slate-500">Principal Approval:</span> <strong>{selectedExchange.requires_principal_approval ? 'Required' : 'Direct HOD Exchange'}</strong></div>
                      <div><span className="text-slate-500">Required Date:</span> <strong>{selectedExchange.required_date}</strong></div>
                    </>
                  ) : (
                    <>
                      <div><span className="text-slate-500">External Institution:</span> <strong>{selectedExchange.external_institution_name}</strong></div>
                      <div><span className="text-slate-500">Dept / External Lab:</span> <strong>{selectedExchange.external_department_or_lab}</strong></div>
                      <div><span className="text-slate-500">External HOD:</span> <strong>{selectedExchange.external_hod_name}</strong></div>
                      <div><span className="text-slate-500">Contact Info:</span> <strong>{selectedExchange.external_contact_info}</strong></div>
                      <div><span className="text-slate-500">Our Reviewing HOD:</span> <strong>{selectedExchange.our_hod_name || 'Assigned HOD'}</strong></div>
                      <div><span className="text-slate-500">Required Date:</span> <strong>{selectedExchange.required_date}</strong></div>
                      <div><span className="text-slate-500">Origin Scope:</span> <strong>{selectedExchange.origin_scope || 'External Institution'}</strong></div>
                      <div><span className="text-slate-500">Principal Permission:</span> <strong>{selectedExchange.requires_principal_approval ? 'Yes (Required)' : 'No (Direct HOD to Instructor)'}</strong></div>
                      {selectedExchange.purpose && (
                        <div className="sm:col-span-2"><span className="text-slate-500">Purpose:</span> <strong>{selectedExchange.purpose}</strong></div>
                      )}
                    </>
                  )}
                  <div className="sm:col-span-2"><span className="text-slate-500">Reason:</span> {selectedExchange.reason}</div>
                  {selectedExchange.additional_message && (
                    <div className="sm:col-span-2"><span className="text-slate-500">Original Additional Message:</span> {selectedExchange.additional_message}</div>
                  )}
                  {selectedExchange.hod_recommendation && (
                    <div className="sm:col-span-2 text-indigo-800 bg-indigo-50 p-2 rounded-lg border border-indigo-100">
                      <strong>Our HOD Recommendation:</strong> {selectedExchange.hod_recommendation}
                      {selectedExchange.forwarded_to_principal_at && (
                        <span className="text-[10px] block text-indigo-600 mt-0.5">
                          Forwarded on {new Date(selectedExchange.forwarded_to_principal_at).toLocaleString()}
                        </span>
                      )}
                    </div>
                  )}
                  {selectedExchange.principal_decision_message && (
                    <div className={`sm:col-span-2 p-2 rounded-lg border ${
                      selectedExchange.principal_decision === 'Approved'
                        ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                        : 'bg-rose-50 border-rose-200 text-rose-900'
                    }`}>
                      <strong>Principal Decision ({selectedExchange.principal_decision}):</strong> {selectedExchange.principal_decision_message}
                      {selectedExchange.principal_decided_at && (
                        <span className="text-[10px] block opacity-80 mt-0.5">
                          Decided on {new Date(selectedExchange.principal_decided_at).toLocaleString()}
                        </span>
                      )}
                    </div>
                  )}
                  {selectedExchange.assigned_instructor_name && (
                    <div className="sm:col-span-2 bg-cyan-50 border border-cyan-200 text-cyan-900 p-2 rounded-lg">
                      <strong>Concerned Lab Instructor:</strong> {selectedExchange.assigned_instructor_name} ({selectedExchange.instructor_availability})
                      {selectedExchange.hod_instructions && (
                        <div className="mt-0.5"><strong>HOD Instructions:</strong> {selectedExchange.hod_instructions}</div>
                      )}
                      {selectedExchange.instructor_notes && (
                        <div className="mt-0.5"><strong>Instructor Update:</strong> {selectedExchange.instructor_notes}</div>
                      )}
                    </div>
                  )}
                </div>

                {/* Role-Based Action Panel */}
                {actionError && (
                  <div className="p-2.5 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-700 font-medium">
                    {actionError}
                  </div>
                )}
                {actionSuccess && (
                  <div className="p-2.5 bg-emerald-50 border border-emerald-200 rounded-xl text-xs text-emerald-800 font-medium">
                    {actionSuccess}
                  </div>
                )}

                {!isTerminal(selectedExchange.status) && (
                  <div className="bg-white p-3.5 rounded-xl border border-slate-200 space-y-3">
                    <div className="text-[11px] font-bold uppercase tracking-wider text-slate-600">
                      Workflow Actions ({user?.role})
                    </div>

                    <textarea
                      rows={2}
                      value={actionText}
                      onChange={(e) => setActionText(e.target.value)}
                      placeholder="Enter remarks, recommendation, decision message, or instructions for your selected action..."
                      className="w-full px-3 py-2 border border-slate-300 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-navy-600"
                    />

                    <div className="flex flex-wrap gap-2 items-center">
                      {/* HOD Option Toggle: Should take permission from Principal? (Yes / No) */}
                      {(isHod || isController) &&
                        !selectedExchange.assigned_instructor_id &&
                        !selectedExchange.forwarded_to_principal_at && (
                          <div className="w-full flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-xs">
                            <span className="font-semibold text-slate-700">
                              Take permission from Principal?
                            </span>
                            <div className="flex items-center gap-2">
                              <button
                                type="button"
                                onClick={() => runAction(`/exchanges/${selectedExchange.id}/principal-permission-choice`, { requires_principal_approval: false, notes: 'HOD selected No Principal permission required (direct to Lab Instructor).' }, 'Updated: Direct HOD-to-Instructor enabled without Principal wait.')}
                                className={`px-3 py-1 rounded-lg font-bold border transition ${!selectedExchange.requires_principal_approval ? 'bg-emerald-600 text-white border-emerald-600' : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-100'}`}
                              >
                                No (Send Direct to Lab Instructor)
                              </button>
                              <button
                                type="button"
                                onClick={() => runAction(`/exchanges/${selectedExchange.id}/principal-permission-choice`, { requires_principal_approval: true, notes: 'HOD selected Yes: Principal permission required before Lab Instructor.' }, 'Updated: Principal permission required (Yes).')}
                                className={`px-3 py-1 rounded-lg font-bold border transition ${selectedExchange.requires_principal_approval ? 'bg-indigo-600 text-white border-indigo-600' : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-100'}`}
                              >
                                Yes (Require Principal Permission)
                              </button>
                            </div>
                          </div>
                        )}

                      {/* Waiting State Notice if Principal Permission is Required (Yes) & Pending */}
                      {(isHod || isController) &&
                        !selectedExchange.assigned_instructor_id &&
                        selectedExchange.requires_principal_approval &&
                        selectedExchange.status !== 'Approved by Principal' && (
                          <div className="w-full p-2.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs flex items-center space-x-2">
                            <Clock className="h-4 w-4 text-amber-600 shrink-0" />
                            <span>
                              <strong>Waiting for Principal Approval:</strong> Forwarding to Lab Instructor on this page is locked until the Principal approves (or change selection to "No" above).
                            </span>
                          </div>
                        )}

                      {/* INTERNAL: Receiving HOD Response */}
                      {selectedExchange.exchange_type === 'INTERNAL' &&
                        (isController || (isHod && selectedExchange.receiving_hod_id === user?.id)) &&
                        selectedExchange.receiving_hod_decision === 'Pending' && (
                          <>
                            <button
                              onClick={() => runAction(`/exchanges/${selectedExchange.id}/internal-respond`, { action: 'accept', message: actionText || 'Internal exchange accepted.' }, 'Internal exchange accepted.')}
                              className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-xs font-semibold flex items-center space-x-1"
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" /><span>Accept Internal Exchange</span>
                            </button>
                            <button
                              onClick={() => runAction(`/exchanges/${selectedExchange.id}/internal-respond`, { action: 'clarify', message: actionText }, 'Clarification requested from sender HOD.')}
                              className="px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white rounded-lg text-xs font-semibold"
                            >
                              Request Clarification
                            </button>
                            <button
                              onClick={() => runAction(`/exchanges/${selectedExchange.id}/internal-respond`, { action: 'reject', message: actionText }, 'Internal exchange rejected.')}
                              className="px-3 py-1.5 bg-rose-600 hover:bg-rose-700 text-white rounded-lg text-xs font-semibold flex items-center space-x-1"
                            >
                              <XCircle className="h-3.5 w-3.5" /><span>Reject</span>
                            </button>
                          </>
                        )}

                      {/* EXTERNAL: Our HOD Step 2 Actions */}
                      {selectedExchange.exchange_type === 'EXTERNAL' &&
                        (isHod || isController) &&
                        !selectedExchange.forwarded_to_principal_at && (
                          <>
                            <button
                              onClick={() => runAction(`/exchanges/${selectedExchange.id}/forward-to-principal`, { hod_recommendation: actionText || 'Recommended for Principal approval.' }, 'Forwarded complete external request to Principal.')}
                              className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-xs font-semibold flex items-center space-x-1"
                            >
                              <ShieldCheck className="h-3.5 w-3.5" /><span>Forward to Principal for Approval</span>
                            </button>
                            <button
                              onClick={() => runAction(`/exchanges/${selectedExchange.id}/hod-external-action`, { action: 'request_info', message: actionText }, 'Requested additional info from External HOD.')}
                              className="px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white rounded-lg text-xs font-semibold"
                            >
                              Request Additional Information
                            </button>
                            <button
                              onClick={() => runAction(`/exchanges/${selectedExchange.id}/hod-external-action`, { action: 'reject', message: actionText }, 'External request rejected by Our HOD.')}
                              className="px-3 py-1.5 bg-rose-600 hover:bg-rose-700 text-white rounded-lg text-xs font-semibold"
                            >
                              Reject Request
                            </button>
                          </>
                        )}

                      {/* INTERNAL: Optional Forward to Principal */}
                      {selectedExchange.exchange_type === 'INTERNAL' &&
                        (isHod || isController) &&
                        !selectedExchange.forwarded_to_principal_at &&
                        !selectedExchange.assigned_instructor_id && (
                          <button
                            onClick={() => runAction(`/exchanges/${selectedExchange.id}/forward-to-principal`, { hod_recommendation: actionText || 'Forwarding internal exchange for Principal approval.' }, 'Forwarded internal exchange to Principal.')}
                            className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-xs font-semibold flex items-center space-x-1"
                          >
                            <ShieldCheck className="h-3.5 w-3.5" /><span>Forward to Principal (If Approval Needed)</span>
                          </button>
                        )}

                      {/* PRINCIPAL: Approve / Reject / Info */}
                      {(isPrincipal || isController) &&
                        selectedExchange.forwarded_to_principal_at &&
                        ['Forwarded to Principal', 'Pending Principal Approval', 'Additional Information Required'].includes(selectedExchange.status) && (
                          <>
                            <button
                              onClick={() => runAction(`/exchanges/${selectedExchange.id}/principal-decision`, { decision: 'approve', decision_message: actionText || 'Approved by Principal for lab exchange execution.' }, 'Approved by Principal and notified Our HOD.')}
                              className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-xs font-semibold flex items-center space-x-1"
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" /><span>Approve</span>
                            </button>
                            <button
                              onClick={() => runAction(`/exchanges/${selectedExchange.id}/principal-decision`, { decision: 'request_info', decision_message: actionText }, 'Requested additional information from Our HOD.')}
                              className="px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white rounded-lg text-xs font-semibold"
                            >
                              Request Additional Info
                            </button>
                            <button
                              onClick={() => runAction(`/exchanges/${selectedExchange.id}/principal-decision`, { decision: 'reject', decision_message: actionText }, 'Rejected by Principal and notified Our HOD.')}
                              className="px-3 py-1.5 bg-rose-600 hover:bg-rose-700 text-white rounded-lg text-xs font-semibold flex items-center space-x-1"
                            >
                              <XCircle className="h-3.5 w-3.5" /><span>Reject</span>
                            </button>
                          </>
                        )}

                      {/* HOD: Forward to Concerned Lab Instructor (Unlocked when Principal approves OR when Principal permission is No) */}
                      {(isHod || isController) &&
                        !selectedExchange.assigned_instructor_id &&
                        (!selectedExchange.requires_principal_approval || selectedExchange.status === 'Approved by Principal') && (
                          <div className="w-full flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100">
                            <select
                              value={selectedInstructorId}
                              onChange={(e) => setSelectedInstructorId(Number(e.target.value))}
                              className="px-2.5 py-1.5 border border-slate-300 rounded-lg text-xs bg-white"
                            >
                              {directory.instructors.map((inst) => (
                                <option key={inst.id} value={inst.id}>
                                  Instructor: {inst.full_name} ({inst.email})
                                </option>
                              ))}
                            </select>
                            <button
                              onClick={() =>
                                runAction(
                                  `/exchanges/${selectedExchange.id}/forward-to-instructor`,
                                  {
                                    instructor_id: Number(selectedInstructorId),
                                    hod_instructions: actionText || 'Please verify availability and coordinate the approved equipment exchange.',
                                  },
                                  'Forwarded exchange instructions to Lab Instructor.'
                                )
                              }
                              className="px-3 py-1.5 bg-cyan-700 hover:bg-cyan-800 text-white rounded-lg text-xs font-semibold flex items-center space-x-1"
                            >
                              <UserCheck className="h-3.5 w-3.5" />
                              <span>
                                {selectedExchange.exchange_type === 'EXTERNAL'
                                  ? 'Forward Approved Request to Lab Instructor'
                                  : 'Send Instructions to Lab Instructor'}
                              </span>
                            </button>
                          </div>
                        )}

                      {/* LAB INSTRUCTOR: Confirm / Unavailable / Progress / Complete */}
                      {(isInstructor || isController) &&
                        selectedExchange.assigned_instructor_id &&
                        (isController || selectedExchange.assigned_instructor_id === user?.id) && (
                          <div className="w-full flex flex-wrap gap-2 pt-2 border-t border-slate-100">
                            {['Forwarded to Lab Instructor', 'Instructor Confirmation Pending', 'Additional Information Required'].includes(selectedExchange.status) && (
                              <>
                                <button
                                  onClick={() => runAction(`/exchanges/${selectedExchange.id}/instructor-action`, { action: 'confirm_available', notes: actionText || 'Equipment available and exchange instruction accepted.' }, 'Confirmed availability & accepted exchange.')}
                                  className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-xs font-semibold flex items-center space-x-1"
                                >
                                  <CheckCircle2 className="h-3.5 w-3.5" /><span>Confirm Available & Accept</span>
                                </button>
                                <button
                                  onClick={() => runAction(`/exchanges/${selectedExchange.id}/instructor-action`, { action: 'report_unavailable', notes: actionText }, 'Reported unavailable equipment to HOD.')}
                                  className="px-3 py-1.5 bg-rose-600 hover:bg-rose-700 text-white rounded-lg text-xs font-semibold"
                                >
                                  Report Unavailable
                                </button>
                                <button
                                  onClick={() => runAction(`/exchanges/${selectedExchange.id}/instructor-action`, { action: 'clarify', notes: actionText }, 'Clarification requested from HOD.')}
                                  className="px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white rounded-lg text-xs font-semibold"
                                >
                                  Request Clarification
                                </button>
                              </>
                            )}
                            {['Exchange Confirmed', 'Instructor Confirmation Pending'].includes(selectedExchange.status) && (
                              <button
                                onClick={() => runAction(`/exchanges/${selectedExchange.id}/instructor-action`, { action: 'in_progress', notes: actionText || 'Equipment exchange in progress.' }, 'Marked Exchange In Progress and notified HODs.')}
                                className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-xs font-semibold flex items-center space-x-1"
                              >
                                <Wrench className="h-3.5 w-3.5" /><span>Mark Exchange In Progress</span>
                              </button>
                            )}
                            {['Exchange Confirmed', 'Exchange In Progress'].includes(selectedExchange.status) && (
                              <button
                                onClick={() => runAction(`/exchanges/${selectedExchange.id}/instructor-action`, { action: 'complete', notes: actionText || 'Exchange completed successfully.' }, 'Marked Exchange Completed and notified both HODs.')}
                                className="px-3 py-1.5 bg-emerald-700 hover:bg-emerald-800 text-white rounded-lg text-xs font-semibold flex items-center space-x-1"
                              >
                                <CheckCircle2 className="h-3.5 w-3.5" /><span>Mark Exchange Completed</span>
                              </button>
                            )}
                          </div>
                        )}
                    </div>
                  </div>
                )}

                {/* Rejected Request Communication Option (Rule: do not forward to Lab Instructor, allow HOD to communicate to External HOD) */}
                {selectedExchange.exchange_type === 'EXTERNAL' &&
                  selectedExchange.status === 'Rejected by Principal' &&
                  (isHod || isController) && (
                    <div className="bg-rose-50 border border-rose-200 p-3.5 rounded-xl space-y-2">
                      <div className="text-xs font-bold text-rose-800">
                        Principal Rejected Request — Forward to Lab Instructor is Blocked
                      </div>
                      <div className="flex gap-2">
                        <input
                          type="text"
                          value={actionText}
                          onChange={(e) => setActionText(e.target.value)}
                          placeholder="Communicate Principal's rejection decision to External HOD..."
                          className="flex-1 px-3 py-1.5 border border-rose-300 rounded-lg text-xs bg-white"
                        />
                        <button
                          onClick={() => runAction(`/exchanges/${selectedExchange.id}/hod-external-action`, { action: 'communicate_decision', message: actionText || `Regret to inform that Principal rejected this request: ${selectedExchange.principal_decision_message}` }, 'Communicated Principal decision to External HOD.')}
                          className="px-3 py-1.5 bg-rose-700 hover:bg-rose-800 text-white rounded-lg text-xs font-semibold"
                        >
                          Notify External HOD
                        </button>
                      </div>
                    </div>
                  )}
              </div>

              {/* Conversation Thread & Status History */}
              <div className="p-5 grid grid-cols-1 lg:grid-cols-12 gap-5">
                {/* Dedicated Conversation History */}
                <div className="lg:col-span-7 flex flex-col space-y-3">
                  <div className="flex items-center space-x-1.5 text-xs font-bold text-slate-800">
                    <MessageSquare className="h-4 w-4 text-navy-700" />
                    <span>Request Conversation History ({selectedExchange.messages?.length || 0})</span>
                  </div>

                  <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                    {selectedExchange.messages.map((m) => (
                      <div key={m.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs">
                        <div className="flex items-center justify-between gap-2 mb-1">
                          <div className="font-bold text-slate-800">
                            {m.sender_name} <span className="text-[10px] font-semibold text-indigo-700">({m.sender_role})</span>
                          </div>
                          {m.action_tag && (
                            <span className="text-[10px] px-2 py-0.5 rounded-full bg-navy-900/10 text-navy-800 font-semibold">
                              {m.action_tag}
                            </span>
                          )}
                        </div>
                        <p className="text-slate-700 whitespace-pre-wrap leading-relaxed">{m.message}</p>
                        <div className="text-[10px] text-slate-400 mt-1">{new Date(m.created_at).toLocaleString()}</div>
                      </div>
                    ))}
                  </div>

                  <form onSubmit={handleSendMessage} className="flex gap-2 pt-2 border-t border-slate-100">
                    <input
                      type="text"
                      value={chatText}
                      onChange={(e) => setChatText(e.target.value)}
                      placeholder="Reply or send request-linked message..."
                      className="flex-1 px-3 py-2 border border-slate-300 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-navy-600"
                    />
                    <button
                      type="submit"
                      className="px-3.5 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-xl text-xs font-semibold flex items-center space-x-1"
                    >
                      <Send className="h-3.5 w-3.5" /><span>Send</span>
                    </button>
                  </form>
                </div>

                {/* Status Tracking History */}
                <div className="lg:col-span-5 space-y-3 border-t lg:border-t-0 lg:border-l border-slate-200 pt-4 lg:pt-0 lg:pl-4">
                  <div className="flex items-center space-x-1.5 text-xs font-bold text-slate-800">
                    <History className="h-4 w-4 text-teal-700" />
                    <span>Status Tracking Timeline</span>
                  </div>

                  <div className="space-y-2.5 max-h-96 overflow-y-auto pr-1">
                    {selectedExchange.status_history.map((h) => (
                      <div key={h.id} className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-[11px]">
                        <div className="font-bold text-slate-800">{h.action}</div>
                        <div className="text-teal-700 font-semibold mt-0.5">→ {h.new_status}</div>
                        {h.remarks && <div className="text-slate-600 mt-0.5">{h.remarks}</div>}
                        <div className="text-[10px] text-slate-400 mt-1">
                          {h.user_name || 'System'} • {new Date(h.created_at).toLocaleString()}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* MODAL: NEW INTERNAL LAB EXCHANGE */}
      {showInternalModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl w-full max-w-lg max-h-[90vh] overflow-y-auto">
            <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-navy-900">Option 1: Internal Lab Exchange Request</h3>
                <p className="text-[11px] text-slate-500">HOD-to-HOD equipment exchange between laboratories within our institution.</p>
              </div>
              <button onClick={() => setShowInternalModal(false)} className="text-slate-400 hover:text-slate-700">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleCreateInternal} className="p-6 space-y-3 text-xs">
              {formError && <div className="p-2.5 bg-rose-50 border border-rose-200 text-rose-700 rounded-xl">{formError}</div>}

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Sender HOD Name</label>
                <input type="text" disabled value={user?.full_name || ''} className="w-full px-3 py-2 border border-slate-200 bg-slate-100 rounded-xl text-slate-600" />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Sending Laboratory *</label>
                  <select value={sendingLabId} onChange={(e) => setSendingLabId(Number(e.target.value))} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                    {directory.labs.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Receiving Laboratory *</label>
                  <select value={receivingLabId} onChange={(e) => setReceivingLabId(Number(e.target.value))} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                    {directory.labs.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
                  </select>
                </div>
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Receiving HOD *</label>
                <select value={receivingHodId} onChange={(e) => setReceivingHodId(Number(e.target.value))} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                  {directory.hods.map((h) => <option key={h.id} value={h.id}>{h.full_name} ({h.email})</option>)}
                </select>
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div className="col-span-2">
                  <label className="block font-semibold text-slate-700 mb-1">Equipment Name *</label>
                  <input type="text" required value={intEquipment} onChange={(e) => setIntEquipment(e.target.value)} placeholder="e.g. Acer Core i5 Workstation" className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Required Qty *</label>
                  <input type="number" min={1} required value={intQty} onChange={(e) => setIntQty(Number(e.target.value))} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Required Date *</label>
                <input type="date" required value={intDate} onChange={(e) => setIntDate(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Reason for Exchange *</label>
                <textarea rows={2} required value={intReason} onChange={(e) => setIntReason(e.target.value)} placeholder="e.g. Practical exam batch expansion in Lab 2" className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Additional Message</label>
                <textarea rows={2} value={intMessage} onChange={(e) => setIntMessage(e.target.value)} placeholder="Any setup instructions or notes for receiving HOD..." className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>

              <div className="bg-slate-50 p-3 rounded-xl border border-slate-200 space-y-2">
                <span className="block font-bold text-slate-700">Should take permission from Principal? *</span>
                <div className="grid grid-cols-2 gap-2">
                  <label className={`flex items-center justify-center p-2 rounded-xl border font-semibold cursor-pointer ${!intRequirePrincipal ? 'bg-emerald-600 text-white border-emerald-600' : 'bg-white text-slate-700 border-slate-300'}`}>
                    <input type="radio" name="intPrincipalPerm" checked={!intRequirePrincipal} onChange={() => setIntRequirePrincipal(false)} className="sr-only" />
                    <span>No (Direct to Lab Instructor)</span>
                  </label>
                  <label className={`flex items-center justify-center p-2 rounded-xl border font-semibold cursor-pointer ${intRequirePrincipal ? 'bg-indigo-600 text-white border-indigo-600' : 'bg-white text-slate-700 border-slate-300'}`}>
                    <input type="radio" name="intPrincipalPerm" checked={intRequirePrincipal} onChange={() => setIntRequirePrincipal(true)} className="sr-only" />
                    <span>Yes (Require Principal Approval)</span>
                  </label>
                </div>
              </div>

              <div className="pt-2 flex justify-end space-x-2">
                <button type="button" onClick={() => setShowInternalModal(false)} className="px-4 py-2 bg-slate-100 hover:bg-slate-200 rounded-xl font-semibold text-slate-700">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-xl font-semibold">Send Internal Exchange Message</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: NEW EXTERNAL LAB EXCHANGE */}
      {showExternalModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl w-full max-w-lg max-h-[90vh] overflow-y-auto">
            <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-teal-900">Option 2: External Lab Exchange Request</h3>
                <p className="text-[11px] text-slate-500">Sent to Our HOD first → Forwarded to Principal → Instructed to Lab Instructor.</p>
              </div>
              <button onClick={() => setShowExternalModal(false)} className="text-slate-400 hover:text-slate-700">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleCreateExternal} className="p-6 space-y-3 text-xs">
              {formError && <div className="p-2.5 bg-rose-50 border border-rose-200 text-rose-700 rounded-xl">{formError}</div>}

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">External Institution Name *</label>
                  <input type="text" required value={extInstitution} onChange={(e) => setExtInstitution(e.target.value)} placeholder="e.g. NMAMIT / CS Dept" className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Department or Lab Name *</label>
                  <input type="text" required value={extDeptLab} onChange={(e) => setExtDeptLab(e.target.value)} placeholder="e.g. Data Science Lab" className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">External HOD Name *</label>
                  <input type="text" required value={extHodName} onChange={(e) => setExtHodName(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Contact Information *</label>
                  <input type="text" required value={extContact} onChange={(e) => setExtContact(e.target.value)} placeholder="Email / Phone" className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Recipient (Our HOD) *</label>
                <select value={ourHodId} onChange={(e) => setOurHodId(Number(e.target.value))} className="w-full px-3 py-2 border border-slate-300 rounded-xl">
                  {directory.hods.map((h) => <option key={h.id} value={h.id}>{h.full_name} ({h.email})</option>)}
                </select>
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div className="col-span-2">
                  <label className="block font-semibold text-slate-700 mb-1">Equipment Required *</label>
                  <input type="text" required value={extEquipment} onChange={(e) => setExtEquipment(e.target.value)} placeholder="e.g. NVIDIA RTX GPU Workstation" className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Quantity Required *</label>
                  <input type="number" min={1} required value={extQty} onChange={(e) => setExtQty(Number(e.target.value))} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Required Date *</label>
                <input type="date" required value={extDate} onChange={(e) => setExtDate(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Purpose *</label>
                <input type="text" required value={extPurpose} onChange={(e) => setExtPurpose(e.target.value)} placeholder="e.g. Inter-collegiate AI Hackathon / Workshop" className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Reason for Requesting Equipment *</label>
                <textarea rows={2} required value={extReason} onChange={(e) => setExtReason(e.target.value)} placeholder="Detailed justification..." className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Additional Message</label>
                <textarea rows={2} value={extMessage} onChange={(e) => setExtMessage(e.target.value)} placeholder="Message for our HOD..." className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Request Origin Scope *</label>
                <select value={extOriginScope} onChange={(e) => setExtOriginScope(e.target.value as any)} className="w-full px-3 py-2 border border-slate-300 rounded-xl bg-white">
                  <option value="External Institution">External Institution / Outside College</option>
                  <option value="Other Dept Within College">Other Dept / Lab Within College</option>
                </select>
              </div>

              <div className="bg-slate-50 p-3 rounded-xl border border-slate-200 space-y-2">
                <span className="block font-bold text-slate-700">Should take permission from Principal? *</span>
                <div className="grid grid-cols-2 gap-2">
                  <label className={`flex items-center justify-center p-2 rounded-xl border font-semibold cursor-pointer ${!extRequirePrincipal ? 'bg-emerald-600 text-white border-emerald-600' : 'bg-white text-slate-700 border-slate-300'}`}>
                    <input type="radio" name="extPrincipalPerm" checked={!extRequirePrincipal} onChange={() => setExtRequirePrincipal(false)} className="sr-only" />
                    <span>No (Direct to Lab Instructor)</span>
                  </label>
                  <label className={`flex items-center justify-center p-2 rounded-xl border font-semibold cursor-pointer ${extRequirePrincipal ? 'bg-indigo-600 text-white border-indigo-600' : 'bg-white text-slate-700 border-slate-300'}`}>
                    <input type="radio" name="extPrincipalPerm" checked={extRequirePrincipal} onChange={() => setExtRequirePrincipal(true)} className="sr-only" />
                    <span>Yes (Wait for Principal Approval)</span>
                  </label>
                </div>
              </div>

              <div className="pt-2 flex justify-end space-x-2">
                <button type="button" onClick={() => setShowExternalModal(false)} className="px-4 py-2 bg-slate-100 hover:bg-slate-200 rounded-xl font-semibold text-slate-700">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-teal-700 hover:bg-teal-800 text-white rounded-xl font-semibold">Send Request to Our HOD</button>
              </div>
            </form>
          </div>
        </div>
      )}
      {/* EDIT EXCHANGE MODAL */}
      {editingExchange && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full overflow-hidden border border-slate-200">
            <div className="bg-navy-900 text-white p-4 flex justify-between items-center">
              <h3 className="font-semibold text-sm">Edit Exchange Request: {editingExchange.request_number}</h3>
              <button onClick={() => setEditingExchange(null)}><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleSaveExchangeEdit} className="p-5 space-y-3 text-xs">
              <div className="grid grid-cols-3 gap-2">
                <div className="col-span-2">
                  <label className="block font-semibold text-slate-700 mb-1">Equipment Name *</label>
                  <input type="text" required value={edExEquip} onChange={(e) => setEdExEquip(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Qty *</label>
                  <input type="number" min={1} required value={edExQty} onChange={(e) => setEdExQty(Number(e.target.value))} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Required Date *</label>
                  <input type="date" required value={edExDate} onChange={(e) => setEdExDate(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Purpose</label>
                  <input type="text" value={edExPurpose} onChange={(e) => setEdExPurpose(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
                </div>
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Reason *</label>
                <textarea rows={2} required value={edExReason} onChange={(e) => setEdExReason(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Additional Message</label>
                <textarea rows={2} value={edExMessage} onChange={(e) => setEdExMessage(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
              </div>
              <div className="pt-2 flex justify-end gap-2">
                <button type="button" onClick={() => setEditingExchange(null)} className="px-4 py-2 bg-slate-100 rounded-xl font-semibold">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-xl font-semibold">Save Exchange Changes</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
