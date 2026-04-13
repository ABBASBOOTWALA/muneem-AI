import { useEffect, useState } from "react";
import { BarChart3, Bell, Database, FileText } from "lucide-react";
import api from "../api/client";
import type { AlertSummary, DataSource, ReportConfig } from "../types";

function StatCard({ icon: Icon, label, value, color }: {
  icon: any; label: string; value: string | number; color: string;
}) {
  return (
    <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-5">
      <div className="flex items-center gap-3">
        <div className={`p-2.5 rounded-lg ${color}`}>
          <Icon size={20} className="text-white" />
        </div>
        <div>
          <p className="text-sm text-slate-500">{label}</p>
          <p className="text-2xl font-bold text-slate-900">{value}</p>
        </div>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const [dataSources, setDataSources] = useState<DataSource[]>([]);
  const [configs, setConfigs] = useState<ReportConfig[]>([]);
  const [alertSummary, setAlertSummary] = useState<AlertSummary | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      api.get("/data-sources").then((r) => setDataSources(r.data)),
      api.get("/report-configs").then((r) => setConfigs(r.data)),
      api.get("/alerts/summary").then((r) => setAlertSummary(r.data)),
    ]).finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="flex items-center justify-center h-64 text-slate-400">Loading...</div>;
  }

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-900 mb-6">Dashboard</h1>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <StatCard icon={Database} label="Data Sources" value={dataSources.length} color="bg-blue-500" />
        <StatCard icon={FileText} label="Report Configs" value={configs.length} color="bg-emerald-500" />
        <StatCard
          icon={Bell}
          label="Active Alerts"
          value={alertSummary?.total_unacknowledged ?? 0}
          color={alertSummary?.critical ? "bg-red-500" : "bg-amber-500"}
        />
        <StatCard icon={BarChart3} label="Active Sources" value={dataSources.filter((d) => d.status === "active").length} color="bg-violet-500" />
      </div>

      {alertSummary && alertSummary.total_unacknowledged > 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 mb-6">
          <h3 className="font-semibold text-amber-800 mb-1">Alerts Requiring Attention</h3>
          <p className="text-sm text-amber-700">
            {alertSummary.critical > 0 && <span className="font-bold text-red-600">{alertSummary.critical} critical</span>}
            {alertSummary.critical > 0 && alertSummary.warning > 0 && ", "}
            {alertSummary.warning > 0 && <span>{alertSummary.warning} warnings</span>}
          </p>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-5">
          <h2 className="text-lg font-semibold text-slate-900 mb-3">Data Sources</h2>
          {dataSources.length === 0 ? (
            <p className="text-slate-400 text-sm">No data sources yet. Upload a CSV to get started.</p>
          ) : (
            <div className="space-y-2">
              {dataSources.map((ds) => (
                <div key={ds.id} className="flex items-center justify-between py-2 border-b border-slate-100 last:border-0">
                  <div>
                    <p className="font-medium text-slate-800 text-sm">{ds.name}</p>
                    <p className="text-xs text-slate-400">{ds.source_type} - {ds.row_count ?? 0} rows</p>
                  </div>
                  <span className={`text-xs px-2 py-1 rounded-full ${ds.status === "active" ? "bg-green-100 text-green-700" : "bg-yellow-100 text-yellow-700"}`}>
                    {ds.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-5">
          <h2 className="text-lg font-semibold text-slate-900 mb-3">Report Configurations</h2>
          {configs.length === 0 ? (
            <p className="text-slate-400 text-sm">No report configs yet.</p>
          ) : (
            <div className="space-y-2">
              {configs.map((c) => (
                <div key={c.id} className="flex items-center justify-between py-2 border-b border-slate-100 last:border-0">
                  <div>
                    <p className="font-medium text-slate-800 text-sm">{c.name}</p>
                    <p className="text-xs text-slate-400">{(c.modules as string[]).join(", ")}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
