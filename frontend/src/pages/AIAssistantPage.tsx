import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../services/api';
import {
  Bot,
  Sparkles,
  Send,
  Cpu,
  TrendingUp,
  ShieldAlert,
  HelpCircle,
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  RefreshCw,
  Box,
  Truck,
  Wrench,
  Layers,
  Database,
  ArrowRight,
  Info,
  Clock,
  ShieldCheck,
  Building,
  Copy,
  Check
} from 'lucide-react';

interface ChatMessage {
  sender: 'user' | 'assistant';
  text: string;
  sql_intent?: string;
  lab_context?: string;
  record_count?: number;
  results?: any[];
  labs?: string[];
  timestamp?: string;
  disclaimer?: string;
}

interface ReorderItem {
  item_id: number;
  item_name: string;
  category: string;
  lab_id: number;
  lab_name: string;
  current_stock: number;
  min_threshold: number;
  shortfall: number;
  outstanding_po_quantity: number;
  outstanding_po_ref?: string;
  suggested_action: 'REORDER_URGENT' | 'REORDER_RECOMMENDED' | 'ORDER_ALREADY_PLACED' | 'STOCK_HEALTHY';
  recommendation_type: string;
  explanation: string;
  safety_notice: string;
  last_evaluated_at: string;
}

interface ForecastItem {
  item_id: number;
  item_name: string;
  category: string;
  lab_id: number;
  lab_name: string;
  current_stock: number;
  min_threshold: number;
  historical_consumption_rate: number;
  forecast_quantity: number;
  forecast_horizon: string;
  data_sufficiency: string;
  model_used: string;
  limitations_notice: string;
  assumptions: string;
}

interface ModelStatus {
  fault_classifier: {
    status: string;
    model_version: string;
    algorithm: string;
    trained_at: string;
    is_synthetic_demonstration: boolean;
    test_accuracy: number;
    test_macro_f1: number;
    disclaimer: string;
  };
  assistant: {
    status: string;
    type: string;
    llm_provider: string;
    safety_controls: string[];
    disclaimer: string;
  };
  demand_forecasting: {
    status: string;
    algorithm: string;
    data_sufficiency: string;
    minimum_observations_needed: number;
    disclaimer: string;
  };
  reorder_engine: {
    status: string;
    algorithm: string;
    features: string[];
    safety_notice: string;
  };
  server_time: string;
}

const SAMPLE_QUERIES = [
  "How many working computers are in Laboratory 1?",
  "Which assets are currently under repair?",
  "Show all high-priority open faults.",
  "Which items are below their configured reorder levels?",
  "What repairs are waiting for instructor verification?",
  "Which purchase requests are awaiting my approval?",
  "What equipment was transferred between laboratories this month?",
  "Which assets have repeated fault reports?",
  "Summarize the current inventory of each laboratory.",
  "Which approved purchase requests have not been fully received?"
];

