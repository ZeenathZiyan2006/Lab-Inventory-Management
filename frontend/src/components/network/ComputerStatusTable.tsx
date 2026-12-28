import React from 'react';
import { Monitor, Wifi, Edit3 } from 'lucide-react';

interface ComputerStatusTableProps {
  devices: any[];
  connFilter: string;
  onChangeConnFilter: (val: string) => void;
  statusFilter: string;
  onChangeStatusFilter: (val: string) => void;
  canEdit?: boolean;
  onEditDevice?: (device: any) => void;
}

export const ComputerStatusTable: React.FC<ComputerStatusTableProps> = ({
  devices,
  connFilter,
  onChangeConnFilter,
  statusFilter,
  onChangeStatusFilter,
  canEdit = false,
  onEditDevice,
}) => {
  const statusBadge = (label: string) => {
    if (label === 'Online') return 'bg-emerald-50 text-emerald-700 border-emerald-200';
    if (label === 'Offline') return 'bg-rose-50 text-rose-700 border-rose-200';
    return 'bg-slate-100 text-slate-700 border-slate-300';
  };

  return (
    <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-3">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <h3 className="text-sm font-bold text-slate-900 flex items-center space-x-2">
          <Monitor className="h-4 w-4 text-cyan-600" />
          <span>Registered Laboratory Computers &amp; Connected Devices ({devices.length})</span>
        </h3>
        <div className="flex flex-wrap gap-2 text-xs">
          <select
            value={connFilter}
            onChange={(e) => onChangeConnFilter(e.target.value)}
            className="px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white text-slate-700"
          >
            <option value="">All Connections</option>
            <option value="Ethernet">Ethernet</option>
            <option value="Wi-Fi">Wi-Fi</option>
          </select>
          <select
            value={statusFilter}
            onChange={(e) => onChangeStatusFilter(e.target.value)}
            className="px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white text-slate-700"
          >
            <option value="">All Statuses</option>
            <option value="Online">Online</option>
            <option value="Offline">Offline</option>
            <option value="Unknown">Unknown</option>
          </select>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead>
            <tr className="bg-slate-50 border-y border-slate-200 text-slate-600">
              <th className="py-2.5 px-3 font-semibold">PC / Device ID</th>
              <th className="py-2.5 px-3 font-semibold">Lab / Source</th>
              <th className="py-2.5 px-3 font-semibold">IP / Conn</th>
              <th className="py-2.5 px-3 font-semibold">Authenticated User</th>
              <th className="py-2.5 px-3 font-semibold">Status</th>
              <th className="py-2.5 px-3 font-semibold">Last Heartbeat</th>
              <th className="py-2.5 px-3 font-semibold">Policy</th>
              {canEdit && <th className="py-2.5 px-3 font-semibold text-right">Edit</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {devices.length === 0 ? (
              <tr>
                <td colSpan={canEdit ? 8 : 7} className="py-8 text-center text-slate-500">
                  No registered devices match your filters.
                </td>
              </tr>
            ) : (
              devices.map((d) => {
                const st = d.status_label || (d.is_online ? 'Online' : 'Offline');
                return (
                  <tr key={d.id} className="hover:bg-slate-50/60">
                    <td className="py-2.5 px-3">
                      <div className="font-mono font-bold text-slate-900">{d.device_code}</div>
                      <div className="text-[11px] text-slate-500">{d.device_name}</div>
                    </td>
                    <td className="py-2.5 px-3">
                      <div className="text-slate-800">{d.lab_name}</div>
                      <span
                        className={`inline-block mt-0.5 text-[10px] font-semibold px-1.5 py-0.5 rounded ${
                          d.data_source === 'Live Agent'
                            ? 'bg-emerald-50 text-emerald-700'
                            : 'bg-amber-50 text-amber-700'
                        }`}
                      >
                        {d.data_source || 'Demo / Simulated'}
                      </span>
                    </td>
                    <td className="py-2.5 px-3">
                      <div className="font-mono text-slate-800">{d.ip_address || '—'}</div>
                      <div className="text-[11px] text-slate-500 flex items-center gap-1">
                        {d.connection_type === 'Wi-Fi' && <Wifi className="h-3 w-3 text-cyan-600" />}
                        {d.connection_type}
                      </div>
                    </td>
                    <td className="py-2.5 px-3">
                      <div className="font-semibold text-slate-800">{d.account_name || 'Unknown User'}</div>
                      <div className="text-[11px] text-slate-500">{d.account_identifier || 'Unverified'}</div>
                    </td>
                    <td className="py-2.5 px-3">
                      <span className={`px-2 py-0.5 rounded-full text-[11px] font-bold border ${statusBadge(st)}`}>
                        {st}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-slate-600">
                      {d.last_heartbeat_at ? new Date(d.last_heartbeat_at).toLocaleString() : 'Never'}
                    </td>
                    <td className="py-2.5 px-3">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                          d.policy_status === 'Violation Detected'
                            ? 'bg-rose-50 text-rose-700'
                            : 'bg-emerald-50 text-emerald-700'
                        }`}
                      >
                        {d.policy_status}
                      </span>
                    </td>
                    {canEdit && (
                      <td className="py-2.5 px-3 text-right">
                        <button
                          type="button"
                          onClick={() => onEditDevice?.(d)}
                          className="px-2 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold inline-flex items-center gap-1"
                        >
                          <Edit3 className="h-3 w-3" /> Edit
                        </button>
                      </td>
                    )}
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
