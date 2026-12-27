import React, { useEffect, useState } from 'react';
import { apiRequest } from '../services/api';
import { Plus, Edit3, Trash2, Check, X, Search, Download } from 'lucide-react';

interface LabEquipmentTrackerProps {
  labId: string;
  labName: string;
  canEdit: boolean;
  onChanged?: () => void;
}

const CATEGORIES = [
  'IT and Computing Assets',
  'Furniture and Fixtures',
  'Electrical and Electronic Assets',
  'Laboratory Equipment',
  'Consumables and Supplies',
  'Maintenance and Utility Items',
  'Other',
];

const CONDITION_TYPES = ['New', 'Old', 'Mixed', 'Working', 'Needs Maintenance'];

export const LabEquipmentTracker: React.FC<LabEquipmentTrackerProps> = ({
  labId,
  labName,
  canEdit,
  onChanged,
}) => {
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState('');
  const [catFilter, setCatFilter] = useState('');
  const [msg, setMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  // Add / Edit form state
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [name, setName] = useState('');
  const [category, setCategory] = useState(CATEGORIES[0]);
  const [maxCount, setMaxCount] = useState(30);
  const [usedCount, setUsedCount] = useState(0);
  const [locationPlace, setLocationPlace] = useState('');
  const [conditionType, setConditionType] = useState('New');
  const [notes, setNotes] = useState('');

  const loadItems = async () => {
    if (!labId) return;
    setLoading(true);
    try {
      const res = await apiRequest<any[]>(`/labs/${labId}/equipment-tracker`);
      setItems(res || []);
    } catch (err) {
      console.error('Failed to load equipment tracker:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadItems();
  }, [labId]);

  const resetForm = () => {
    setEditingId(null);
    setName('');
    setCategory(CATEGORIES[0]);
    setMaxCount(30);
    setUsedCount(0);
    setLocationPlace('');
    setConditionType('New');
    setNotes('');
    setShowForm(false);
  };

  const openEdit = (item: any) => {
    setEditingId(item.id);
    setName(item.equipment_name);
    setCategory(item.category);
    setMaxCount(item.max_count);
    setUsedCount(item.used_count);
    setLocationPlace(item.location_place || '');
    setConditionType(item.condition_type || 'New');
    setNotes(item.notes || '');
    setShowForm(true);
    setMsg(null);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    const body = {
      equipment_name: name.trim(),
      category,
      max_count: Number(maxCount),
      used_count: Number(usedCount),
      location_place: locationPlace.trim() || undefined,
      condition_type: conditionType,
      notes: notes.trim() || undefined,
    };
    try {
      if (editingId) {
        await apiRequest(`/labs/${labId}/equipment-tracker/${editingId}`, {
          method: 'PUT',
          body: JSON.stringify(body),
        });
        setMsg({ type: 'ok', text: `Updated "${body.equipment_name}" successfully.` });
      } else {
        await apiRequest(`/labs/${labId}/equipment-tracker`, {
          method: 'POST',
          body: JSON.stringify(body),
        });
        setMsg({ type: 'ok', text: `Added "${body.equipment_name}" to ${labName}.` });
      }
      resetForm();
      await loadItems();
      onChanged?.();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message || 'Failed to save item' });
    }
  };

  const handleDelete = async (item: any) => {
    try {
      await apiRequest(`/labs/${labId}/equipment-tracker/${item.id}`, { method: 'DELETE' });
      setConfirmDeleteId(null);
      setMsg({ type: 'ok', text: `Removed "${item.equipment_name}".` });
      await loadItems();
      onChanged?.();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message || 'Failed to delete item' });
    }
  };

  const PRESETS = [
    { label: 'Computer', category: 'IT and Computing Assets', place: 'Row 1–4' },
    { label: 'Chair', category: 'Furniture and Fixtures', place: 'Workstations' },
    { label: 'Desk', category: 'Furniture and Fixtures', place: 'Row 1–4' },
    { label: 'AC', category: 'Electrical and Electronic Assets', place: 'Wall Mount' },
    { label: 'Ceiling Fan', category: 'Electrical and Electronic Assets', place: 'Ceiling' },
    { label: 'Arduino Kit', category: 'Laboratory Equipment', place: 'Storage Rack' },
  ];

  const filtered = items.filter((it) => {
    if (catFilter && it.category !== catFilter) return false;
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      return (
        it.equipment_name.toLowerCase().includes(q) ||
        it.category.toLowerCase().includes(q) ||
        (it.location_place || '').toLowerCase().includes(q) ||
        (it.condition_type || '').toLowerCase().includes(q)
      );
    }
    return true;
  });

  const liveRem = Math.max(0, Number(maxCount || 0) - Number(usedCount || 0));

  const totalMax = filtered.reduce((acc, it) => acc + (Number(it.max_count) || 0), 0);
  const totalUsed = filtered.reduce((acc, it) => acc + (Number(it.used_count) || 0), 0);
  const totalRem = filtered.reduce((acc, it) => acc + (Number(it.remaining_count) || 0), 0);
  const overLimitCount = filtered.filter((it) => (it.over_count || 0) > 0).length;

  const handleExportCsv = () => {
    if (filtered.length === 0) return;
    const headers = ['Lab', 'Equipment Name', 'Category', 'Max', 'Used', 'Remaining', 'Place / Location', 'Status', 'Notes'];
    const esc = (v: any) => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const rows = filtered.map((it) => [
      it.lab_code,
      it.equipment_name,
      it.category,
      it.max_count,
      it.used_count,
      it.remaining_count,
      it.location_place || '',
      it.condition_type,
      it.notes || '',
    ].map(esc).join(','));
    const csv = [headers.map(esc).join(','), ...rows].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${labName.replace(/\s+/g, '_')}_equipment_capacity.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="pt-3 border-t border-slate-200 space-y-3">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h4 className="text-sm font-bold text-slate-900">Equipment &amp; Furniture Capacity Breakdown</h4>
          <p className="text-[11px] text-slate-500">
            Track computers, chairs, desks, ACs, fans, sensors, and any other equipment with location &amp; New/Old status.
          </p>
        </div>
        <div className="flex flex-wrap gap-2 self-start sm:self-auto">
          {filtered.length > 0 && (
            <button
              type="button"
              onClick={handleExportCsv}
              className="px-3 py-1.5 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold inline-flex items-center gap-1"
            >
              <Download className="h-3.5 w-3.5" />
              <span>Export CSV</span>
            </button>
          )}
          {canEdit && (
            <button
              type="button"
              onClick={() => {
                resetForm();
                setShowForm(true);
              }}
              className="px-3 py-1.5 rounded-xl bg-navy-900 hover:bg-navy-800 text-white text-xs font-bold inline-flex items-center gap-1"
            >
              <Plus className="h-3.5 w-3.5" />
              <span>Add Equipment Type</span>
            </button>
          )}
        </div>
      </div>

      {msg && (
        <div
          className={`p-2.5 rounded-xl border text-xs font-semibold ${
            msg.type === 'ok'
              ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
              : 'bg-rose-50 text-rose-800 border-rose-200'
          }`}
        >
          {msg.text}
        </div>
      )}

      {showForm && canEdit && (
        <form onSubmit={handleSave} className="p-4 rounded-xl bg-slate-50 border border-slate-200 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 text-xs">
          {!editingId && (
            <div className="sm:col-span-2 lg:col-span-4 flex flex-wrap items-center gap-1.5 pb-2 border-b border-slate-200">
              <span className="text-[10px] font-semibold text-slate-500 mr-1">Quick Fill:</span>
              {PRESETS.map((p) => (
                <button
                  key={p.label}
                  type="button"
                  onClick={() => {
                    setName(p.label);
                    setCategory(p.category);
                    setLocationPlace(p.place);
                  }}
                  className="px-2 py-0.5 rounded-full bg-white border border-slate-300 hover:border-cyan-500 text-slate-700 text-[10px] font-semibold transition"
                >
                  + {p.label}
                </button>
              ))}
            </div>
          )}
          <div>
            <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">Equipment Name</label>
            <input required type="text" placeholder="e.g., Computers, Chairs, AC" value={name} onChange={(e) => setName(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
          </div>
          <div>
            <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">Category</label>
            <select value={category} onChange={(e) => setCategory(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white">
              {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">Max Number</label>
            <input required type="number" min={0} value={maxCount} onChange={(e) => setMaxCount(Number(e.target.value))} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
          </div>
          <div>
            <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">Used / Present</label>
            <input required type="number" min={0} value={usedCount} onChange={(e) => setUsedCount(Number(e.target.value))} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
          </div>
          <div>
            <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">Remaining</label>
            <div className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white font-bold text-emerald-700">{liveRem}</div>
          </div>
          <div>
            <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">Place / Location in Lab</label>
            <input type="text" placeholder="e.g., Row 1–4, Wall Corner" value={locationPlace} onChange={(e) => setLocationPlace(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
          </div>
          <div>
            <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">New / Old Status</label>
            <select value={conditionType} onChange={(e) => setConditionType(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white">
              {CONDITION_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">Notes (optional)</label>
            <input type="text" placeholder="Optional note" value={notes} onChange={(e) => setNotes(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white" />
          </div>
          <div className="sm:col-span-2 lg:col-span-4 flex justify-end gap-2 pt-1">
            <button type="button" onClick={resetForm} className="px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-slate-700 font-semibold inline-flex items-center gap-1">
              <X className="h-3.5 w-3.5" /> Cancel
            </button>
            <button type="submit" className="px-3.5 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white font-bold inline-flex items-center gap-1">
              <Check className="h-3.5 w-3.5" /> {editingId ? 'Save Changes' : 'Save Item'}
            </button>
          </div>
        </form>
      )}

      {/* Live Summary KPI Strip */}
      {items.length > 0 && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center text-xs">
          <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
            <span className="block text-[10px] text-slate-500">Tracked Types</span>
            <strong className="text-base text-slate-900">{filtered.length}</strong>
          </div>
          <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
            <span className="block text-[10px] text-slate-500">Total Max</span>
            <strong className="text-base text-slate-900">{totalMax}</strong>
          </div>
          <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
            <span className="block text-[10px] text-indigo-700">Total Used</span>
            <strong className="text-base text-indigo-700">{totalUsed}</strong>
          </div>
          <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
            <span className="block text-[10px] text-emerald-700">Total Remaining</span>
            <strong className={`text-base ${overLimitCount > 0 ? 'text-rose-600' : 'text-emerald-700'}`}>{totalRem}</strong>
          </div>
        </div>
      )}

      {/* Search & Category filter */}
      <div className="flex flex-wrap gap-2 text-xs">
        <div className="relative">
          <Search className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-2" />
          <input type="text" placeholder="Search name, place, New/Old..." value={search} onChange={(e) => setSearch(e.target.value)} className="pl-8 pr-3 py-1.5 border border-slate-300 rounded-xl bg-white w-56" />
        </div>
        <select value={catFilter} onChange={(e) => setCatFilter(e.target.value)} className="px-3 py-1.5 border border-slate-300 rounded-xl bg-white">
          <option value="">All Categories</option>
          {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        {(search || catFilter) && (
          <button
            type="button"
            onClick={() => { setSearch(''); setCatFilter(''); }}
            className="px-2.5 py-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold"
          >
            Clear Filters
          </button>
        )}
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead>
            <tr className="bg-slate-50 border-y border-slate-200 text-slate-600">
              <th className="py-2 px-3">Equipment Name</th>
              <th className="py-2 px-3">Category</th>
              <th className="py-2 px-3">Max</th>
              <th className="py-2 px-3">Used</th>
              <th className="py-2 px-3">Remaining</th>
              <th className="py-2 px-3">Lab / Place</th>
              <th className="py-2 px-3">Status</th>
              {canEdit && <th className="py-2 px-3 text-right">Actions</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? (
              <tr><td colSpan={canEdit ? 8 : 7} className="py-6 text-center text-slate-500">Loading...</td></tr>
            ) : filtered.length === 0 ? (
              <tr><td colSpan={canEdit ? 8 : 7} className="py-6 text-center text-slate-500">No equipment entries yet. Click &quot;Add Equipment Type&quot; to start tracking.</td></tr>
            ) : (
              filtered.map((it) => (
                <tr key={it.id} className="hover:bg-slate-50/50">
                  <td className="py-2 px-3 font-bold text-slate-900">
                    {it.equipment_name}
                    {it.notes && <div className="text-[10px] font-normal text-slate-500">{it.notes}</div>}
                  </td>
                  <td className="py-2 px-3 text-slate-700">{it.category}</td>
                  <td className="py-2 px-3 font-semibold">{it.max_count}</td>
                  <td className="py-2 px-3 font-semibold text-indigo-700">{it.used_count}</td>
                  <td className={`py-2 px-3 font-bold ${it.over_count > 0 ? 'text-rose-600' : it.utilization_percent >= 85 ? 'text-amber-600' : 'text-emerald-700'}`}>
                    <div>
                      {it.remaining_count}
                      {it.over_count > 0 && <span className="ml-1 text-[10px] font-semibold text-rose-600">(+{it.over_count} over)</span>}
                    </div>
                    <div className="w-20 bg-slate-200 h-1.5 rounded-full overflow-hidden mt-1">
                      <div
                        className={`h-full ${it.over_count > 0 ? 'bg-rose-500' : it.utilization_percent >= 85 ? 'bg-amber-500' : 'bg-emerald-600'}`}
                        style={{ width: `${Math.min(100, it.utilization_percent || 0)}%` }}
                      />
                    </div>
                  </td>
                  <td className="py-2 px-3 text-slate-700">{it.lab_code}{it.location_place ? ` · ${it.location_place}` : ''}</td>
                  <td className="py-2 px-3">
                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${it.condition_type === 'New' ? 'bg-emerald-50 text-emerald-700' : it.condition_type === 'Old' ? 'bg-amber-50 text-amber-800' : 'bg-slate-100 text-slate-700'}`}>
                      {it.condition_type}
                    </span>
                  </td>
                  {canEdit && (
                    <td className="py-2 px-3 text-right whitespace-nowrap space-x-1">
                      {confirmDeleteId === it.id ? (
                        <span className="inline-flex items-center gap-1">
                          <button type="button" onClick={() => handleDelete(it)} className="px-2 py-1 rounded-lg bg-rose-600 text-white font-bold text-[10px]">
                            Confirm Delete
                          </button>
                          <button type="button" onClick={() => setConfirmDeleteId(null)} className="px-2 py-1 rounded-lg bg-slate-200 text-slate-700 font-semibold text-[10px]">
                            No
                          </button>
                        </span>
                      ) : (
                        <>
                          <button type="button" onClick={() => openEdit(it)} className="px-2 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 inline-flex items-center gap-1 font-semibold">
                            <Edit3 className="h-3 w-3" /> Edit
                          </button>
                          <button type="button" onClick={() => setConfirmDeleteId(it.id)} className="px-2 py-1 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 inline-flex items-center gap-1 font-semibold" title="Remove item">
                            <Trash2 className="h-3 w-3" />
                          </button>
                        </>
                      )}
                    </td>
                  )}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
