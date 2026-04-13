import { useEffect, useRef, useState } from "react";
import { Database, Trash2, Upload, Wand2 } from "lucide-react";
import api from "../api/client";
import type { ColumnInfo, ColumnMapping, DataSource } from "../types";

export default function DataSourcesPage() {
  const [sources, setSources] = useState<DataSource[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [selected, setSelected] = useState<DataSource | null>(null);
  const [columns, setColumns] = useState<ColumnInfo[]>([]);
  const [preview, setPreview] = useState<{ columns: string[]; rows: Record<string, string>[] } | null>(null);
  const [suggestions, setSuggestions] = useState<ColumnMapping[]>([]);
  const [mappings, setMappings] = useState<ColumnMapping[]>([]);
  const [activeTab, setActiveTab] = useState<"preview" | "columns" | "mapping">("preview");
  const fileRef = useRef<HTMLInputElement>(null);

  const load = () => {
    api.get("/data-sources").then((r) => { setSources(r.data); setLoading(false); });
  };

  useEffect(() => { load(); }, []);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      await api.post("/data-sources/upload", form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      load();
    } catch (err: any) {
      alert(err.response?.data?.error?.message || "Upload failed");
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const selectSource = async (ds: DataSource) => {
    setSelected(ds);
    setActiveTab("preview");
    const [colRes, prevRes, mapRes] = await Promise.all([
      api.get(`/data-sources/${ds.id}/columns`),
      api.get(`/data-sources/${ds.id}/preview?rows=20`),
      api.get(`/data-sources/${ds.id}/mappings`),
    ]);
    setColumns(colRes.data.columns);
    setPreview(prevRes.data);
    setMappings(mapRes.data);
  };

  const autoDetect = async (module: string) => {
    if (!selected) return;
    const { data } = await api.post(`/data-sources/${selected.id}/auto-detect-mapping`, { module });
    setSuggestions(data);
  };

  const saveMappings = async () => {
    if (!selected || suggestions.length === 0) return;
    const body = {
      mappings: suggestions.map((s) => ({
        source_column: s.source_column,
        mapped_field: s.mapped_field,
        data_type: s.data_type,
        module: s.module,
        is_required: s.is_required,
      })),
    };
    await api.post(`/data-sources/${selected.id}/mappings`, body);
    const { data } = await api.get(`/data-sources/${selected.id}/mappings`);
    setMappings(data);
    setSuggestions([]);
    alert("Mappings saved!");
  };

  const deleteSource = async (id: string) => {
    if (!confirm("Delete this data source?")) return;
    await api.delete(`/data-sources/${id}`);
    if (selected?.id === id) { setSelected(null); setColumns([]); setPreview(null); }
    load();
  };

  if (loading) return <div className="text-slate-400 p-8">Loading...</div>;

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-slate-900">Data Sources</h1>
        <label className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2.5 rounded-lg cursor-pointer hover:bg-blue-700 text-sm font-medium transition-colors">
          <Upload size={16} />
          {uploading ? "Uploading..." : "Upload CSV/XLSX"}
          <input ref={fileRef} type="file" accept=".csv,.xlsx,.tsv" className="hidden" onChange={handleUpload} />
        </label>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Source list */}
        <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-4">
          <h2 className="font-semibold text-slate-800 mb-3">Sources ({sources.length})</h2>
          {sources.length === 0 ? (
            <p className="text-slate-400 text-sm">Upload a CSV or XLSX file to begin.</p>
          ) : (
            <div className="space-y-2">
              {sources.map((ds) => (
                <div
                  key={ds.id}
                  className={`flex items-center justify-between p-3 rounded-lg cursor-pointer border transition-colors ${
                    selected?.id === ds.id ? "border-blue-500 bg-blue-50" : "border-slate-100 hover:bg-slate-50"
                  }`}
                  onClick={() => selectSource(ds)}
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <Database size={16} className="text-slate-400 shrink-0" />
                    <div className="min-w-0">
                      <p className="font-medium text-sm text-slate-800 truncate">{ds.name}</p>
                      <p className="text-xs text-slate-400">{ds.row_count} rows</p>
                    </div>
                  </div>
                  <button onClick={(e) => { e.stopPropagation(); deleteSource(ds.id); }} className="text-slate-300 hover:text-red-500">
                    <Trash2 size={14} />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Detail panel */}
        <div className="lg:col-span-2 bg-white rounded-xl shadow-sm border border-slate-200 p-4">
          {!selected ? (
            <div className="flex items-center justify-center h-64 text-slate-400 text-sm">Select a data source to view details</div>
          ) : (
            <>
              <div className="flex gap-2 mb-4 border-b border-slate-200">
                {(["preview", "columns", "mapping"] as const).map((tab) => (
                  <button
                    key={tab}
                    onClick={() => setActiveTab(tab)}
                    className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors -mb-px ${
                      activeTab === tab ? "border-blue-600 text-blue-600" : "border-transparent text-slate-500 hover:text-slate-700"
                    }`}
                  >
                    {tab === "preview" ? "Preview" : tab === "columns" ? "Columns" : "Mapping"}
                  </button>
                ))}
              </div>

              {activeTab === "preview" && preview && (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr>{preview.columns.map((c) => <th key={c} className="text-left px-2 py-1.5 bg-slate-50 font-medium text-slate-600 border-b">{c}</th>)}</tr>
                    </thead>
                    <tbody>
                      {preview.rows.map((row, i) => (
                        <tr key={i} className="border-b border-slate-50 hover:bg-slate-50">
                          {preview.columns.map((c) => <td key={c} className="px-2 py-1.5 text-slate-700 max-w-[150px] truncate">{row[c]}</td>)}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {activeTab === "columns" && (
                <div className="space-y-2">
                  {columns.map((col) => (
                    <div key={col.name} className="flex items-center justify-between p-2 bg-slate-50 rounded-lg">
                      <div>
                        <span className="font-medium text-sm text-slate-800">{col.name}</span>
                        <span className={`ml-2 text-xs px-2 py-0.5 rounded-full ${
                          col.detected_type === "date" ? "bg-purple-100 text-purple-700" :
                          col.detected_type === "currency" ? "bg-green-100 text-green-700" :
                          col.detected_type === "number" ? "bg-blue-100 text-blue-700" :
                          "bg-slate-100 text-slate-600"
                        }`}>{col.detected_type}</span>
                      </div>
                      <span className="text-xs text-slate-400">{col.unique_count} unique, {col.null_count} null</span>
                    </div>
                  ))}
                </div>
              )}

              {activeTab === "mapping" && (
                <div>
                  <div className="flex items-center gap-2 mb-4">
                    <span className="text-sm text-slate-600">Auto-detect for:</span>
                    {["sales", "inventory", "payments", "expenses", "orders"].map((m) => (
                      <button key={m} onClick={() => autoDetect(m)} className="text-xs px-3 py-1.5 bg-violet-50 text-violet-700 rounded-lg hover:bg-violet-100 font-medium">
                        <Wand2 size={12} className="inline mr-1" />{m}
                      </button>
                    ))}
                  </div>

                  {suggestions.length > 0 && (
                    <div className="mb-4 p-3 bg-blue-50 rounded-lg border border-blue-200">
                      <h4 className="font-medium text-sm text-blue-800 mb-2">Suggested Mappings</h4>
                      {suggestions.map((s, i) => (
                        <div key={i} className="flex items-center justify-between text-xs py-1">
                          <span className="text-slate-700">{s.source_column}</span>
                          <span className="text-blue-600 font-medium">{s.mapped_field} ({s.module})</span>
                          <span className="text-emerald-600">{((s.confidence ?? 0) * 100).toFixed(0)}%</span>
                        </div>
                      ))}
                      <button onClick={saveMappings} className="mt-2 bg-blue-600 text-white text-xs px-4 py-1.5 rounded-lg hover:bg-blue-700">
                        Save Mappings
                      </button>
                    </div>
                  )}

                  <h4 className="font-medium text-sm text-slate-700 mb-2">Saved Mappings ({mappings.length})</h4>
                  {mappings.length === 0 ? (
                    <p className="text-slate-400 text-sm">No mappings yet. Use auto-detect above.</p>
                  ) : (
                    <div className="space-y-1">
                      {mappings.map((m) => (
                        <div key={m.id} className="flex items-center justify-between text-xs p-2 bg-slate-50 rounded">
                          <span className="text-slate-600">{m.source_column}</span>
                          <span className="font-medium text-slate-800">{m.mapped_field}</span>
                          <span className="text-slate-400">{m.module}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
