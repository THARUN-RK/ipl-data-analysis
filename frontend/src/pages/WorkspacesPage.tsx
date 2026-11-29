import React, { useEffect, useState } from "react";
import { Building2, Plus, Trash2, UserPlus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../services/api";
import type { Franchise, FranchiseMember, ScoutingReport } from "../types";

const ROLES = ["FRANCHISE_OWNER", "AUCTION_MANAGER", "DATA_ANALYST", "SCOUT", "VIEWER"];

export function WorkspacesPage() {
  const { franchises, activeFranchise, setActiveFranchise, refreshFranchises } = useAuth();
  const [name, setName] = useState("");
  const [shortCode, setShortCode] = useState("");
  const [homeCity, setHomeCity] = useState("");
  const [members, setMembers] = useState<FranchiseMember[]>([]);
  const [reports, setReports] = useState<ScoutingReport[]>([]);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("SCOUT");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const loadWorkspaceDetails = async (fid: number) => {
    try {
      const [m, r] = await Promise.all([
        apiFetch<FranchiseMember[]>(`/franchises/${fid}/members`),
        apiFetch<ScoutingReport[]>(`/franchises/${fid}/scouting`),
      ]);
      setMembers(m);
      setReports(r);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to load workspace details");
    }
  };

  useEffect(() => {
    if (activeFranchise) loadWorkspaceDetails(activeFranchise.id);
  }, [activeFranchise]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(""); setMsg("");
    try {
      const created = await apiFetch<Franchise>("/franchises", {
        method: "POST",
        body: JSON.stringify({ name, short_code: shortCode, home_city: homeCity || null }),
      });
      await refreshFranchises();
      setActiveFranchise(created);
      setName(""); setShortCode(""); setHomeCity("");
      setMsg(`Created workspace "${created.name}"`);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Create failed");
    }
  };

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeFranchise) return;
    setErr(""); setMsg("");
    try {
      const inv = await apiFetch<{ status: string }>(`/franchises/${activeFranchise.id}/invite`, {
        method: "POST",
        body: JSON.stringify({ email: inviteEmail, role: inviteRole }),
      });
      setInviteEmail("");
      setMsg(`Invitation ${inv.status} for ${inviteEmail}`);
      await loadWorkspaceDetails(activeFranchise.id);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Invite failed");
    }
  };

  const handleRemove = async (uid: number) => {
    if (!activeFranchise) return;
    setErr(""); setMsg("");
    try {
      await apiFetch(`/franchises/${activeFranchise.id}/members/${uid}`, { method: "DELETE" });
      await loadWorkspaceDetails(activeFranchise.id);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Remove failed");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Franchise Workspaces &amp; RBAC</h1>
        <p className="text-sm text-slate-400">Create isolated franchise tenants, invite team members, and manage role permissions.</p>
      </div>

      {msg && <div className="p-3 rounded-xl bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 text-sm">{msg}</div>}
      {err && <div className="p-3 rounded-xl bg-red-500/15 border border-red-500/40 text-red-300 text-sm">{err}</div>}

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="bg-[#0b1630] border border-slate-800 rounded-2xl p-5">
          <h2 className="font-semibold flex items-center gap-2 mb-4"><Plus className="w-4 h-4 text-orange-400" /> Create Franchise Workspace</h2>
          <form onSubmit={handleCreate} className="space-y-3">
            <input required placeholder="Franchise Name (e.g., Bengaluru Royals)" value={name} onChange={(e) => setName(e.target.value)} className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-sm" />
            <div className="grid grid-cols-2 gap-3">
              <input required placeholder="Short Code (e.g., BLR)" value={shortCode} onChange={(e) => setShortCode(e.target.value)} className="bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-sm" />
              <input placeholder="Home City" value={homeCity} onChange={(e) => setHomeCity(e.target.value)} className="bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-sm" />
            </div>
            <button className="px-4 py-2 bg-orange-500 hover:bg-orange-600 rounded-xl text-sm font-semibold text-white cursor-pointer">Create Workspace</button>
          </form>
        </div>

        <div className="bg-[#0b1630] border border-slate-800 rounded-2xl p-5">
          <h2 className="font-semibold flex items-center gap-2 mb-4"><Building2 className="w-4 h-4 text-sky-400" /> My Workspaces ({franchises.length})</h2>
          <div className="space-y-2">
            {franchises.map((f) => (
              <button
                key={f.id}
                onClick={() => setActiveFranchise(f)}
                className={`w-full text-left p-3 rounded-xl border flex items-center justify-between cursor-pointer ${
                  activeFranchise?.id === f.id ? "bg-orange-500/15 border-orange-500/40" : "bg-slate-900/60 border-slate-800"
                }`}
              >
                <div>
                  <div className="font-semibold text-sm">{f.name} ({f.short_code})</div>
                  <div className="text-xs text-slate-400">{f.home_city || "Neutral"} &bull; Budget Cap: ₹{f.budget_cap_cr} Cr</div>
                </div>
                <span className="text-xs px-2.5 py-1 rounded-full bg-slate-800 text-sky-400 font-semibold">{f.my_role}</span>
              </button>
            ))}
          </div>
        </div>
      </div>

      {activeFranchise && (
        <div className="bg-[#0b1630] border border-slate-800 rounded-2xl p-5 space-y-4">
          <h2 className="font-semibold flex items-center gap-2"><UserPlus className="w-4 h-4 text-orange-400" /> Members &amp; Invitations — {activeFranchise.name}</h2>
          <form onSubmit={handleInvite} className="flex flex-wrap gap-3">
            <input type="email" required placeholder="Member email..." value={inviteEmail} onChange={(e) => setInviteEmail(e.target.value)} className="flex-1 min-w-48 bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-sm" />
            <select value={inviteRole} onChange={(e) => setInviteRole(e.target.value)} className="bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-sm">
              {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
            </select>
            <button className="px-4 py-2 bg-sky-500 hover:bg-sky-600 rounded-xl text-sm font-semibold text-white cursor-pointer">Invite / Assign Role</button>
          </form>

          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-slate-400 border-b border-slate-800">
                  <th className="py-2">Name</th><th>Email</th><th>Role</th><th></th>
                </tr>
              </thead>
              <tbody>
                {members.map((m) => (
                  <tr key={m.user_id} className="border-b border-slate-800/60">
                    <td className="py-2 font-medium">{m.full_name}</td>
                    <td className="text-slate-400">{m.email}</td>
                    <td><span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-orange-300">{m.role}</span></td>
                    <td className="text-right">
                      {m.user_id !== activeFranchise.owner_user_id && (
                        <button onClick={() => handleRemove(m.user_id)} className="text-red-400 hover:text-red-300 cursor-pointer"><Trash2 className="w-4 h-4" /></button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="pt-2 border-t border-slate-800 text-xs text-slate-400">
            Private Franchise Scouting Reports stored: <strong>{reports.length}</strong> (strictly isolated to {activeFranchise.short_code})
          </div>
        </div>
      )}
    </div>
  );
}
