import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Trophy } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await register(email, fullName, password);
      navigate("/workspaces");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#060d1f] flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-[#0b1630] border border-slate-800 rounded-2xl p-8">
        <div className="flex items-center gap-2 mb-6">
          <Trophy className="w-6 h-6 text-orange-500" />
          <h1 className="text-xl font-bold">Create Franchise Account</h1>
        </div>
        {error && <div className="mb-4 p-3 rounded-xl bg-red-500/15 border border-red-500/40 text-red-300 text-sm">{error}</div>}
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="text-xs text-slate-400 block mb-1">Full Name</label>
            <input type="text" required minLength={2} value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3.5 py-2.5 text-sm" />
          </div>
          <div>
            <label className="text-xs text-slate-400 block mb-1">Email</label>
            <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3.5 py-2.5 text-sm" />
          </div>
          <div>
            <label className="text-xs text-slate-400 block mb-1">Password (min 8 characters)</label>
            <input type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3.5 py-2.5 text-sm" />
          </div>
          <button disabled={submitting} className="w-full py-2.5 bg-orange-500 hover:bg-orange-600 rounded-xl font-semibold text-sm text-white cursor-pointer">
            {submitting ? "Creating account..." : "Register & Continue"}
          </button>
        </form>
        <p className="text-xs text-slate-400 mt-4 text-center">
          Already have an account? <Link to="/login" className="text-orange-400 hover:underline">Sign In</Link>
        </p>
      </div>
    </div>
  );
}
