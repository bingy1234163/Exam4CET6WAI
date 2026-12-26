"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  BarChart3,
  Bell,
  CreditCard,
  Database,
  Download,
  FilePlus2,
  Lock,
  Play,
  RefreshCw,
  RotateCcw,
  Save,
  Search,
  Settings,
  Shield,
  Terminal,
  Users,
} from "lucide-react";
import { api } from "@/lib/api";
import type {
  AdminAnalyticsOverview,
  AdminAppConfig,
  AdminSqlQueryResult,
  AdminUserSummary,
  AuthUser,
} from "@/lib/types";
import { AdminIssuesAlertsTab } from "@/components/admin/AdminIssuesAlertsTab";
import { AdminExamStudioTab } from "@/components/admin/AdminExamStudioTab";
import { AdminLogsTab } from "@/components/admin/AdminLogsTab";
import { BillingPaymentsTab } from "@/components/billing/BillingPaymentsTab";

type AdminSection = "analytics" | "exams" | "logs" | "users" | "permissions" | "config" | "issues" | "billing";

function downloadCsv(filename: string, columns: string[], rows: (string | number | boolean | null)[][]) {
  const escapeCell = (val: unknown) => {
    const s = val === null || val === undefined ? "" : String(val);
    if (/[",\n]/.test(s)) return `"${s.replace(/"/g, '""')}"`;
    return s;
  };
  const lines = [
    columns.map(escapeCell).join(","),
    ...rows.map((r) => r.map(escapeCell).join(",")),
  ];
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function AdminConsole() {
  const [section, setSection] = useState<AdminSection>("analytics");
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [loadingAuth, setLoadingAuth] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Analytics & SQL Data Explorer
  const [analytics, setAnalytics] = useState<AdminAnalyticsOverview | null>(null);
  const [sqlText, setSqlText] = useState(
    "SELECT section, COUNT(*) AS attempts, ROUND(AVG(total_score_710), 1) AS avg_score_710 FROM attempts GROUP BY section ORDER BY attempts DESC"
  );
  const [sqlResult, setSqlResult] = useState<AdminSqlQueryResult | null>(null);
  const [sqlRunning, setSqlRunning] = useState(false);

  // Users & Plans
  const [users, setUsers] = useState<AdminUserSummary[]>([]);
  const [userSearch, setUserSearch] = useState("");

  // Editable RBAC Permissions
  const [allPerms, setAllPerms] = useState<string[]>([]);
  const [roleMatrix, setRoleMatrix] = useState<Record<string, string[]>>({});

  // App Configurations
  const [appConfig, setAppConfig] = useState<AdminAppConfig | null>(null);
  const [saving, setSaving] = useState(false);

  const isAdmin = Boolean(
    authUser?.authenticated && !authUser?.is_guest && authUser?.permissions?.includes("rbac:manage")
  );

  const loadConsoleData = useCallback(async () => {
    setError(null);
    try {
      const [an, usr, rbac, cfg] = await Promise.all([
        api.adminGetAnalytics(),
        api.adminListUsers(),
        api.adminGetRbacPermissions(),
        api.adminGetConfig(),
      ]);
      setAnalytics(an);
      setUsers(usr.users || []);
      setAllPerms(rbac.all_permissions || []);
      setRoleMatrix(rbac.roles || {});
      setAppConfig(cfg.config);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load admin console data");
    }
  }, []);

  useEffect(() => {
    setLoadingAuth(true);
    api
      .getAuthMe()
      .then((res) => {
        setAuthUser(res.user);
        if (res.user?.authenticated && !res.user?.is_guest && res.user?.permissions?.includes("rbac:manage")) {
          void loadConsoleData();
        }
      })
      .catch(() => setAuthUser(null))
      .finally(() => setLoadingAuth(false));
  }, [loadConsoleData]);

  const runSql = async (queryOverride?: string) => {
    const q = (queryOverride ?? sqlText).trim();
    if (!q) return;
    setSqlRunning(true);
    setError(null);
    try {
      const res = await api.adminRunAnalyticsQuery(q, 200);
      setSqlResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "SQL query failed");
    } finally {
      setSqlRunning(false);
    }
  };

  const toggleRolePerm = (role: string, perm: string) => {
    setRoleMatrix((prev) => {
      const current = prev[role] || [];
      const next = current.includes(perm) ? current.filter((p) => p !== perm) : [...current, perm];
      return { ...prev, [role]: next };
    });
  };

  const saveRolePerms = async (role: string) => {
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.adminUpdateRolePermissions(role, roleMatrix[role] || []);
      setRoleMatrix(res.roles);
      setNotice(`Saved RBAC permissions for role "${role}".`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save permissions");
    } finally {
      setSaving(false);
    }
  };

  const resetRolePerms = async () => {
    setSaving(true);
    setError(null);
    try {
      const res = await api.adminResetRbacPermissions();
      setRoleMatrix(res.roles);
      setNotice("Reset RBAC permissions to defaults.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to reset permissions");
    } finally {
      setSaving(false);
    }
  };

  const saveAppConfig = async () => {
    if (!appConfig) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.adminUpdateConfig(appConfig);
      setAppConfig(res.config);
      setNotice("App configurations saved.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save app configuration");
    } finally {
      setSaving(false);
    }
  };

  if (loadingAuth) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-600">
        Loading Admin Console...
      </div>
    );
  }

  if (!isAdmin) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 p-6 text-center">
        <div className="max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-3">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-amber-100 text-amber-700">
            <Lock className="h-5 w-5" />
          </div>
          <h1 className="text-lg font-bold text-slate-900">Admin Access Required</h1>
          <p className="text-xs text-slate-600">
            Sign in with an <strong>admin</strong> account in the main app to access the Admin Console,
            RBAC Permissions, App Configurations, and Data Analysis tools.
          </p>
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Return to Exam4CET6WAI
          </Link>
        </div>
      </div>
    );
  }

  const filteredUsers = users.filter((u) => {
    const q = userSearch.trim().toLowerCase();
    if (!q) return true;
    return (
      (u.name || "").toLowerCase().includes(q) ||
      (u.username || "").toLowerCase().includes(q) ||
      (u.email || "").toLowerCase().includes(q) ||
      (u.role || "").toLowerCase().includes(q)
    );
  });

  const NAV: { id: AdminSection; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { id: "analytics", label: "Data Analysis", icon: BarChart3 },
    { id: "exams", label: "Exam Generation", icon: FilePlus2 },
    { id: "users", label: "Users & Plans", icon: Users },
    { id: "permissions", label: "RBAC Permissions", icon: Shield },
    { id: "config", label: "App Config", icon: Settings },
    { id: "logs", label: "Live Logs", icon: Terminal },
    { id: "issues", label: "Issues & Alerts", icon: Bell },
    { id: "billing", label: "Orders & Revenue", icon: CreditCard },
  ];

  const maxScoreBucket = Math.max(
    1,
    ...(analytics?.score_distribution.map((b) => b.count) || [1])
  );

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
      {/* Admin Top Header */}
      <header className="flex h-14 shrink-0 items-center justify-between border-b border-slate-200 bg-white px-4">
        <div className="flex items-center gap-3">
          <Link
            href="/"
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> App
          </Link>
          <span className="rounded-lg bg-slate-900 px-2.5 py-1 text-xs font-extrabold tracking-wide text-white">
            Exam4CET6WAI Admin Console
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void loadConsoleData()}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
          <span className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-800">
            <Shield className="h-3.5 w-3.5" />
            {authUser?.name} ({authUser?.role})
          </span>
        </div>
      </header>

      <div className="flex flex-1 overflow-hidden">
        {/* Left Navigation Sidebar */}
        <aside className="w-56 shrink-0 border-r border-slate-200 bg-white p-3 space-y-1">
          {NAV.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => {
                setSection(id);
                setError(null);
                setNotice(null);
              }}
              className={`flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold transition-colors ${
                section === id
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              <Icon className="h-4 w-4" />
              {label}
            </button>
          ))}
        </aside>

        {/* Main Content Area */}
        <main className="flex-1 overflow-y-auto p-5 space-y-4">
          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700">
              {error}
            </div>
          )}
          {notice && (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-700">
              {notice}
            </div>
          )}

          {/* 1. DATA ANALYSIS */}
          {section === "analytics" && analytics && (
            <div className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                  <div className="text-[11px] font-semibold text-slate-500">Total Users / Pro</div>
                  <div className="mt-1 text-xl font-bold text-slate-900">
                    {analytics.kpis.total_users}{" "}
                    <span className="text-xs font-semibold text-emerald-700">
                      ({analytics.kpis.pro_users} Pro · {analytics.kpis.pro_conversion_pct}%)
                    </span>
                  </div>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                  <div className="text-[11px] font-semibold text-slate-500">Total Revenue (CNY)</div>
                  <div className="mt-1 text-xl font-bold text-emerald-700">
                    ¥{analytics.kpis.total_revenue_cny.toFixed(2)}{" "}
                    <span className="text-xs font-normal text-slate-500">
                      ({analytics.kpis.paid_orders} paid)
                    </span>
                  </div>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                  <div className="text-[11px] font-semibold text-slate-500">Avg CET-6 Score / Attempts</div>
                  <div className="mt-1 text-xl font-bold text-indigo-700">
                    {analytics.kpis.avg_estimated_score}{" "}
                    <span className="text-xs font-normal text-slate-500">
                      ({analytics.kpis.total_attempts} tries · {analytics.kpis.full_mocks} mocks)
                    </span>
                  </div>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                  <div className="text-[11px] font-semibold text-slate-500">AI Coach Today &amp; Issues</div>
                  <div className="mt-1 text-xl font-bold text-slate-900">
                    {analytics.kpis.ai_coach_minutes_today}m{" "}
                    <span className="text-xs font-semibold text-rose-600">
                      · {analytics.kpis.open_p0_p1_issues} P0/P1 open
                    </span>
                  </div>
                </div>
              </div>

              {/* Charts Row */}
              <div className="grid gap-4 lg:grid-cols-2">
                <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-3">
                  <h2 className="text-xs font-bold uppercase tracking-wide text-slate-700">
                    CET-6 Estimated Score Distribution
                  </h2>
                  <div className="space-y-2">
                    {analytics.score_distribution.map((b) => (
                      <div key={b.bucket} className="flex items-center gap-2 text-xs">
                        <span className="w-16 font-semibold text-slate-600">{b.bucket}</span>
                        <div className="flex-1 h-5 rounded bg-slate-100 overflow-hidden">
                          <div
                            className="h-full bg-indigo-600 rounded transition-all"
                            style={{ width: `${Math.round((b.count / maxScoreBucket) * 100)}%` }}
                          />
                        </div>
                        <span className="w-8 text-right font-bold tabular-nums text-slate-800">{b.count}</span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-3">
                  <h2 className="text-xs font-bold uppercase tracking-wide text-slate-700">
                    Section Performance &amp; Top Mistake Tags
                  </h2>
                  <div className="space-y-1.5">
                    {analytics.section_performance.map((s) => (
                      <div key={s.section} className="flex items-center justify-between rounded-lg bg-slate-50 px-2.5 py-1.5 text-xs">
                        <span className="font-semibold capitalize text-slate-800">{s.section}</span>
                        <span className="text-slate-600">
                          {s.attempts} attempts · Avg <strong>{s.avg_scaled_score}</strong> ({s.avg_pct}%)
                        </span>
                      </div>
                    ))}
                  </div>
                  {analytics.top_mistakes.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {analytics.top_mistakes.map((m) => (
                        <span
                          key={`${m.section}-${m.error_tag}`}
                          className="rounded-full border border-rose-200 bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-700"
                        >
                          {m.section}: {m.error_tag} ({m.count})
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* Interactive Read-Only SQL Data Analysis Tool */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Database className="h-4 w-4 text-indigo-600" />
                    <h2 className="text-sm font-bold text-slate-900">
                      Interactive Data Analysis Explorer (Read-Only SQL)
                    </h2>
                  </div>
                  {sqlResult && (
                    <button
                      type="button"
                      onClick={() => downloadCsv("exam4cet6wai-analysis.csv", sqlResult.columns, sqlResult.rows)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                    >
                      <Download className="h-3.5 w-3.5" /> Export CSV ({sqlResult.row_count} rows)
                    </button>
                  )}
                </div>

                {/* Preset Analytical Queries */}
                <div className="flex flex-wrap gap-1.5">
                  {analytics.preset_queries.map((pq) => (
                    <button
                      key={pq.id}
                      type="button"
                      onClick={() => {
                        setSqlText(pq.sql);
                        void runSql(pq.sql);
                      }}
                      title={pq.description}
                      className="rounded-md border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
                    >
                      {pq.title}
                    </button>
                  ))}
                </div>

                <textarea
                  value={sqlText}
                  onChange={(e) => setSqlText(e.target.value)}
                  rows={3}
                  className="w-full rounded-lg border border-slate-300 bg-slate-950 p-2.5 font-mono text-xs text-emerald-300"
                  placeholder="SELECT * FROM users LIMIT 20"
                />

                <div className="flex items-center justify-between">
                  <span className="text-[11px] text-slate-500">
                    Read-only SELECT queries only (writes/DDL blocked, max 200 rows).
                  </span>
                  <button
                    type="button"
                    disabled={sqlRunning}
                    onClick={() => void runSql()}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                  >
                    <Play className="h-3.5 w-3.5" /> {sqlRunning ? "Running..." : "Run Query"}
                  </button>
                </div>

                {sqlResult && (
                  <div className="overflow-x-auto rounded-lg border border-slate-200">
                    <table className="min-w-full divide-y divide-slate-200 text-xs">
                      <thead className="bg-slate-50">
                        <tr>
                          {sqlResult.columns.map((col) => (
                            <th key={col} className="px-3 py-2 text-left font-bold text-slate-700">
                              {col}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 bg-white">
                        {sqlResult.rows.map((row, rIdx) => (
                          <tr key={rIdx} className="hover:bg-slate-50">
                            {row.map((cell, cIdx) => (
                              <td key={cIdx} className="px-3 py-1.5 font-mono text-[11px] text-slate-700">
                                {cell === null ? "NULL" : String(cell)}
                              </td>
                            ))}
                          </tr>
                        ))}
                        {sqlResult.rows.length === 0 && (
                          <tr>
                            <td colSpan={Math.max(1, sqlResult.columns.length)} className="px-3 py-4 text-center text-slate-500">
                              No rows returned.
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* 2. USERS & PLANS */}
          {section === "users" && (
            <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-bold text-slate-900">Users, Roles &amp; Subscription Plans</h2>
                <div className="relative">
                  <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
                  <input
                    value={userSearch}
                    onChange={(e) => setUserSearch(e.target.value)}
                    placeholder="Search name, username, role..."
                    className="rounded-lg border border-slate-200 pl-8 pr-3 py-1 text-xs"
                  />
                </div>
              </div>
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-xs">
                  <thead className="bg-slate-50">
                    <tr>
                      <th className="px-3 py-2 text-left font-bold text-slate-700">User</th>
                      <th className="px-3 py-2 text-left font-bold text-slate-700">Role</th>
                      <th className="px-3 py-2 text-left font-bold text-slate-700">Status</th>
                      <th className="px-3 py-2 text-left font-bold text-slate-700">Quick Plan Grant</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredUsers.map((u) => (
                      <tr key={u.id}>
                        <td className="px-3 py-2">
                          <div className="font-semibold text-slate-900">{u.name}</div>
                          <div className="text-[11px] text-slate-500">
                            @{u.username || u.id} {u.email ? `· ${u.email}` : ""}
                          </div>
                        </td>
                        <td className="px-3 py-2">
                          <select
                            value={u.role}
                            onChange={async (e) => {
                              await api.adminUpdateUser(u.id, { role: e.target.value as "student" | "teacher" | "admin" });
                              setNotice(`Updated ${u.name}'s role to ${e.target.value}.`);
                              void loadConsoleData();
                            }}
                            className="rounded border border-slate-200 px-2 py-1 text-xs"
                          >
                            <option value="student">student</option>
                            <option value="teacher">teacher</option>
                            <option value="admin">admin</option>
                          </select>
                        </td>
                        <td className="px-3 py-2">
                          <button
                            type="button"
                            onClick={async () => {
                              await api.adminUpdateUser(u.id, { is_active: !u.is_active });
                              setNotice(`${u.is_active ? "Disabled" : "Activated"} ${u.name}.`);
                              void loadConsoleData();
                            }}
                            className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                              u.is_active
                                ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                                : "bg-rose-50 text-rose-700 border border-rose-200"
                            }`}
                          >
                            {u.is_active ? "Active" : "Disabled"}
                          </button>
                        </td>
                        <td className="px-3 py-2 space-x-1.5">
                          <button
                            type="button"
                            onClick={async () => {
                              await api.adminSetUserPlan(u.id, "pro_monthly", 30);
                              setNotice(`Granted 30-day Pro to ${u.name}.`);
                              void loadConsoleData();
                            }}
                            className="rounded border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
                          >
                            +30d Pro
                          </button>
                          <button
                            type="button"
                            onClick={async () => {
                              await api.adminSetUserPlan(u.id, "free", 0);
                              setNotice(`Reset ${u.name} to Free plan.`);
                              void loadConsoleData();
                            }}
                            className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-semibold text-slate-600 hover:bg-slate-100"
                          >
                            Set Free
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* 3. EDITABLE RBAC PERMISSIONS */}
          {section === "permissions" && (
            <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">Editable RBAC Role Permissions</h2>
                  <p className="text-xs text-slate-500">
                    Customize permissions per role. Core admin management permissions remain protected.
                  </p>
                </div>
                <button
                  type="button"
                  disabled={saving}
                  onClick={() => void resetRolePerms()}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <RotateCcw className="h-3.5 w-3.5" /> Reset Defaults
                </button>
              </div>
              <div className="grid gap-3 md:grid-cols-2">
                {Object.entries(roleMatrix).map(([role, perms]) => (
                  <div key={role} className="rounded-lg border border-slate-200 p-3 space-y-2.5">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold uppercase tracking-wide text-indigo-700">{role}</span>
                      <button
                        type="button"
                        disabled={saving}
                        onClick={() => void saveRolePerms(role)}
                        className="inline-flex items-center gap-1 rounded-md bg-indigo-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-indigo-700"
                      >
                        <Save className="h-3 w-3" /> Save {role}
                      </button>
                    </div>
                    <div className="grid grid-cols-2 gap-1.5">
                      {allPerms.map((perm) => (
                        <label key={perm} className="flex items-center gap-1.5 text-[11px] text-slate-700">
                          <input
                            type="checkbox"
                            checked={perms.includes(perm)}
                            onChange={() => toggleRolePerm(role, perm)}
                          />
                          <span className="font-mono">{perm}</span>
                        </label>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* 4. APP CONFIGURATIONS */}
          {section === "config" && appConfig && (
            <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-4 max-w-2xl">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">Centralized App Configurations</h2>
                  <p className="text-xs text-slate-500">
                    Persisted in SQLite (`app_config`) and applied live across the platform.
                  </p>
                </div>
                <button
                  type="button"
                  disabled={saving}
                  onClick={() => void saveAppConfig()}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  <Save className="h-3.5 w-3.5" /> {saving ? "Saving..." : "Save Config"}
                </button>
              </div>

              <div className="grid gap-3 sm:grid-cols-2 text-xs">
                <label className="space-y-1">
                  <span className="font-semibold text-slate-700">Free AI Coach Daily Limit (minutes)</span>
                  <input
                    type="number"
                    min={1}
                    max={1440}
                    value={appConfig.free_ai_coach_daily_minutes}
                    onChange={(e) =>
                      setAppConfig({ ...appConfig, free_ai_coach_daily_minutes: Number(e.target.value) || 15 })
                    }
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                  />
                </label>

                <label className="space-y-1">
                  <span className="font-semibold text-slate-700">Default Answer Retention</span>
                  <select
                    value={appConfig.default_answer_retention_days}
                    onChange={(e) =>
                      setAppConfig({
                        ...appConfig,
                        default_answer_retention_days: Number(e.target.value) as 7 | 30 | 180 | 365,
                      })
                    }
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                  >
                    <option value={7}>1 Week (7 days)</option>
                    <option value={30}>1 Month (30 days)</option>
                    <option value={180}>6 Months (180 days)</option>
                    <option value={365}>1 Year (365 days)</option>
                  </select>
                </label>

                <label className="space-y-1">
                  <span className="font-semibold text-slate-700">Per-User Storage Quota (MB)</span>
                  <input
                    type="number"
                    min={1}
                    max={10240}
                    value={appConfig.default_storage_limit_mb}
                    onChange={(e) =>
                      setAppConfig({ ...appConfig, default_storage_limit_mb: Number(e.target.value) || 100 })
                    }
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                  />
                </label>

                <label className="space-y-1">
                  <span className="font-semibold text-slate-700">Pro Monthly Price (CNY)</span>
                  <input
                    type="number"
                    min={1}
                    value={appConfig.plan_price_pro_monthly_cny}
                    onChange={(e) =>
                      setAppConfig({ ...appConfig, plan_price_pro_monthly_cny: Number(e.target.value) || 19 })
                    }
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                  />
                </label>
              </div>

              <div className="flex flex-wrap gap-4 pt-1 text-xs">
                <label className="inline-flex items-center gap-2 font-medium text-slate-700">
                  <input
                    type="checkbox"
                    checked={appConfig.allow_guest_mode}
                    onChange={(e) => setAppConfig({ ...appConfig, allow_guest_mode: e.target.checked })}
                  />
                  Allow Guest Mode
                </label>
                <label className="inline-flex items-center gap-2 font-medium text-slate-700">
                  <input
                    type="checkbox"
                    checked={appConfig.oauth_allow_sandbox}
                    onChange={(e) => setAppConfig({ ...appConfig, oauth_allow_sandbox: e.target.checked })}
                  />
                  Allow OAuth Sandbox
                </label>
                <label className="inline-flex items-center gap-2 font-medium text-slate-700">
                  <input
                    type="checkbox"
                    checked={appConfig.payments_allow_sandbox}
                    onChange={(e) => setAppConfig({ ...appConfig, payments_allow_sandbox: e.target.checked })}
                  />
                  Allow Payment Sandbox
                </label>
              </div>

              <label className="block space-y-1 text-xs">
                <span className="font-semibold text-slate-700">Global App Notice Banner (optional)</span>
                <input
                  type="text"
                  value={appConfig.app_banner_notice}
                  onChange={(e) => setAppConfig({ ...appConfig, app_banner_notice: e.target.value })}
                  placeholder="e.g., CET-6 December Sprint Mock is now live!"
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                />
              </label>
            </div>
          )}

          {/* 1B. EXAM GENERATION STUDIO & AI CHAT */}
          {section === "exams" && <AdminExamStudioTab />}
          {section === "logs" && <AdminLogsTab />}

          {/* 5. ISSUES & DEPLOY ALERTS */}
          {section === "issues" && (
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <AdminIssuesAlertsTab />
            </div>
          )}

          {/* 6. ORDERS & REVENUE */}
          {section === "billing" && (
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <BillingPaymentsTab isAdmin={true} />
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
