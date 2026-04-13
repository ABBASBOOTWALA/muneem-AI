import { useEffect, useState } from "react";
import { Play, Plus } from "lucide-react";
import api from "../api/client";
import type { DataSource, GeneratedReport, ReportConfig } from "../types";

export default function ReportsPage() {
  const [configs, setConfigs] = useState<ReportConfig[]>([]);
  const [dataSources, setDataSources] = useState<DataSource[]>([]);
  const [selectedConfig, setSelectedConfig] = useState<ReportConfig | null>(null);
  const [reports, setReports] = useState<GeneratedReport[]>([]);
  const [selectedReport, setSelectedReport] = useState<GeneratedReport | null>(null);
  const [generating, setGenerating] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ name: "", modules: ["sales_summary"], data_source_ids: [] as string[] });
  const [loading, setLoading] = useState(true);

  const allModules = [
    { id: "sales_summary", label: "Sales Summary" },
    { id: "orders_fulfillment", label: "Orders & Fulfillment" },
    { id: "inventory_alerts", label: "Inventory Alerts" },
    { id: "payments_receivables", label: "Payments & Receivables" },
    { id: "expenses_payables", label: "Expenses & Payables" },
    { id: "cash_flow", label: "Cash Flow" },
    { id: "tax_compliance", label: "Tax & Compliance" },
    { id: "custom_kpis", label: "Custom KPIs" },
  ];

  useEffect(() => {
    Promise.all([
      api.get("/report-configs").then((r) => setConfigs(r.data)),
      api.get("/data-sources").then((r) => setDataSources(r.data)),
    ]).finally(() => setLoading(false));
  }, []);

  const selectConfig = async (c: ReportConfig) => {
    setSelectedConfig(c);
    setSelectedReport(null);
    const { data } = await api.get(`/report-configs/${c.id}/reports`);
    setReports(data);
  };

  const generateReport = async () => {
    if (!selectedConfig) return;
    setGenerating(true);
    try {
      const { data } = await api.post(`/report-configs/${selectedConfig.id}/generate`, {});
      setReports((prev) => [data, ...prev]);
      setSelectedReport(data);
    } catch (err: any) {
      alert(err.response?.data?.error?.message || "Generation failed");
    } finally {
      setGenerating(false);
    }
  };

  const createConfig = async () => {
    if (!form.name || form.data_source_ids.length === 0) { alert("Name and at least one data source required"); return; }
    const { data } = await api.post("/report-configs", form);
    setConfigs((p) => [data, ...p]);
    setShowCreate(false);
    setForm({ name: "", modules: ["sales_summary"], data_source_ids: [] });
    selectConfig(data);
  };

  const toggleModule = (id: string) => {
    setForm((p) => ({
      ...p,
      modules: p.modules.includes(id) ? p.modules.filter((m) => m !== id) : [...p.modules, id],
    }));
  };

  const toggleDS = (id: string) => {
    setForm((p) => ({
      ...p,
      data_source_ids: p.data_source_ids.includes(id) ? p.data_source_ids.filter((d) => d !== id) : [...p.data_source_ids, id],
    }));
  };

  if (loading) return <div className="text-slate-400 p-8">Loading...</div>;

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-slate-900">Reports</h1>
        <button onClick={() => setShowCreate(!showCreate)} className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2.5 rounded-lg text-sm font-medium hover:bg-blue-700">
          <Plus size={16} /> New Config
        </button>
      </div>

      {showCreate && (
        <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-5 mb-6">
          <h2 className="font-semibold text-slate-800 mb-4">Create Report Configuration</h2>
          <div className="space-y-4">
            <input value={form.name} onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))} placeholder="Report name" className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm" />
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-2">Modules</label>
              <div className="flex flex-wrap gap-2">
                {allModules.map((m) => (
                  <button key={m.id} onClick={() => toggleModule(m.id)} className={`text-xs px-3 py-1.5 rounded-lg border transition-colors ${form.modules.includes(m.id) ? "bg-blue-100 border-blue-300 text-blue-700" : "bg-white border-slate-200 text-slate-500"}`}>
                    {m.label}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-2">Data Sources</label>
              <div className="space-y-1">
                {dataSources.map((ds) => (
                  <label key={ds.id} className="flex items-center gap-2 text-sm text-slate-700">
                    <input type="checkbox" checked={form.data_source_ids.includes(ds.id)} onChange={() => toggleDS(ds.id)} className="rounded" />
                    {ds.name} ({ds.row_count} rows)
                  </label>
                ))}
              </div>
            </div>
            <button onClick={createConfig} className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-blue-700">Create</button>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Config list */}
        <div className="space-y-4">
          <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-4">
            <h2 className="font-semibold text-slate-800 mb-3">Configurations</h2>
            {configs.map((c) => (
              <div key={c.id} onClick={() => selectConfig(c)} className={`p-3 rounded-lg cursor-pointer border mb-2 transition-colors ${selectedConfig?.id === c.id ? "border-blue-500 bg-blue-50" : "border-slate-100 hover:bg-slate-50"}`}>
                <p className="font-medium text-sm text-slate-800">{c.name}</p>
                <p className="text-xs text-slate-400 mt-1">{(c.modules as string[]).join(", ")}</p>
              </div>
            ))}
          </div>

          {selectedConfig && (
            <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-4">
              <div className="flex items-center justify-between mb-3">
                <h2 className="font-semibold text-slate-800">History</h2>
                <button onClick={generateReport} disabled={generating} className="flex items-center gap-1 text-xs bg-emerald-600 text-white px-3 py-1.5 rounded-lg hover:bg-emerald-700 disabled:opacity-50">
                  <Play size={12} /> {generating ? "Generating..." : "Generate Now"}
                </button>
              </div>
              {reports.map((r) => (
                <div key={r.id} onClick={() => setSelectedReport(r)} className={`p-2 rounded-lg cursor-pointer text-sm mb-1 ${selectedReport?.id === r.id ? "bg-blue-50" : "hover:bg-slate-50"}`}>
                  <span className="font-medium text-slate-700">{r.report_date}</span>
                  <span className={`ml-2 text-xs px-2 py-0.5 rounded-full ${r.status === "delivered" ? "bg-green-100 text-green-700" : "bg-blue-100 text-blue-700"}`}>{r.status}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Report viewer */}
        <div className="lg:col-span-2 bg-white rounded-xl shadow-sm border border-slate-200 p-5">
          {!selectedReport ? (
            <div className="flex items-center justify-center h-64 text-slate-400 text-sm">Select a report to view</div>
          ) : (
            <div>
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-lg font-semibold text-slate-900">Report - {selectedReport.report_date}</h2>
                  <p className="text-xs text-slate-400">Generated {new Date(selectedReport.created_at).toLocaleString()}</p>
                </div>
                <span className={`text-xs px-3 py-1 rounded-full ${selectedReport.status === "delivered" ? "bg-green-100 text-green-700" : "bg-blue-100 text-blue-700"}`}>{selectedReport.status}</span>
              </div>

              {selectedReport.alerts && selectedReport.alerts.length > 0 && (
                <div className="mb-4 space-y-2">
                  {selectedReport.alerts.map((a, i) => (
                    <div key={i} className={`px-3 py-2 rounded-lg text-sm ${a.severity === "critical" ? "bg-red-50 text-red-800 border-l-4 border-red-500" : "bg-amber-50 text-amber-800 border-l-4 border-amber-500"}`}>
                      <strong>{a.title}</strong>
                      <p className="text-xs mt-0.5">{a.description}</p>
                    </div>
                  ))}
                </div>
              )}

              {selectedReport.executive_summary && (
                <div className="bg-blue-50 border-l-4 border-blue-500 p-3 rounded-r-lg mb-4">
                  <p className="text-sm text-blue-900 whitespace-pre-wrap">{selectedReport.executive_summary}</p>
                </div>
              )}

              <div className="prose prose-sm max-w-none">
                <pre className="whitespace-pre-wrap text-sm text-slate-700 bg-slate-50 p-4 rounded-lg overflow-x-auto font-sans leading-relaxed">{selectedReport.narrative}</pre>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
