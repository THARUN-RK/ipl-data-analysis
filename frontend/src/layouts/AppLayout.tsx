import React from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { Building2, LayoutDashboard, LogOut, Shield, Trophy, Users } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export function AppLayout() {
  const { user, franchises, activeFranchise, setActiveFranchise, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium transition ${
      isActive ? "bg-orange-500/15 text-orange-400 border border-orange-500/40" : "text-slate-400 hover:bg-slate-800/70 hover:text-slate-100"
    }`;

  return (
    <div className="min-h-screen flex bg-[#060d1f] text-slate-100">
      <aside className="w-68 bg-[#0b1630] border-r border-slate-800 p-4 flex flex-col justify-between">
        <div>
          <div className="flex items-center gap-2.5 px-2 mb-6">
            <Trophy className="w-6 h-6 text-orange-500" />
            <div>
              <div className="font-bold text-base tracking-tight">IPL Intelligence</div>
              <div className="text-xs text-slate-400">Multi-Tenant SaaS</div>
            </div>
          </div>

          <div className="mb-5">
            <label className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold block mb-1.5 px-1">
              Active Franchise
            </label>
            <select
              className="w-full bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-2 text-sm text-slate-100"
              value={activeFranchise?.id ?? ""}
              onChange={(e) => {
                const f = franchises.find((x) => x.id === Number(e.target.value)) || null;
                setActiveFranchise(f);
              }}
            >
              {franchises.length === 0 && <option value="">No workspace yet</option>}
              {franchises.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name} ({f.my_role})
                </option>
              ))}
            </select>
          </div>

          <nav className="space-y-1">
            <NavLink to="/dashboard" className={linkClass}><LayoutDashboard className="w-4 h-4" /> Dashboard</NavLink>
            <NavLink to="/players" className={linkClass}><Users className="w-4 h-4" /> Player Intelligence</NavLink>
            <NavLink to="/workspaces" className={linkClass}><Building2 className="w-4 h-4" /> Franchise Workspaces</NavLink>
          </nav>
        </div>

        <div className="border-t border-slate-800 pt-3">
          <div className="flex items-center gap-2 px-2 mb-2">
            <Shield className="w-4 h-4 text-sky-400" />
            <div className="truncate">
              <div className="text-xs font-semibold truncate">{user?.full_name}</div>
              <div className="text-[11px] text-slate-400 truncate">{user?.email}</div>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-200 cursor-pointer"
          >
            <LogOut className="w-3.5 h-3.5" /> Logout
          </button>
        </div>
      </aside>

      <main className="flex-1 p-6 overflow-y-auto">
        <Outlet />
      </main>
    </div>
  );
}
