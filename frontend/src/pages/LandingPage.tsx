import React from "react";
import { Link } from "react-router-dom";
import { ArrowRight, BarChart3, Lock, ShieldCheck, Trophy } from "lucide-react";

export function LandingPage() {
  return (
    <div className="min-h-screen bg-[#060d1f] text-slate-100 flex flex-col">
      <header className="border-b border-slate-800/80 px-6 py-4 flex items-center justify-between max-w-6xl w-full mx-auto">
        <div className="flex items-center gap-2 font-bold text-lg">
          <Trophy className="w-6 h-6 text-orange-500" />
          <span>IPL Franchise Intelligence</span>
        </div>
        <div className="flex items-center gap-3">
          <Link to="/login" className="px-4 py-2 text-sm font-medium text-slate-300 hover:text-white">Sign In</Link>
          <Link to="/register" className="px-4 py-2 text-sm font-semibold bg-orange-500 hover:bg-orange-600 text-white rounded-xl">Get Started</Link>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto px-6 py-16">
        <div className="max-w-3xl">
          <span className="inline-block px-3 py-1 rounded-full bg-orange-500/15 border border-orange-500/30 text-orange-400 text-xs font-semibold mb-4">
            Multi-Tenant Sports Analytics SaaS
          </span>
          <h1 className="text-4xl md:text-5xl font-bold tracking-tight leading-tight mb-4">
            Data-Driven Scouting &amp; Franchise Intelligence for the IPL
          </h1>
          <p className="text-slate-400 text-lg mb-8">
            Create isolated franchise workspaces, invite scouts and auction managers with role-based permissions, and analyze 2008–2026 ball-by-ball cricket intelligence.
          </p>
          <div className="flex flex-wrap gap-3">
            <Link to="/register" className="inline-flex items-center gap-2 px-6 py-3 bg-orange-500 hover:bg-orange-600 text-white font-semibold rounded-xl">
              Create Franchise Workspace <ArrowRight className="w-4 h-4" />
            </Link>
            <Link to="/login" className="inline-flex items-center gap-2 px-6 py-3 bg-slate-800 hover:bg-slate-700 text-slate-100 font-semibold rounded-xl">
              Sign In to Console
            </Link>
          </div>
        </div>

        <div className="grid md:grid-cols-3 gap-6 mt-16">
          <div className="bg-[#0b1630] border border-slate-800 rounded-2xl p-6">
            <Lock className="w-6 h-6 text-orange-400 mb-3" />
            <h3 className="font-bold text-lg mb-1">Strict Tenant Isolation</h3>
            <p className="text-sm text-slate-400">Private scouting reports, squad plans, and budgets are isolated per franchise at both API and database layers.</p>
          </div>
          <div className="bg-[#0b1630] border border-slate-800 rounded-2xl p-6">
            <ShieldCheck className="w-6 h-6 text-sky-400 mb-3" />
            <h3 className="font-bold text-lg mb-1">6-Role RBAC Security</h3>
            <p className="text-sm text-slate-400">Granular permissions for Super Admin, Franchise Owner, Auction Manager, Data Analyst, Scout, and Viewer.</p>
          </div>
          <div className="bg-[#0b1630] border border-slate-800 rounded-2xl p-6">
            <BarChart3 className="w-6 h-6 text-amber-400 mb-3" />
            <h3 className="font-bold text-lg mb-1">Real IPL Intelligence</h3>
            <p className="text-sm text-slate-400">Cricket-rule-accurate batting, bowling, season trajectories, and player comparison powered by PostgreSQL/SQLAlchemy.</p>
          </div>
        </div>
      </main>
    </div>
  );
}