export const AIAssistantPage: React.FC = () => {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState<'assistant' | 'reorder' | 'forecast' | 'classifier' | 'failures' | 'repair-replace' | 'online-price' | 'models'>('assistant');

  // New AI Modules State (Points 5, 8, 9, 10)
  const [failureData, setFailureData] = useState<any>(null);
  const [healthData, setHealthData] = useState<any>(null);
  const [loadingFailures, setLoadingFailures] = useState(false);
  const [reminderMsg, setReminderMsg] = useState<string | null>(null);

  const [rrItemName, setRrItemName] = useState('Dell 24-inch IPS Monitor');
  const [rrRepairCost, setRrRepairCost] = useState<number>(4000);
  const [rrNewCost, setRrNewCost] = useState<number>(7000);
  const [rrPrevCost, setRrPrevCost] = useState<number>(0);
  const [rrAgeYears, setRrAgeYears] = useState<number>(2);
  const [rrLifespanYears, setRrLifespanYears] = useState<number>(5);
  const [rrFaultsCount, setRrFaultsCount] = useState<number>(0);
  const [rrResult, setRrResult] = useState<any>(null);
  const [rrLoading, setRrLoading] = useState(false);

  const [priceQuery, setPriceQuery] = useState('Dell 24 inch FHD Monitor');
  const [priceRepairCost, setPriceRepairCost] = useState<string>('4000');
  const [priceResult, setPriceResult] = useState<any>(null);
  const [priceLoading, setPriceLoading] = useState(false);
  const [fetchingListingIdx, setFetchingListingIdx] = useState<number | null>(null);
  const [listingStatusMsg, setListingStatusMsg] = useState<Record<number, string>>({});

  const handleFetchSingleListingPrice = async (idx: number, productUrl: string) => {
    setFetchingListingIdx(idx);
    setListingStatusMsg((prev) => ({ ...prev, [idx]: '' }));
    try {
      const res = await apiRequest<any>('/ai/fetch-listing-price', {
        method: 'POST',
        body: JSON.stringify({ product_url: productUrl }),
      });
      if (res?.price_inr != null) {
        setPriceResult((prev: any) => {
          if (!prev?.listings) return prev;
          const updated = prev.listings.map((it: any, i: number) =>
            i === idx ? { ...it, price_inr: res.price_inr, is_live_verified: true } : it
          );
          const priced = updated.filter((r: any) => r.price_inr != null);
          const cheapest = priced.length
            ? priced.reduce((a: any, b: any) => (a.price_inr <= b.price_inr ? a : b))
            : prev.cheapest_option;
          return { ...prev, listings: updated, cheapest_option: cheapest, verified_priced_count: priced.length };
        });
      } else {
        setListingStatusMsg((prev) => ({
          ...prev,
          [idx]: res?.message || 'Blocked by platform — click View to check price.',
        }));
        window.open(productUrl, '_blank', 'noopener,noreferrer');
      }
    } catch (err: any) {
      setListingStatusMsg((prev) => ({ ...prev, [idx]: err.message || 'Could not fetch price.' }));
    } finally {
      setFetchingListingIdx(null);
    }
  };
  
  // Model status state
  const [modelStatus, setModelStatus] = useState<ModelStatus | null>(null);
  const [loadingStatus, setLoadingStatus] = useState(false);

  // Assistant Chat state
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      sender: 'assistant',
      text: 'Welcome to the SMVITM Smart Inventory Assistant. I am grounded in live, authorized database records. Ask me about equipment status, pending repairs, transfer workflows, low-stock items, or purchase requisitions.',
      labs: ['Computer Laboratory 1', 'Computer Laboratory 2']
    }
  ]);
  const [inputQuery, setInputQuery] = useState('');
  const [isQuerying, setIsQuerying] = useState(false);
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null);

  // Reorder Recommendations state
  const [reorderLabFilter, setReorderLabFilter] = useState<number | 'ALL'>('ALL');
  const [recommendations, setRecommendations] = useState<ReorderItem[]>([]);
  const [loadingReorder, setLoadingReorder] = useState(false);

  // Demand Forecast state
  const [forecastLab, setForecastLab] = useState<number>(1);
  const [forecasts, setForecasts] = useState<ForecastItem[]>([]);
  const [loadingForecast, setLoadingForecast] = useState(false);

  // Fault Classifier Sandbox state
  const [testText, setTestText] = useState('CPU cooling fan failed on workstation 02 and burning smell observed from switchboard');
  const [classificationResult, setClassificationResult] = useState<any>(null);
  const [classifying, setClassifying] = useState(false);

  useEffect(() => {
    loadModelStatus();
    loadReorderRecommendations();
    loadForecast(forecastLab);
  }, []);

  const loadModelStatus = async () => {
    try {
      setLoadingStatus(true);
      const data = await apiRequest<ModelStatus>('/ai/status');
      setModelStatus(data);
    } catch (err) {
      console.error('Failed to load AI model status:', err);
    } finally {
      setLoadingStatus(false);
    }
  };

  const loadFailureAndHealthAnalysis = async () => {
    setLoadingFailures(true);
    setReminderMsg(null);
    try {
      const [failRes, healthRes] = await Promise.all([
        apiRequest<any>('/ai/failure-analysis'),
        apiRequest<any>('/ai/asset-health-analysis'),
      ]);
      setFailureData(failRes);
      setHealthData(healthRes);
    } catch (err) {
      console.error('Failed to load AI failure/health analysis:', err);
    } finally {
      setLoadingFailures(false);
    }
  };

  const handleDispatchReminders = async () => {
    try {
      const res = await apiRequest<any>('/ai/send-health-reminders', { method: 'POST' });
      setReminderMsg(`Checked warranties & lifespans: dispatched ${res.reminders_dispatched} reminder(s) via notifications & email.`);
      await loadFailureAndHealthAnalysis();
    } catch (err: any) {
      setReminderMsg(`Reminder dispatch note: ${err.message}`);
    }
  };

  const handleRunRepairVsReplace = async (e: React.FormEvent) => {
    e.preventDefault();
    setRrLoading(true);
    try {
      const res = await apiRequest<any>('/ai/repair-vs-replace', {
        method: 'POST',
        body: JSON.stringify({
          item_name: rrItemName.trim(),
          estimated_repair_cost: Number(rrRepairCost),
          new_equipment_cost: Number(rrNewCost),
          previous_repair_expenses: Number(rrPrevCost),
          age_years: Number(rrAgeYears),
          expected_lifespan_years: Number(rrLifespanYears),
          recurring_faults_count: Number(rrFaultsCount),
        }),
      });
      setRrResult(res);
    } catch (err: any) {
      alert(err.message || 'Analysis failed');
    } finally {
      setRrLoading(false);
    }
  };

  const handleRunOnlinePriceSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!priceQuery.trim()) return;
    setPriceLoading(true);
    try {
      const res = await apiRequest<any>('/ai/online-price-compare', {
        method: 'POST',
        body: JSON.stringify({
          query: priceQuery.trim(),
          repair_cost_estimate: priceRepairCost !== '' ? Number(priceRepairCost) : undefined,
        }),
      });
      setPriceResult(res);
    } catch (err: any) {
      alert(err.message || 'Price search failed');
    } finally {
      setPriceLoading(false);
    }
  };

  const loadReorderRecommendations = async (labId?: number) => {
    try {
      setLoadingReorder(true);
      const url = labId ? `/ai/recommendations?lab_id=${labId}` : '/ai/recommendations';
      const data = await apiRequest<ReorderItem[]>(url);
      setRecommendations(data);
    } catch (err) {
      console.error('Failed to load reorder recommendations:', err);
    } finally {
      setLoadingReorder(false);
    }
  };

  const loadForecast = async (labId: number) => {
    try {
      setLoadingForecast(true);
      const data = await apiRequest<ForecastItem[]>(`/ai/forecast?lab_id=${labId}`);
      setForecasts(data);
    } catch (err) {
      console.error('Failed to load demand forecast:', err);
    } finally {
      setLoadingForecast(false);
    }
  };

  const handleSendQuery = async (queryText?: string) => {
    const q = (queryText || inputQuery).trim();
    if (!q) return;

    setMessages(prev => [...prev, { sender: 'user', text: q }]);
    setInputQuery('');
    setIsQuerying(true);

    try {
      const data = await apiRequest<{
        query: string;
        answer: string;
        sql_intent: string;
        lab_context: string;
        record_count: number;
        results?: any[];
        authorized_labs: string[];
        timestamp: string;
        disclaimer: string;
      }>('/ai/assistant', {
        method: 'POST',
        body: JSON.stringify({ query: q })
      });

      setMessages(prev => [
        ...prev,
        {
          sender: 'assistant',
          text: data.answer,
          sql_intent: data.sql_intent,
          lab_context: data.lab_context,
          record_count: data.record_count,
          results: data.results,
          labs: data.authorized_labs,
          timestamp: data.timestamp,
          disclaimer: data.disclaimer
        }
      ]);
    } catch (err: any) {
      setMessages(prev => [
        ...prev,
        {
          sender: 'assistant',
          text: `Query processing halted: ${err.message || 'Server error'}. Please check your permissions or network connection.`
        }
      ]);
    } finally {
      setIsQuerying(false);
    }
  };

  const handleRunClassification = async (customText?: string) => {
    const textToClassify = customText || testText;
    if (!textToClassify.trim()) return;

    setClassifying(true);
    try {
      const data = await apiRequest<any>('/ai/classify', {
        method: 'POST',
        body: JSON.stringify({ description: textToClassify })
      });
      setClassificationResult(data);
    } catch (err: any) {
      console.error('Classification error:', err);
    } finally {
      setClassifying(false);
    }
  };

  const copyToClipboard = (text: string, index: number) => {
    navigator.clipboard.writeText(text);
    setCopiedIndex(index);
    setTimeout(() => setCopiedIndex(null), 2000);
  };

  return (
    <div className="space-y-6">
      
      {/* Top Header Banner */}
      <div className="bg-gradient-to-r from-navy-900 via-navy-800 to-navy-900 rounded-2xl p-6 text-white shadow-lg border border-navy-700 flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
        <div>
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight">
            AI Assistant
          </h2>
        </div>
      </div>

      {/* Navigation Tabs (Simplified: 3 Clean Tabs, No Sideways Scroll) */}
      <div className="flex flex-wrap gap-2 border-b border-slate-700/60 pb-2 text-sm font-semibold">
        <button
          onClick={() => setActiveTab('assistant')}
          className={`flex items-center space-x-2 px-4 py-2.5 rounded-xl transition ${
            activeTab === 'assistant'
              ? 'bg-blue-500 text-white shadow'
              : 'text-slate-300 hover:text-white hover:bg-slate-800/70'
          }`}
        >
          <Bot className="h-4 w-4" />
          <span>Smart Assistant</span>
        </button>

        <button
          onClick={() => {
            setActiveTab('reorder');
            const labVal = reorderLabFilter === 'ALL' ? undefined : reorderLabFilter;
            loadReorderRecommendations(labVal);
            loadForecast(labVal || 1);
          }}
          className={`flex items-center space-x-2 px-4 py-2.5 rounded-xl transition ${
            activeTab === 'reorder'
              ? 'bg-blue-500 text-white shadow'
              : 'text-slate-300 hover:text-white hover:bg-slate-800/70'
          }`}
        >
          <TrendingUp className="h-4 w-4" />
          <span>Reorder Recommendations</span>
        </button>

        <button
          onClick={() => {
            setActiveTab('repair-replace');
            loadFailureAndHealthAnalysis();
          }}
          className={`flex items-center space-x-2 px-4 py-2.5 rounded-xl transition ${
            activeTab === 'repair-replace'
              ? 'bg-blue-500 text-white shadow'
              : 'text-slate-300 hover:text-white hover:bg-slate-800/70'
          }`}
        >
          <Wrench className="h-4 w-4" />
          <span>Repair vs Replace</span>
        </button>

        <button
          onClick={() => {
            setActiveTab('models');
            loadModelStatus();
          }}
          className={`flex items-center space-x-2 px-4 py-2.5 rounded-xl transition ${
            activeTab === 'models'
              ? 'bg-navy-900 text-white shadow'
              : 'text-slate-600 hover:text-navy-900 hover:bg-slate-100'
          }`}
        >
          <Database className="h-4 w-4" />
          <span>Model Registry & Health</span>
        </button>
      </div>

      {/* ========================================================================= */}
      {/* TAB 1: SMART INVENTORY ASSISTANT */}
      {/* ========================================================================= */}
      {activeTab === 'assistant' && (
        <div className="space-y-4">
          
          {/* Quick Query Suggestion Chips */}
          <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-700 uppercase tracking-wide flex items-center">
                <Sparkles className="h-3.5 w-3.5 text-cyan-600 mr-1.5" />
                Authorized Grounded Queries (Click to Run)
              </span>
              <span className="text-[11px] text-slate-500">
                100% Grounded in Live SQLite/PostgreSQL Database
              </span>
            </div>
            <div className="flex flex-wrap gap-2">
              {SAMPLE_QUERIES.map((q, idx) => (
                <button
                  key={idx}
                  onClick={() => handleSendQuery(q)}
                  className="text-xs bg-slate-50 hover:bg-cyan-50 hover:text-cyan-900 text-slate-700 px-3 py-1.5 rounded-lg border border-slate-200 hover:border-cyan-300 transition text-left"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>

          {/* Chat Stream Window */}
          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden flex flex-col h-[520px]">
            
            <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-4">
              {messages.map((m, idx) => (
                <div
                  key={idx}
                  className={`flex ${m.sender === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`max-w-2xl rounded-2xl p-4 text-xs sm:text-sm ${
                      m.sender === 'user'
                        ? 'bg-navy-900 text-white shadow'
                        : 'bg-slate-50 text-slate-800 border border-slate-200 shadow-sm'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-2">
                      <div className="flex items-center space-x-1.5 font-bold text-xs">
                        {m.sender === 'assistant' ? (
                          <>
                            <Bot className="h-4 w-4 text-cyan-600" />
                            <span>SMVITM Inventory Assistant</span>
                          </>
                        ) : (
                          <span>You ({user?.full_name})</span>
                        )}
                      </div>
                      {m.sender === 'assistant' && (
                        <button
                          onClick={() => copyToClipboard(m.text, idx)}
                          className="text-slate-400 hover:text-navy-900 transition p-1"
                          title="Copy Answer"
                        >
                          {copiedIndex === idx ? (
                            <Check className="h-3.5 w-3.5 text-emerald-600" />
                          ) : (
                            <Copy className="h-3.5 w-3.5" />
                          )}
                        </button>
                      )}
                    </div>

                    {/* Markdown Body */}
                    <div className="whitespace-pre-line leading-relaxed">{m.text}</div>

                    {/* Structured Results Table if returned */}
                    {m.results && m.results.length > 0 && (
                      <div className="mt-3 border-t border-slate-200 pt-3">
                        <div className="text-[11px] font-bold text-slate-600 uppercase mb-1.5">
                          Matching Database Records ({m.results.length})
                        </div>
                        <div className="overflow-x-auto max-h-48 rounded-lg border border-slate-200">
                          <table className="min-w-full divide-y divide-slate-200 text-left text-[11px]">
                            <thead className="bg-slate-100 font-semibold text-slate-700">
                              <tr>
                                <th className="px-2.5 py-1.5">Identifier</th>
                                <th className="px-2.5 py-1.5">Item / Subject</th>
                                <th className="px-2.5 py-1.5">Status / Details</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100 bg-white">
                              {m.results.slice(0, 10).map((r, rIdx) => (
                                <tr key={rIdx} className="hover:bg-slate-50">
                                  <td className="px-2.5 py-1.5 font-mono text-cyan-800 font-semibold">
                                    {r.asset_id || r.report_number || r.request_number || r.item_name || `#${r.id}`}
                                  </td>
                                  <td className="px-2.5 py-1.5 text-slate-800 font-medium">
                                    {r.name || r.title || r.item_name || `Lab ${r.lab_id}`}
                                  </td>
                                  <td className="px-2.5 py-1.5 text-slate-600">
                                    {r.status || (r.deficit ? `Shortfall: ${r.deficit}` : `Working: ${r.working_assets || 0}`)}
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    )}

                    {/* Footnote Disclaimers */}
                    {m.disclaimer && (
                      <div className="mt-2 text-[10px] text-slate-400 italic">
                        {m.disclaimer}
                      </div>
                    )}
                  </div>
                </div>
              ))}

              {isQuerying && (
                <div className="flex justify-start">
                  <div className="bg-slate-50 border border-slate-200 rounded-2xl p-4 text-xs flex items-center space-x-2 text-slate-600">
                    <RefreshCw className="h-4 w-4 animate-spin text-cyan-600" />
                    <span>Querying verified database records with server-side RBAC filter...</span>
                  </div>
                </div>
              )}
            </div>

            {/* Input Bar */}
            <div className="p-3 sm:p-4 bg-slate-50 border-t border-slate-200">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  handleSendQuery();
                }}
                className="flex items-center space-x-2"
              >
                <input
                  type="text"
                  value={inputQuery}
                  onChange={(e) => setInputQuery(e.target.value)}
                  placeholder="Ask a question about equipment, repairs, transfers, or purchase orders..."
                  className="flex-1 bg-white border border-slate-300 rounded-xl px-4 py-2.5 text-xs sm:text-sm focus:outline-none focus:ring-2 focus:ring-navy-900"
                />
                <button
                  type="submit"
                  disabled={isQuerying || !inputQuery.trim()}
                  className="bg-navy-900 hover:bg-navy-800 disabled:opacity-50 text-white px-5 py-2.5 rounded-xl text-xs sm:text-sm font-semibold transition flex items-center space-x-1.5 shadow"
                >
                  <Send className="h-4 w-4" />
                  <span className="hidden sm:inline">Ask Assistant</span>
                </button>
              </form>
            </div>

          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 2: COMBINED REORDER RECOMMENDATIONS & DEMAND FORECASTING              */}
      {/* ========================================================================= */}
      {activeTab === 'reorder' && (
        <div className="space-y-4">
          {/* Filter Bar */}
          <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
            <div className="flex items-center space-x-2 text-xs">
              <span className="font-semibold text-slate-700">Filter by Laboratory:</span>
              <select
                value={reorderLabFilter}
                onChange={(e) => {
                  const val = e.target.value === 'ALL' ? 'ALL' : Number(e.target.value);
                  setReorderLabFilter(val);
                  loadReorderRecommendations(val === 'ALL' ? undefined : val);
                  loadForecast(val === 'ALL' ? 1 : val);
                }}
                className="border border-slate-300 rounded-lg px-3 py-1.5 text-xs bg-white focus:outline-none focus:ring-1 focus:ring-navy-900"
              >
                <option value="ALL">All Authorized Labs</option>
                <option value="1">Computer Laboratory 1</option>
                <option value="2">Computer Laboratory 2</option>
              </select>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setActiveTab('online-price')}
                className="text-xs bg-slate-800 hover:bg-slate-700 border border-slate-600 text-slate-100 px-3 py-1.5 rounded-lg font-semibold transition"
              >
                Check price
              </button>
              <button
                onClick={() => {
                  const labVal = reorderLabFilter === 'ALL' ? undefined : reorderLabFilter;
                  loadReorderRecommendations(labVal);
                  loadForecast(labVal || 1);
                }}
                className="text-xs bg-slate-100 hover:bg-slate-200 text-slate-700 px-3 py-1.5 rounded-lg flex items-center space-x-1 font-semibold transition"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${(loadingReorder || loadingForecast) ? 'animate-spin' : ''}`} />
                <span>Refresh</span>
              </button>
            </div>
          </div>

          {/* Combined Reorder & Demand Forecast Table */}
          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                <thead className="bg-slate-50 font-bold text-slate-700 uppercase tracking-wide">
                  <tr>
                    <th className="px-4 py-3">Item</th>
                    <th className="px-4 py-3">Laboratory</th>
                    <th className="px-4 py-3">Stock / Min</th>
                    <th className="px-4 py-3">Open PO</th>
                    <th className="px-4 py-3">Projected Demand</th>
                    <th className="px-4 py-3">Action</th>
                    <th className="px-4 py-3">Remarks</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {loadingReorder || loadingForecast ? (
                    <tr>
                      <td colSpan={7} className="text-center py-10 text-slate-500">
                        <div className="flex items-center justify-center space-x-2">
                          <RefreshCw className="h-4 w-4 animate-spin text-navy-900" />
                          <span>Loading reorder &amp; demand forecast data...</span>
                        </div>
                      </td>
                    </tr>
                  ) : recommendations.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="text-center py-10 text-slate-500">
                        No consumable items found for the selected laboratory.
                      </td>
                    </tr>
                  ) : (
                    recommendations.map((rec) => {
                      const fc = forecasts.find(
                        (f) => f.item_id === rec.item_id || f.item_name.toLowerCase() === rec.item_name.toLowerCase()
                      );

                      let badgeColor = 'bg-slate-100 text-slate-700';
                      let badgeIcon = CheckCircle2;
                      if (rec.suggested_action === 'REORDER_URGENT') {
                        badgeColor = 'bg-rose-100 text-rose-800 border-rose-200';
                        badgeIcon = AlertTriangle;
                      } else if (rec.suggested_action === 'ORDER_ALREADY_PLACED') {
                        badgeColor = 'bg-blue-100 text-blue-800 border-blue-200';
                        badgeIcon = Truck;
                      } else if (rec.suggested_action === 'REORDER_RECOMMENDED') {
                        badgeColor = 'bg-amber-100 text-amber-800 border-amber-200';
                        badgeIcon = AlertCircle;
                      } else if (rec.suggested_action === 'STOCK_HEALTHY') {
                        badgeColor = 'bg-emerald-100 text-emerald-800 border-emerald-200';
                        badgeIcon = CheckCircle2;
                      }
                      const ActionIcon = badgeIcon;

                      const remarkParts = [
                        rec.explanation,
                        fc ? `Forecast: ${fc.forecast_quantity} units (${fc.forecast_horizon}).` : '',
                      ].filter(Boolean);

                      return (
                        <tr key={rec.item_id} className="hover:bg-slate-50/80 transition">
                          <td className="px-4 py-3">
                            <div className="font-bold text-navy-900">{rec.item_name}</div>
                            <div className="text-[11px] text-slate-500">{rec.category}</div>
                          </td>
                          <td className="px-4 py-3 text-slate-700 font-medium">{rec.lab_name}</td>
                          <td className="px-4 py-3">
                            <div className="font-semibold text-slate-800">
                              {rec.current_stock} / {rec.min_threshold}
                            </div>
                            {rec.shortfall > 0 ? (
                              <span className="text-[10px] text-rose-600 font-bold">Deficit: {rec.shortfall}</span>
                            ) : (
                              <span className="text-[10px] text-emerald-600 font-bold">OK</span>
                            )}
                          </td>
                          <td className="px-4 py-3">
                            {rec.outstanding_po_quantity > 0 ? (
                              <span className="font-semibold text-blue-700">
                                {rec.outstanding_po_quantity} in transit
                              </span>
                            ) : (
                              <span className="text-[11px] text-slate-400">None</span>
                            )}
                          </td>
                          <td className="px-4 py-3 font-bold text-cyan-800">
                            {fc ? `${fc.forecast_quantity} units` : '—'}
                          </td>
                          <td className="px-4 py-3">
                            <span className={`inline-flex items-center space-x-1 px-2.5 py-1 rounded-full text-[10px] font-bold border whitespace-nowrap ${badgeColor}`}>
                              <ActionIcon className="h-3 w-3" />
                              <span>{rec.suggested_action.replace(/_/g, ' ')}</span>
                            </span>
                          </td>
                          <td className="px-4 py-3 text-slate-600 text-xs leading-relaxed max-w-md">
                            {remarkParts.join(' ')}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 4: FAULT CLASSIFIER SANDBOX */}
      {/* ========================================================================= */}
      {activeTab === 'classifier' && (
        <div className="space-y-4">
          
          <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
            <div>
              <h3 className="font-bold text-base text-navy-900">
                Scikit-Learn TF-IDF + Logistic Regression Classifier Sandbox
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Test the machine-learning fault classifier with arbitrary fault text. Inspect category prediction, probability scores, technician routing, and uncertainty thresholding.
              </p>
            </div>

            {/* Quick Test Presets */}
            <div className="flex flex-wrap gap-2 text-xs">
              <span className="text-slate-400 text-xs self-center font-semibold">Quick Presets:</span>
              <button
                onClick={() => {
                  const t = "Sparks and burning smell noticed from wall socket switchboard near row 2 computer workbench";
                  setTestText(t);
                  handleRunClassification(t);
                }}
                className="bg-slate-100 hover:bg-slate-200 text-slate-700 px-2.5 py-1 rounded-lg transition"
              >
                Electrical Sparking
              </button>
              <button
                onClick={() => {
                  const t = "Dell 24 inch LCD monitor display has vertical colored distortion lines running across the screen";
                  setTestText(t);
                  handleRunClassification(t);
                }}
                className="bg-slate-100 hover:bg-slate-200 text-slate-700 px-2.5 py-1 rounded-lg transition"
              >
                Monitor Distortion
              </button>
              <button
                onClick={() => {
                  const t = "Ethernet cable RJ45 connector locking tab snapped off and network disconnects continuously";
                  setTestText(t);
                  handleRunClassification(t);
                }}
                className="bg-slate-100 hover:bg-slate-200 text-slate-700 px-2.5 py-1 rounded-lg transition"
              >
                Network RJ45
              </button>
              <button
                onClick={() => {
                  const t = "Ergonomic rolling lab chair castor wheel broken off and base is tilted dangerously";
                  setTestText(t);
                  handleRunClassification(t);
                }}
                className="bg-slate-100 hover:bg-slate-200 text-slate-700 px-2.5 py-1 rounded-lg transition"
              >
                Chair Broken
              </button>
              <button
                onClick={() => {
                  const t = "Students are having tea and samosas at the campus canteen";
                  setTestText(t);
                  handleRunClassification(t);
                }}
                className="bg-rose-50 hover:bg-rose-100 text-rose-800 px-2.5 py-1 rounded-lg border border-rose-200 transition"
              >
                Out-of-Distribution Query
              </button>
            </div>

            {/* Input Box */}
            <div className="space-y-2">
              <textarea
                value={testText}
                onChange={(e) => setTestText(e.target.value)}
                rows={3}
                placeholder="Enter equipment fault description..."
                className="w-full bg-slate-50 border border-slate-300 rounded-xl p-3 text-xs sm:text-sm focus:outline-none focus:ring-2 focus:ring-navy-900"
              />

              <button
                onClick={() => handleRunClassification()}
                disabled={classifying || !testText.trim()}
                className="bg-navy-900 hover:bg-navy-800 disabled:opacity-50 text-white px-5 py-2.5 rounded-xl text-xs font-semibold transition flex items-center space-x-2 shadow"
              >
                <Sparkles className="h-4 w-4 text-cyan-400" />
                <span>{classifying ? 'Running ML Inference...' : 'Predict Category & Route Technician'}</span>
              </button>
            </div>

            {/* Inference Result Box */}
            {classificationResult && (
              <div className="bg-slate-50 rounded-2xl border border-slate-200 p-5 space-y-4 animate-fade-in">
                <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2">
                  <div className="flex items-center space-x-2">
                    <span className="text-xs text-slate-500 font-semibold uppercase">Prediction:</span>
                    <span className="text-sm font-bold text-navy-900 bg-white px-3 py-1 rounded-xl border border-slate-200 shadow-sm">
                      {classificationResult.category}
                    </span>
                    {classificationResult.needs_manual_review && (
                      <span className="text-[10px] bg-rose-100 text-rose-800 px-2.5 py-1 rounded-full font-bold border border-rose-200">
                        Needs Manual Review
                      </span>
                    )}
                  </div>

                  <div className="text-xs text-slate-500">
                    Model: <span className="font-mono font-bold text-slate-700">{classificationResult.model_version}</span>
                  </div>
                </div>

                {/* Confidence Bar */}
                <div className="space-y-1">
                  <div className="flex justify-between text-xs font-semibold">
                    <span className="text-slate-600">Model Confidence Score:</span>
                    <span className="text-navy-900">{Math.round(classificationResult.confidence * 100)}%</span>
                  </div>
                  <div className="w-full bg-slate-200 rounded-full h-2 overflow-hidden">
                    <div
                      className={`h-2 rounded-full transition-all duration-500 ${
                        classificationResult.confidence >= 0.70
                          ? 'bg-emerald-500'
                          : classificationResult.confidence >= 0.40
                          ? 'bg-amber-500'
                          : 'bg-rose-500'
                      }`}
                      style={{ width: `${Math.round(classificationResult.confidence * 100)}%` }}
                    ></div>
                  </div>
                </div>

                {/* Detailed Attributes */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 text-xs">
                  <div className="bg-white p-3 rounded-xl border border-slate-200">
                    <span className="text-[10px] text-slate-400 uppercase font-semibold">Suggested Priority</span>
                    <div className="font-bold text-slate-800 mt-0.5">{classificationResult.suggested_priority}</div>
                  </div>
                  <div className="bg-white p-3 rounded-xl border border-slate-200">
                    <span className="text-[10px] text-slate-400 uppercase font-semibold">Recommended Technician</span>
                    <div className="font-bold text-slate-800 mt-0.5">{classificationResult.recommended_technician}</div>
                  </div>
                </div>

                {/* Top Probability Distribution */}
                {classificationResult.top_probabilities && Object.keys(classificationResult.top_probabilities).length > 0 && (
                  <div className="text-xs space-y-1 pt-1">
                    <div className="text-[11px] font-bold text-slate-600 uppercase">Top Class Probabilities:</div>
                    <div className="flex flex-wrap gap-2">
                      {Object.entries(classificationResult.top_probabilities).map(([cat, prob]: any) => (
                        <span key={cat} className="bg-white px-2.5 py-1 rounded-lg border border-slate-200 text-[11px] font-medium text-slate-700">
                          {cat}: <strong className="text-navy-900">{Math.round(prob * 100)}%</strong>
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {/* Safety Warning */}
                <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 text-[11px] text-amber-800 flex items-start space-x-2">
                  <ShieldAlert className="h-4 w-4 text-amber-700 flex-shrink-0 mt-0.5" />
                  <p>{classificationResult.safety_disclaimer}</p>
                </div>
              </div>
            )}
          </div>

        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 5: MODEL REGISTRY & SYSTEM HEALTH */}
      {/* ========================================================================= */}
      {activeTab === 'models' && (
        <div className="space-y-4">
          
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            
            {/* Fault Classifier Card */}
            <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-3">
              <div className="flex justify-between items-start">
                <div>
                  <h4 className="font-bold text-navy-900">Fault Category Classifier</h4>
                  <div className="text-xs text-slate-500">Supervised Text Classifier</div>
                </div>
                <span className="bg-emerald-100 text-emerald-800 text-[10px] px-2.5 py-0.5 rounded-full font-bold border border-emerald-200">
                  {modelStatus?.fault_classifier.status || 'AVAILABLE'}
                </span>
              </div>

              <div className="space-y-1.5 text-xs text-slate-700 pt-2 border-t border-slate-100">
                <div><strong>Algorithm:</strong> {modelStatus?.fault_classifier.algorithm}</div>
                <div><strong>Model Version:</strong> {modelStatus?.fault_classifier.model_version}</div>
                <div><strong>Training Corpus:</strong> 160 Balanced Demonstration Samples</div>
                <div><strong>Cross-Val Accuracy:</strong> 93.1% on Full Corpus</div>
                <div><strong>Dataset Source:</strong> Synthetic Demonstration (Explicitly Disclosed)</div>
              </div>

              <div className="p-3 bg-slate-50 rounded-xl text-[10px] text-slate-500 italic">
                {modelStatus?.fault_classifier.disclaimer}
              </div>
            </div>

            {/* Smart Assistant Card */}
            <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-3">
              <div className="flex justify-between items-start">
                <div>
                  <h4 className="font-bold text-navy-900">Smart Inventory Assistant</h4>
                  <div className="text-xs text-slate-500">Deterministic Database Engine</div>
                </div>
                <span className="bg-emerald-100 text-emerald-800 text-[10px] px-2.5 py-0.5 rounded-full font-bold border border-emerald-200">
                  {modelStatus?.assistant.status || 'AVAILABLE'}
                </span>
              </div>

              <div className="space-y-1.5 text-xs text-slate-700 pt-2 border-t border-slate-100">
                <div><strong>Architecture:</strong> Deterministic Pattern Interpretation + Grounded Queries</div>
                <div><strong>Database Safety:</strong> Zero Arbitrary Model-Generated SQL Execution</div>
                <div><strong>Access Control:</strong> Server-Side Lab & Role Scoping</div>
                <div><strong>Supported Queries:</strong> 10 Core Academic Inventory Questions</div>
              </div>

              <div className="p-3 bg-slate-50 rounded-xl text-[10px] text-slate-500 italic">
                {modelStatus?.assistant.disclaimer}
              </div>
            </div>

            {/* Demand Forecasting Card */}
            <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-3">
              <div className="flex justify-between items-start">
                <div>
                  <h4 className="font-bold text-navy-900">Demand Forecasting Engine</h4>
                  <div className="text-xs text-slate-500">Chronological Depletion Tracker</div>
                </div>
                <span className="bg-amber-100 text-amber-800 text-[10px] px-2.5 py-0.5 rounded-full font-bold border border-amber-200">
                  {modelStatus?.demand_forecasting.status || 'NEEDS MORE DATA'}
                </span>
              </div>

              <div className="space-y-1.5 text-xs text-slate-700 pt-2 border-t border-slate-100">
                <div><strong>Algorithm:</strong> Moving Average Baseline + Reorder Deficit</div>
                <div><strong>Sufficiency Status:</strong> {modelStatus?.demand_forecasting.data_sufficiency}</div>
                <div><strong>Horizon:</strong> 30-Day / 60-Day Semester Projection</div>
                <div><strong>Target Items:</strong> Consumable Cables, Keyboards, Mice, Chairs</div>
              </div>

              <div className="p-3 bg-slate-50 rounded-xl text-[10px] text-slate-500 italic">
                {modelStatus?.demand_forecasting.disclaimer}
              </div>
            </div>

            {/* Reorder Recommendation Engine Card */}
            <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-3">
              <div className="flex justify-between items-start">
                <div>
                  <h4 className="font-bold text-navy-900">Reorder Decision Support</h4>
                  <div className="text-xs text-slate-500">Explainable Safety-Stock Rule Engine</div>
                </div>
                <span className="bg-emerald-100 text-emerald-800 text-[10px] px-2.5 py-0.5 rounded-full font-bold border border-emerald-200">
                  {modelStatus?.reorder_engine.status || 'AVAILABLE'}
                </span>
              </div>

              <div className="space-y-1.5 text-xs text-slate-700 pt-2 border-t border-slate-100">
                <div><strong>Features:</strong> Active Purchase Order Deduplication</div>
                <div><strong>Guards:</strong> Anti-Duplicate Requisitions for In-Transit Stock</div>
                <div><strong>Explainability:</strong> Natural Language Deficit Rationale</div>
                <div><strong>Human Review:</strong> Required for All Requisitions</div>
              </div>

              <div className="p-3 bg-slate-50 rounded-xl text-[10px] text-slate-500 italic">
                {modelStatus?.reorder_engine.safety_notice}
              </div>
            </div>

          </div>

        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 6: AI EQUIPMENT FAILURE & LIFESPAN HEALTH ANALYSIS (Points 5 & 8) */}
      {/* ========================================================================= */}
      {activeTab === 'failures' && (
        <div className="space-y-5">
          <div className="bg-white p-5 rounded-2xl border border-slate-200 flex flex-wrap justify-between items-center gap-3">
            <div>
              <h3 className="text-base font-bold text-navy-900">AI Equipment Failure, Warranty &amp; Lifespan Health Analysis</h3>
              <p className="text-xs text-slate-500 mt-0.5">
                {failureData?.plain_english_summary || 'Analyzes repeat failures, repair expenses, expiring warranties & end-of-lifespan hardware.'}
              </p>
            </div>
            {['ADMIN', 'SERVER', 'HOD'].includes(user?.role || '') && (
              <button
                onClick={handleDispatchReminders}
                className="px-4 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-xl text-xs font-bold"
              >
                Send Warranty &amp; Lifespan Reminders
              </button>
            )}
          </div>

          {reminderMsg && (
            <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-xl text-xs font-semibold text-emerald-800">
              {reminderMsg}
            </div>
          )}

          {loadingFailures ? (
            <div className="p-10 text-center text-xs text-slate-500">Analyzing equipment defect &amp; lifespan history...</div>
          ) : (
            <>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="bg-white p-4 rounded-2xl border border-slate-200 space-y-2">
                  <h4 className="font-bold text-sm text-navy-900">Warranties Expiring Within 30 Days ({healthData?.expiring_warranties_count ?? 0})</h4>
                  {(healthData?.expiring_warranties || []).length === 0 ? (
                    <div className="text-xs text-slate-500">No active warranties expiring within the next 30 days.</div>
                  ) : (
                    (healthData?.expiring_warranties || []).map((w: any) => (
                      <div key={w.id} className="p-2.5 bg-slate-50 rounded-xl border border-slate-200 text-xs">
                        <div className="font-bold text-navy-900">{w.asset_id} — {w.name} ({w.days_remaining}d left)</div>
                        <div className="text-[11px] text-slate-600">{w.suggestion}</div>
                      </div>
                    ))
                  )}
                </div>

                <div className="bg-white p-4 rounded-2xl border border-slate-200 space-y-2">
                  <h4 className="font-bold text-sm text-navy-900">End-of-Lifespan Hardware Alerts ({healthData?.end_of_lifespan_count ?? 0})</h4>
                  {(healthData?.end_of_lifespan_alerts || []).length === 0 ? (
                    <div className="text-xs text-slate-500">No assets have reached 80%+ of their expected lifespan yet.</div>
                  ) : (
                    (healthData?.end_of_lifespan_alerts || []).map((a: any) => (
                      <div key={a.id} className="p-2.5 bg-slate-50 rounded-xl border border-slate-200 text-xs">
                        <div className="font-bold text-rose-700">{a.asset_id} — {a.name} ({a.lifespan_used_percent}% used)</div>
                        <div className="text-[11px] text-slate-600">{a.ai_suggestion} &bull; Defects: {a.defect_count}</div>
                      </div>
                    ))
                  )}
                </div>
              </div>

              <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-3">
                <h4 className="font-bold text-sm text-navy-900">Repeatedly Damaged &amp; High-Repair-Cost Equipment</h4>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="border-b border-slate-200">
                        <th className="py-2 px-3">Asset ID &amp; Name</th>
                        <th className="py-2 px-3">Lab &amp; Category</th>
                        <th className="py-2 px-3 text-center">Defects</th>
                        <th className="py-2 px-3 text-right">Repair Spend (₹)</th>
                        <th className="py-2 px-3">Warranty / Lifespan</th>
                        <th className="py-2 px-3">AI Recommendation</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {(failureData?.frequent_failure_assets || []).map((f: any) => (
                        <tr key={f.id}>
                          <td className="py-2 px-3">
                            <div className="font-mono font-bold text-cyan-700">{f.asset_id}</div>
                            <div className="font-semibold text-slate-900">{f.name}</div>
                          </td>
                          <td className="py-2 px-3 text-[11px] text-slate-600">{f.lab_name} &bull; {f.category}</td>
                          <td className="py-2 px-3 text-center font-bold text-rose-700">{f.defect_count}</td>
                          <td className="py-2 px-3 text-right font-bold">₹{(f.previous_repair_expenses || 0).toLocaleString()}</td>
                          <td className="py-2 px-3 text-[11px]">
                            <div>Warranty: {f.warranty_status}</div>
                            <div>{f.remaining_lifespan_years != null ? `Rem Life: ${f.remaining_lifespan_years}y` : 'Lifespan N/R'}</div>
                          </td>
                          <td className="py-2 px-3 text-[11px] max-w-xs">
                            <div className="font-bold text-amber-700">{f.risk_level}</div>
                            <div className="text-slate-600">{f.ai_recommendation}</div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 7: AI REPAIR VS REPLACE ADVISOR (Redesigned Clean Dark Layout)        */}
      {/* ========================================================================= */}
      {activeTab === 'repair-replace' && (() => {
        const repairVal = Math.max(0, Number(rrRepairCost) || 0);
        const newVal = Math.max(0, Number(rrNewCost) || 0);
        const prevVal = Math.max(0, Number(rrPrevCost) || 0);
        const totalRepair = repairVal + prevVal;
        const limit65 = Math.round(newVal * 0.65);
        const ageVal = Math.max(0, Number(rrAgeYears) || 0);
        const lifeVal = Math.max(0.5, Number(rrLifespanYears) || 1);
        const remLife = Math.max(0, Number((lifeVal - ageVal).toFixed(1)));
        const faultsVal = Math.max(0, Number(rrFaultsCount) || 0);

        const spendConcern = newVal > 0 ? totalRepair >= limit65 : repairVal > 0;
        const lifeConcern = remLife <= 1;
        const faultConcern = faultsVal >= 3;
        const concernCount = [spendConcern, lifeConcern, faultConcern].filter(Boolean).length;

        const apiRec = String(rrResult?.recommendation || '').toLowerCase();
        const isReplace = apiRec
          ? apiRec.includes('replace') || apiRec.includes('new') || apiRec.includes('buy')
          : (spendConcern || faultConcern || concernCount >= 2);

        const mainReason = spendConcern
          ? 'total repair spend.'
          : faultConcern
          ? 'repeated faults.'
          : lifeConcern
          ? 'low remaining lifespan.'
          : 'repair cost is within safe limits.';

        const maxBar = Math.max(repairVal, prevVal, totalRepair, newVal, 1);
        const pct = (v: number) => `${Math.min(100, Math.round((v / maxBar) * 100))}%`;
        const inr = (v: number) => `₹${v.toLocaleString('en-IN')}`;
        const inputCls =
          'w-full px-3.5 py-2.5 bg-[#0f172a] border border-slate-700 rounded-lg text-slate-100 text-sm focus:outline-none focus:border-sky-400 [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none';

        return (
          <div className="bg-[#091120] p-6 rounded-2xl border border-slate-800 space-y-5 text-slate-100">
            <div>
              <h3 className="text-xl font-bold text-white tracking-tight">AI Repair vs. Replace Decision Advisor</h3>
              <p className="text-xs text-slate-400 mt-1">
                Enter the equipment details, then analyze.
              </p>
            </div>

            <form
              onSubmit={handleRunRepairVsReplace}
              className="bg-[#0d1629] p-5 rounded-xl border border-slate-700/70 grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs"
            >
              <div className="sm:col-span-3">
                <label className="block font-medium text-slate-300 mb-1.5">Equipment name</label>
                <input
                  type="text"
                  required
                  value={rrItemName}
                  onChange={(e) => setRrItemName(e.target.value)}
                  className={inputCls}
                />
              </div>
              <div>
                <label className="block font-medium text-slate-300 mb-1.5">Estimated repair cost (₹)</label>
                <input
                  type="text"
                  inputMode="numeric"
                  required
                  value={rrRepairCost}
                  onChange={(e) => setRrRepairCost(Number(e.target.value.replace(/[^\d.]/g, '')) || 0)}
                  className={inputCls}
                />
              </div>
              <div>
                <label className="block font-medium text-slate-300 mb-1.5">New equipment cost (₹)</label>
                <input
                  type="text"
                  inputMode="numeric"
                  required
                  value={rrNewCost}
                  onChange={(e) => setRrNewCost(Number(e.target.value.replace(/[^\d.]/g, '')) || 0)}
                  className={inputCls}
                />
              </div>
              <div>
                <label className="block font-medium text-slate-300 mb-1.5">Previous repair expenses (₹)</label>
                <input
                  type="text"
                  inputMode="numeric"
                  value={rrPrevCost}
                  onChange={(e) => setRrPrevCost(Number(e.target.value.replace(/[^\d.]/g, '')) || 0)}
                  className={inputCls}
                />
              </div>
              <div>
                <label className="block font-medium text-slate-300 mb-1.5">Equipment age (years)</label>
                <input
                  type="text"
                  inputMode="decimal"
                  value={rrAgeYears}
                  onChange={(e) => setRrAgeYears(Number(e.target.value.replace(/[^\d.]/g, '')) || 0)}
                  className={inputCls}
                />
              </div>
              <div>
                <label className="block font-medium text-slate-300 mb-1.5">Expected lifespan (years)</label>
                <input
                  type="text"
                  inputMode="decimal"
                  value={rrLifespanYears}
                  onChange={(e) => setRrLifespanYears(Number(e.target.value.replace(/[^\d.]/g, '')) || 0)}
                  className={inputCls}
                />
              </div>
              <div>
                <label className="block font-medium text-slate-300 mb-1.5">Recurring fault count</label>
                <input
                  type="text"
                  inputMode="numeric"
                  value={rrFaultsCount}
                  onChange={(e) => setRrFaultsCount(Number(e.target.value.replace(/[^\d]/g, '')) || 0)}
                  className={inputCls}
                />
              </div>
              <div className="sm:col-span-3 pt-1 flex flex-wrap gap-2">
                <button
                  type="submit"
                  disabled={rrLoading}
                  className="flex-1 py-2.5 bg-blue-500 hover:bg-blue-400 disabled:opacity-60 text-white rounded-lg text-sm font-semibold transition-colors"
                >
                  {rrLoading ? 'Analyzing...' : 'Analyze repair vs replace'}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setPriceQuery(rrItemName);
                    setPriceRepairCost(String(rrRepairCost));
                    setActiveTab('online-price');
                  }}
                  className="px-4 py-2.5 bg-slate-800 hover:bg-slate-700 border border-slate-600 text-slate-100 rounded-lg text-xs font-semibold transition-colors"
                >
                  Check price
                </button>
                <button
                  type="button"
                  onClick={() => {
                    loadFailureAndHealthAnalysis();
                    setActiveTab('failures');
                  }}
                  className="px-4 py-2.5 bg-slate-800 hover:bg-slate-700 border border-slate-600 text-slate-100 rounded-lg text-xs font-semibold transition-colors"
                >
                  Failure &amp; Lifespan
                </button>
              </div>
            </form>

            {rrResult && (
              <div className="space-y-4">
                {/* Recommendation Summary Card */}
                <div
                  className={`p-5 rounded-xl border border-slate-700/70 bg-[#0d1629] border-l-4 ${
                    isReplace ? 'border-l-rose-400' : 'border-l-emerald-400'
                  }`}
                >
                  <div className="text-xs text-slate-300">Recommendation for {rrItemName || 'Equipment'}</div>
                  <div
                    className={`text-2xl font-extrabold mt-1 ${
                      isReplace ? 'text-rose-400' : 'text-emerald-400'
                    }`}
                  >
                    {isReplace ? 'Replace it' : 'Repair it'}
                  </div>
                  <div className="text-xs text-slate-300 mt-1">Main reason: {mainReason}</div>
                </div>

                {/* Cost Comparison Card */}
                <div className="p-5 rounded-xl border border-slate-700/70 bg-[#0d1629] space-y-4">
                  <h4 className="text-sm font-bold text-white">Cost comparison</h4>

                  <div className="space-y-1.5">
                    <div className="text-xs text-slate-200 font-semibold">This repair {inr(repairVal)}</div>
                    <div className="w-full h-2.5 bg-slate-800 rounded-full overflow-hidden">
                      <div className="h-full bg-amber-400 rounded-full transition-all" style={{ width: pct(repairVal) }} />
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <div className="text-xs text-slate-200 font-semibold">Past repairs {inr(prevVal)}</div>
                    <div className="w-full h-2.5 bg-slate-800 rounded-full overflow-hidden">
                      <div className="h-full bg-slate-300 rounded-full transition-all" style={{ width: pct(prevVal) }} />
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <div className="text-xs text-slate-200 font-semibold">Total repair spend {inr(totalRepair)}</div>
                    <div className="w-full h-2.5 bg-slate-800 rounded-full overflow-hidden">
                      <div className="h-full bg-rose-400 rounded-full transition-all" style={{ width: pct(totalRepair) }} />
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <div className="text-xs text-slate-200 font-semibold">New unit {inr(newVal)}</div>
                    <div className="w-full h-2.5 bg-slate-800 rounded-full overflow-hidden">
                      <div className="h-full bg-blue-500 rounded-full transition-all" style={{ width: pct(newVal) }} />
                    </div>
                  </div>
                </div>

                {/* What Was Checked Card */}
                <div className="p-5 rounded-xl border border-slate-700/70 bg-[#0d1629] space-y-3">
                  <h4 className="text-sm font-bold text-white">What was checked</h4>

                  <div className="flex items-start justify-between py-2 border-b border-slate-800 text-xs">
                    <div>
                      <div className="font-semibold text-slate-100">Total repair spend</div>
                      <div className="text-slate-400 mt-0.5">
                        {inr(totalRepair)} against a limit of {inr(limit65)} (65% of new)
                      </div>
                    </div>
                    <span className={`font-bold ${spendConcern ? 'text-rose-400' : 'text-emerald-400'}`}>
                      {spendConcern ? '× Concern' : '✓ OK'}
                    </span>
                  </div>

                  <div className="flex items-start justify-between py-2 border-b border-slate-800 text-xs">
                    <div>
                      <div className="font-semibold text-slate-100">Remaining life</div>
                      <div className="text-slate-400 mt-0.5">
                        {remLife} of {lifeVal} years
                      </div>
                    </div>
                    <span className={`font-bold ${lifeConcern ? 'text-rose-400' : 'text-emerald-400'}`}>
                      {lifeConcern ? '× Concern' : '✓ OK'}
                    </span>
                  </div>

                  <div className="flex items-start justify-between pt-2 text-xs">
                    <div>
                      <div className="font-semibold text-slate-100">Repeat faults</div>
                      <div className="text-slate-400 mt-0.5">
                        {faultsVal} recorded (concern at 3 or more)
                      </div>
                    </div>
                    <span className={`font-bold ${faultConcern ? 'text-rose-400' : 'text-emerald-400'}`}>
                      {faultConcern ? '× Concern' : '✓ OK'}
                    </span>
                  </div>
                </div>

                {/* Next Steps Card */}
                <div className="p-5 rounded-xl border border-slate-700/70 bg-[#0d1629] space-y-2.5 text-xs">
                  <h4 className="text-sm font-bold text-white">Next steps</h4>
                  <ul className="list-disc pl-5 space-y-1.5 text-slate-300">
                    {isReplace ? (
                      <>
                        <li>Get a quotation for a new unit.</li>
                        <li>Send this summary for approval.</li>
                        <li>Check warranty, resale or e-waste disposal for the old unit.</li>
                      </>
                    ) : (
                      <>
                        <li>Check active warranty or guarantee before paying for service.</li>
                        <li>Approve the repair quotation and log the updated cost.</li>
                        <li>Monitor future faults—3rd defect triggers E-Waste review.</li>
                      </>
                    )}
                  </ul>
                  <p className="text-slate-400 pt-2">
                    Final decision remains with the authorized HOD, Principal or Store In-charge.
                  </p>
                </div>
              </div>
            )}
          </div>
        );
      })()}

      {/* ========================================================================= */}
      {/* TAB 8: ONLINE PURCHASING & VERIFIABLE PRICE COMPARISON (Point 10) */}
      {/* ========================================================================= */}
      {activeTab === 'online-price' && (
        <div className="bg-white p-6 rounded-2xl border border-slate-200 space-y-5">
          <div>
            <h3 className="text-base font-bold text-navy-900">AI-Assisted Online Replacement Purchasing &amp; Price Lookup (₹)</h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Searches live Amazon India &amp; Flipkart product listings in INR and compares against repair cost (never fabricates fake prices).
            </p>
          </div>
          <form onSubmit={handleRunOnlinePriceSearch} className="grid grid-cols-1 sm:grid-cols-4 gap-3 text-xs items-end">
            <div className="sm:col-span-2">
              <label className="block font-semibold text-slate-700 mb-1">Replacement Product Query *</label>
              <input type="text" required value={priceQuery} onChange={(e) => setPriceQuery(e.target.value)} placeholder="e.g. Logitech B100 Optical Mouse or Dell 24 Monitor" className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Current Repair Cost (₹, Optional)</label>
              <input type="number" min="0" value={priceRepairCost} onChange={(e) => setPriceRepairCost(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-xl" />
            </div>
            <button type="submit" disabled={priceLoading} className="px-4 py-2 bg-navy-900 hover:bg-navy-800 text-white rounded-xl font-bold">
              {priceLoading ? 'Searching Live...' : 'Compare Online Prices'}
            </button>
          </form>

          {priceResult && (
            <div className="space-y-4 text-xs">
              <div className="p-3.5 bg-slate-50 border border-slate-200 rounded-xl space-y-1.5">
                <div className="flex flex-wrap justify-between items-center gap-2">
                  <span className="font-bold text-navy-900">Last Price-Check: {new Date(priceResult.last_checked_at).toLocaleString()}</span>
                  {priceResult.cheapest_option && (
                    <span className="px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-bold">
                      Cheapest Verified: ₹{priceResult.cheapest_option.price_inr.toLocaleString()} ({priceResult.cheapest_option.source_platform})
                    </span>
                  )}
                </div>
                <p className="text-slate-700">{priceResult.comparison_summary}</p>
                <div className="flex flex-wrap gap-2 pt-1">
                  {(priceResult.direct_search_links || []).map((lnk: any) => (
                    <a
                      key={lnk.platform}
                      href={lnk.search_url}
                      target="_blank"
                      rel="noreferrer"
                      className="px-3 py-1 bg-cyan-950 text-cyan-300 border border-cyan-500/40 rounded-lg font-semibold hover:underline"
                    >
                      Open {lnk.platform} Search &rarr;
                    </a>
                  ))}
                </div>
              </div>

              {priceResult.listings && priceResult.listings.length > 0 && (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-slate-200">
                        <th className="py-2 px-3">Platform &amp; Mfr</th>
                        <th className="py-2 px-3">Product &amp; Specs</th>
                        <th className="py-2 px-3 text-right">Verified Price (₹)</th>
                        <th className="py-2 px-3 text-right">Link</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {priceResult.listings.map((item: any, idx: number) => (
                        <tr key={idx}>
                          <td className="py-2 px-3 font-semibold">{item.source_platform}<div className="text-[10px] text-slate-500">{item.manufacturer}</div></td>
                          <td className="py-2 px-3 max-w-md"><div className="font-bold">{item.product_name}</div><div className="text-[10px] text-slate-500">{item.specs_summary}</div></td>
                          <td className="py-2 px-3 text-right font-bold text-emerald-700">
                            {item.price_inr != null ? (
                              <span>₹{Number(item.price_inr).toLocaleString('en-IN')}</span>
                            ) : (
                              <div className="inline-flex flex-col items-end gap-0.5">
                                <button
                                  type="button"
                                  disabled={fetchingListingIdx === idx}
                                  onClick={() => handleFetchSingleListingPrice(idx, item.product_url)}
                                  className="text-sky-600 hover:text-sky-500 font-semibold underline cursor-pointer disabled:opacity-60"
                                >
                                  {fetchingListingIdx === idx ? 'Checking...' : 'See listing'}
                                </button>
                                {listingStatusMsg[idx] && (
                                  <span className="text-[10px] font-normal text-amber-600 max-w-[180px] text-right">
                                    {listingStatusMsg[idx]}
                                  </span>
                                )}
                              </div>
                            )}
                          </td>
                          <td className="py-2 px-3 text-right"><a href={item.product_url} target="_blank" rel="noreferrer" className="text-cyan-700 font-semibold hover:underline">View</a></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      )}

    </div>
  );
};
