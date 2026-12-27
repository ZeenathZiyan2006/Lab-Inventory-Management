import React, { useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../services/api';
import { Users, Box, AlertTriangle, RefreshCw } from 'lucide-react';
import { LabEquipmentTracker } from './LabEquipmentTracker';

interface LabCapacityPanelProps {
  labs: Array<{ id: number; name: string; code: string }>;
}

export const LabCapacityPanel: React.FC<LabCapacityPanelProps> = ({ labs }) => {
  const { user } = useAuth();
  const canEditEquipmentCap = user?.role === 'ADMIN' || user?.role === 'SERVER';
  const canEditSeating = ['ADMIN', 'SERVER', 'LAB_INSTRUCTOR'].includes(user?.role || '');

  const [selectedLabId, setSelectedLabId] = useState<string>(labs[0] ? String(labs[0].id) : '');
  const [cap, setCap] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  // Equipment Capacity Edit Form
  const [maxCap, setMaxCap] = useState(60);
  const [unitType, setUnitType] = useState('Computer Sets');
  const [capReason, setCapReason] = useState('');
  const [eqMsg, setEqMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [eqSaving, setEqSaving] = useState(false);

  // Seating Capacity Edit Form
  const [totalSeats, setTotalSeats] = useState(60);
  const [unusableSeats, setUnusableSeats] = useState(0);
  const [occupiedSeats, setOccupiedSeats] = useState(0);
  const [unusableReason, setUnusableReason] = useState('');
  const [seatMsg, setSeatMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [seatSaving, setSeatSaving] = useState(false);

  const loadCap = async (labId: string) => {
    if (!labId) return;
    setLoading(true);
    try {
      const res = await apiRequest<any>(`/labs/${labId}/capacity`);
      setCap(res);
      setMaxCap(res.equipment_capacity.max_equipment_capacity);
      setUnitType(res.equipment_capacity.capacity_unit_type);
      setTotalSeats(res.seating_capacity.total_physical_seats);
      setUnusableSeats(res.seating_capacity.unusable_seats);
      setOccupiedSeats(res.seating_capacity.occupied_seats);
      setUnusableReason(res.seating_capacity.unusable_seats_reason || '');
    } catch (err) {
      console.error('Failed to load lab capacity:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!selectedLabId && labs.length) setSelectedLabId(String(labs[0].id));
  }, [labs]);

  useEffect(() => {
    setEqMsg(null);
    setSeatMsg(null);
    loadCap(selectedLabId);
  }, [selectedLabId]);

  const handleSaveEquipment = async (e: React.FormEvent) => {
    e.preventDefault();
    setEqMsg(null);
    setEqSaving(true);
    try {
      const res = await apiRequest<any>(`/labs/${selectedLabId}/equipment-capacity`, {
        method: 'PUT',
        body: JSON.stringify({
          max_equipment_capacity: Number(maxCap),
          capacity_unit_type: unitType,
          reason: capReason.trim() || 'Capacity update',
        }),
      });
      setCap(res);
      setCapReason('');
      setEqMsg({ type: 'ok', text: `Saved! Max capacity is now ${res.equipment_capacity.max_equipment_capacity} (${res.equipment_capacity.capacity_unit_type}).` });
    } catch (err: any) {
      setEqMsg({ type: 'err', text: err.message || 'Failed to update equipment capacity' });
    } finally {
      setEqSaving(false);
    }
  };

  const handleSaveSeating = async (e: React.FormEvent) => {
    e.preventDefault();
    setSeatMsg(null);
    setSeatSaving(true);
    try {
      const res = await apiRequest<any>(`/labs/${selectedLabId}/seating-capacity`, {
        method: 'PUT',
        body: JSON.stringify({
          total_physical_seats: Number(totalSeats),
          unusable_seats: Number(unusableSeats),
          occupied_seats: Number(occupiedSeats),
          unusable_seats_reason: unusableReason.trim() || undefined,
        }),
      });
      setCap(res);
      setSeatMsg({ type: 'ok', text: `Saved! Usable: ${res.seating_capacity.usable_seats}, Available: ${res.seating_capacity.available_seats}.` });
    } catch (err: any) {
      setSeatMsg({ type: 'err', text: err.message || 'Failed to update seating capacity' });
    } finally {
      setSeatSaving(false);
    }
  };

  const eq = cap?.equipment_capacity;
  const st = cap?.seating_capacity;

  // Live instant calculations while editing (updates automatically as you type)
  const liveRegistered = eq ? eq.currently_registered : 0;
  const liveEqRemaining = Math.max(0, Number(maxCap || 0) - liveRegistered);
  const liveEqOver = Math.max(0, liveRegistered - Number(maxCap || 0));
  const liveEqPct = Number(maxCap || 0) > 0 ? Math.round((liveRegistered / Number(maxCap)) * 1000) / 10 : 0;

  const liveUsable = Math.max(0, Number(totalSeats || 0) - Number(unusableSeats || 0));
  const liveAvailable = Math.max(0, liveUsable - Number(occupiedSeats || 0));
  const liveSeatInvalid = Number(unusableSeats || 0) > Number(totalSeats || 0) || Number(occupiedSeats || 0) > liveUsable;
  const liveSeatPct = liveUsable > 0 ? Math.round((Number(occupiedSeats || 0) / liveUsable) * 1000) / 10 : 0;

  return (
    <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-200">
        <div className="flex items-start gap-3">
          <div className="p-2.5 rounded-xl bg-cyan-950 border border-cyan-500/40 text-cyan-300 shrink-0">
            <Box className="h-5 w-5" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-base font-bold text-slate-900">Lab Equipment &amp; Student Seating Capacity</h3>
              {cap?.lab_code && (
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-cyan-50 text-cyan-800 border border-cyan-200">
                  {cap.lab_code}
                </span>
              )}
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Centralized capacity planning, seating availability, and per-item tracking for every laboratory.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <select value={selectedLabId} onChange={(e) => setSelectedLabId(e.target.value)} className="px-3 py-2 border border-slate-300 rounded-xl bg-white font-medium text-slate-800">
            {labs.map((l) => <option key={l.id} value={String(l.id)}>{l.name} ({l.code})</option>)}
          </select>
          <button type="button" onClick={() => loadCap(selectedLabId)} title="Refresh capacity data" className="p-2 bg-slate-100 hover:bg-slate-200 rounded-xl text-slate-700 transition">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {eq && st && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {/* Equipment Capacity Card */}
          <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200 space-y-3.5 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-bold text-sm text-slate-900 flex items-center gap-1.5"><Box className="h-4 w-4 text-cyan-600" /> Equipment Capacity</span>
              <div className="flex items-center gap-1.5">
                <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-white border border-slate-200 text-slate-600">{eq.capacity_unit_type}</span>
                <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                  liveEqOver > 0
                    ? 'bg-rose-50 text-rose-700 border-rose-200'
                    : liveEqPct >= 85
                    ? 'bg-amber-50 text-amber-800 border-amber-200'
                    : 'bg-emerald-50 text-emerald-700 border-emerald-200'
                }`}>
                  {liveEqOver > 0 ? 'Over Limit' : liveEqPct >= 85 ? 'Nearly Full' : 'Optimal'}
                </span>
              </div>
            </div>
            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="bg-white p-2 rounded-lg border"><span className="block text-[10px] text-slate-500">Max</span><strong className="text-base">{canEditEquipmentCap ? maxCap : eq.max_equipment_capacity}</strong></div>
              <div className="bg-white p-2 rounded-lg border"><span className="block text-[10px] text-slate-500">Registered</span><strong className="text-base text-indigo-600">{liveRegistered}</strong></div>
              <div className="bg-white p-2 rounded-lg border"><span className="block text-[10px] text-slate-500">Remaining</span><strong className={`text-base ${liveEqOver > 0 ? 'text-rose-600' : 'text-emerald-600'}`}>{canEditEquipmentCap ? liveEqRemaining : eq.remaining_capacity}</strong></div>
            </div>
            <div className="w-full bg-slate-200 h-2.5 rounded-full overflow-hidden">
              <div className={`h-full ${liveEqPct >= 85 ? 'bg-rose-500' : 'bg-cyan-600'}`} style={{ width: `${Math.min(100, liveEqPct)}%` }} />
            </div>
            {eq.is_over_capacity ? (
              <div className="flex items-center gap-1.5 text-rose-800 bg-rose-50 p-2 rounded-lg border border-rose-200">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                <span>
                  <strong>Over capacity ({eq.utilization_percent}%):</strong> {eq.currently_registered - eq.max_equipment_capacity} item(s) over the configured limit of {eq.max_equipment_capacity}. Increase Max Capacity or change Count Unit below.
                </span>
              </div>
            ) : eq.is_nearly_full && (
              <div className="flex items-center gap-1.5 text-amber-800 bg-amber-50 p-2 rounded-lg border border-amber-200">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                <span>Lab equipment capacity is nearly full ({eq.utilization_percent}%).</span>
              </div>
            )}
            {eqMsg && (
              <div className={`p-2 rounded-lg border text-[11px] font-semibold ${eqMsg.type === 'ok' ? 'bg-emerald-50 text-emerald-800 border-emerald-200' : 'bg-rose-50 text-rose-800 border-rose-200'}`}>
                {eqMsg.text}
              </div>
            )}
            {canEditEquipmentCap && (
              <form onSubmit={handleSaveEquipment} className="grid grid-cols-2 gap-2 pt-1">
                <div>
                  <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">Max Equipment Capacity</label>
                  <input type="number" min={0} value={maxCap} onChange={(e) => setMaxCap(Number(e.target.value))} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
                </div>
                <div>
                  <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">Counting Unit</label>
                  <select value={unitType} onChange={(e) => setUnitType(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white">
                    <option value="Computer Sets">Computer Sets</option>
                    <option value="Individual Assets">Individual Assets</option>
                    <option value="All Units">All Units</option>
                  </select>
                </div>
                <div className="col-span-2">
                  <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">Reason for Change</label>
                  <input type="text" placeholder="e.g., Added 15 new workstations" value={capReason} onChange={(e) => setCapReason(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
                </div>
                <button type="submit" disabled={eqSaving} className="col-span-2 py-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-white font-bold">
                  {eqSaving ? 'Saving...' : 'Update Equipment Capacity'}
                </button>
              </form>
            )}
          </div>

          {/* Student Seating Capacity Card */}
          <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200 space-y-3.5 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-bold text-sm text-slate-900 flex items-center gap-1.5"><Users className="h-4 w-4 text-emerald-600" /> Student Seating Capacity</span>
              <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                liveSeatInvalid
                  ? 'bg-rose-50 text-rose-700 border-rose-200'
                  : liveSeatPct >= 90
                  ? 'bg-amber-50 text-amber-800 border-amber-200'
                  : 'bg-emerald-50 text-emerald-700 border-emerald-200'
              }`}>
                {liveSeatInvalid ? 'Check Values' : `${canEditSeating ? liveSeatPct : st.utilization_percent}% Occupied`}
              </span>
            </div>
            <div className="grid grid-cols-4 gap-1.5 text-center">
              <div className="bg-white p-2 rounded-lg border"><span className="block text-[10px] text-slate-500">Total</span><strong className="text-sm">{canEditSeating ? totalSeats : st.total_physical_seats}</strong></div>
              <div className="bg-white p-2 rounded-lg border"><span className="block text-[10px] text-rose-600">Unusable</span><strong className="text-sm text-rose-600">{canEditSeating ? unusableSeats : st.unusable_seats}</strong></div>
              <div className="bg-white p-2 rounded-lg border"><span className="block text-[10px] text-indigo-600">Occupied</span><strong className="text-sm text-indigo-600">{canEditSeating ? occupiedSeats : st.occupied_seats}</strong></div>
              <div className="bg-white p-2 rounded-lg border"><span className="block text-[10px] text-emerald-600">Available</span><strong className={`text-sm ${liveSeatInvalid ? 'text-rose-600' : 'text-emerald-600'}`}>{canEditSeating ? liveAvailable : st.available_seats}</strong></div>
            </div>
            <div className="w-full bg-slate-200 h-2.5 rounded-full overflow-hidden">
              <div
                className={`h-full transition-all ${liveSeatInvalid || liveSeatPct >= 90 ? 'bg-rose-500' : liveSeatPct >= 75 ? 'bg-amber-500' : 'bg-emerald-600'}`}
                style={{ width: `${Math.min(100, canEditSeating ? liveSeatPct : st.utilization_percent)}%` }}
              />
            </div>
            {canEditSeating && liveSeatInvalid && (
              <div className="flex items-center gap-1.5 text-rose-800 bg-rose-50 p-2 rounded-lg border border-rose-200 text-[11px]">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                <span>
                  {Number(unusableSeats) > Number(totalSeats)
                    ? `Unusable seats (${unusableSeats}) cannot be greater than Total (${totalSeats}).`
                    : `Occupied seats (${occupiedSeats}) cannot exceed Usable seats (${liveUsable}).`}
                </span>
              </div>
            )}
            {seatMsg && (
              <div className={`p-2 rounded-lg border text-[11px] font-semibold ${seatMsg.type === 'ok' ? 'bg-emerald-50 text-emerald-800 border-emerald-200' : 'bg-rose-50 text-rose-800 border-rose-200'}`}>
                {seatMsg.text}
              </div>
            )}
            {canEditSeating && (
              <form onSubmit={handleSaveSeating} className="grid grid-cols-3 gap-2 pt-1">
                <div><label className="block text-[10px] font-semibold text-slate-600 mb-0.5">Total</label><input type="number" min={0} value={totalSeats} onChange={(e) => setTotalSeats(Number(e.target.value))} className="w-full px-2 py-1.5 border border-slate-300 rounded-lg bg-white" /></div>
                <div><label className="block text-[10px] font-semibold text-slate-600 mb-0.5">Unusable</label><input type="number" min={0} value={unusableSeats} onChange={(e) => setUnusableSeats(Number(e.target.value))} className="w-full px-2 py-1.5 border border-slate-300 rounded-lg bg-white" /></div>
                <div><label className="block text-[10px] font-semibold text-slate-600 mb-0.5">Occupied</label><input type="number" min={0} value={occupiedSeats} onChange={(e) => setOccupiedSeats(Number(e.target.value))} className="w-full px-2 py-1.5 border border-slate-300 rounded-lg bg-white" /></div>
                <input type="text" placeholder="Reason for unusable seats (optional)" value={unusableReason} onChange={(e) => setUnusableReason(e.target.value)} className="col-span-3 px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
                <button type="submit" disabled={seatSaving} className="col-span-3 py-2 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white font-bold">
                  {seatSaving ? 'Saving...' : 'Update Seating Capacity'}
                </button>
              </form>
            )}
          </div>
        </div>
      )}
      {selectedLabId && (
        <LabEquipmentTracker
          labId={selectedLabId}
          labName={labs.find((l) => String(l.id) === selectedLabId)?.name || 'Selected Lab'}
          canEdit={canEditSeating}
          onChanged={() => loadCap(selectedLabId)}
        />
      )}

      {cap?.history?.length > 0 && (
        <div className="pt-2 border-t border-slate-200 space-y-2">
          <h4 className="text-xs font-bold text-slate-800">Recent Capacity &amp; Seating Change History</h4>
          <div className="overflow-x-auto">
            <table className="w-full text-[11px] text-left border-collapse">
              <thead>
                <tr className="bg-slate-50 border-y border-slate-200 text-slate-600">
                  <th className="py-1.5 px-2.5">Date</th>
                  <th className="py-1.5 px-2.5">Type</th>
                  <th className="py-1.5 px-2.5">Changed By</th>
                  <th className="py-1.5 px-2.5">Previous → New</th>
                  <th className="py-1.5 px-2.5">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {cap.history.slice(0, 8).map((h: any) => (
                  <tr key={h.id}>
                    <td className="py-1.5 px-2.5 text-slate-600 whitespace-nowrap">{h.created_at ? new Date(h.created_at).toLocaleString() : '—'}</td>
                    <td className="py-1.5 px-2.5 font-semibold text-slate-800">{h.capacity_kind}</td>
                    <td className="py-1.5 px-2.5 text-slate-700">{h.changed_by_name}</td>
                    <td className="py-1.5 px-2.5 text-slate-600">{h.previous_value} → {h.new_value}</td>
                    <td className="py-1.5 px-2.5 text-slate-600">{h.reason || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
