"use client";

import React from "react";
import {
  BookOpen,
  Bug,
  Compass,
  Eye,
  EyeOff,
  MessageSquare,
  PanelLeft,
  PanelRight,
  PanelTop,
  Settings,
  Type,
  UserCircle2,
  Volume2,
  X,
} from "lucide-react";
import { useAudioCoordinator } from "@/lib/audio";
import type { WordbookCatalogItem } from "@/lib/types";

export type MenuPosition = "top" | "right" | "left";
export type DeviceClass = "pc" | "tablet" | "mobile";

interface SetupModalProps {
  open: boolean;
  onClose: () => void;
  menuPosition: MenuPosition;
  onChangeMenuPosition: (pos: MenuPosition) => void;
  menuHidden: boolean;
  onToggleMenuHidden: () => void;
  openPanels: { main: boolean; chat: boolean; demo: boolean };
  openCount: number;
  onTogglePanel: (key: "main" | "chat" | "demo") => void;
  deviceClass: DeviceClass;
  deviceFonts: Record<DeviceClass, number>;
  devicePresets: Record<DeviceClass, { label: string; px: number }[]>;
  minFontPx: number;
  maxFontPx: number;
  onChangeDeviceFont: (dev: DeviceClass, px: number) => void;
  onResetFonts: () => void;
  defaultWordbook: string;
  wordbooks: WordbookCatalogItem[];
  onChangeDefaultWordbook: (bookId: string) => void;
  showChinese: boolean;
  onChangeShowChinese: (show: boolean) => void;
  onOpenAccount: () => void;
  onOpenReport: () => void;
}

