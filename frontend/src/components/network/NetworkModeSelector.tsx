import React, { useState } from 'react';
import { ShieldCheck, Lock, WifiOff, AlertTriangle } from 'lucide-react';

interface NetworkModeSelectorProps {
  currentMode: string;
  enforcementStatus: string;
  adapterMode: string;
  canManage: boolean;
  labs: Array<{ id: number; name: string; code: string }>;
  onApplyMode: (payload: {
    lab_id: number | null;
    mode: string;
    session_name: string;
    confirm_change: boolean;
  }) => Promise<void>;
}

const MODES = [
  {
    id: 'NORMAL_LAB',
    label: 'Normal Lab Mode',
    desc: 'Educational websites, college email, programming docs, and standard lab apps permitted.',
    icon: ShieldCheck,
    activeClass: 'border-emerald-400 bg-emerald-50 text-emerald-800',
  },
  {
    id: 'EXAMINATION',
    label: 'Examination Mode',
    desc: 'Allowlist-only exam access; restricts gaming, streaming, social media, and VPNs.',
    icon: Lock,
    activeClass: 'border-rose-400 bg-rose-50 text-rose-800',
  },
  {
    id: 'RESTRICTED_OFFLINE',
    label: 'Restricted / Offline Mode',
    desc: 'Disables external internet for selected lab while keeping local LAN servers reachable.',
    icon: WifiOff,
    activeClass: 'border-amber-400 bg-amber-50 text-amber-800',
  },
];

export const NetworkModeSelector: React.FC<NetworkModeSelectorProps> = ({
  currentMode,
  enforcementStatus,
  adapterMode,
  canManage,
  labs,
  onApplyMode,
}) => {
  const [selectedLabId, setSelectedLabId] = useState<string>('global');
  const [sessionName, setSessionName] = useState('');
  const [pendingMode, setPendingMode] = useState<string | null>(null);
  const [applying, setApplying] = useState(false);

  const handleConfirm = async () => {
    if (!pendingMode) return;
    setApplying(true);
    try {
      await onApplyMode({
        lab_id: selectedLabId === 'global' ? null : Number(selectedLabId),
        mode: pendingMode,
        session_name:
          sessionName.trim() ||
          (pendingMode === 'NORMAL_LAB'
            ? 'Regular Academic Lab Schedule'
            : pendingMode === 'EXAMINATION'
            ? 'Active Examination Session'
            : 'Restricted Local LAN Session'),
        confirm_change: true,
      });
      setPendingMode(null);
      setSessionName('');
    } finally {
      setApplying(false);
    }
  };

  return (
    <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-bold text-slate-900">Network Operating Modes</h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Current Enforcement Status: <strong className="text-slate-800">{enforcementStatus}</strong>
          </p>
        </div>
        <span
          className={`inline-flex items-center gap-1.5 text-[11px] font-bold px-3 py-1 rounded-full border ${
            adapterMode === 'live_enforced'
              ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
              : 'bg-amber-50 text-amber-800 border-amber-300'
          }`}
        >
          <AlertTriangle className="h-3.5 w-3.5" />
          {adapterMode === 'live_enforced'
            ? 'Live Firewall Enforced'
            : adapterMode === 'read_only'
            ? 'Connected (Read-Only Monitoring)'
            : 'Demonstration Mode (Not Enforced on Firewall)'}
        </span>
      </div>

      {canManage && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Target Scope</label>
            <select
              value={selectedLabId}
              onChange={(e) => setSelectedLabId(e.target.value)}
              className="w-full px-3 py-2 border border-slate-300 rounded-xl bg-white text-slate-800"
            >
              <option value="global">Global Default (All Unconfigured Labs)</option>
              {labs.map((l) => (
                <option key={l.id} value={String(l.id)}>
                  {l.name} ({l.code})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Session Label (optional)</label>
            <input
              type="text"
              placeholder="e.g., Sem 6 Practical Exam — Batch A"
              value={sessionName}
              onChange={(e) => setSessionName(e.target.value)}
              className="w-full px-3 py-2 border border-slate-300 rounded-xl text-slate-800"
            />
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {MODES.map((m) => {
          const Icon = m.icon;
          const isActive = currentMode === m.id;
          return (
            <button
              key={m.id}
              type="button"
              disabled={!canManage}
              onClick={() => canManage && setPendingMode(m.id)}
              className={`text-left p-4 rounded-xl border-2 transition ${
                isActive ? m.activeClass : 'border-slate-200 bg-slate-50 text-slate-700 hover:border-slate-300'
              } ${!canManage ? 'cursor-default opacity-90' : 'cursor-pointer'}`}
            >
              <div className="flex items-center justify-between mb-1.5">
                <Icon className="h-4 w-4" />
                {isActive && <span className="text-[10px] font-bold uppercase tracking-wider">Active</span>}
              </div>
              <div className="text-xs font-bold">{m.label}</div>
              <p className="text-[11px] opacity-85 mt-1 leading-relaxed">{m.desc}</p>
            </button>
          );
        })}
      </div>

      {pendingMode && (
        <div className="p-4 rounded-xl bg-amber-50 border border-amber-300 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="text-xs text-amber-900">
            <strong>Confirm mode switch:</strong> Set{' '}
            {selectedLabId === 'global'
              ? 'Global Default'
              : labs.find((l) => String(l.id) === selectedLabId)?.name || 'Selected Lab'}{' '}
            to <strong>{MODES.find((m) => m.id === pendingMode)?.label}</strong>?
            {adapterMode !== 'live_enforced' && (
              <span className="block text-[11px] mt-0.5">
                Note: This records policy state in software (Demonstration Mode). Real traffic blocking requires firewall integration.
              </span>
            )}
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setPendingMode(null)}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold border border-slate-300 bg-white text-slate-700"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={applying}
              onClick={handleConfirm}
              className="px-3 py-1.5 rounded-lg text-xs font-bold bg-navy-900 hover:bg-navy-800 text-white"
            >
              {applying ? 'Applying...' : 'Confirm & Apply'}
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
