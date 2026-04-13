import {
  BarChart3,
  Bell,
  Calendar,
  Database,
  FileText,
  LogOut,
  Send,
} from "lucide-react";
import { NavLink } from "react-router-dom";
import { useAuth } from "../../store/auth";
import { cn } from "../../lib/utils";

const navItems = [
  { to: "/", icon: BarChart3, label: "Dashboard" },
  { to: "/data-sources", icon: Database, label: "Data Sources" },
  { to: "/reports", icon: FileText, label: "Reports" },
  { to: "/delivery", icon: Send, label: "Delivery" },
  { to: "/schedules", icon: Calendar, label: "Schedules" },
  { to: "/alerts", icon: Bell, label: "Alerts" },
];

export default function Sidebar() {
  const logout = useAuth((s) => s.logout);

  return (
    <aside className="w-60 bg-slate-900 text-white flex flex-col min-h-screen">
      <div className="p-5 border-b border-slate-700">
        <h1 className="text-lg font-semibold">Muneem AI</h1>
        <p className="text-xs text-slate-400 mt-1">Your AI Business Advisor</p>
      </div>

      <nav className="flex-1 p-3 space-y-1">
        {navItems.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors",
                isActive
                  ? "bg-blue-600 text-white"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              )
            }
            end={to === "/"}
          >
            <Icon size={18} />
            {label}
          </NavLink>
        ))}
      </nav>

      <div className="p-3 border-t border-slate-700">
        <button
          onClick={logout}
          className="flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm text-slate-300 hover:bg-slate-800 hover:text-white w-full transition-colors"
        >
          <LogOut size={18} />
          Logout
        </button>
      </div>
    </aside>
  );
}