export function SetupModal({
  open,
  onClose,
  menuPosition,
  onChangeMenuPosition,
  menuHidden,
  onToggleMenuHidden,
  openPanels,
  openCount,
  onTogglePanel,
  deviceClass,
  deviceFonts,
  devicePresets,
  minFontPx,
  maxFontPx,
  onChangeDeviceFont,
  onResetFonts,
  defaultWordbook,
  wordbooks,
  onChangeDefaultWordbook,
  showChinese,
  onChangeShowChinese,
  onOpenAccount,
  onOpenReport,
}: SetupModalProps) {
  const audio = useAudioCoordinator();

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[1px]"
      onClick={onClose}
    >
      <div
        className="w-full max-w-lg max-h-[88vh] overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <Settings className="h-4 w-4 text-indigo-600" />
            <h2 className="text-sm font-bold text-slate-900">Workspace Setup</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close setup"
            className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-5 space-y-5 text-xs">
          {/* 1. Menu Layout & Visibility */}
          <section className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="font-bold text-slate-800">Menu &amp; Controls Position</span>
              <button
                type="button"
                onClick={onToggleMenuHidden}
                className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[11px] font-semibold ${
                  menuHidden
                    ? "border-indigo-300 bg-indigo-50 text-indigo-700"
                    : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                }`}
              >
                {menuHidden ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
                {menuHidden ? "Show Menu" : "Hide Menu"}
              </button>
            </div>
            <div className="grid grid-cols-3 gap-2">
              {(
                [
                  { id: "top" as const, label: "Top Bar", icon: PanelTop },
                  { id: "right" as const, label: "Right Menu", icon: PanelRight },
                  { id: "left" as const, label: "Left Menu", icon: PanelLeft },
                ] as const
              ).map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => onChangeMenuPosition(id)}
                  className={`flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2 font-semibold transition-colors ${
                    menuPosition === id
                      ? "border-indigo-600 bg-indigo-50 text-indigo-800 shadow-sm"
                      : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {label}
                </button>
              ))}
            </div>
          </section>

          {/* 2. Visible Workspace Panels */}
          <section className="space-y-2 border-t border-slate-100 pt-4">
            <div className="font-bold text-slate-800">Visible Workspace Panels (Desktop)</div>
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                disabled={openPanels.main && openCount <= 1}
                onClick={() => onTogglePanel("main")}
                className={`flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2 font-semibold transition-colors disabled:opacity-60 ${
                  openPanels.main
                    ? "border-indigo-600 bg-indigo-600 text-white"
                    : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                }`}
              >
                Main Function
              </button>
              <button
                type="button"
                disabled={openPanels.chat && openCount <= 1}
                onClick={() => onTogglePanel("chat")}
                className={`flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2 font-semibold transition-colors disabled:opacity-60 ${
                  openPanels.chat
                    ? "border-indigo-600 bg-indigo-600 text-white"
                    : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                }`}
              >
                <MessageSquare className="h-3.5 w-3.5" />
                AI Coach
              </button>
              <button
                type="button"
                disabled={openPanels.demo && openCount <= 1}
                onClick={() => onTogglePanel("demo")}
                className={`flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2 font-semibold transition-colors disabled:opacity-60 ${
                  openPanels.demo
                    ? "border-emerald-600 bg-emerald-600 text-white"
                    : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                }`}
              >
                <Compass className="h-3.5 w-3.5" />
                Demo &amp; Assist
              </button>
            </div>
          </section>

          {/* 3. Font Size by Device */}
          <section className="space-y-3 border-t border-slate-100 pt-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5 font-bold text-slate-800">
                <Type className="h-3.5 w-3.5 text-indigo-600" />
                Font Size by Device
              </div>
              <button
                type="button"
                onClick={onResetFonts}
                className="text-[11px] font-semibold text-indigo-600 hover:underline"
              >
                Reset Defaults
              </button>
            </div>

            <div className="flex items-center gap-1.5">
              <span className="text-[11px] text-slate-500 uppercase font-semibold mr-1">
                Quick ({deviceClass}):
              </span>
              {devicePresets[deviceClass].map((opt) => (
                <button
                  key={opt.label}
                  type="button"
                  onClick={() => onChangeDeviceFont(deviceClass, opt.px)}
                  className={`rounded-lg border px-2.5 py-1 text-[11px] font-semibold ${
                    deviceFonts[deviceClass] === opt.px
                      ? "border-indigo-600 bg-indigo-600 text-white"
                      : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  {opt.label} ({opt.px}px)
                </button>
              ))}
            </div>

            <div className="space-y-2.5">
              {(["pc", "tablet", "mobile"] as DeviceClass[]).map((dev) => (
                <div key={dev} className="space-y-1">
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="font-semibold text-slate-700 uppercase">
                      {dev}
                      {dev === deviceClass && (
                        <span className="ml-1.5 rounded bg-indigo-50 px-1.5 py-0.5 text-[9px] text-indigo-700">
                          Active
                        </span>
                      )}
                    </span>
                    <span className="tabular-nums font-bold text-indigo-700">{deviceFonts[dev]}px</span>
                  </div>
                  <input
                    type="range"
                    min={minFontPx}
                    max={maxFontPx}
                    step={1}
                    value={deviceFonts[dev]}
                    onChange={(e) => onChangeDeviceFont(dev, Number(e.target.value))}
                    className="w-full accent-indigo-600"
                  />
                </div>
              ))}
            </div>
          </section>

          {/* 4. Default Audio Narrator Voice */}
          <section className="space-y-2 border-t border-slate-100 pt-4">
            <div className="flex items-center gap-1.5 font-bold text-slate-800">
              <Volume2 className="h-3.5 w-3.5 text-indigo-600" />
              Default Audio Voice (Listening &amp; Reading)
            </div>
            <div className="flex items-center gap-2">
              <select
                value={audio.voicePreset}
                onChange={(e) => audio.setVoicePreset(e.target.value)}
                className="flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              >
                {audio.voices.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.name} ({v.accent} · {v.sex}) — {v.characteristics}
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={() => audio.previewVoice(audio.voicePreset)}
                className="rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
              >
                Preview
              </button>
            </div>
          </section>

          {/* 4b. Global Default Wordbook Scope */}
          <section className="space-y-2 border-t border-slate-100 pt-4">
            <div className="flex items-center gap-1.5 font-bold text-slate-800">
              <BookOpen className="h-3.5 w-3.5 text-indigo-600" />
              Default Wordbook Scope (Global)
            </div>
            <p className="text-[11px] text-slate-500">
              Applies as the default vocabulary scope across FlashCard, Timed Word Rush, Fun Play, Arena, and Custom Exam. You can override it locally inside each tool.
            </p>
            <select
              value={defaultWordbook}
              onChange={(e) => onChangeDefaultWordbook(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs font-semibold text-slate-800"
            >
              {wordbooks.length > 0 ? (
                wordbooks.map((wb) => (
                  <option key={wb.id} value={wb.id}>
                    {wb.name} ({wb.total_words} words)
                  </option>
                ))
              ) : (
                <option value="cet6_core">CET-6 Official Syllabus Core (50 words)</option>
              )}
            </select>

            <label className="mt-2 flex items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 cursor-pointer">
              <div>
                <div className="font-bold text-slate-800">Show Chinese Information (Global)</div>
                <div className="text-[11px] text-slate-500">
                  Show Chinese meanings/clues in FlashCard, word games, and Arena. Turn off for English-only immersion (overridable per tool).
                </div>
              </div>
              <input
                type="checkbox"
                checked={showChinese}
                onChange={(e) => onChangeShowChinese(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              />
            </label>
          </section>

          {/* 5. Quick Actions */}
          <section className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-4">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  onClose();
                  onOpenAccount();
                }}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
              >
                <UserCircle2 className="h-3.5 w-3.5" /> Account &amp; Billing
              </button>
              <button
                type="button"
                onClick={() => {
                  onClose();
                  onOpenReport();
                }}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
              >
                <Bug className="h-3.5 w-3.5 text-rose-500" /> Report Bug / ER
              </button>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg bg-indigo-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              Done
            </button>
          </section>
        </div>
      </div>
    </div>
  );
}
