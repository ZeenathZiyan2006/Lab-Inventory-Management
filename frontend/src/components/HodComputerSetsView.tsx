import React, { useMemo, useState } from 'react';
import { apiRequest } from '../services/api';
import { ChevronDown, ChevronRight, Download, Search, X } from 'lucide-react';

interface HodComputerSetsViewProps {
  sets: any[];
  labs: any[];
  loading: boolean;
}

const isProblemCondition = (cond?: string) => {
  const c = (cond || '').toLowerCase();
  return c.includes('repair') || c.includes('damage') || c.includes('maintenance') || c.includes('fault') || c.includes('e-waste');
};

const badgeClasses = (cond?: string) => {
  const c = (cond || '').toLowerCase();
  if (c.includes('repair')) return 'bg-amber-500/20 text-amber-300 border-amber-400/40';
  if (c.includes('damage') || c.includes('fault') || c.includes('e-waste')) return 'bg-rose-500/20 text-rose-300 border-rose-400/40';
  if (c.includes('maintenance')) return 'bg-sky-500/20 text-sky-300 border-sky-400/40';
  return 'bg-emerald-500/20 text-emerald-300 border-emerald-400/40';
};

const formatDate = (iso?: string | null) => {
  if (!iso) return 'Date unavailable';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' });
};

