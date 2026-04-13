import { useEffect, useState } from "react";
import { Mail, MessageSquare, Phone, Send, Hash } from "lucide-react";
import api from "../api/client";
import type { DeliveryConfig, ReportConfig } from "../types";

const channelIcons: Record<string, any> = { email: Mail, whatsapp: MessageSquare, sms: Phone, slack: Hash };
const channelColors: Record<string, string> = {
  email: "bg-blue-100 text-blue-700",
  whatsapp: "bg-green-100 text-green-700",
  sms: "bg-purple-100 text-purple-700",
  slack: "bg-amber-100 text-amber-700",
};

export default function DeliveryPage() {
  const [configs, setConfigs] = useState<ReportConfig[]>([]);
  const [selectedConfig, setSelectedConfig] = useState<ReportConfig | null>(null);
  const [deliveries, setDeliveries] = useState<DeliveryConfig[]>([]);
  const [showAdd, setShowAdd] = useState(false);
  const [channel, setChannel] = useState("email");
  const [configJson, setConfigJson] = useState('{"recipients":["owner@example.com"]}');
  const [testing, setTesting] = useState<string | null>(null);

  useEffect(() => {
    api.get("/report-configs").then((r) => setConfigs(r.data));
  }, []);

  const loadDeliveries = async (c: ReportConfig) => {
    setSelectedConfig(c);
    const { data } = await api.get(`/report-configs/${c.id}/delivery`);
    setDeliveries(data);
  };

  const addDelivery = async () => {
    if (!selectedConfig) return;
    try {
      const parsed = JSON.parse(configJson);
      await api.post(`/report-configs/${selectedConfig.id}/delivery`, { channel, config: parsed });
      loadDeliveries(selectedConfig);
      setShowAdd(false);
    } catch (e: any) {
      alert("Invalid JSON config or API error");
    }
  };

  const toggleEnabled = async (dc: DeliveryConfig) => {
    await api.put(`/delivery-configs/${dc.id}`, { is_enabled: !dc.is_enabled });
    if (selectedConfig) loadDeliveries(selectedConfig);
  };

  const testDelivery = async (dc: DeliveryConfig) => {
    setTesting(dc.id);
    try {
      const { data } = await api.post(`/delivery-configs/${dc.id}/test`);
      alert(data.message);
    } catch (e: any) {
      alert("Test failed");
    } finally {
      setTesting(null);
    }
  };

  const deleteDelivery = async (dc: DeliveryConfig) => {
    if (!confirm("Delete this delivery config?")) return;
    await api.delete(`/delivery-configs/${dc.id}`);
    if (selectedConfig) loadDeliveries(selectedConfig);
  };

  const configTemplates: Record<string, string> = {
    email: '{"recipients":["owner@example.com"],"cc":[]}',
    whatsapp: '{"phone_numbers":["+919876543210"]}',
    sms: '{"phone_numbers":["+919876543210"],"max_length":480}',
    slack: '{"webhook_url":"https://hooks.slack.com/...","channel":"#reports"}',
  };

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-900 mb-6">Delivery Channels</h1>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-4">
          <h2 className="font-semibold text-slate-800 mb-3">Report Configs</h2>
          {configs.map((c) => (
            <div key={c.id} onClick={() => loadDeliveries(c)} className={`p-3 rounded-lg cursor-pointer border mb-2 ${selectedConfig?.id === c.id ? "border-blue-500 bg-blue-50" : "border-slate-100 hover:bg-slate-50"}`}>
              <p className="font-medium text-sm text-slate-800">{c.name}</p>
            </div>
          ))}
        </div>

        <div className="lg:col-span-2 bg-white rounded-xl shadow-sm border border-slate-200 p-5">
          {!selectedConfig ? (
            <div className="flex items-center justify-center h-48 text-slate-400 text-sm">Select a report config</div>
          ) : (
            <>
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-semibold text-slate-800">Channels for "{selectedConfig.name}"</h2>
                <button onClick={() => { setShowAdd(!showAdd); setChannel("email"); setConfigJson(configTemplates.email); }} className="text-xs bg-blue-600 text-white px-3 py-1.5 rounded-lg hover:bg-blue-700">
                  + Add Channel
                </button>
              </div>

              {showAdd && (
                <div className="bg-slate-50 rounded-lg p-4 mb-4 border border-slate-200">
                  <div className="flex gap-2 mb-3">
                    {["email", "whatsapp", "sms", "slack"].map((ch) => (
                      <button key={ch} onClick={() => { setChannel(ch); setConfigJson(configTemplates[ch]); }} className={`text-xs px-3 py-1.5 rounded-lg border ${channel === ch ? "bg-blue-100 border-blue-300 text-blue-700" : "bg-white border-slate-200"}`}>
                        {ch}
                      </button>
                    ))}
                  </div>
                  <textarea value={configJson} onChange={(e) => setConfigJson(e.target.value)} rows={3} className="w-full text-xs font-mono px-3 py-2 border border-slate-300 rounded-lg mb-2" />
                  <button onClick={addDelivery} className="bg-blue-600 text-white text-xs px-4 py-1.5 rounded-lg hover:bg-blue-700">Save</button>
                </div>
              )}

              <div className="space-y-3">
                {deliveries.map((dc) => {
                  const Icon = channelIcons[dc.channel] || Send;
                  return (
                    <div key={dc.id} className="flex items-center justify-between p-3 border border-slate-200 rounded-lg">
                      <div className="flex items-center gap-3">
                        <div className={`p-2 rounded-lg ${channelColors[dc.channel] || "bg-slate-100"}`}>
                          <Icon size={16} />
                        </div>
                        <div>
                          <p className="font-medium text-sm text-slate-800 capitalize">{dc.channel}</p>
                          <p className="text-xs text-slate-400">{JSON.stringify(dc.config).slice(0, 60)}</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <button onClick={() => toggleEnabled(dc)} className={`text-xs px-2 py-1 rounded ${dc.is_enabled ? "bg-green-100 text-green-700" : "bg-slate-100 text-slate-500"}`}>
                          {dc.is_enabled ? "Enabled" : "Disabled"}
                        </button>
                        <button onClick={() => testDelivery(dc)} disabled={testing === dc.id} className="text-xs px-2 py-1 bg-violet-100 text-violet-700 rounded hover:bg-violet-200">
                          {testing === dc.id ? "..." : "Test"}
                        </button>
                        <button onClick={() => deleteDelivery(dc)} className="text-xs px-2 py-1 bg-red-50 text-red-600 rounded hover:bg-red-100">Delete</button>
                      </div>
                    </div>
                  );
                })}
                {deliveries.length === 0 && <p className="text-slate-400 text-sm text-center py-8">No delivery channels configured.</p>}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
