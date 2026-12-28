import React, { useState } from 'react';
import {
  Check,
  Truck,
  Package,
  ExternalLink,
  X,
  Calendar,
  FileText,
  Edit3,
  ArrowLeft,
  Clock,
} from 'lucide-react';

interface DeliveryTrackModalProps {
  request: any;
  canEdit: boolean;
  trkDeliveryStatus: string;
  setTrkDeliveryStatus: (v: string) => void;
  trkDispatchDate: string;
  setTrkDispatchDate: (v: string) => void;
  trkNumber: string;
  setTrkNumber: (v: string) => void;
  trkCourier: string;
  setTrkCourier: (v: string) => void;
  trkInspection: string;
  setTrkInspection: (v: string) => void;
  trkInstallation: string;
  setTrkInstallation: (v: string) => void;
  trkUrl: string;
  setTrkUrl: (v: string) => void;
  trkNotes: string;
  setTrkNotes: (v: string) => void;
  trkWarranty: string;
  setTrkWarranty: (v: string) => void;
  trkGuarantee: string;
  setTrkGuarantee: (v: string) => void;
  onSave: (stageOverride?: string) => Promise<void>;
  onClose: () => void;
}

const STEPS = [
  {
    key: 'placed',
    label: 'Purchase Order Placed',
    desc: 'Purchase order has been created successfully.',
    matches: ['Purchase Approval Pending', 'Approved for Purchase', 'Order Placed'],
  },
  {
    key: 'confirmed',
    label: 'Order Confirmed',
    desc: 'Supplier has confirmed and is processing the order.',
    matches: ['Supplier Processing', 'Dispatched by Supplier'],
  },
  {
    key: 'transit',
    label: 'In Transit',
    desc: 'Items are on the way from the supplier.',
    matches: ['In Transit'],
  },
  {
    key: 'out',
    label: 'Out for Delivery',
    desc: 'Items will be delivered to the institution soon.',
    matches: ['Out for Delivery'],
  },
  {
    key: 'delivered',
    label: 'Delivered',
    desc: 'Items delivered, inspected, or assigned to laboratory.',
    matches: [
      'Delivered to Institution',
      'Partially Received',
      'Awaiting Inspection',
      'Inspection Completed',
      'Installation Pending',
      'Installed',
      'Assigned to Laboratory',
    ],
  },
];

function getActiveStepIndex(status: string): number {
  const s = (status || '').trim();
  for (let i = 0; i < STEPS.length; i++) {
    if (STEPS[i].matches.includes(s)) return i;
  }
  return 0;
}

