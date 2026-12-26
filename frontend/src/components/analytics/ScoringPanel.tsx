"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Award,
  BarChart3,
  Calculator,
  CheckCircle2,
  Clock,
  Flame,
  Layers,
  Save,
  Trash2,
  TrendingUp,
} from "lucide-react";
import { api } from "@/lib/api";
import type { MainTab, ScoringOverview } from "@/lib/types";

interface Props {
  onNavigate?: (tab: MainTab) => void;
}

const RUBRIC_BANDS = [
  { band: 14, label: "14 · Excellent", desc: "Clear thesis, rich vocabulary, rare grammar errors" },
  { band: 11, label: "11 · Good", desc: "Coherent flow, solid CET-6 phrasing, minor slips" },
  { band: 8, label: "8 · Passing", desc: "Main points covered, some awkward expressions" },
  { band: 5, label: "5 · Basic", desc: "Incomplete development or frequent grammar gaps" },
  { band: 2, label: "2 · Weak", desc: "Minimal content or off-topic response" },
];

export function ScoringPanel({ onNavigate }: Props) {
  const [subTab, setSubTab] = useState<"self" | "action">("self");
  const [overview, setOverview] = useState<ScoringOverview | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  // Self-scoring inputs (CET-6 official weights)
  const [label, setLabel] = useState("CET-6 Self-Score Check-in");
  const [note, setNote] = useState("");
  const [la, setLa] = useState(5); // max 8 (x7.1)
  const [lb, setLb] = useState(5); // max 7 (x7.1)
  const [lc, setLc] = useState(6); // max 10 (x14.2)
  const [ra, setRa] = useState(6); // max 10 (x3.55)
  const [rb, setRb] = useState(7); // max 10 (x7.1)
  const [rc, setRc] = useState(7); // max 10 (x14.2)
  const [writingRaw, setWritingRaw] = useState(10); // max 15 -> 106.5
  const [translationRaw, setTranslationRaw] = useState(10); // max 15 -> 106.5

  const loadOverview = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getScoringOverview();
      setOverview(data);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  const liveCalc = useMemo(() => {
    const listening = Number((la * 7.1 + lb * 7.1 + lc * 14.2).toFixed(1));
    const reading = Number((ra * 3.55 + rb * 7.1 + rc * 14.2).toFixed(1));
    const writing = Number(((writingRaw / 15) * 106.5).toFixed(1));
    const translation = Number(((translationRaw / 15) * 106.5).toFixed(1));
    const total = Math.min(710, Math.round(listening + reading + writing + translation));
    return { listening, reading, writing, translation, total };
  }, [la, lb, lc, ra, rb, rc, writingRaw, translationRaw]);

  const handleSaveSelfScore = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      const res = await api.saveSelfScore({
        label: label.trim() || "CET-6 Self-Score Check-in",
        listening_a: la,
        listening_b: lb,
        listening_c: lc,
        reading_a: ra,
        reading_b: rb,
        reading_c: rc,
        writing_raw: writingRaw,
        translation_raw: translationRaw,
        note: note.trim(),
      });
      setOverview(res.overview);
      setNote("");
      setNotice(`Saved self-score: ${res.self_score.total_score_710}/710 (+20 Action Points!).`);
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteSelfScore = async (id: string) => {
    const res = await api.deleteSelfScore(id);
    setOverview(res.overview);
  };

  const targetScore = overview?.summary.target_score ?? 425;
  const gapToTarget = targetScore - liveCalc.total;

  return (
    <div className="space-y-5">
      {/* Header & Sub-Tab Switcher */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-extrabold text-slate-900 flex items-center gap-2">
              <Award className="h-5 w-5 text-indigo-600" />
              Scoring Hub · Self-Scoring &amp; Score by Action
            </h2>
            <p className="text-xs text-slate-500">
              Calculate your 710-point CET-6 self-score with official subsection weights, and track
              study points earned by action, section, and time period.
            </p>
          </div>
          <div className="flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 p-1 text-xs">
            <button
              type="button"
              onClick={() => setSubTab("self")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-bold ${
                subTab === "self"
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "text-slate-600 hover:bg-slate-200/70"
              }`}
            >
              <Calculator className="h-3.5 w-3.5" /> Self-Scoring (710)
            </button>
            <button
              type="button"
              onClick={() => setSubTab("action")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-bold ${
                subTab === "action"
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "text-slate-600 hover:bg-slate-200/70"
              }`}
            >
              <BarChart3 className="h-3.5 w-3.5" /> Score by Action / Section
            </button>
          </div>
        </div>

        {/* Summary KPI Strip */}
        {overview && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-3">
              <div className="text-[10px] font-bold uppercase text-indigo-700">Total Action Points</div>
              <div className="mt-0.5 text-xl font-extrabold text-indigo-950">
                {overview.summary.total_points} <span className="text-xs font-semibold">pts</span>
              </div>
              <div className="text-[11px] font-semibold text-indigo-700">{overview.summary.level}</div>
            </div>
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-3">
              <div className="text-[10px] font-bold uppercase text-emerald-700">Today / Last 7d</div>
              <div className="mt-0.5 text-xl font-extrabold text-emerald-950">
                +{overview.summary.points_today}{" "}
                <span className="text-xs font-semibold text-emerald-700">/ +{overview.summary.points_7d}</span>
              </div>
              <div className="text-[11px] text-emerald-700">Active momentum</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
              <div className="text-[10px] font-bold uppercase text-slate-500">Latest Self-Score</div>
              <div className="mt-0.5 text-xl font-extrabold text-slate-900">
                {overview.summary.latest_self_score !== null
                  ? `${overview.summary.latest_self_score} / 710`
                  : "Not logged"}
              </div>
              <div className="text-[11px] text-slate-500">Target: {overview.summary.target_score}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
              <div className="text-[10px] font-bold uppercase text-slate-500">Latest Exam Score</div>
              <div className="mt-0.5 text-xl font-extrabold text-slate-900">
                {overview.summary.latest_exam_score} / 710
              </div>
              <div className="text-[11px] text-slate-500">Recorded attempt</div>
            </div>
          </div>
        )}
      </div>

      {notice && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-bold text-emerald-800">
          <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {/* ========== SUB-TAB 1: SELF-SCORING CALCULATOR ========== */}
      {subTab === "self" && (
        <div className="space-y-5">
          <form
            onSubmit={handleSaveSelfScore}
            className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-5"
          >
            {/* Live Total Banner */}
            <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-indigo-200 bg-gradient-to-r from-indigo-600 to-sky-600 p-4 text-white">
              <div>
                <div className="text-[11px] font-bold uppercase tracking-wider text-indigo-100">
                  Live CET-6 Self-Score Estimate
                </div>
                <div className="text-3xl font-black">
                  {liveCalc.total} <span className="text-base font-semibold text-indigo-100">/ 710</span>
                </div>
                <div className="mt-0.5 text-xs text-indigo-100">
                  {gapToTarget <= 0
                    ? `Target ${targetScore} reached (+${Math.abs(gapToTarget)} pts above goal!)`
                    : `${gapToTarget} pts to reach your target of ${targetScore}`}
                </div>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                <div className="rounded-xl bg-white/15 px-3 py-2 text-center">
                  <div className="text-[10px] text-indigo-100">Listening</div>
                  <div className="font-extrabold">{liveCalc.listening}</div>
                </div>
                <div className="rounded-xl bg-white/15 px-3 py-2 text-center">
                  <div className="text-[10px] text-indigo-100">Reading</div>
                  <div className="font-extrabold">{liveCalc.reading}</div>
                </div>
                <div className="rounded-xl bg-white/15 px-3 py-2 text-center">
                  <div className="text-[10px] text-indigo-100">Writing</div>
                  <div className="font-extrabold">{liveCalc.writing}</div>
                </div>
                <div className="rounded-xl bg-white/15 px-3 py-2 text-center">
                  <div className="text-[10px] text-indigo-100">Translation</div>
                  <div className="font-extrabold">{liveCalc.translation}</div>
                </div>
              </div>
            </div>

            {/* Listening & Reading Sliders */}
            <div className="grid gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-slate-200 p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-slate-900">Listening (Max 248.5)</h3>
                  <span className="text-xs font-extrabold text-indigo-700">{liveCalc.listening} pts</span>
                </div>
                {[
                  { label: "Section A · Long Conversations (8 Qs × 7.1)", val: la, set: setLa, max: 8 },
                  { label: "Section B · Passages (7 Qs × 7.1)", val: lb, set: setLb, max: 7 },
                  { label: "Section C · Lectures/Talks (10 Qs × 14.2)", val: lc, set: setLc, max: 10 },
                ].map((row) => (
                  <div key={row.label} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="text-slate-600">{row.label}</span>
                      <span className="font-bold text-slate-900">
                        {row.val} / {row.max}
                      </span>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={row.max}
                      value={row.val}
                      onChange={(e) => row.set(Number(e.target.value))}
                      className="w-full accent-indigo-600"
                    />
                  </div>
                ))}
              </div>

              <div className="rounded-xl border border-slate-200 p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-slate-900">Reading (Max 248.5)</h3>
                  <span className="text-xs font-extrabold text-indigo-700">{liveCalc.reading} pts</span>
                </div>
                {[
                  { label: "Section A · Banked Cloze (10 Qs × 3.55)", val: ra, set: setRa, max: 10 },
                  { label: "Section B · Paragraph Matching (10 Qs × 7.1)", val: rb, set: setRb, max: 10 },
                  { label: "Section C · Careful Reading (10 Qs × 14.2)", val: rc, set: setRc, max: 10 },
                ].map((row) => (
                  <div key={row.label} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="text-slate-600">{row.label}</span>
                      <span className="font-bold text-slate-900">
                        {row.val} / {row.max}
                      </span>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={row.max}
                      value={row.val}
                      onChange={(e) => row.set(Number(e.target.value))}
                      className="w-full accent-indigo-600"
                    />
                  </div>
                ))}
              </div>
            </div>

            {/* Writing & Translation Rubric Self-Grade */}
            <div className="grid gap-4 md:grid-cols-2">
              {[
                {
                  title: "Writing Rubric (Max 106.5)",
                  scaled: liveCalc.writing,
                  raw: writingRaw,
                  setRaw: setWritingRaw,
                },
                {
                  title: "Translation Rubric (Max 106.5)",
                  scaled: liveCalc.translation,
                  raw: translationRaw,
                  setRaw: setTranslationRaw,
                },
              ].map((sec) => (
                <div key={sec.title} className="rounded-xl border border-slate-200 p-4 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-slate-900">{sec.title}</h3>
                    <span className="text-xs font-extrabold text-indigo-700">
                      {sec.raw}/15 → {sec.scaled} pts
                    </span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={15}
                    step={0.5}
                    value={sec.raw}
                    onChange={(e) => sec.setRaw(Number(e.target.value))}
                    className="w-full accent-indigo-600"
                  />
                  <div className="flex flex-wrap gap-1.5">
                    {RUBRIC_BANDS.map((b) => (
                      <button
                        key={b.band}
                        type="button"
                        title={b.desc}
                        onClick={() => sec.setRaw(b.band)}
                        className={`rounded-lg border px-2 py-1 text-[11px] font-semibold ${
                          sec.raw === b.band
                            ? "border-indigo-500 bg-indigo-50 text-indigo-800"
                            : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                        }`}
                      >
                        {b.label}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>

            {/* Save Check-in Controls */}
            <div className="grid gap-3 sm:grid-cols-3 items-end">
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">
                  Check-in Label
                </label>
                <input
                  type="text"
                  value={label}
                  onChange={(e) => setLabel(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">
                  Reflection Note (Optional)
                </label>
                <input
                  type="text"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="e.g., Improved Listening C pace, need Reading A vocab"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                <Save className="h-4 w-4" />
                {saving ? "Saving..." : "Save Self-Score (+20 pts)"}
              </button>
            </div>
          </form>

          {/* Saved Self-Score History */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <h3 className="text-sm font-bold text-slate-900">Saved Self-Score History</h3>
            {!overview || overview.self_scores.length === 0 ? (
              <p className="text-xs text-slate-500">
                No self-scores saved yet. Adjust the sliders above and click Save Self-Score to track your progress.
              </p>
            ) : (
              <div className="space-y-2">
                {overview.self_scores.map((s) => (
                  <div
                    key={s.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50/70 px-3.5 py-2.5 text-xs"
                  >
                    <div>
                      <div className="font-bold text-slate-900">
                        {s.label}{" "}
                        <span className="ml-1 rounded-full bg-indigo-100 px-2 py-0.5 text-indigo-800">
                          {s.total_score_710} / 710
                        </span>
                      </div>
                      <div className="text-[11px] text-slate-500">
                        L {s.listening_score} · R {s.reading_score} · W {s.writing_score} · T{" "}
                        {s.translation_score} · {s.created_at.slice(0, 10)}
                      </div>
                      {s.note && <div className="mt-0.5 text-[11px] text-slate-600">{s.note}</div>}
                    </div>
                    <button
                      type="button"
                      onClick={() => void handleDeleteSelfScore(s.id)}
                      className="rounded-lg border border-slate-200 bg-white p-1.5 text-slate-400 hover:text-rose-600 hover:border-rose-200"
                      title="Delete self-score"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ========== SUB-TAB 2: SCORE BY ACTION / SECTION / PERIOD ========== */}
      {subTab === "action" && overview && (
        <div className="space-y-5">
          {/* Level Progress Bar */}
          <div className="rounded-2xl border border-amber-200 bg-gradient-to-r from-amber-50 to-orange-50 p-4 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="inline-flex items-center gap-1.5 font-extrabold text-amber-950">
                <Flame className="h-4 w-4 text-amber-600" />
                Current Rank: {overview.summary.level}
              </span>
              <span className="font-semibold text-amber-800">
                {overview.summary.points_to_next > 0
                  ? `${overview.summary.points_to_next} pts to ${overview.summary.next_level}`
                  : "Top Tier Achieved!"}
              </span>
            </div>
            <div className="h-2.5 w-full overflow-hidden rounded-full bg-amber-200/70">
              <div
                className="h-full rounded-full bg-amber-500 transition-all"
                style={{ width: `${overview.summary.progress_pct}%` }}
              />
            </div>
          </div>

          {/* Score by Action */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <div className="flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-indigo-600" />
              <h3 className="text-sm font-bold text-slate-900">Score by Action</h3>
            </div>
            <div className="space-y-2.5">
              {overview.by_action.map((row) => (
                <div
                  key={row.action}
                  className="rounded-xl border border-slate-200 p-3 space-y-1.5 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="font-bold text-slate-800">
                      {row.label}{" "}
                      <span className="font-normal text-slate-500">
                        ({row.count} × +{row.points_per} pts)
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-extrabold text-indigo-700">{row.points} pts</span>
                      {onNavigate && row.tab !== "scoring" && (
                        <button
                          type="button"
                          onClick={() => onNavigate(row.tab as MainTab)}
                          className="rounded-md border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
                        >
                          Earn More
                        </button>
                      )}
                    </div>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full bg-indigo-600"
                      style={{ width: `${Math.max(row.points > 0 ? 4 : 0, row.share_pct)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Score by Section & By Period */}
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
              <div className="flex items-center gap-2">
                <Layers className="h-4 w-4 text-sky-600" />
                <h3 className="text-sm font-bold text-slate-900">Score by Section</h3>
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                {overview.by_section.map((sec) => (
                  <button
                    key={sec.section}
                    type="button"
                    onClick={() => onNavigate?.(sec.tab as MainTab)}
                    className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-left hover:border-indigo-300 hover:bg-indigo-50/40 transition-colors"
                  >
                    <div className="font-bold text-slate-800">{sec.label}</div>
                    <div className="mt-1 text-base font-extrabold text-indigo-700">
                      {sec.points} pts
                    </div>
                    <div className="text-[11px] text-slate-500">{sec.actions_count} actions</div>
                  </button>
                ))}
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
              <div className="flex items-center gap-2">
                <Clock className="h-4 w-4 text-emerald-600" />
                <h3 className="text-sm font-bold text-slate-900">Score by Time Period</h3>
              </div>
              <div className="space-y-2 text-xs">
                {overview.by_period.map((p) => (
                  <div
                    key={p.period}
                    className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50/70 px-4 py-3"
                  >
                    <span className="font-bold text-slate-700">{p.label}</span>
                    <span className="text-base font-extrabold text-emerald-700">{p.points} pts</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {loading && !overview && (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
          Loading scoring breakdown...
        </div>
      )}
    </div>
  );
}