export const HodComputerSetsView: React.FC<HodComputerSetsViewProps> = ({ sets, labs, loading }) => {
  const [search, setSearch] = useState('');
  const [labFilter, setLabFilter] = useState('');
  const [condFilter, setCondFilter] = useState('');
  const [expandedOverrides, setExpandedOverrides] = useState<Record<number, boolean>>({});
  const [selectedComp, setSelectedComp] = useState<{ set: any; comp: any } | null>(null);
  const [historyData, setHistoryData] = useState<any>(null);
  const [loadingHistory, setLoadingHistory] = useState(false);

  const filteredSets = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (sets || [])
      .filter((s) => (!labFilter ? true : String(s.lab_id) === labFilter))
      .map((s) => {
        const comps: any[] = s.components || [];
        const matchedComps = comps.filter((c) => {
          if (condFilter === 'problem' && !isProblemCondition(c.condition || c.status)) return false;
          if (condFilter === 'working' && isProblemCondition(c.condition || c.status)) return false;
          if (!q) return true;
          const hay = `${s.set_code || ''} ${s.set_name || ''} ${s.location_in_lab || ''} ${s.lab_name || ''} ${c.component_role || ''} ${c.name || ''} ${c.component_code || c.asset_id || ''}`.toLowerCase();
          return hay.includes(q);
        });
        const setMatches =
          !q ||
          `${s.set_code || ''} ${s.set_name || ''} ${s.location_in_lab || ''} ${s.lab_name || ''}`.toLowerCase().includes(q);
        if (condFilter && matchedComps.length === 0) return null;
        if (q && !setMatches && matchedComps.length === 0) return null;
        return { ...s, visibleComponents: condFilter || (q && !setMatches) ? matchedComps : comps };
      })
      .filter(Boolean) as any[];
  }, [sets, labFilter, condFilter, search]);

  const kpis = useMemo(() => {
    const allComps = (sets || []).flatMap((s) => s.components || []);
    const underRepair = allComps.filter((c) => isProblemCondition(c.condition || c.status)).length;
    const totalRepairCost = allComps.reduce((acc, c) => acc + (Number(c.total_repair_cost) || 0), 0);
    return {
      totalSets: sets.length,
      totalParts: allComps.length,
      underRepair,
      totalRepairCost,
    };
  }, [sets]);

  const isExpanded = (s: any) => {
    if (expandedOverrides[s.id] !== undefined) return expandedOverrides[s.id];
    const hasProblem = (s.components || []).some((c: any) => isProblemCondition(c.condition || c.status));
    return hasProblem || Boolean(search.trim()) || Boolean(condFilter);
  };

  const toggleExpand = (s: any) => {
    setExpandedOverrides((prev) => ({ ...prev, [s.id]: !isExpanded(s) }));
  };

  const openHistory = async (setObj: any, comp: any) => {
    setSelectedComp({ set: setObj, comp });
    setLoadingHistory(true);
    try {
      const res = await apiRequest<any>(`/computer-sets/components/${comp.id}/history`);
      setHistoryData(res);
    } catch {
      setHistoryData(null);
    } finally {
      setLoadingHistory(false);
    }
  };

  const timelineItems = useMemo(() => {
    if (!historyData) return [];
    const items: { date: string; sortTs: number; title: string; detail: string; dot: string }[] = [];

    (historyData.events || []).forEach((e: any) => {
      const et = String(e.event_type || 'Update');
      const low = et.toLowerCase();
      const dot = low.includes('repair')
        ? 'bg-amber-400'
        : low.includes('damage') || low.includes('fault')
        ? 'bg-rose-400'
        : low.includes('transfer') || low.includes('swap') || low.includes('replace')
        ? 'bg-sky-400'
        : 'bg-emerald-400';
      const route =
        e.from_set_code && e.to_set_code && e.from_set_code !== e.to_set_code
          ? `Moved from ${e.from_set_code} to ${e.to_set_code}`
          : '';
      const title = route || et;
      const parts = [
        formatDate(e.created_at),
        e.performed_by_name ? `by ${e.performed_by_name}` : '',
        e.reason ? `${e.reason}` : '',
        e.repair_cost ? `Cost ₹${Number(e.repair_cost).toLocaleString('en-IN')}` : '',
      ].filter(Boolean);
      items.push({
        date: e.created_at || '',
        sortTs: e.created_at ? new Date(e.created_at).getTime() : 0,
        title,
        detail: parts.join(' • '),
        dot,
      });
    });

    (historyData.replacements || []).forEach((r: any) => {
      const title =
        r.previous_set_code && r.new_set_code
          ? `Transferred: ${r.previous_set_code} → ${r.new_set_code}`
          : `Component replacement`;
      const parts = [
        formatDate(r.replaced_at),
        r.old_component_code && r.new_component_code ? `${r.old_component_code} → ${r.new_component_code}` : '',
        r.reason || '',
      ].filter(Boolean);
      items.push({
        date: r.replaced_at || '',
        sortTs: r.replaced_at ? new Date(r.replaced_at).getTime() : 0,
        title,
        detail: parts.join(' • '),
        dot: 'bg-sky-400',
      });
    });

    const c = historyData.component;
    if (c?.purchase_date || c?.warranty_expiry) {
      items.push({
        date: c.purchase_date || '',
        sortTs: c.purchase_date ? new Date(c.purchase_date).getTime() : 0,
        title: 'Added to inventory',
        detail: [
          c.purchase_date ? formatDate(c.purchase_date) : '',
          c.warranty_expiry ? `warranty until ${formatDate(c.warranty_expiry)}` : 'no warranty recorded',
        ]
          .filter(Boolean)
          .join(', '),
        dot: 'bg-slate-400',
      });
    }

    return items.sort((a, b) => b.sortTs - a.sortTs);
  }, [historyData]);

  const totalCompRepairCost = useMemo(() => {
    if (!historyData?.events) return 0;
    return historyData.events.reduce((acc: number, e: any) => acc + (Number(e.repair_cost) || 0), 0);
  }, [historyData]);

  const handleDownloadCsv = () => {
    if (!selectedComp) return;
    const compCode = historyData?.component?.component_code || selectedComp.comp.component_code || selectedComp.comp.asset_id;
    const rows = [
      ['Date', 'Event', 'Details'],
      ...timelineItems.map((it) => [it.date, it.title.replace(/,/g, ';'), it.detail.replace(/,/g, ';')]),
    ];
    const csv = rows.map((r) => r.map((v) => `"${String(v ?? '').replace(/"/g, '""')}"`).join(',')).join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${compCode}_history.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-4 text-slate-100">
      {/* Header */}
      <div>
        <h2 className="text-2xl font-bold text-white tracking-tight">Computer Sets</h2>
        <p className="text-xs text-slate-400 mt-0.5">HOD view, read-only</p>
      </div>

      {/* Main Split Layout: Left list + Right history side panel */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
        <div className={`${selectedComp ? 'xl:col-span-8' : 'xl:col-span-12'} space-y-4`}>
          {/* 4 Summary KPI Cards */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="bg-[#0d1629] border border-slate-700/80 rounded-xl p-4">
              <div className="text-[11px] text-slate-400">Computer sets</div>
              <div className="text-2xl font-extrabold text-white mt-1">{kpis.totalSets}</div>
            </div>
            <div className="bg-[#0d1629] border border-slate-700/80 rounded-xl p-4">
              <div className="text-[11px] text-slate-400">Parts tracked</div>
              <div className="text-2xl font-extrabold text-white mt-1">{kpis.totalParts}</div>
            </div>
            <div className="bg-[#0d1629] border border-slate-700/80 rounded-xl p-4">
              <div className="text-[11px] text-slate-400">Needs attention</div>
              <div className="text-2xl font-extrabold text-amber-300 mt-1">{kpis.underRepair}</div>
            </div>
            <div className="bg-[#0d1629] border border-slate-700/80 rounded-xl p-4">
              <div className="text-[11px] text-slate-400">Repair cost</div>
              <div className="text-2xl font-extrabold text-white mt-1">
                ₹{kpis.totalRepairCost.toLocaleString('en-IN')}
              </div>
            </div>
          </div>

          {/* Search & Filters */}
          <div className="grid grid-cols-1 sm:grid-cols-12 gap-2.5">
            <div className="sm:col-span-6 relative">
              <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search set, part or seat"
                className="w-full pl-9 pr-3 py-2 bg-[#0d1629] border border-slate-700 rounded-xl text-xs text-slate-100 placeholder-slate-400 focus:outline-none focus:border-sky-400"
              />
            </div>
            <select
              value={labFilter}
              onChange={(e) => setLabFilter(e.target.value)}
              className="sm:col-span-3 px-3 py-2 bg-[#0d1629] border border-slate-700 rounded-xl text-xs text-slate-100"
            >
              <option value="">All laboratories</option>
              {labs.map((l) => (
                <option key={l.id} value={String(l.id)}>
                  {l.name}
                </option>
              ))}
            </select>
            <select
              value={condFilter}
              onChange={(e) => setCondFilter(e.target.value)}
              className="sm:col-span-3 px-3 py-2 bg-[#0d1629] border border-slate-700 rounded-xl text-xs text-slate-100"
            >
              <option value="">All conditions</option>
              <option value="problem">Needs attention</option>
              <option value="working">Working only</option>
            </select>
          </div>

          {/* Computer Set Cards */}
          {loading ? (
            <div className="bg-[#0d1629] border border-slate-700/80 rounded-xl p-10 text-center text-xs text-slate-400">
              Loading computer sets...
            </div>
          ) : filteredSets.length === 0 ? (
            <div className="bg-[#0d1629] border border-slate-700/80 rounded-xl p-10 text-center text-xs text-slate-400">
              No matching computer sets found.
            </div>
          ) : (
            <div className="space-y-3">
              {filteredSets.map((s) => {
                const comps: any[] = s.components || [];
                const visibleComps: any[] = s.visibleComponents || comps;
                const problemCount = comps.filter((c) => isProblemCondition(c.condition || c.status)).length;
                const open = isExpanded(s);

                return (
                  <div
                    key={s.id}
                    className="bg-[#0d1629] border border-slate-700/80 rounded-2xl overflow-hidden"
                  >
                    {/* Card Header (clickable to expand/collapse) */}
                    <button
                      type="button"
                      onClick={() => toggleExpand(s)}
                      className="w-full px-5 py-3.5 flex items-center justify-between gap-3 text-left hover:bg-sky-500/5 transition-colors"
                    >
                      <div className="min-w-0">
                        <div className="flex items-center flex-wrap gap-2">
                          <span className="text-base font-bold text-white">{s.set_name || s.set_code}</span>
                          {problemCount > 0 ? (
                            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold border bg-amber-500/20 text-amber-300 border-amber-400/40">
                              {problemCount} {problemCount === 1 ? 'part needs' : 'parts need'} attention
                            </span>
                          ) : (
                            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold border bg-emerald-500/20 text-emerald-300 border-emerald-400/40">
                              All {comps.length} parts working
                            </span>
                          )}
                        </div>
                        <div className="text-xs text-slate-400 mt-0.5">
                          {s.lab_name || `Lab ${s.lab_id}`}
                          {s.location_in_lab ? `, ${s.location_in_lab}` : ''}
                          {!open && problemCount === 0 ? '. Select to view parts.' : ''}
                        </div>
                      </div>
                      {open ? (
                        <ChevronDown className="h-4 w-4 text-slate-400 shrink-0" />
                      ) : (
                        <ChevronRight className="h-4 w-4 text-slate-400 shrink-0" />
                      )}
                    </button>

                    {/* Parts List */}
                    {open && (
                      <div className="border-t border-slate-800 divide-y divide-slate-800/80">
                        {visibleComps.map((c) => {
                          const problem = isProblemCondition(c.condition || c.status);
                          const selected = selectedComp?.comp?.id === c.id;
                          const partTitle = c.component_role || c.name;
                          const partId = c.component_code || c.asset_id;
                          const condLabel = c.condition || c.status || 'Working';
                          return (
                            <div
                              key={c.id}
                              className={`px-5 py-3 flex items-center justify-between gap-3 transition-colors ${
                                selected
                                  ? 'bg-sky-500/15 border-l-4 border-l-sky-400'
                                  : problem
                                  ? 'bg-amber-500/5 border-l-4 border-l-amber-400'
                                  : 'border-l-4 border-l-transparent hover:bg-slate-800/40'
                              }`}
                            >
                              <div className="min-w-0">
                                <div className="text-sm font-semibold text-white truncate">{partTitle}</div>
                                <div className="text-[11px] font-mono text-slate-400 truncate">{partId}</div>
                              </div>
                              <div className="flex items-center gap-3 shrink-0">
                                <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${badgeClasses(condLabel)}`}>
                                  {condLabel}
                                </span>
                                <button
                                  type="button"
                                  onClick={() => openHistory(s, c)}
                                  className="px-3 py-1.5 rounded-lg border border-slate-600 bg-slate-800/70 hover:bg-slate-700 text-xs font-semibold text-slate-100 leading-tight transition-colors"
                                >
                                  View history
                                </button>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Right History Side Panel */}
        {selectedComp && (
          <div className="xl:col-span-4 bg-[#0d1629] border border-slate-700/80 rounded-2xl p-5 space-y-4 xl:sticky xl:top-24">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="text-lg font-bold text-white">
                  {selectedComp.comp.component_role || selectedComp.comp.name} history
                </h3>
                <div className="text-xs font-mono text-slate-400 mt-0.5">
                  {selectedComp.comp.component_code || selectedComp.comp.asset_id}
                </div>
              </div>
              <button
                type="button"
                onClick={() => {
                  setSelectedComp(null);
                  setHistoryData(null);
                }}
                className="text-slate-400 hover:text-white p-1 rounded-lg"
                aria-label="Close history panel"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {loadingHistory ? (
              <div className="py-10 text-center text-xs text-slate-400">Loading history...</div>
            ) : (
              <>
                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div className="bg-[#091120] border border-slate-700/70 rounded-xl p-3">
                    <div className="text-[10px] text-slate-400">Condition</div>
                    <div className="font-semibold text-white mt-0.5">
                      {historyData?.component?.condition || selectedComp.comp.condition || 'Working'}
                    </div>
                  </div>
                  <div className="bg-[#091120] border border-slate-700/70 rounded-xl p-3">
                    <div className="text-[10px] text-slate-400">Location</div>
                    <div className="font-semibold text-white mt-0.5 truncate">
                      {selectedComp.set.lab_name || `Lab ${selectedComp.set.lab_id}`}
                    </div>
                  </div>
                  <div className="bg-[#091120] border border-slate-700/70 rounded-xl p-3">
                    <div className="text-[10px] text-slate-400">Source</div>
                    <div className="font-semibold text-white mt-0.5 truncate">
                      {historyData?.component?.acquisition_source || 'College inventory'}
                    </div>
                  </div>
                  <div className="bg-[#091120] border border-slate-700/70 rounded-xl p-3">
                    <div className="text-[10px] text-slate-400">Total repair cost</div>
                    <div className="font-semibold text-white mt-0.5">
                      ₹{totalCompRepairCost.toLocaleString('en-IN')}
                    </div>
                  </div>
                </div>

                {/* Newest-first timeline */}
                <div className="space-y-3 pt-1 max-h-[380px] overflow-y-auto pr-1">
                  {timelineItems.length === 0 ? (
                    <div className="text-xs text-slate-400 py-4 text-center">No history events recorded yet.</div>
                  ) : (
                    timelineItems.map((it, idx) => (
                      <div key={idx} className="flex items-start gap-3">
                        <span className={`mt-1.5 h-2.5 w-2.5 rounded-full shrink-0 ${it.dot}`} />
                        <div className="min-w-0 text-xs">
                          <div className="font-semibold text-white">{it.title}</div>
                          <div className="text-[11px] text-slate-400 mt-0.5 leading-relaxed">{it.detail}</div>
                        </div>
                      </div>
                    ))
                  )}
                </div>

                <button
                  type="button"
                  onClick={handleDownloadCsv}
                  className="w-full py-2 rounded-xl border border-slate-600 bg-slate-800/70 hover:bg-slate-700 text-xs font-semibold text-slate-100 flex items-center justify-center gap-1.5 transition-colors"
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>Download history</span>
                </button>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