export const DeliveryTrackModal: React.FC<DeliveryTrackModalProps> = ({
  request,
  canEdit,
  trkDeliveryStatus,
  setTrkDeliveryStatus,
  trkDispatchDate,
  setTrkDispatchDate,
  trkNumber,
  setTrkNumber,
  trkCourier,
  setTrkCourier,
  trkInspection,
  setTrkInspection,
  trkInstallation,
  setTrkInstallation,
  trkUrl,
  setTrkUrl,
  trkNotes,
  setTrkNotes,
  trkWarranty,
  setTrkWarranty,
  trkGuarantee,
  setTrkGuarantee,
  onSave,
  onClose,
}) => {
  const [editMode, setEditMode] = useState(false);
  const [saving, setSaving] = useState(false);

  const currentStatus = trkDeliveryStatus || request.delivery_status || 'Order Placed';
  const activeIdx = getActiveStepIndex(currentStatus);
  const allCompleted = ['Installed', 'Assigned to Laboratory', 'Inspection Completed'].includes(currentStatus) || request.status === 'Received' || request.status === 'Completed';

  const STAGE_SEQUENCE = [
    'Order Placed',
    'Supplier Processing',
    'In Transit',
    'Out for Delivery',
    'Delivered to Institution',
  ];

  const advanceToStage = async (stageValue: string) => {
    setTrkDeliveryStatus(stageValue);
    setSaving(true);
    try {
      await onSave(stageValue);
    } finally {
      setSaving(false);
    }
  };

  const poLabel = request.po_number || request.request_number;
  const totalCost =
    request.total_estimated_cost ||
    request.approved_amount ||
    request.po_total_amount ||
    (request.unit_cost && request.quantity ? request.unit_cost * request.quantity : null);

  const hasValidUrl = Boolean(trkUrl && trkUrl.trim().startsWith('http'));

  const handleSaveClick = async () => {
    setSaving(true);
    try {
      await onSave();
      setEditMode(false);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-3 sm:p-4 overflow-y-auto"
      onClick={onClose}
    >
      <div
        className="w-full max-w-4xl rounded-2xl border border-slate-700/80 bg-[#0B1221] text-white shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Top Bar */}
        <div className="px-5 py-3.5 border-b border-slate-800 flex items-center justify-between bg-[#0E1729]">
          <button
            type="button"
            onClick={editMode ? () => setEditMode(false) : onClose}
            className="text-xs font-semibold text-cyan-300 hover:text-cyan-200 inline-flex items-center gap-1.5"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>{editMode ? 'Back to Delivery Track' : 'Back to Purchase Requests'}</span>
          </button>
          <button type="button" onClick={onClose} className="text-slate-400 hover:text-white p-1 rounded-lg">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-5 sm:p-6 space-y-5">
          {/* Summary Banner */}
          <div className="rounded-2xl border border-slate-700/70 bg-[#111B30] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-blue-600/20 border border-blue-400/40 text-blue-300 shrink-0">
                <FileText className="h-5 w-5" />
              </div>
              <div>
                <div className="text-base font-bold text-white tracking-tight">{poLabel}</div>
                <div className="text-xs text-slate-400">{request.vendor_name || request.supplier_name || 'Authorized Supplier'}</div>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-5 sm:gap-7">
              <div>
                <span className="text-[10px] text-slate-400 block">Items</span>
                <span className="text-xs font-bold text-white">
                  {request.quantity || 1} {request.item_name}
                </span>
              </div>
              {totalCost ? (
                <div>
                  <span className="text-[10px] text-slate-400 block">Total Cost</span>
                  <span className="text-sm font-bold text-sky-400">₹{Number(totalCost).toLocaleString('en-IN')}</span>
                </div>
              ) : null}
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-emerald-500/15 text-emerald-300 border border-emerald-400/50">
                <Check className="h-3.5 w-3.5" />
                {request.status || currentStatus}
              </span>
            </div>
          </div>

          {!editMode ? (
            /* VISUAL TIMELINE CARD */
            <div className="rounded-2xl border border-slate-700/70 bg-[#111B30] p-5 sm:p-6 space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="p-2 rounded-xl bg-sky-500/15 text-sky-400">
                    <Truck className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-white">Delivery Track</h3>
                    <p className="text-[11px] text-slate-400">
                      Real-time database tracking of your purchase order · Stage: <strong className="text-sky-300">{currentStatus}</strong>
                    </p>
                  </div>
                </div>
                {canEdit && (
                  <button
                    type="button"
                    onClick={() => setEditMode(true)}
                    className="px-3.5 py-2 rounded-xl bg-blue-600/20 hover:bg-blue-600/30 border border-blue-400/40 text-blue-200 text-xs font-semibold inline-flex items-center gap-1.5 self-start sm:self-auto"
                  >
                    <Edit3 className="h-3.5 w-3.5" />
                    <span>Update Tracking</span>
                  </button>
                )}
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                {/* Vertical Stepper */}
                <div className="lg:col-span-7 space-y-0">
                  {STEPS.map((step, idx) => {
                    const isDone = allCompleted ? idx <= activeIdx : idx < activeIdx;
                    const isActive = !allCompleted && idx === activeIdx;
                    const isLast = idx === STEPS.length - 1;

                    const stateBadge = isDone ? 'Completed' : isActive ? 'In Progress' : 'Pending';
                    const targetStage = STAGE_SEQUENCE[idx];

                    return (
                      <div key={step.key} className="flex items-start gap-3.5 relative pb-5 last:pb-0">
                        {!isLast && (
                          <div
                            className={`absolute left-[15px] top-[32px] bottom-0 w-0.5 ${
                              isDone ? 'bg-emerald-500' : 'bg-slate-700'
                            }`}
                          />
                        )}
                        <div
                          className={`h-8 w-8 rounded-full flex items-center justify-center shrink-0 z-10 border transition ${
                            isDone
                              ? 'bg-emerald-500 border-emerald-300 text-white'
                              : isActive
                              ? 'bg-blue-500 border-sky-300 text-white shadow-[0_0_16px_rgba(56,189,248,0.65)] animate-pulse'
                              : 'bg-slate-800 border-slate-600 text-slate-400'
                          }`}
                        >
                          {isDone ? (
                            <Check className="h-4 w-4" />
                          ) : isActive ? (
                            <Truck className="h-4 w-4" />
                          ) : idx === 3 ? (
                            <Package className="h-4 w-4" />
                          ) : (
                            <Clock className="h-3.5 w-3.5" />
                          )}
                        </div>
                        <div className="flex-1 min-w-0 pt-0.5">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className={`text-xs font-bold ${isActive ? 'text-sky-300' : isDone ? 'text-white' : 'text-slate-400'}`}>
                              {step.label}
                            </span>
                            <div className="flex items-center gap-1.5">
                              <span
                                className={`text-[10px] px-2.5 py-0.5 rounded-full font-bold border ${
                                  isDone
                                    ? 'bg-emerald-500/15 border-emerald-400/40 text-emerald-300'
                                    : isActive
                                    ? 'bg-blue-500/20 border-blue-400/40 text-sky-200'
                                    : 'bg-slate-800 border-slate-600 text-slate-400'
                                }`}
                              >
                                {stateBadge}
                              </span>
                              {canEdit && !isDone && idx === activeIdx && (
                                <button
                                  type="button"
                                  disabled={saving}
                                  onClick={() => advanceToStage(STAGE_SEQUENCE[Math.min(idx + 1, STAGE_SEQUENCE.length - 1)])}
                                  className="text-[10px] px-2 py-0.5 rounded-full bg-cyan-600 hover:bg-cyan-500 text-white font-bold"
                                >
                                  Mark Done
                                </button>
                              )}
                              {canEdit && !isDone && idx > activeIdx && (
                                <button
                                  type="button"
                                  disabled={saving}
                                  onClick={() => advanceToStage(targetStage)}
                                  className="text-[10px] px-2 py-0.5 rounded-full border border-slate-600 hover:border-sky-400 text-slate-300 hover:text-sky-200 font-semibold"
                                >
                                  Set Active
                                </button>
                              )}
                            </div>
                          </div>
                          <p className="text-[11px] text-slate-400 mt-0.5">{step.desc}</p>
                        </div>
                      </div>
                    );
                  })}
                </div>

                {/* Right Courier Summary Card */}
                <div className="lg:col-span-5 lg:border-l lg:border-slate-700/70 lg:pl-6 space-y-4">
                  <div className="rounded-2xl bg-gradient-to-br from-blue-950/60 to-slate-900 border border-slate-700/60 p-5 flex items-center justify-center">
                    <div className="flex items-center gap-3 text-sky-300">
                      <div className="space-y-1">
                        <div className="h-1 w-8 rounded-full bg-sky-400/70" />
                        <div className="h-1 w-12 rounded-full bg-blue-400/60" />
                        <div className="h-1 w-6 rounded-full bg-cyan-400/50" />
                      </div>
                      <Truck className="h-14 w-14 text-blue-400 drop-shadow-[0_0_14px_rgba(56,189,248,0.45)]" />
                    </div>
                  </div>

                  <div className="space-y-3 text-xs">
                    <div>
                      <span className="text-[11px] text-slate-400 block">Dispatch / Expected Date</span>
                      <div className="font-bold text-white flex items-center gap-1.5 mt-0.5">
                        <Calendar className="h-3.5 w-3.5 text-sky-400" />
                        <span>{trkDispatchDate || request.expected_delivery_date || 'Not Recorded'}</span>
                      </div>
                    </div>
                    <div>
                      <span className="text-[11px] text-slate-400 block">Delivery Partner</span>
                      <div className="font-semibold text-white mt-0.5">{trkCourier || 'Direct Vendor / Not Set'}</div>
                    </div>
                    <div>
                      <span className="text-[11px] text-slate-400 block">Tracking Number</span>
                      <div className="font-mono font-bold text-sky-300 mt-0.5">{trkNumber || 'Not Assigned Yet'}</div>
                    </div>
                    {(trkInspection || trkInstallation || trkWarranty || trkGuarantee) && (
                      <div className="pt-2 border-t border-slate-800 space-y-1 text-[11px] text-slate-300">
                        {trkInspection && <div>Inspection: <strong>{trkInspection}</strong></div>}
                        {trkInstallation && <div>Installation: <strong>{trkInstallation}</strong></div>}
                        {trkWarranty && <div>Warranty: <strong>{trkWarranty}</strong></div>}
                        {trkGuarantee && <div>Guarantee: <strong>{trkGuarantee}</strong></div>}
                      </div>
                    )}

                    {hasValidUrl ? (
                      <a
                        href={trkUrl.trim()}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="w-full py-2.5 px-4 rounded-xl border border-sky-400/60 bg-sky-500/15 hover:bg-sky-500/25 text-sky-200 font-bold text-xs inline-flex items-center justify-center gap-1.5 transition"
                      >
                        <span>Track with Courier Partner</span>
                        <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    ) : (
                      <div className="w-full py-2 px-3 rounded-xl border border-slate-700 bg-slate-800/70 text-slate-400 text-[11px] text-center">
                        Add a courier tracking URL via &quot;Update Tracking&quot; to enable live courier link.
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </div>
          ) : (
            /* EDIT FORM */
            <div className="rounded-2xl border border-slate-700/70 bg-[#111B30] p-5 space-y-3 text-xs">
              <h3 className="text-sm font-bold text-white">Update Delivery &amp; Commissioning Status</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-slate-300 mb-1">Delivery &amp; Commissioning Stage *</label>
                  <select
                    value={trkDeliveryStatus}
                    onChange={(e) => setTrkDeliveryStatus(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-600 rounded-xl bg-slate-900 text-white"
                  >
                    {[
                      'Purchase Approval Pending', 'Approved for Purchase', 'Order Placed',
                      'Supplier Processing', 'Dispatched by Supplier', 'In Transit',
                      'Out for Delivery', 'Delivered to Institution', 'Partially Received',
                      'Awaiting Inspection', 'Inspection Completed', 'Installation Pending',
                      'Installed', 'Assigned to Laboratory',
                    ].map((st) => <option key={st} value={st}>{st}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-300 mb-1">Supplier Dispatch Date</label>
                  <input type="date" value={trkDispatchDate} onChange={(e) => setTrkDispatchDate(e.target.value)} className="w-full px-3 py-2 border border-slate-600 rounded-xl bg-slate-900 text-white" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-300 mb-1">Tracking Number</label>
                  <input type="text" value={trkNumber} onChange={(e) => setTrkNumber(e.target.value)} placeholder="e.g. AWB-984321" className="w-full px-3 py-2 border border-slate-600 rounded-xl bg-slate-900 text-white font-mono" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-300 mb-1">Courier / Logistics Partner</label>
                  <input type="text" value={trkCourier} onChange={(e) => setTrkCourier(e.target.value)} placeholder="BlueDart / DTDC / Direct Vendor" className="w-full px-3 py-2 border border-slate-600 rounded-xl bg-slate-900 text-white" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-300 mb-1">Inspection Status</label>
                  <input type="text" value={trkInspection} onChange={(e) => setTrkInspection(e.target.value)} placeholder="e.g. Passed Inspection" className="w-full px-3 py-2 border border-slate-600 rounded-xl bg-slate-900 text-white" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-300 mb-1">Installation Status</label>
                  <input type="text" value={trkInstallation} onChange={(e) => setTrkInstallation(e.target.value)} placeholder="e.g. Installed in Lab 1" className="w-full px-3 py-2 border border-slate-600 rounded-xl bg-slate-900 text-white" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-300 mb-1">Warranty Duration (Optional)</label>
                  <input type="text" value={trkWarranty} onChange={(e) => setTrkWarranty(e.target.value)} placeholder="e.g. 2 Years (leave blank if N/A)" className="w-full px-3 py-2 border border-slate-600 rounded-xl bg-slate-900 text-white" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-300 mb-1">Guarantee Duration (Optional)</label>
                  <input type="text" value={trkGuarantee} onChange={(e) => setTrkGuarantee(e.target.value)} placeholder="e.g. 1 Year (leave blank if N/A)" className="w-full px-3 py-2 border border-slate-600 rounded-xl bg-slate-900 text-white" />
                </div>
                <div className="sm:col-span-2">
                  <label className="block font-semibold text-slate-300 mb-1">Tracking URL (Optional)</label>
                  <input type="text" value={trkUrl} onChange={(e) => setTrkUrl(e.target.value)} placeholder="https://..." className="w-full px-3 py-2 border border-slate-600 rounded-xl bg-slate-900 text-white" />
                </div>
                <div className="sm:col-span-2">
                  <label className="block font-semibold text-slate-300 mb-1">Status Notes</label>
                  <textarea rows={2} value={trkNotes} onChange={(e) => setTrkNotes(e.target.value)} placeholder="Delivery remarks..." className="w-full px-3 py-2 border border-slate-600 rounded-xl bg-slate-900 text-white" />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setEditMode(false)} className="px-4 py-2 rounded-xl border border-slate-600 text-slate-200 font-semibold">Cancel</button>
                <button type="button" disabled={saving} onClick={handleSaveClick} className="px-4 py-2 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white font-bold">
                  {saving ? 'Saving...' : 'Save Tracking Update'}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
