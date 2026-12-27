import React from 'react';
import { ShieldAlert, CheckCircle2, Info } from 'lucide-react';

interface SecurityAlertPanelProps {
  violations: any[];
  canInvestigate: boolean;
  onSelectInvestigate: (v: any) => void;
}

export const SecurityAlertPanel: React.FC<SecurityAlertPanelProps> = ({
  violations,
  canInvestigate,
  onSelectInvestigate,
}) => {
  return (
    <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-3">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <h3 className="text-sm font-bold text-slate-900 flex items-center space-x-2">
          <ShieldAlert className="h-4 w-4 text-rose-600" />
          <span>Security Alerts &amp; Policy Incidents ({violations.length})</span>
        </h3>
        <span className="inline-flex items-center gap-1 text-[11px] text-slate-500">
          <Info className="h-3.5 w-3.5" />
          AI alerts are advisory only and require administrator review.
        </span>
      </div>

      {violations.length === 0 ? (
        <div className="py-8 text-center text-xs text-slate-500">
          No policy alerts or reported network issues found.
        </div>
      ) : (
        <div className="space-y-2.5">
          {violations.map((v) => (
            <div
              key={v.id}
              className="p-3.5 rounded-xl border border-slate-200 bg-slate-50/70 flex flex-col lg:flex-row justify-between gap-3"
            >
              <div className="space-y-1 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono font-bold text-slate-900">{v.incident_code}</span>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                      v.severity === 'Critical'
                        ? 'bg-rose-100 text-rose-800'
                        : v.severity === 'High'
                        ? 'bg-orange-100 text-orange-800'
                        : 'bg-amber-100 text-amber-800'
                    }`}
                  >
                    {v.severity}
                  </span>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                      v.is_verified_event
                        ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                        : 'bg-indigo-50 text-indigo-700 border-indigo-200'
                    }`}
                  >
                    {v.is_verified_event ? 'Verified Log Event' : 'AI-Assisted Suspicion / Demo'}
                  </span>
                  <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-slate-200 text-slate-700">
                    {v.network_mode_at_event || (v.exam_mode_active ? 'EXAMINATION' : 'NORMAL_LAB')}
                  </span>
                </div>
                <div className="font-semibold text-slate-900">
                  {v.violation_category} — <span className="font-normal text-slate-700">{v.detected_service_or_domain}</span>
                </div>
                <div className="text-[11px] text-slate-600">
                  Device: <span className="font-mono">{v.device_code}</span> · Account:{' '}
                  <strong>{v.account_name || 'Unknown User'}</strong> ({v.account_identifier || 'Unverified'}) ·
                  Evidence: {v.source_of_evidence || 'Network Policy Log'}
                </div>
                {v.ai_explanation && (
                  <div className="text-[11px] text-indigo-700 bg-indigo-50/70 px-2.5 py-1.5 rounded-lg border border-indigo-100 mt-1">
                    <strong>Analysis:</strong> {v.ai_explanation}
                    {v.ai_confidence ? ` (Confidence: ${Math.round(v.ai_confidence * 100)}%)` : ''}
                  </div>
                )}
                {v.investigation_notes && (
                  <div className="text-[11px] text-emerald-700 flex items-center gap-1 mt-1">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    <span>
                      {v.investigation_status}: {v.investigation_notes} ({v.investigated_by_name || 'Admin'})
                    </span>
                  </div>
                )}
              </div>

              <div className="flex flex-col items-end justify-between shrink-0 gap-2">
                <span className="text-[11px] text-slate-500">
                  {v.detected_at ? new Date(v.detected_at).toLocaleString() : ''}
                </span>
                <span
                  className={`text-[11px] font-bold px-2.5 py-1 rounded-full ${
                    v.investigation_status === 'Resolved'
                      ? 'bg-emerald-100 text-emerald-800'
                      : 'bg-rose-100 text-rose-800'
                  }`}
                >
                  {v.investigation_status}
                </span>
                {canInvestigate && v.investigation_status !== 'Resolved' && (
                  <button
                    type="button"
                    onClick={() => onSelectInvestigate(v)}
                    className="px-3 py-1.5 rounded-lg text-xs font-bold bg-navy-900 hover:bg-navy-800 text-white"
                  >
                    Investigate
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
