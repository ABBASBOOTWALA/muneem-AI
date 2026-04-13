import { useEffect, useState } from "react";
import { Calendar, Play, Plus, Trash2 } from "lucide-react";
import api from "../api/client";
import type { ReportConfig, Schedule } from "../types";

export default function SchedulesPage() {
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [configs, setConfigs] = useState<ReportConfig[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ report_config_id: "", name: "", cron_expression: "0 8 * * *", timezone: "Asia/Kolkata" });
  const [loading, setLoading] = useState(true);

  const load = () => {
    Promise.all([
      api.get("/schedules").then((r) => setSchedules(r.data)),
      api.get("/report-configs").then((r) => setConfigs(r.data)),
    ]).finally(() => setLoading(false));
  };

  useEffect(() => { load(); }, []);

  const create = async () => {
    if (!form.report_config_id || !form.name) { alert("Fill all fields"); return; }
    await api.post("/schedules", form);
    load();
    setShowCreate(false);
  };

  const toggleEnabled = async (s: Schedule) => {
    await api.put(`/schedules/${s.id}`, { is_enabled: !s.is_enabled });
    load();
  };

  const runNow = async (s: Schedule) => {
    await api.post(`/schedules/${s.id}/run-now`);
    alert("Job triggered!");
    setTimeout(load, 2000);
  };

  const remove = async (s: Schedule) => {
    if (!confirm("Delete this schedule?")) return;
    await api.delete(`/schedules/${s.id}`);
    load();
  };

  const presets = [
    { label: "Daily 8 AM", cron: "0 8 * * *" },
    { label: "Daily 9 AM", cron: "0 9 * * *" },
    { label: "Mon-Fri 8 AM", cron: "0 8 * * 1-5" },
    { label: "Weekly Mon 9 AM", cron: "0 9 * * 1" },
    { label: "Monthly 1st 8 AM", cron: "0 8 1 * *" },
  ];

  if (loading) return <div className="text-slate-400 p-8">Loading...</div>;

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-slate-900">Schedules</h1>
        <button onClick={() => setShowCreate(!showCreate)} className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2.5 rounded-lg text-sm font-medium hover:bg-blue-700">
          <Plus size={16} /> New Schedule
        </button>
      </div>

      {showCreate && (
        <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-5 mb-6">
          <h2 className="font-semibold text-slate-800 mb-4">Create Schedule</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Name</label>
              <input value={form.name} onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))} className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm" placeholder="Daily Morning Report" />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Report Config</label>
              <select value={form.report_config_id} onChange={(e) => setForm((p) => ({ ...p, report_config_id: e.target.value }))} className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm">
                <option value="">Select...</option>
                {configs.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Cron Expression</label>
              <input value={form.cron_expression} onChange={(e) => setForm((p) => ({ ...p, cron_expression: e.target.value }))} className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm font-mono" />
              <div className="flex flex-wrap gap-1 mt-2">
                {presets.map((p) => (
                  <button key={p.cron} onClick={() => setForm((f) => ({ ...f, cron_expression: p.cron }))} className="text-xs px-2 py-1 bg-slate-100 text-slate-600 rounded hover:bg-slate-200">{p.label}</button>
                ))}
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Timezone</label>
              <select value={form.timezone} onChange={(e) => setForm((p) => ({ ...p, timezone: e.target.value }))} className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm">
                <option value="Asia/Kolkata">Asia/Kolkata (IST)</option>
                <option value="America/New_York">America/New_York (ET)</option>
                <option value="America/Chicago">America/Chicago (CT)</option>
                <option value="America/Denver">America/Denver (MT)</option>
                <option value="America/Los_Angeles">America/Los_Angeles (PT)</option>
                <option value="UTC">UTC</option>
              </select>
            </div>
          </div>
          <button onClick={create} className="mt-4 bg-blue-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-blue-700">Create Schedule</button>
        </div>
      )}

      <div className="space-y-3">
        {schedules.map((s) => (
          <div key={s.id} className="bg-white rounded-xl shadow-sm border border-slate-200 p-4 flex items-center justify-between">
            <div className="flex items-center gap-4">
              <div className={`p-2.5 rounded-lg ${s.is_enabled ? "bg-emerald-100" : "bg-slate-100"}`}>
                <Calendar size={18} className={s.is_enabled ? "text-emerald-600" : "text-slate-400"} />
              </div>
              <div>
                <p className="font-semibold text-slate-800">{s.name}</p>
                <p className="text-xs text-slate-400 font-mono">{s.cron_expression} ({s.timezone})</p>
                <p className="text-xs text-slate-500 mt-0.5">
                  Next: {s.next_run_at ? new Date(s.next_run_at).toLocaleString() : "N/A"}
                  {s.last_status && <span className={`ml-2 px-1.5 py-0.5 rounded text-xs ${s.last_status === "success" ? "bg-green-100 text-green-700" : s.last_status === "failed" ? "bg-red-100 text-red-700" : "bg-blue-100 text-blue-700"}`}>{s.last_status}</span>}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button onClick={() => toggleEnabled(s)} className={`text-xs px-3 py-1.5 rounded-lg ${s.is_enabled ? "bg-green-100 text-green-700" : "bg-slate-100 text-slate-500"}`}>
                {s.is_enabled ? "Enabled" : "Disabled"}
              </button>
              <button onClick={() => runNow(s)} className="text-xs px-3 py-1.5 bg-violet-100 text-violet-700 rounded-lg hover:bg-violet-200 flex items-center gap-1">
                <Play size={12} /> Run Now
              </button>
              <button onClick={() => remove(s)} className="text-slate-300 hover:text-red-500"><Trash2 size={16} /></button>
            </div>
          </div>
        ))}
        {schedules.length === 0 && (
          <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-12 text-center text-slate-400">
            No schedules yet. Create one to automate your daily reports.
          </div>
        )}
      </div>
    </div>
  );
}
