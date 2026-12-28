import React, { useEffect, useState } from 'react';
import { apiRequest } from '../services/api';
import {
  Sparkles,
  RefreshCw,
  Search,
  AlertTriangle,
  ShieldAlert,
  Building2,
  FileBadge,
  Repeat,
  Truck,
  PackageCheck,
} from 'lucide-react';

type TabId = 'overview' | 'digital_twin' | 'emergency' | 'passport' | 'warranty' | 'vendors' | 'risks';

export const IntelligenceHubPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<TabId>('overview');

  // Emergency Finder
  const [finderQuery, setFinderQuery] = useState('');
  const [finderResult, setFinderResult] = useState<any>(null);

  // Digital Asset Passport
  const [passportId, setPassportId] = useState('');
  const [passportData, setPassportData] = useState<any>(null);
  const [passportErr, setPassportErr] = useState<string | null>(null);

  const loadOverview = async () => {
    setLoading(true);
    try {
      const res = await apiRequest<any>('/intelligence/overview');
      setData(res);
    } catch (err) {
      console.error('Failed to load intelligence hub:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadOverview();
  }, []);

  const handleEmergencySearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!finderQuery.trim()) return;
    try {
      const res = await apiRequest<any>(`/intelligence/emergency-finder?query=${encodeURIComponent(finderQuery.trim())}`);
      setFinderResult(res);
    } catch (err: any) {
      alert(err.message || 'Search failed');
    }
  };

  const handleLoadPassport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!passportId.trim()) return;
    setPassportErr(null);
    setPassportData(null);
    try {
      const res = await apiRequest<any>(`/intelligence/asset-passport/${encodeURIComponent(passportId.trim())}`);
      setPassportData(res);
    } catch (err: any) {
      setPassportErr(err.message || 'Asset not found');
    }
  };

  const s = data?.summary || {};

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="bg-white p-5 rounded-2xl border border-slate-200 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3">
        <div className="flex items-start gap-3">
          <div className="p-2.5 rounded-xl bg-cyan-950 border border-cyan-500/40 text-cyan-300">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-slate-900">Smart Intelligence Hub</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Real-data analytics: failure forecasting, replacement advisor, Digital Twin lab grid, emergency finder, Digital Asset Passport, vendor metrics &amp; compliance risks.
            </p>
          </div>
        </div>
        <button onClick={loadOverview} className="px-3 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-xl text-xs font-bold flex items-center gap-1.5">
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh Analytics</span>
        </button>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2.5">
        <div className="bg-white p-3 rounded-xl border border-slate-200"><span className="text-[10px] text-slate-500 block">Active Assets</span><strong className="text-lg text-slate-900">{s.total_active_assets ?? 0}</strong></div>
        <div className="bg-white p-3 rounded-xl border border-slate-200"><span className="text-[10px] text-slate-500 block">Labs</span><strong className="text-lg text-cyan-600">{s.total_labs ?? 0}</strong></div>
        <div className="bg-white p-3 rounded-xl border border-slate-200"><span className="text-[10px] text-rose-700 block">High Risk</span><strong className="text-lg text-rose-600">{s.high_risk_assets ?? 0}</strong></div>
        <div className="bg-white p-3 rounded-xl border border-slate-200"><span className="text-[10px] text-amber-700 block">Replace Review</span><strong className="text-lg text-amber-600">{s.replacement_candidates ?? 0}</strong></div>
        <div className="bg-white p-3 rounded-xl border border-slate-200"><span className="text-[10px] text-emerald-700 block">Warranty Claims</span><strong className="text-lg text-emerald-600">{s.active_warranty_claims ?? 0}</strong></div>
        <div className="bg-white p-3 rounded-xl border border-slate-200"><span className="text-[10px] text-indigo-700 block">Expiring (60d)</span><strong className="text-lg text-indigo-600">{s.expiring_warranties_60d ?? 0}</strong></div>
        <div className="bg-white p-3 rounded-xl border border-slate-200"><span className="text-[10px] text-slate-500 block">Duplicates</span><strong className="text-lg text-slate-700">{s.potential_duplicates ?? 0}</strong></div>
        <div className="bg-white p-3 rounded-xl border border-slate-200"><span className="text-[10px] text-rose-700 block">Reorder Alerts</span><strong className="text-lg text-rose-600">{s.reorder_alerts ?? 0}</strong></div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 text-xs font-semibold">
        {[
          { id: 'overview', label: 'Failure & Replacement AI' },
          { id: 'digital_twin', label: 'Digital Twin Lab Grid' },
          { id: 'emergency', label: 'Emergency Finder' },
          { id: 'passport', label: 'Digital Asset Passport' },
          { id: 'warranty', label: 'Warranty & Reorder' },
          { id: 'vendors', label: 'Vendors & Duplicates' },
          { id: 'risks', label: 'Compliance Risks' },
        ].map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id as TabId)}
            className={`px-3 py-2 rounded-xl transition ${tab === t.id ? 'bg-navy-900 text-white' : 'bg-white border border-slate-200 text-slate-700 hover:bg-slate-50'}`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {tab === 'overview' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-3">
            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5"><AlertTriangle className="h-4 w-4 text-rose-600" /> Predictive Failure Risk Ranking</h3>
            <div className="space-y-2 text-xs max-h-96 overflow-y-auto">
              {(data?.failure_risks || []).length === 0 ? (
                <div className="py-6 text-center text-slate-500">No elevated-risk assets detected from current defect logs.</div>
              ) : (data.failure_risks.map((x: any) => (
                <div key={x.asset_id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex justify-between items-center gap-2">
                  <div>
                    <div className="font-bold text-slate-900">{x.asset_code} — {x.name}</div>
                    <div className="text-[11px] text-slate-500">{x.lab_name} · Defects: {x.defect_count} · Repairs: ₹{x.repair_cost_inr}</div>
                  </div>
                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${x.risk_level === 'High' ? 'bg-rose-100 text-rose-800' : 'bg-amber-100 text-amber-800'}`}>
                    {x.risk_level} ({x.risk_score})
                  </span>
                </div>
              )))}
            </div>
          </div>

          <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-3">
            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5"><Repeat className="h-4 w-4 text-amber-600" /> Replacement &amp; Lifecycle Cost Advisor</h3>
            <div className="space-y-2 text-xs max-h-96 overflow-y-auto">
              {(data?.replacement_recommendations || []).length === 0 ? (
                <div className="py-6 text-center text-slate-500">No assets currently meet replacement review thresholds.</div>
              ) : (data.replacement_recommendations.map((x: any, idx: number) => (
                <div key={idx} className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                  <div className="font-bold text-slate-900">{x.asset_code} — {x.name}</div>
                  <div className="text-[11px] text-slate-600">{x.lab_name} · Purchase: ₹{x.purchase_cost_inr} · Repair Spend: ₹{x.total_repair_cost_inr}</div>
                  <div className="text-[11px] text-amber-800">{(x.reasons || []).join(' · ')}</div>
                </div>
              )))}
            </div>
          </div>
        </div>
      )}

      {tab === 'digital_twin' && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {(data?.lab_benchmarks || []).map((l: any) => (
            <div key={l.lab_id} className="bg-white p-5 rounded-2xl border border-slate-200 space-y-3 text-xs">
              <div className="flex justify-between items-start">
                <div>
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-cyan-50 text-cyan-800 border border-cyan-200">{l.lab_code}</span>
                  <h4 className="font-bold text-sm text-slate-900 mt-1 flex items-center gap-1"><Building2 className="h-4 w-4 text-cyan-600" /> {l.lab_name}</h4>
                </div>
                <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${l.health_percent >= 85 ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'}`}>
                  {l.health_percent}% Healthy
                </span>
              </div>
              <div className="grid grid-cols-3 gap-1.5 text-center">
                <div className="p-2 rounded-lg bg-slate-50 border"><span className="block text-[10px] text-slate-500">Assets</span><strong>{l.total_assets}</strong></div>
                <div className="p-2 rounded-lg bg-slate-50 border"><span className="block text-[10px] text-emerald-700">Working</span><strong className="text-emerald-600">{l.working_assets}</strong></div>
                <div className="p-2 rounded-lg bg-slate-50 border"><span className="block text-[10px] text-rose-700">Faulty</span><strong className="text-rose-600">{l.faulty_assets}</strong></div>
              </div>
              <div className="text-[11px] text-slate-600">
                Computer Sets: <strong>{l.computer_sets}/{l.max_equipment_capacity}</strong> · Seats: <strong>{l.available_seats}</strong> available of <strong>{l.usable_seats}</strong> usable
              </div>
              <div className="w-full bg-slate-200 h-2 rounded-full overflow-hidden">
                <div className={`h-full ${l.health_percent >= 85 ? 'bg-emerald-600' : 'bg-amber-500'}`} style={{ width: `${Math.min(100, l.health_percent)}%` }} />
              </div>
            </div>
          ))}
        </div>
      )}

      {tab === 'emergency' && (
        <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-4">
          <form onSubmit={handleEmergencySearch} className="flex flex-wrap gap-2 text-xs">
            <div className="relative flex-1 min-w-[220px]">
              <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                placeholder="Find working spare equipment across all labs (e.g., Mouse, Keyboard, Arduino, Monitor)..."
                value={finderQuery}
                onChange={(e) => setFinderQuery(e.target.value)}
                className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-xl"
              />
            </div>
            <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-xl font-bold">Find Available Now</button>
          </form>
          {finderResult && (
            <div className="space-y-2 text-xs">
              <div className="font-semibold text-slate-700">Found {finderResult.matches_found} working item(s) for &quot;{finderResult.query}&quot;</div>
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead><tr className="bg-slate-50 border-y border-slate-200 text-slate-600"><th className="py-2 px-3">Asset ID</th><th className="py-2 px-3">Name</th><th className="py-2 px-3">Laboratory</th><th className="py-2 px-3">Location</th></tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {(finderResult.items || []).map((it: any) => (
                      <tr key={it.asset_code}><td className="py-2 px-3 font-mono font-bold">{it.asset_code}</td><td className="py-2 px-3">{it.name}</td><td className="py-2 px-3">{it.lab_name}</td><td className="py-2 px-3">{it.location_in_lab}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {tab === 'passport' && (
        <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-4">
          <form onSubmit={handleLoadPassport} className="flex flex-wrap gap-2 text-xs">
            <input
              type="text"
              placeholder="Enter Asset ID (e.g., CS-001 or SMVITM-AIDS-LAB1-PC-01)..."
              value={passportId}
              onChange={(e) => setPassportId(e.target.value)}
              className="flex-1 min-w-[240px] px-3 py-2 border border-slate-300 rounded-xl font-mono"
            />
            <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-xl font-bold flex items-center gap-1"><FileBadge className="h-4 w-4" /> View Passport</button>
          </form>
          {passportErr && <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-semibold">{passportErr}</div>}
          {passportData && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
                <h4 className="font-bold text-sm text-slate-900">{passportData.asset.asset_code} — {passportData.asset.name}</h4>
                <div>Category: <strong>{passportData.asset.category}</strong></div>
                <div>Lab / Place: <strong>{passportData.asset.lab_name}</strong> ({passportData.asset.location_in_lab})</div>
                <div>Condition / Source: <strong>{passportData.asset.condition}</strong> / {passportData.asset.acquisition_source}</div>
                <div>Warranty: <strong>{passportData.asset.warranty_state}</strong> (Expiry: {passportData.asset.warranty_expiry})</div>
                <div>Purchase: {passportData.asset.purchase_date} · Cost: {passportData.asset.purchase_cost ? `₹${passportData.asset.purchase_cost}` : 'Not Recorded'}</div>
                <div>Defects: <strong>{passportData.asset.defect_count}</strong> · E-Waste: {passportData.asset.ewaste_status}</div>
              </div>
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                <h4 className="font-bold text-sm text-slate-900">Recorded Lifecycle Events</h4>
                <div>Fault Reports: <strong>{passportData.faults.length}</strong></div>
                <div>Movements / Service Handovers: <strong>{passportData.movements.length}</strong></div>
                <div>Component Swap Events: <strong>{passportData.component_events.length}</strong></div>
              </div>
            </div>
          )}
        </div>
      )}

      {tab === 'warranty' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-3 text-xs">
            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5"><PackageCheck className="h-4 w-4 text-emerald-600" /> Active Warranty Faults (Claim Before Paying!)</h3>
            {(data?.warranty_claims || []).length === 0 ? <div className="py-6 text-center text-slate-500">No faulty assets currently inside active warranty.</div> : (
              data.warranty_claims.map((w: any) => (
                <div key={w.asset_code} className="p-3 rounded-xl bg-emerald-50 border border-emerald-200">
                  <div className="font-bold text-emerald-900">{w.asset_code} — {w.name}</div>
                  <div className="text-[11px] text-emerald-800">Supplier: {w.supplier_name} · Expires: {w.warranty_expiry} ({w.days_remaining}d left)</div>
                </div>
              ))
            )}
          </div>
          <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-3 text-xs">
            <h3 className="text-sm font-bold text-slate-900">Dynamic Reorder Threshold Alerts</h3>
            {(data?.reorder_alerts || []).length === 0 ? <div className="py-6 text-center text-slate-500">All tracked bulk stock items are above reorder thresholds.</div> : (
              data.reorder_alerts.map((r: any, idx: number) => (
                <div key={idx} className="p-3 rounded-xl bg-amber-50 border border-amber-200">
                  <div className="font-bold text-amber-900">{r.item_name} ({r.lab_name})</div>
                  <div className="text-[11px] text-amber-800">Working: {r.working_quantity} / Threshold: {r.reorder_threshold} · Suggested Order: {r.suggested_order_qty} {r.has_open_po ? '(Open PO Exists)' : ''}</div>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {tab === 'vendors' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-3 text-xs">
            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5"><Truck className="h-4 w-4 text-indigo-600" /> Vendor / Supplier Performance</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead><tr className="bg-slate-50 border-y border-slate-200"><th className="py-2 px-3">Vendor</th><th className="py-2 px-3">Items</th><th className="py-2 px-3">Spend</th><th className="py-2 px-3">Defect %</th></tr></thead>
                <tbody className="divide-y divide-slate-100">
                  {(data?.vendors || []).map((v: any) => (
                    <tr key={v.vendor}><td className="py-2 px-3 font-semibold">{v.vendor}</td><td className="py-2 px-3">{v.assets_supplied}</td><td className="py-2 px-3">₹{v.total_spend_inr}</td><td className="py-2 px-3">{v.defect_rate_percent}%</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-3 text-xs">
            <h3 className="text-sm font-bold text-slate-900">Duplicate Serial Number Check</h3>
            {(data?.duplicates || []).length === 0 ? <div className="py-6 text-center text-slate-500">No duplicate serial numbers detected.</div> : (
              data.duplicates.map((d: any, idx: number) => (
                <div key={idx} className="p-3 rounded-xl bg-amber-50 border border-amber-200">
                  <div className="font-bold text-amber-900">Serial: {d.value}</div>
                  <div className="text-[11px] text-amber-800">{d.asset_a} &amp; {d.asset_b} ({d.name})</div>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {tab === 'risks' && (
        <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-3 text-xs">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5"><ShieldAlert className="h-4 w-4 text-rose-600" /> Automated Compliance Risk Detection</h3>
          {(data?.compliance_risks || []).length === 0 ? <div className="py-6 text-center text-slate-500">No active compliance risks flagged.</div> : (
            data.compliance_risks.map((r: any, idx: number) => (
              <div key={idx} className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex justify-between items-center">
                <div><strong>{r.type}</strong> — {r.target}<div className="text-[11px] text-slate-600">{r.detail}</div></div>
                <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${r.severity === 'High' ? 'bg-rose-100 text-rose-800' : 'bg-amber-100 text-amber-800'}`}>{r.severity}</span>
              </div>
            ))
          )}
        </div>
      )}

      {data?.data_notice && (
        <div className="text-[11px] text-slate-500 text-center">{data.data_notice}</div>
      )}
    </div>
  );
};
