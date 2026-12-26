"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BookMarked,
  CheckCircle2,
  GraduationCap,
  Layers,
  Shield,
  Sparkles,
  UserCircle2,
} from "lucide-react";
import { AccountManagerModal } from "@/components/auth/AccountManagerModal";
import { api } from "@/lib/api";
import { PORTAL_APPS, PORTAL_META, type PortalAppItem } from "@/lib/appRegistry";
import type { AuthUser } from "@/lib/types";

function AppCardIcon({ id }: { id: string }) {
  if (id === "exam4cet6wai") return <GraduationCap className="h-6 w-6" />;
  if (id === "wordrememberwai") return <BookMarked className="h-6 w-6" />;
  return <Layers className="h-6 w-6" />;
}

const ACCENT_STYLES: Record<
  PortalAppItem["accent"],
  { iconBg: string; badge: string; btn: string; border: string }
> = {
  indigo: {
    iconBg: "bg-indigo-600 text-white",
    badge: "bg-indigo-50 text-indigo-700 border-indigo-200",
    btn: "bg-indigo-600 text-white hover:bg-indigo-700",
    border: "border-indigo-200 hover:border-indigo-400",
  },
  emerald: {
    iconBg: "bg-emerald-600 text-white",
    badge: "bg-emerald-50 text-emerald-700 border-emerald-200",
    btn: "bg-emerald-600 text-white hover:bg-emerald-700",
    border: "border-emerald-200 hover:border-emerald-400",
  },
  amber: {
    iconBg: "bg-amber-600 text-white",
    badge: "bg-amber-50 text-amber-800 border-amber-200",
    btn: "bg-amber-600 text-white hover:bg-amber-700",
    border: "border-amber-200 hover:border-amber-400",
  },
  slate: {
    iconBg: "bg-slate-200 text-slate-600",
    badge: "bg-slate-100 text-slate-600 border-slate-200",
    btn: "bg-slate-100 text-slate-500 cursor-not-allowed",
    border: "border-dashed border-slate-300",
  },
};

export function PortalHome() {
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [accountModalOpen, setAccountModalOpen] = useState(false);

  const loadAuth = useCallback(async () => {
    try {
      const me = await api.getAuthMe();
      setAuthUser(me.user);
    } catch {
      setAuthUser(null);
    }
  }, []);

  useEffect(() => {
    void loadAuth();
  }, [loadAuth]);

  const isSignedIn = Boolean(authUser?.authenticated && !authUser.is_guest);
  const isAdminUser = Boolean(isSignedIn && authUser?.permissions?.includes("rbac:manage"));

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
      {/* Shared Portal Header */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 sm:px-6 py-3">
          <div className="flex items-center gap-2.5">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
              <Sparkles className="h-4 w-4" />
            </span>
            <div>
              <div className="text-sm font-extrabold tracking-tight text-slate-900">
                {PORTAL_META.brandName}
              </div>
              <div className="text-[11px] text-slate-500 hidden sm:block">
                {PORTAL_META.tagline}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {isAdminUser && (
              <Link
                href="/admin"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-900 bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
              >
                <Shield className="h-3.5 w-3.5 text-amber-300" />
                Admin Console
              </Link>
            )}

            <button
              type="button"
              onClick={() => setAccountModalOpen(true)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors ${
                isSignedIn
                  ? "border-indigo-200 bg-indigo-50 text-indigo-800 hover:bg-indigo-100"
                  : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              {isSignedIn && authUser ? (
                <>
                  <Shield className="h-3.5 w-3.5 text-indigo-600" />
                  <span>{authUser.name}</span>
                  <span className="rounded bg-indigo-600 px-1.5 py-0.5 text-[9px] uppercase text-white">
                    {authUser.role}
                  </span>
                </>
              ) : (
                <>
                  <UserCircle2 className="h-3.5 w-3.5 text-slate-500" />
                  <span>Sign In / Guest</span>
                </>
              )}
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 sm:px-6 py-10 space-y-8">
        {/* Hero */}
        <section className="rounded-2xl border border-slate-200 bg-white p-6 sm:p-8 shadow-sm">
          <div className="max-w-2xl space-y-3">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 border border-indigo-200 px-3 py-1 text-xs font-semibold text-indigo-700">
              <Layers className="h-3.5 w-3.5" /> Multi-App Learning Platform
            </span>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
              Choose an App to Start Practicing
            </h1>
            <p className="text-sm text-slate-600 leading-relaxed">{PORTAL_META.subtitle}</p>
          </div>
        </section>

        {/* Apps Grid */}
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold uppercase tracking-wide text-slate-600">
              Available Applications ({PORTAL_APPS.filter((a) => a.status !== "coming_soon").length} active)
            </h2>
          </div>

          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {PORTAL_APPS.map((app) => {
              const st = ACCENT_STYLES[app.accent];
              const isComingSoon = app.status === "coming_soon";

              return (
                <div
                  key={app.id}
                  className={`flex flex-col justify-between rounded-2xl border bg-white p-6 shadow-sm transition-all ${st.border}`}
                >
                  <div className="space-y-4">
                    <div className="flex items-start justify-between gap-3">
                      <span
                        className={`inline-flex h-12 w-12 items-center justify-center rounded-xl shadow-sm ${st.iconBg}`}
                      >
                        <AppCardIcon id={app.id} />
                      </span>
                      {app.badge && (
                        <span
                          className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${st.badge}`}
                        >
                          {app.badge}
                        </span>
                      )}
                    </div>

                    <div>
                      <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                        {app.category}
                      </div>
                      <h3 className="mt-0.5 text-lg font-extrabold text-slate-900">{app.name}</h3>
                      <p className="text-xs font-semibold text-indigo-700 mt-0.5">{app.tagline}</p>
                      <p className="mt-2 text-xs leading-relaxed text-slate-600">
                        {app.description}
                      </p>
                    </div>

                    <ul className="space-y-1.5 pt-1">
                      {app.highlights.map((hl) => (
                        <li key={hl} className="flex items-start gap-2 text-xs text-slate-700">
                          <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-500 mt-0.5" />
                          <span>{hl}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="mt-6 pt-4 border-t border-slate-100">
                    {isComingSoon ? (
                      <button
                        type="button"
                        disabled
                        className={`w-full inline-flex items-center justify-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-semibold ${st.btn}`}
                      >
                        Planned · Modular Slot Ready
                      </button>
                    ) : (
                      <Link
                        href={app.href}
                        className={`w-full inline-flex items-center justify-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-semibold shadow-sm transition-colors ${st.btn}`}
                      >
                        <span>Open {app.name}</span>
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      </main>

      <footer className="border-t border-slate-200 bg-white py-4 text-center text-xs text-slate-500">
        {PORTAL_META.brandName} · Guest access enabled by default · Press{" "}
        <kbd className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px]">Alt+Shift+R</kbd>{" "}
        anytime to report an issue
      </footer>

      <AccountManagerModal
        open={accountModalOpen}
        user={authUser}
        onClose={() => setAccountModalOpen(false)}
        onAuthChanged={loadAuth}
      />
    </div>
  );
}
