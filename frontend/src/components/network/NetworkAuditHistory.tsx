import React from 'react';
import { History } from 'lucide-react';

interface NetworkAuditHistoryProps {
  logs: any[];
}

export const NetworkAuditHistory: React.FC<NetworkAuditHistoryProps> = ({ logs }) => {
  return (
    <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-3">
      <h3 className="text-sm font-bold text-slate-900 flex items-center space-x-2">
        <History className="h-4 w-4 text-indigo-600" />
        <span>Network Administration &amp; Policy Audit History ({logs.length})</span>
      </h3>
      <div className="overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead>
            <tr className="bg-slate-50 border-y border-slate-200 text-slate-600">
              <th className="py-2 px-3 font-semibold">Time</th>
              <th className="py-2 px-3 font-semibold">Actor</th>
              <th className="py-2 px-3 font-semibold">Action</th>
              <th className="py-2 px-3 font-semibold">Target</th>
              <th className="py-2 px-3 font-semibold">Previous → New</th>
              <th className="py-2 px-3 font-semibold">Result</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {logs.length === 0 ? (
              <tr>
                <td colSpan={6} className="py-6 text-center text-slate-500">
                  No network administration events logged yet.
                </td>
              </tr>
            ) : (
              logs.map((r) => (
                <tr key={r.id}>
                  <td className="py-2 px-3 text-slate-600 whitespace-nowrap">
                    {r.created_at ? new Date(r.created_at).toLocaleString() : '—'}
                  </td>
                  <td className="py-2 px-3 text-slate-800">{r.user_email}</td>
                  <td className="py-2 px-3 font-mono font-bold text-slate-900">{r.action}</td>
                  <td className="py-2 px-3 text-slate-700">{r.target_id || r.lab_name || r.target_type}</td>
                  <td className="py-2 px-3 text-slate-600">
                    {r.previous_value ? `${r.previous_value} → ` : ''}
                    {r.new_value || '—'}
                  </td>
                  <td className="py-2 px-3">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        r.result === 'Success'
                          ? 'bg-emerald-50 text-emerald-700'
                          : 'bg-rose-50 text-rose-700'
                      }`}
                    >
                      {r.result}
                    </span>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
