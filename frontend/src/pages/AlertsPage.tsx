import { useEffect, useState } from "react";
import { AlertTriangle, Bell, CheckCircle, Shield } from "lucide-react";
import api from "../api/client";
import type { Alert, AlertSummary } from "../types";

export default function AlertsPage() {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [summary, setSummary] = useState<AlertSummary | null>(null);
  const [filter, setFilter] = useState<string>("all");
  const [loading, setLoading] = useState(true);

  const load = () => {
    const params: Record<string, string> = {};
    if (filter === "critical") params.severity = "critical";
    if (filter === "warning") params.severity = "warning";
    if (filter === "unacknowledged") params.acknowledged = "false";

    Promise.all([
      api.get("/alerts", { params }).then((r) => setAlerts(r.data)),
      api.get("/alerts/summary").then((r) => setSummary(r.data)),
    ]).finally(() => setLoading(false));
  };

  useEffect(() => { load(); }, [filter]);

  const acknowledge = async (id: string) => {
    await api.post(`/alerts/${id}/acknowledge`);
    load();
  };

  const severityConfig: Record<string, { icon: any; bg: string; border: string; text: string }> = {
    critical: { icon: AlertTriangle, bg: "bg-red-50", border: "border-red-300", text: "text-red-800" },
    warning: { icon: Shield, bg: "bg-amber-50", border: "border-amber-300", text: "text-amber-800" },
    info: { icon: Bell, bg: "bg-blue-50", border: "border-blue-300", text: "text-blue-800" },
  };

  if (loading) return <div className="text-slate-400 p-8">Loading...</div>;

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-900 mb-6">Alerts</h1>

      {summary && (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
          <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-4 text-center">
            <p className="text-3xl font-bold text-slate-900">{summary.total_unacknowledged}</p>
            <p className="text-xs text-slate-500 mt-1">Total Unacknowledged</p>
          </div>
          <div className="bg-red-50 rounded-xl border border-red-200 p-4 text-center">
            <p className="text-3xl font-bold text-red-600">{summary.critical}</p>
            <p className="text-xs text-red-500 mt-1">Critical</p>
          </div>
          <div className="bg-amber-50 rounded-xl border border-amber-200 p-4 text-center">
            <p className="text-3xl font-bold text-amber-600">{summary.warning}</p>
            <p className="text-xs text-amber-500 mt-1">Warnings</p>
          </div>
          <div className="bg-blue-50 rounded-xl border border-blue-200 p-4 text-center">
            <p className="text-3xl font-bold text-blue-600">{summary.info}</p>
            <p className="text-xs text-blue-500 mt-1">Info</p>
          </div>
        </div>
      )}

      <div className="flex gap-2 mb-4">
        {["all", "critical", "warning", "unacknowledged"].map((f) => (
          <button key={f} onClick={() => setFilter(f)} className={`text-xs px-3 py-1.5 rounded-lg border transition-colors capitalize ${filter === f ? "bg-blue-100 border-blue-300 text-blue-700" : "bg-white border-slate-200 text-slate-500"}`}>
            {f}
          </button>
        ))}
      </div>

      <div className="space-y-3">
        {alerts.map((a) => {
          const cfg = severityConfig[a.severity] || severityConfig.info;
          const Icon = cfg.icon;
          return (
            <div key={a.id} className={`${cfg.bg} border ${cfg.border} rounded-xl p-4 flex items-start justify-between`}>
              <div className="flex items-start gap-3">
                <Icon size={20} className={cfg.text} />
                <div>
                  <p className={`font-semibold text-sm ${cfg.text}`}>{a.title}</p>
                  <p className="text-xs text-slate-600 mt-1">{a.description}</p>
                  {a.created_at && <p className="text-xs text-slate-400 mt-1">{new Date(a.created_at).toLocaleString()}</p>}
                </div>
              </div>
              {!a.is_acknowledged && (
                <button onClick={() => acknowledge(a.id!)} className="text-xs px-3 py-1.5 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 flex items-center gap-1">
                  <CheckCircle size={12} /> Acknowledge
                </button>
              )}
              {a.is_acknowledged && (
                <span className="text-xs text-green-600 flex items-center gap-1"><CheckCircle size={12} /> Done</span>
              )}
            </div>
          );
        })}
        {alerts.length === 0 && (
          <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-12 text-center text-slate-400">
            No alerts found for the selected filter.
          </div>
        )}
      </div>
    </div>
  );
}
