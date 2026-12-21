"use client";

import React, { useEffect, useState } from "react";
import {
  Bell,
  CheckCircle2,
  CreditCard,
  KeyRound,
  Link2,
  LogIn,
  LogOut,
  MessageCircle,
  Shield,
  Trash2,
  User,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { api, setAuthToken } from "@/lib/api";
import { AdminIssuesAlertsTab } from "@/components/admin/AdminIssuesAlertsTab";
import { BillingPaymentsTab } from "@/components/billing/BillingPaymentsTab";
import type { AdminUserSummary, AuthUser, OAuthProviderInfo } from "@/lib/types";

interface Props {
  open: boolean;
  user: AuthUser | null;
  onClose: () => void;
  onAuthChanged: () => Promise<void> | void;
}

type AccountTab = "profile" | "billing" | "connections" | "security" | "rbac" | "issues";

export function AccountManagerModal({ open, user, onClose, onAuthChanged }: Props) {
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [accountTab, setAccountTab] = useState<AccountTab>("profile");
  const [providers, setProviders] = useState<OAuthProviderInfo[]>([]);
  const [roleMatrix, setRoleMatrix] = useState<Record<string, string[]>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Login / Register fields
  const [identifier, setIdentifier] = useState("");
  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [claimGuest, setClaimGuest] = useState(true);

  // Sandbox OAuth flow state
  const [sandboxFlow, setSandboxFlow] = useState<{
    provider: string;
    state: string;
    mode: "login" | "link";
    displayName: string;
  } | null>(null);

  // Account Profile form
  const [profName, setProfName] = useState("");
  const [profEmail, setProfEmail] = useState("");
  const [profTarget, setProfTarget] = useState(425);
  const [profDate, setProfDate] = useState("");
  const [profMinutes, setProfMinutes] = useState(45);
  const [profRetention, setProfRetention] = useState(30);
  const [answerRetention, setAnswerRetention] = useState<7 | 30 | 180 | 365>(30);
  const [storageStats, setStorageStats] = useState<{ bytes: number; limitMb: number }>({
    bytes: 0,
    limitMb: 100,
  });

  // Security form
  const [curPw, setCurPw] = useState("");
  const [newPw, setNewPw] = useState("");
  const [delPw, setDelPw] = useState("");

  // RBAC Admin state
  const [adminUsers, setAdminUsers] = useState<AdminUserSummary[]>([]);
  const [loadingAdmin, setLoadingAdmin] = useState(false);

  const isSignedIn = Boolean(user?.authenticated && !user?.is_guest);
  const canManageUsers = Boolean(user?.permissions?.includes("users:read"));
  const canManageIssues = Boolean(user?.permissions?.includes("rbac:manage"));

  useEffect(() => {
    if (!open) return;
    setError(null);
    setNotice(null);
    setSandboxFlow(null);
    api
      .getAuthProviders()
      .then((res) => {
        setProviders(res.providers || []);
        setRoleMatrix(res.roles || {});
      })
      .catch(() => {});
    api
      .getAnswerSettings()
      .then((s) => {
        setAnswerRetention(s.answer_retention_days);
        setStorageStats({ bytes: s.estimated_bytes, limitMb: s.storage_limit_mb });
      })
      .catch(() => {});
  }, [open]);

  useEffect(() => {
    if (user) {
      setProfName(user.name || "");
      setProfEmail(user.email || "");
      setProfTarget(user.target_score || 425);
      setProfDate(user.exam_date || "");
      setProfMinutes(user.avg_daily_minutes || 45);
      setProfRetention(user.chat_retention_days || 30);
    }
  }, [user]);

  useEffect(() => {
    if (open && isSignedIn && canManageUsers && accountTab === "rbac") {
      setLoadingAdmin(true);
      api
        .adminListUsers()
        .then((res) => {
          setAdminUsers(res.users || []);
          if (res.roles) setRoleMatrix(res.roles);
        })
        .catch((err) => setError(err instanceof Error ? err.message : "Failed to load users"))
        .finally(() => setLoadingAdmin(false));
    }
  }, [open, isSignedIn, canManageUsers, accountTab]);

  if (!open) return null;

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await api.login({ identifier, password });
      setAuthToken(res.token);
      await onAuthChanged();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await api.register({
        username,
        password,
        display_name: displayName || undefined,
        email: email || undefined,
        claim_guest_data: claimGuest,
      });
      setAuthToken(res.token);
      await onAuthChanged();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleStartOAuth = async (provider: string, mode: "login" | "link") => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.startOAuth(provider, mode);
      if (res.mode === "live" && res.authorize_url) {
        window.location.href = res.authorize_url;
        return;
      }
      setSandboxFlow({
        provider,
        state: res.state,
        mode,
        displayName:
          provider === "wechat"
            ? "WeChat Student"
            : provider === "google"
              ? "Google Student"
              : "GitHub Student",
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "OAuth start failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleCompleteSandbox = async () => {
    if (!sandboxFlow) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.completeOAuthSandbox(sandboxFlow.provider, {
        state: sandboxFlow.state,
        display_name: sandboxFlow.displayName || `${sandboxFlow.provider} User`,
      });
      if (res.token) {
        setAuthToken(res.token);
      }
      setSandboxFlow(null);
      await onAuthChanged();
      if (sandboxFlow.mode === "login") {
        onClose();
      } else {
        setNotice(`${sandboxFlow.provider.toUpperCase()} account linked.`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "OAuth completion failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleUnlink = async (provider: string) => {
    setBusy(true);
    setError(null);
    try {
      await api.unlinkOAuth(provider);
      await onAuthChanged();
      setNotice(`Unlinked ${provider.toUpperCase()}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to unlink provider.");
    } finally {
      setBusy(false);
    }
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await api.updateAccountProfile({
        name: profName,
        email: profEmail,
        target_score: profTarget,
        exam_date: profDate,
        avg_daily_minutes: profMinutes,
        chat_retention_days: profRetention,
      });
      const updatedAns = await api.updateAnswerSettings({ answer_retention_days: answerRetention });
      setStorageStats({ bytes: updatedAns.estimated_bytes, limitMb: updatedAns.storage_limit_mb });
      await onAuthChanged();
      setNotice("Account settings saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save profile.");
    } finally {
      setBusy(false);
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await api.changePassword({ current_password: curPw, new_password: newPw });
      setCurPw("");
      setNewPw("");
      await onAuthChanged();
      setNotice("Password updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update password.");
    } finally {
      setBusy(false);
    }
  };

  const handleLogout = async () => {
    setBusy(true);
    try {
      await api.logout();
    } catch {
      // ignore
    } finally {
      setAuthToken(null);
      await onAuthChanged();
      setBusy(false);
      onClose();
    }
  };

  const handleDeleteAccount = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.deleteAccount(delPw);
      setAuthToken(null);
      await onAuthChanged();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Account deletion failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleAdminUpdate = async (
    targetId: string,
    patch: { role?: "student" | "teacher" | "admin"; is_active?: boolean }
  ) => {
    setError(null);
    setNotice(null);
    try {
      await api.adminUpdateUser(targetId, patch);
      const refreshed = await api.adminListUsers();
      setAdminUsers(refreshed.users || []);
      setNotice("Updated user permissions.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed.");
    }
  };

  const providerBadgeStyle = (p: string) => {
    if (p === "wechat") return "border-emerald-300 bg-emerald-50 text-emerald-800 hover:bg-emerald-100";
    if (p === "google") return "border-sky-300 bg-sky-50 text-sky-800 hover:bg-sky-100";
    return "border-slate-300 bg-slate-50 text-slate-800 hover:bg-slate-100";
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="w-full max-w-xl max-h-[90vh] overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div className="flex items-center gap-2">
            <Shield className="h-5 w-5 text-indigo-600" />
            <div>
              <h2 className="text-base font-bold text-slate-900">
                {isSignedIn ? "Account & RBAC Settings" : "Sign In or Create Account"}
              </h2>
              <p className="text-xs text-slate-500">
                {isSignedIn
                  ? `${user?.name} · Role: ${user?.role?.toUpperCase()} (${user?.permissions?.length || 0} permissions)`
                  : "Guest Mode is active — sign in anytime to sync across devices & unlock account controls."}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-5 space-y-4">
          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
              {error}
            </div>
          )}
          {notice && (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800 flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
              {notice}
            </div>
          )}

          {/* Sandbox OAuth Confirmation Box */}
          {sandboxFlow && (
            <div className="rounded-xl border border-emerald-300 bg-emerald-50/70 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <div className="text-xs font-bold text-emerald-900">
                  {sandboxFlow.provider.toUpperCase()} OAuth Sandbox ({sandboxFlow.mode === "link" ? "Link" : "Sign In"})
                </div>
                <button
                  type="button"
                  onClick={() => setSandboxFlow(null)}
                  className="text-xs text-emerald-700 hover:underline"
                >
                  Cancel
                </button>
              </div>
              <p className="text-[11px] text-emerald-800">
                Live {sandboxFlow.provider.toUpperCase()} credentials are not configured on this server yet
                {sandboxFlow.provider === "wechat" ? " (requires WeChat Open Platform AppID + HTTPS domain)" : ""}.
                Complete this sandbox authorization to test the full OAuth + RBAC flow now:
              </p>
              <div className="flex items-center gap-2">
                <input
                  type="text"
                  value={sandboxFlow.displayName}
                  onChange={(e) =>
                    setSandboxFlow({ ...sandboxFlow, displayName: e.target.value })
                  }
                  placeholder="Mock provider display name"
                  className="flex-1 rounded-lg border border-emerald-300 bg-white px-3 py-1.5 text-xs"
                />
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleCompleteSandbox}
                  className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  Authorize
                </button>
              </div>
            </div>
          )}

          {!isSignedIn ? (
            <>
              {/* Guest -> Login / Register */}
              <div className="flex rounded-lg bg-slate-100 p-1">
                <button
                  type="button"
                  onClick={() => {
                    setAuthMode("login");
                    setError(null);
                  }}
                  className={`flex-1 inline-flex items-center justify-center gap-1.5 rounded-md py-1.5 text-xs font-semibold ${
                    authMode === "login" ? "bg-white text-indigo-700 shadow-sm" : "text-slate-600"
                  }`}
                >
                  <LogIn className="h-3.5 w-3.5" /> Sign In
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setAuthMode("register");
                    setError(null);
                  }}
                  className={`flex-1 inline-flex items-center justify-center gap-1.5 rounded-md py-1.5 text-xs font-semibold ${
                    authMode === "register" ? "bg-white text-indigo-700 shadow-sm" : "text-slate-600"
                  }`}
                >
                  <UserPlus className="h-3.5 w-3.5" /> Create Account
                </button>
              </div>

              {authMode === "login" ? (
                <form onSubmit={handleLogin} className="space-y-3">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Username or Email
                    </label>
                    <input
                      type="text"
                      required
                      value={identifier}
                      onChange={(e) => setIdentifier(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                      placeholder="e.g. alice or alice@univ.edu"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Password</label>
                    <input
                      type="password"
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                      placeholder="••••••••"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={busy}
                    className="w-full rounded-lg bg-indigo-600 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                  >
                    {busy ? "Signing in..." : "Sign In"}
                  </button>
                </form>
              ) : (
                <form onSubmit={handleRegister} className="space-y-3">
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Username *</label>
                      <input
                        type="text"
                        required
                        minLength={3}
                        value={username}
                        onChange={(e) => setUsername(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                        placeholder="letters, numbers, _"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Display Name</label>
                      <input
                        type="text"
                        value={displayName}
                        onChange={(e) => setDisplayName(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                        placeholder="e.g. Bing"
                      />
                    </div>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">
                        Email (optional)
                      </label>
                      <input
                        type="email"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                        placeholder="student@univ.edu"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">
                        Password * (min 6 chars)
                      </label>
                      <input
                        type="password"
                        required
                        minLength={6}
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                        placeholder="••••••••"
                      />
                    </div>
                  </div>
                  <label className="flex items-center gap-2 text-xs text-slate-700">
                    <input
                      type="checkbox"
                      checked={claimGuest}
                      onChange={(e) => setClaimGuest(e.target.checked)}
                    />
                    Keep my current guest mock exams, mistakes, and study plan
                  </label>
                  <button
                    type="submit"
                    disabled={busy}
                    className="w-full rounded-lg bg-indigo-600 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                  >
                    {busy ? "Creating account..." : "Create Account"}
                  </button>
                </form>
              )}

              {/* 3rd-Party OAuth Providers */}
              <div className="pt-2 border-t border-slate-200 space-y-2">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  Or continue with 3rd-Party Auth
                </div>
                <div className="grid gap-2 sm:grid-cols-3">
                  {providers.map((p) => (
                    <button
                      key={p.provider}
                      type="button"
                      disabled={busy || (!p.configured && !p.sandbox_available)}
                      onClick={() => handleStartOAuth(p.provider, "login")}
                      className={`inline-flex items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-semibold transition-colors disabled:opacity-50 ${providerBadgeStyle(
                        p.provider
                      )}`}
                    >
                      {p.provider === "wechat" && <MessageCircle className="h-3.5 w-3.5" />}
                      <span>{p.label}</span>
                      {!p.configured && p.sandbox_available && (
                        <span className="text-[10px] opacity-75">(Test)</span>
                      )}
                    </button>
                  ))}
                </div>
              </div>
            </>
          ) : (
            <>
              {/* Authenticated Account Management Tabs */}
              <div className="flex flex-wrap gap-1 rounded-lg bg-slate-100 p-1">
                <button
                  type="button"
                  onClick={() => setAccountTab("profile")}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold ${
                    accountTab === "profile" ? "bg-white text-indigo-700 shadow-sm" : "text-slate-600"
                  }`}
                >
                  <User className="h-3.5 w-3.5" /> Profile & Role
                </button>
                <button
                  type="button"
                  onClick={() => setAccountTab("billing")}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold ${
                    accountTab === "billing" ? "bg-white text-indigo-700 shadow-sm" : "text-slate-600"
                  }`}
                >
                  <CreditCard className="h-3.5 w-3.5" /> Billing
                </button>
                <button
                  type="button"
                  onClick={() => setAccountTab("connections")}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold ${
                    accountTab === "connections" ? "bg-white text-indigo-700 shadow-sm" : "text-slate-600"
                  }`}
                >
                  <Link2 className="h-3.5 w-3.5" /> 3rd-Party Auth
                </button>
                <button
                  type="button"
                  onClick={() => setAccountTab("security")}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold ${
                    accountTab === "security" ? "bg-white text-indigo-700 shadow-sm" : "text-slate-600"
                  }`}
                >
                  <KeyRound className="h-3.5 w-3.5" /> Security
                </button>
                {canManageUsers && (
                  <button
                    type="button"
                    onClick={() => setAccountTab("rbac")}
                    className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold ${
                      accountTab === "rbac" ? "bg-white text-indigo-700 shadow-sm" : "text-slate-600"
                    }`}
                  >
                    <Users className="h-3.5 w-3.5" /> RBAC Users
                  </button>
                )}
                {canManageIssues && (
                  <button
                    type="button"
                    onClick={() => setAccountTab("issues")}
                    className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold ${
                      accountTab === "issues" ? "bg-white text-indigo-700 shadow-sm" : "text-slate-600"
                    }`}
                  >
                    <Bell className="h-3.5 w-3.5" /> Issues &amp; Alerts
                  </button>
                )}
              </div>

              {accountTab === "profile" && (
                <form onSubmit={handleSaveProfile} className="space-y-3">
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Display Name</label>
                      <input
                        type="text"
                        required
                        value={profName}
                        onChange={(e) => setProfName(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
                      <input
                        type="email"
                        value={profEmail}
                        onChange={(e) => setProfEmail(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">
                        Target CET-6 Score
                      </label>
                      <input
                        type="number"
                        min={300}
                        max={710}
                        value={profTarget}
                        onChange={(e) => setProfTarget(Number(e.target.value))}
                        className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Exam Date</label>
                      <input
                        type="date"
                        value={profDate}
                        onChange={(e) => setProfDate(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">
                        Daily Study Minutes
                      </label>
                      <input
                        type="number"
                        min={15}
                        max={240}
                        value={profMinutes}
                        onChange={(e) => setProfMinutes(Number(e.target.value))}
                        className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">
                        AI Chat Retention (days)
                      </label>
                      <input
                        type="number"
                        min={1}
                        max={365}
                        value={profRetention}
                        onChange={(e) => setProfRetention(Number(e.target.value))}
                        className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                      />
                    </div>
                    <div className="sm:col-span-2">
                      <label className="block text-xs font-semibold text-slate-700 mb-1">
                        Answer &amp; Exam History Retention
                      </label>
                      <div className="flex flex-wrap items-center gap-2">
                        <select
                          value={answerRetention}
                          onChange={(e) =>
                            setAnswerRetention(Number(e.target.value) as 7 | 30 | 180 | 365)
                          }
                          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                        >
                          <option value={7}>1 Week (7 days)</option>
                          <option value={30}>1 Month (30 days)</option>
                          <option value={180}>6 Months (180 days)</option>
                          <option value={365}>1 Year (365 days)</option>
                        </select>
                        <span className="text-[11px] text-slate-500">
                          Saved until expired · Storage: {(storageStats.bytes / 1024).toFixed(1)} KB /{" "}
                          {storageStats.limitMb} MB (oldest auto-pruned if over limit)
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Active RBAC permissions */}
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-1.5">
                    <div className="text-xs font-bold text-slate-700">
                      Active Role: <span className="uppercase text-indigo-700">{user?.role}</span>
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {(user?.permissions || []).map((perm) => (
                        <span
                          key={perm}
                          className="rounded-full bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-[10px] font-medium text-indigo-800"
                        >
                          {perm}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-1">
                    <button
                      type="button"
                      onClick={handleLogout}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      <LogOut className="h-3.5 w-3.5" /> Sign Out
                    </button>
                    <button
                      type="submit"
                      disabled={busy}
                      className="rounded-lg bg-indigo-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                    >
                      Save Changes
                    </button>
                  </div>
                </form>
              )}

              {accountTab === "connections" && (
                <div className="space-y-3">
                  <p className="text-xs text-slate-600">
                    Link WeChat, Google, or GitHub to sign in with 1 click while keeping all CET-6 progress unified.
                  </p>
                  {providers.map((p) => {
                    const linked = user?.connected_providers?.find((c) => c.provider === p.provider);
                    return (
                      <div
                        key={p.provider}
                        className="flex items-center justify-between rounded-xl border border-slate-200 px-4 py-3"
                      >
                        <div>
                          <div className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                            <span>{p.label}</span>
                            {linked ? (
                              <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-800">
                                Linked · {linked.display_name}
                              </span>
                            ) : (
                              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-500">
                                Not connected
                              </span>
                            )}
                          </div>
                          {p.provider === "wechat" && !p.configured && (
                            <div className="text-[11px] text-slate-500 mt-0.5">
                              Set WECHAT_APP_ID & WECHAT_APP_SECRET with HTTPS domain for live QR login (sandbox active).
                            </div>
                          )}
                        </div>
                        {linked ? (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => handleUnlink(p.provider)}
                            className="rounded-lg border border-rose-200 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                          >
                            Unlink
                          </button>
                        ) : (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => handleStartOAuth(p.provider, "link")}
                            className={`rounded-lg border px-3 py-1.5 text-xs font-semibold ${providerBadgeStyle(
                              p.provider
                            )}`}
                          >
                            Link {p.label}
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              {accountTab === "security" && (
                <div className="space-y-4">
                  <form onSubmit={handleChangePassword} className="space-y-3 rounded-xl border border-slate-200 p-4">
                    <div className="text-xs font-bold text-slate-800">
                      {user?.has_password ? "Change Password" : "Set Local Password"}
                    </div>
                    {user?.has_password && (
                      <input
                        type="password"
                        required
                        value={curPw}
                        onChange={(e) => setCurPw(e.target.value)}
                        placeholder="Current password"
                        className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                      />
                    )}
                    <input
                      type="password"
                      required
                      minLength={6}
                      value={newPw}
                      onChange={(e) => setNewPw(e.target.value)}
                      placeholder="New password (min 6 chars)"
                      className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                    <button
                      type="submit"
                      disabled={busy}
                      className="rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                    >
                      Update Password
                    </button>
                  </form>

                  <div className="rounded-xl border border-rose-200 bg-rose-50/50 p-4 space-y-2.5">
                    <div className="text-xs font-bold text-rose-800 flex items-center gap-1.5">
                      <Trash2 className="h-3.5 w-3.5" /> Danger Zone — Delete Account
                    </div>
                    <p className="text-[11px] text-rose-700">
                      Permanently deletes your account, mock exam history, mistakes, and linked providers.
                    </p>
                    <div className="flex items-center gap-2">
                      {user?.has_password && (
                        <input
                          type="password"
                          value={delPw}
                          onChange={(e) => setDelPw(e.target.value)}
                          placeholder="Confirm password"
                          className="flex-1 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs"
                        />
                      )}
                      <button
                        type="button"
                        disabled={busy}
                        onClick={handleDeleteAccount}
                        className="rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700"
                      >
                        Delete Account
                      </button>
                    </div>
                  </div>
                </div>
              )}

              {accountTab === "rbac" && canManageUsers && (
                <div className="space-y-3">
                  <div className="text-xs text-slate-600">
                    Manage user roles (`student`, `teacher`, `admin`) and active status.
                  </div>
                  {loadingAdmin ? (
                    <div className="text-xs text-slate-500 py-4 text-center">Loading accounts...</div>
                  ) : (
                    <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                      {adminUsers.map((u) => (
                        <div
                          key={u.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2 text-xs"
                        >
                          <div>
                            <div className="font-semibold text-slate-900">
                              {u.name}{" "}
                              <span className="font-normal text-slate-500">@{u.username}</span>
                              {u.providers.length > 0 && (
                                <span className="ml-1.5 rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] text-emerald-700">
                                  {u.providers.join(", ")}
                                </span>
                              )}
                            </div>
                            <div className="text-[11px] text-slate-500">
                              Score: {u.estimated_score} / Goal: {u.target_score}
                            </div>
                          </div>
                          <div className="flex items-center gap-2">
                            <select
                              value={u.role}
                              disabled={u.id === user?.id}
                              onChange={(e) =>
                                handleAdminUpdate(u.id, {
                                  role: e.target.value as "student" | "teacher" | "admin",
                                })
                              }
                              className="rounded-md border border-slate-300 bg-white px-2 py-1 text-xs"
                            >
                              <option value="student">student</option>
                              <option value="teacher">teacher</option>
                              <option value="admin">admin</option>
                            </select>
                            <button
                              type="button"
                              disabled={u.id === user?.id}
                              onClick={() => handleAdminUpdate(u.id, { is_active: !u.is_active })}
                              className={`rounded-md px-2 py-1 text-[11px] font-semibold disabled:opacity-40 ${
                                u.is_active
                                  ? "bg-emerald-100 text-emerald-800 hover:bg-emerald-200"
                                  : "bg-rose-100 text-rose-800 hover:bg-rose-200"
                              }`}
                            >
                              {u.is_active ? "Active" : "Disabled"}
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* RBAC Permission Matrix */}
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-1.5">
                    <div className="text-[11px] font-bold uppercase text-slate-600">RBAC Permission Matrix</div>
                    {Object.entries(roleMatrix).map(([r, perms]) => (
                      <div key={r} className="text-[11px] text-slate-700">
                        <strong className="uppercase text-indigo-700">{r}:</strong>{" "}
                        <span className="text-slate-600">{perms.join(", ")}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {accountTab === "billing" && <BillingPaymentsTab isAdmin={canManageIssues} />}
              {accountTab === "issues" && canManageIssues && <AdminIssuesAlertsTab />}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
