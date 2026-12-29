import React, { useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../services/api';
import {
  Wifi,
  Activity,
  RefreshCw,
  Send,
  AlertTriangle,
  Plus,
} from 'lucide-react';
import { NetworkModeSelector } from '../components/network/NetworkModeSelector';
import { ComputerStatusTable } from '../components/network/ComputerStatusTable';
import { SecurityAlertPanel } from '../components/network/SecurityAlertPanel';
import { NetworkAuditHistory } from '../components/network/NetworkAuditHistory';

export const NetworkMonitorPage: React.FC = () => {
  const { user } = useAuth();
  const canManage = ['SERVER', 'ADMIN', 'HOD'].includes(user?.role || '');
  const canViewAudit = canManage || user?.role === 'PRINCIPAL';
  const [connTest, setConnTest] = useState<{ ok: boolean; status_label: string; message: string } | null>(null);
  const [testingConn, setTestingConn] = useState(false);

  const handleTestConnection = async () => {
    setTestingConn(true);
    try {
      const res = await apiRequest<any>('/network/test-connection', { method: 'POST' });
      setConnTest(res);
    } catch (err: any) {
      setConnTest({ ok: false, status_label: 'Error', message: err.message || 'Connection test failed.' });
    } finally {
      setTestingConn(false);
    }
  };

  const [data, setData] = useState<any>(null);
  const [labs, setLabs] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [connFilter, setConnFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [activeTab, setActiveTab] = useState<'overview' | 'alerts' | 'sessions' | 'audit'>('overview');

  // Demo Activity Tester (Admin/Server only)
  const [actDeviceCode, setActDeviceCode] = useState('WIFI-STU-01');
  const [actAccountEmail, setActAccountEmail] = useState('Unknown User');
  const [actAccountName, setActAccountName] = useState('Unknown User');
  const [actService, setActService] = useState('https://store.steampowered.com (Gaming Service)');
  const [actMsg, setActMsg] = useState<string | null>(null);

  // Staff Network Issue Report Form
  const [showIssueForm, setShowIssueForm] = useState(false);
  const [issueLabId, setIssueLabId] = useState('');
  const [issueDevice, setIssueDevice] = useState('');
  const [issueTitle, setIssueTitle] = useState('');
  const [issueDesc, setIssueDesc] = useState('');
  const [issueSeverity, setIssueSeverity] = useState('Medium');

  // Investigation Modal
  const [investigating, setInvestigating] = useState<any>(null);
  const [invStatus, setInvStatus] = useState('Resolved');
  const [invDecision, setInvDecision] = useState('Verified & Closed');
  const [invNotes, setInvNotes] = useState('');

  // Edit Device Modal
  const [editingDevice, setEditingDevice] = useState<any>(null);
  const [devName, setDevName] = useState('');
  const [devConnType, setDevConnType] = useState('Ethernet');
  const [devIp, setDevIp] = useState('');
  const [devMac, setDevMac] = useState('');
  const [devAp, setDevAp] = useState('');
  const [devAccId, setDevAccId] = useState('');
  const [devAccName, setDevAccName] = useState('');
  const [devPolicy, setDevPolicy] = useState('Compliant');

  const loadAll = async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (connFilter) qs.set('connection_type', connFilter);
      if (statusFilter) qs.set('status_filter', statusFilter);
      const url = `/network/overview${qs.toString() ? `?${qs.toString()}` : ''}`;
      const [ov, labList] = await Promise.all([
        apiRequest<any>(url),
        apiRequest<any[]>('/labs').catch(() => []),
      ]);
      setData(ov);
      setLabs(labList || []);
      if (!issueLabId && labList?.length) setIssueLabId(String(labList[0].id));
      if (canViewAudit) {
        const logs = await apiRequest<any[]>('/network/audit-logs?limit=100').catch(() => []);
        setAuditLogs(logs || []);
      }
    } catch (err) {
      console.error('Failed to load network monitor:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [connFilter, statusFilter]);

  const handleApplyMode = async (payload: {
    lab_id: number | null;
    mode: string;
    session_name: string;
    confirm_change: boolean;
  }) => {
    await apiRequest('/network/modes/apply', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    await loadAll();
  };

  const handleIngestActivity = async (e: React.FormEvent) => {
    e.preventDefault();
    setActMsg(null);
    try {
      const res = await apiRequest<any>('/network/ingest-activity', {
        method: 'POST',
        body: JSON.stringify({
          device_code: actDeviceCode.trim(),
          device_type: 'Wi-Fi Client',
          connection_type: 'Wi-Fi',
          ip_address: '10.10.20.145',
          account_identifier: actAccountEmail.trim() || 'Unknown User',
          account_name: actAccountName.trim() || 'Unknown User',
          account_role: 'Unverified',
          ap_or_switch_name: 'AP-EXAM-DEMO-01',
          bandwidth_mbps: 48.5,
          duration_minutes: 22,
          accessed_service_or_domain: actService.trim(),
        }),
      });
      if (res.violation_detected) {
        setActMsg(`Alert generated (${res.incident_code}) under ${res.network_mode} mode.`);
        window.dispatchEvent(
          new CustomEvent('smvitm-show-alert-toast', {
            detail: {
              id: Date.now(),
              title: `Network Policy Alert [${res.violation?.severity || 'High'}]: ${res.violation?.violation_category || 'Restricted Activity'}`,
              message: `Device ${res.device_code} (${res.violation?.account_name || actAccountName.trim() || 'Unknown User'}) accessed '${actService.trim()}' [${res.violation?.source_of_evidence || 'Demo / Manual Test'}].`,
              link: '/network',
              incident_code: res.incident_code,
              violation: res.violation,
              is_read: false,
              created_at: new Date().toISOString(),
            },
          })
        );
      } else {
        setActMsg(`No violation — activity logged cleanly (${res.policy_status}).`);
      }
      await loadAll();
    } catch (err: any) {
      setActMsg(`Error: ${err.message}`);
    }
  };

  const handleSubmitIssue = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!issueLabId || !issueTitle.trim() || !issueDesc.trim()) return;
    try {
      await apiRequest('/network/issues/report', {
        method: 'POST',
        body: JSON.stringify({
          lab_id: Number(issueLabId),
          device_code: issueDevice.trim() || undefined,
          title: issueTitle.trim(),
          description: issueDesc.trim(),
          severity: issueSeverity,
        }),
      });
      setShowIssueForm(false);
      setIssueTitle('');
      setIssueDesc('');
      setIssueDevice('');
      await loadAll();
    } catch (err: any) {
      alert(err.message || 'Failed to report issue');
    }
  };

  useEffect(() => {
    const onViewAlert = (ev: Event) => {
      const detail = (ev as CustomEvent).detail || {};
      setActiveTab('alerts');
      const incCode = detail.incident_code || detail.violation?.incident_code;
      const list: any[] = data?.violations || [];
      const found =
        detail.violation ||
        (incCode ? list.find((v) => v.incident_code === incCode) : null) ||
        list.find((v) => detail.message && v.detected_service_or_domain && detail.message.includes(v.detected_service_or_domain)) ||
        list[0];
      if (found) {
        setInvestigating(found);
        setInvStatus(found.investigation_status || 'Open Alert');
        setInvNotes(found.investigation_notes || '');
      }
    };
    window.addEventListener('smvitm-view-network-alert', onViewAlert);
    return () => window.removeEventListener('smvitm-view-network-alert', onViewAlert);
  }, [data?.violations]);

  const handleQuickIncidentAction = async (status: 'Acknowledged' | 'Resolved') => {
    if (!investigating) return;
    try {
      const noteText =
        invNotes.trim() ||
        (status === 'Acknowledged'
          ? 'Incident acknowledged by administrator for review.'
          : 'Incident resolved and verified.');
      await apiRequest(`/network/violations/${investigating.id}/investigate`, {
        method: 'POST',
        body: JSON.stringify({
          investigation_status: status,
          investigation_notes: noteText,
          resolution_decision: status === 'Resolved' ? 'Resolved via Network Monitor' : 'Acknowledged',
        }),
      });
      setInvestigating((prev: any) =>
        prev ? { ...prev, investigation_status: status, investigation_notes: noteText } : null
      );
      await loadAll();
    } catch (err: any) {
      alert(err.message || `Failed to mark incident as ${status}`);
    }
  };

  const handleSaveInvestigation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!investigating || !invNotes.trim()) return;
    try {
      await apiRequest(`/network/violations/${investigating.id}/investigate`, {
        method: 'POST',
        body: JSON.stringify({
          investigation_status: invStatus,
          investigation_notes: invNotes.trim(),
          resolution_decision: invDecision,
        }),
      });
      setInvestigating(null);
      setInvNotes('');
      await loadAll();
    } catch (err: any) {
      alert(err.message || 'Failed to update investigation');
    }
  };

  const summary = data?.summary || {};
  const policy = data?.policy_config || {};
  const integration = data?.integration_status || {};
  const devices: any[] = data?.devices || [];
  const violations: any[] = data?.violations || [];
  const activeSessions: any[] = data?.active_sessions || [];

  return (
    <div className="space-y-5">
      {/* Header Banner */}
      <div className="bg-white p-5 rounded-2xl border border-slate-200 flex flex-col lg:flex-row justify-between items-start lg:items-center gap-4">
        <div className="flex items-start space-x-3">
          <div className="p-2.5 bg-cyan-950 rounded-xl border border-cyan-500/40 text-cyan-300">
            <Wifi className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center flex-wrap gap-2">
              <h2 className="text-lg font-bold text-slate-900">
                Centralized Network Monitoring &amp; Access Control
              </h2>
              <span
                className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                  connTest?.ok && integration.adapter_mode === 'live_enforced'
                    ? 'bg-emerald-500/20 text-emerald-300 border-emerald-400/40'
                    : 'bg-amber-500/20 text-amber-300 border-amber-400/40'
                }`}
              >
                {connTest?.ok && integration.adapter_mode === 'live_enforced' ? 'Live' : 'Demo mode'}
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              {integration.display_name || 'Demonstration Mode (Software Only)'}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {canManage && (
            <button
              type="button"
              disabled={testingConn}
              onClick={handleTestConnection}
              className="px-3 py-2 bg-slate-800 hover:bg-slate-700 border border-slate-600 text-slate-100 rounded-xl text-xs font-semibold flex items-center gap-1"
            >
              <Activity className="h-3.5 w-3.5" />
              <span>{testingConn ? 'Testing...' : 'Test connection'}</span>
            </button>
          )}
          <button
            type="button"
            onClick={() => setShowIssueForm((v) => !v)}
            className="px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-800 rounded-xl text-xs font-semibold flex items-center gap-1"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Report Network Issue</span>
          </button>
          <button
            type="button"
            onClick={loadAll}
            className="px-3 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-xl text-xs font-semibold flex items-center gap-1"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Connection Test Feedback (only shown after clicking Test connection) */}
      {connTest && (
        <div
          className={`p-3 rounded-xl border text-xs flex items-center justify-between gap-2 ${
            connTest.ok
              ? 'bg-emerald-50 border-emerald-300 text-emerald-800'
              : 'bg-rose-50 border-rose-300 text-rose-800'
          }`}
        >
          <span>
            <strong>{connTest.status_label}:</strong> {connTest.message}
          </span>
          <button type="button" onClick={() => setConnTest(null)} className="text-xs font-bold opacity-80 hover:opacity-100">
            ✕
          </button>
        </div>
      )}

      {/* Report Network Issue Inline Form */}
      {showIssueForm && (
        <form onSubmit={handleSubmitIssue} className="bg-white p-4 rounded-2xl border border-slate-200 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 text-xs">
          <select value={issueLabId} onChange={(e) => setIssueLabId(e.target.value)} required className="px-2.5 py-2 border border-slate-300 rounded-xl bg-white">
            <option value="">Select Laboratory</option>
            {labs.map((l) => (
              <option key={l.id} value={String(l.id)}>{l.name}</option>
            ))}
          </select>
          <input type="text" placeholder="PC / Device Code (optional)" value={issueDevice} onChange={(e) => setIssueDevice(e.target.value)} className="px-2.5 py-2 border border-slate-300 rounded-xl" />
          <input type="text" required placeholder="Issue Title" value={issueTitle} onChange={(e) => setIssueTitle(e.target.value)} className="px-2.5 py-2 border border-slate-300 rounded-xl" />
          <input type="text" required placeholder="Description" value={issueDesc} onChange={(e) => setIssueDesc(e.target.value)} className="px-2.5 py-2 border border-slate-300 rounded-xl" />
          <div className="flex gap-2">
            <select value={issueSeverity} onChange={(e) => setIssueSeverity(e.target.value)} className="px-2 py-2 border border-slate-300 rounded-xl bg-white">
              <option>Low</option>
              <option>Medium</option>
              <option>High</option>
              <option>Critical</option>
            </select>
            <button type="submit" className="px-3 py-2 bg-navy-900 text-white rounded-xl font-bold flex-1">Submit</button>
          </div>
        </form>
      )}

      {/* Summary KPI Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2.5">
        <div className="bg-white p-3 rounded-xl border border-slate-200">
          <span className="text-[10px] text-slate-500 block">Registered PCs</span>
          <span className="text-lg font-bold text-slate-900">{summary.total_registered_devices ?? 0}</span>
        </div>
        <div className="bg-white p-3 rounded-xl border border-slate-200">
          <span className="text-[10px] text-emerald-700 block">Online</span>
          <span className="text-lg font-bold text-emerald-600">{summary.online_devices ?? 0}</span>
        </div>
        <div className="bg-white p-3 rounded-xl border border-slate-200">
          <span className="text-[10px] text-rose-700 block">Offline</span>
          <span className="text-lg font-bold text-rose-600">{summary.offline_devices ?? 0}</span>
        </div>
        <div className="bg-white p-3 rounded-xl border border-slate-200">
          <span className="text-[10px] text-slate-500 block">Unknown</span>
          <span className="text-lg font-bold text-slate-600">{summary.unknown_devices ?? 0}</span>
        </div>
        <div className="bg-white p-3 rounded-xl border border-slate-200">
          <span className="text-[10px] text-cyan-700 block">Wi-Fi Clients</span>
          <span className="text-lg font-bold text-cyan-600">{summary.wifi_connected_clients ?? 0}</span>
        </div>
        <div className="bg-white p-3 rounded-xl border border-slate-200">
          <span className="text-[10px] text-indigo-700 block">Auth Sessions</span>
          <span className="text-lg font-bold text-indigo-600">{summary.authenticated_users ?? 0}</span>
        </div>
        <div className="bg-white p-3 rounded-xl border border-slate-200">
          <span className="text-[10px] text-amber-700 block">Active Mode</span>
          <span className="text-xs font-bold text-amber-700 block mt-1">{summary.active_network_mode || 'NORMAL_LAB'}</span>
        </div>
        <div className="bg-white p-3 rounded-xl border border-slate-200">
          <span className="text-[10px] text-rose-700 block">Open Alerts</span>
          <span className="text-lg font-bold text-rose-600">{summary.open_policy_alerts ?? 0}</span>
        </div>
      </div>

      {/* 3-Mode Selector */}
      <NetworkModeSelector
        currentMode={policy.mode || 'NORMAL_LAB'}
        enforcementStatus={policy.enforcement_status || 'Simulated (Demo Mode)'}
        adapterMode={integration.adapter_mode || 'demonstration'}
        canManage={canManage}
        labs={labs}
        onApplyMode={handleApplyMode}
      />

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2 text-xs font-semibold">
        {[
          { id: 'overview', label: `Computers & Devices (${devices.length})` },
          { id: 'alerts', label: `Security Alerts (${violations.length})` },
          { id: 'sessions', label: `Active Sessions (${activeSessions.length})` },
          ...(canViewAudit ? [{ id: 'audit', label: `Audit History (${auditLogs.length})` }] : []),
        ].map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setActiveTab(t.id as any)}
            className={`px-3.5 py-2 rounded-xl transition ${
              activeTab === t.id
                ? 'bg-navy-900 text-white'
                : 'bg-white border border-slate-200 text-slate-700 hover:bg-slate-50'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {activeTab === 'overview' && (
        <div className="space-y-4">
          <ComputerStatusTable
            devices={devices}
            connFilter={connFilter}
            onChangeConnFilter={setConnFilter}
            statusFilter={statusFilter}
            onChangeStatusFilter={setStatusFilter}
            canEdit={canManage}
            onEditDevice={(d) => {
              setEditingDevice(d);
              setDevName(d.device_name || '');
              setDevConnType(d.connection_type || 'Ethernet');
              setDevIp(d.ip_address || '');
              setDevMac(d.mac_address || '');
              setDevAp(d.ap_or_switch_name || '');
              setDevAccId(d.account_identifier || 'Unknown User');
              setDevAccName(d.account_name || 'Unknown User');
              setDevPolicy(d.policy_status || 'Compliant');
            }}
          />
          {canManage && (
            <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-3">
              <h3 className="text-sm font-bold text-slate-900 flex items-center space-x-2">
                <Activity className="h-4 w-4 text-cyan-600" />
                <span>Log Activity Event / Policy Test (Demo Ingestion)</span>
              </h3>
              {actMsg && (
                <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-xs font-semibold text-slate-800">
                  {actMsg}
                </div>
              )}
              <form onSubmit={handleIngestActivity} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5 text-xs items-end">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Device ID</label>
                  <input type="text" required value={actDeviceCode} onChange={(e) => setActDeviceCode(e.target.value)} className="w-full px-2.5 py-2 border border-slate-300 rounded-xl font-mono" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">User Identifier</label>
                  <input type="text" value={actAccountEmail} onChange={(e) => setActAccountEmail(e.target.value)} className="w-full px-2.5 py-2 border border-slate-300 rounded-xl" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">User Name</label>
                  <input type="text" value={actAccountName} onChange={(e) => setActAccountName(e.target.value)} className="w-full px-2.5 py-2 border border-slate-300 rounded-xl" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Service / Domain</label>
                  <input type="text" required value={actService} onChange={(e) => setActService(e.target.value)} className="w-full px-2.5 py-2 border border-slate-300 rounded-xl" />
                </div>
                <button type="submit" className="px-3 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-xl font-bold flex items-center justify-center gap-1">
                  <Send className="h-3.5 w-3.5" />
                  <span>Check &amp; Log</span>
                </button>
              </form>
            </div>
          )}
        </div>
      )}

      {activeTab === 'alerts' && (
        <SecurityAlertPanel
          violations={violations}
          canInvestigate={canManage}
          onSelectInvestigate={(v) => {
            setInvestigating(v);
            setInvStatus('Resolved');
            setInvNotes('');
          }}
        />
      )}

      {activeTab === 'sessions' && (
        <div className="bg-white p-5 rounded-2xl border border-slate-200">
          <h3 className="text-sm font-bold text-slate-900 mb-3">Active Authentication Sessions</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr className="bg-slate-50 border-y border-slate-200 text-slate-600">
                  <th className="py-2 px-3">PC ID</th>
                  <th className="py-2 px-3">User</th>
                  <th className="py-2 px-3">Source</th>
                  <th className="py-2 px-3">Lab</th>
                  <th className="py-2 px-3">Login Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {activeSessions.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-6 text-center text-slate-500">
                      No active verified agent sessions yet. Unverified devices appear as &quot;Unknown User&quot;.
                    </td>
                  </tr>
                ) : (
                  activeSessions.map((s) => (
                    <tr key={s.id}>
                      <td className="py-2 px-3 font-mono font-bold">{s.device_code}</td>
                      <td className="py-2 px-3">{s.user_name} ({s.user_identifier})</td>
                      <td className="py-2 px-3">{s.auth_source}</td>
                      <td className="py-2 px-3">{s.lab_name}</td>
                      <td className="py-2 px-3">{s.login_at ? new Date(s.login_at).toLocaleString() : '—'}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {activeTab === 'audit' && canViewAudit && <NetworkAuditHistory logs={auditLogs} />}

      {/* Incident Details & Investigation Modal */}
      {investigating && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-xs flex items-center justify-center z-50 p-4">
          <form onSubmit={handleSaveInvestigation} className="bg-[#0b152a] text-slate-100 rounded-2xl border border-cyan-500/35 p-5 w-full max-w-lg space-y-4 text-xs shadow-2xl">
            <div className="flex items-start justify-between border-b border-slate-800 pb-3">
              <div>
                <h3 className="text-sm font-bold text-white">Incident Details: {investigating.incident_code}</h3>
                <p className="text-[11px] text-cyan-300 mt-0.5">{investigating.violation_category || 'Network Policy Alert'}</p>
              </div>
              <button
                type="button"
                onClick={() => setInvestigating(null)}
                className="text-slate-400 hover:text-white p-1 rounded-lg"
                aria-label="Close incident details"
              >
                ✕
              </button>
            </div>

            <div className="grid grid-cols-2 gap-2.5 bg-[#0f1d38] border border-slate-700/80 rounded-xl p-3">
              <div><span className="text-slate-400 block text-[10px]">Incident ID</span><strong className="font-mono text-white">{investigating.incident_code}</strong></div>
              <div><span className="text-slate-400 block text-[10px]">Device</span><strong className="font-mono text-white">{investigating.device_code}</strong></div>
              <div><span className="text-slate-400 block text-[10px]">User</span><strong className="text-white">{investigating.account_name || 'Unknown User'}</strong></div>
              <div><span className="text-slate-400 block text-[10px]">Severity</span><strong className="text-rose-300">{investigating.severity || 'High'}</strong></div>
              <div className="col-span-2"><span className="text-slate-400 block text-[10px]">Website / Domain</span><strong className="text-sky-300 break-all">{investigating.detected_service_or_domain}</strong></div>
              <div><span className="text-slate-400 block text-[10px]">Detected Time</span><strong className="text-slate-200">{investigating.detected_at ? new Date(investigating.detected_at).toLocaleString() : '—'}</strong></div>
              <div><span className="text-slate-400 block text-[10px]">Current Status</span><strong className={investigating.investigation_status === 'Resolved' ? 'text-emerald-400' : investigating.investigation_status === 'Acknowledged' ? 'text-amber-300' : 'text-rose-400'}>{investigating.investigation_status || 'Open Alert'}</strong></div>
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => handleQuickIncidentAction('Acknowledged')}
                className="flex-1 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold transition-colors"
              >
                Acknowledge
              </button>
              <button
                type="button"
                onClick={() => handleQuickIncidentAction('Resolved')}
                className="flex-1 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold transition-colors"
              >
                Resolve
              </button>
            </div>

            <div>
              <label className="block font-semibold text-slate-300 mb-1">Update Status</label>
              <select value={invStatus} onChange={(e) => setInvStatus(e.target.value)} className="w-full px-3 py-2 border border-slate-700 rounded-xl bg-[#0f1d38] text-white">
                <option value="Open Alert">Open Alert</option>
                <option value="Acknowledged">Acknowledged</option>
                <option value="Under Investigation">Under Investigation</option>
                <option value="Resolved">Resolved</option>
                <option value="Escalated">Escalated</option>
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-300 mb-1">Investigation Notes</label>
              <textarea required rows={2} value={invNotes} onChange={(e) => setInvNotes(e.target.value)} className="w-full px-3 py-2 border border-slate-700 rounded-xl bg-[#0f1d38] text-white" placeholder="Document findings..." />
            </div>
            <div className="flex justify-end gap-2 pt-1">
              <button type="button" onClick={() => setInvestigating(null)} className="px-3.5 py-2 rounded-xl border border-slate-600 bg-slate-800 text-slate-100 font-semibold">Close</button>
              <button type="submit" className="px-4 py-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold">Save Notes</button>
            </div>
          </form>
        </div>
      )}

      {/* Edit Registered Device Modal */}
      {editingDevice && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiRequest(`/network/devices/${editingDevice.id}`, {
                  method: 'PUT',
                  body: JSON.stringify({
                    device_name: devName.trim(),
                    connection_type: devConnType,
                    ip_address: devIp.trim(),
                    mac_address: devMac.trim(),
                    ap_or_switch_name: devAp.trim(),
                    account_identifier: devAccId.trim() || 'Unknown User',
                    account_name: devAccName.trim() || 'Unknown User',
                    policy_status: devPolicy,
                  }),
                });
                setEditingDevice(null);
                await loadAll();
              } catch (err: any) {
                alert(err.message || 'Failed to update device');
              }
            }}
            className="bg-white rounded-2xl border border-slate-200 p-5 w-full max-w-md space-y-2.5 text-xs"
          >
            <h3 className="text-sm font-bold text-slate-900">Edit Device ({editingDevice.device_code})</h3>
            <div className="grid grid-cols-2 gap-2">
              <div className="col-span-2">
                <label className="block font-semibold text-slate-700 mb-0.5">Device Name</label>
                <input required type="text" value={devName} onChange={(e) => setDevName(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-xl" />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-0.5">Connection</label>
                <select value={devConnType} onChange={(e) => setDevConnType(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-xl bg-white">
                  <option>Ethernet</option>
                  <option>Wi-Fi</option>
                </select>
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-0.5">IP Address</label>
                <input type="text" value={devIp} onChange={(e) => setDevIp(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-xl font-mono" />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-0.5">MAC Address</label>
                <input type="text" value={devMac} onChange={(e) => setDevMac(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-xl font-mono" />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-0.5">Switch / AP</label>
                <input type="text" value={devAp} onChange={(e) => setDevAp(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-xl" />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-0.5">Account ID</label>
                <input type="text" value={devAccId} onChange={(e) => setDevAccId(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-xl" />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-0.5">Account Name</label>
                <input type="text" value={devAccName} onChange={(e) => setDevAccName(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-xl" />
              </div>
              <div className="col-span-2">
                <label className="block font-semibold text-slate-700 mb-0.5">Policy Status</label>
                <select value={devPolicy} onChange={(e) => setDevPolicy(e.target.value)} className="w-full px-2.5 py-1.5 border border-slate-300 rounded-xl bg-white">
                  <option>Compliant</option>
                  <option>Violation Detected</option>
                  <option>Restricted</option>
                </select>
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditingDevice(null)} className="px-3 py-2 rounded-xl border border-slate-300">Cancel</button>
              <button type="submit" className="px-3 py-2 rounded-xl bg-navy-900 text-white font-bold">Save Changes</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
