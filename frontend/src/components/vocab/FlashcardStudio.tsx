"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Download,
  Flame,
  Headphones,
  Layers,
  ListChecks,
  Plus,
  RotateCcw,
  Sparkles,
  Trash2,
  Upload,
  Volume2,
} from "lucide-react";
import { api } from "@/lib/api";
import type { FlashcardDeck, FlashcardStats, VocabCard, WordbookCatalogItem } from "@/lib/types";
import { FunPlayPanel } from "@/components/vocab/FunPlayPanel";

type StudyMode = "flip" | "cloze" | "dictation" | "quiz";
type FilterMode = "due" | "all" | "new" | "leeches" | "mastered";
type Rating = "again" | "hard" | "good" | "easy";

interface Props {
  defaultWordbook?: string;
  defaultShowChinese?: boolean;
  onRefreshParent: () => void;
  onAskChat: (prompt: string, extra?: { section?: string }) => void;
}

function formatCardMeaning(card: { meaning?: string; meaning_en?: string; word?: string }, showChinese: boolean): string {
  if (showChinese) {
    return card.meaning || card.meaning_en || "";
  }
  if (card.meaning_en && card.meaning_en.trim()) return card.meaning_en.trim();
  const stripped = (card.meaning || "").replace(/[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+/g, "").trim();
  return stripped || "(English definition unavailable — use audio or AI Coach)";
}

function speakText(text: string, lang: "en-US" | "en-GB" = "en-US") {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = lang;
    utter.rate = 0.95;
    window.speechSynthesis.speak(utter);
  } catch {
    // ignore speech errors
  }
}

function maskWordInSentence(sentence: string, word: string): string {
  if (!sentence) return `Fill in the blank: _____`;
  const escaped = word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const re = new RegExp(`\\b${escaped}[a-z]*\\b`, "gi");
  if (re.test(sentence)) return sentence.replace(re, "______");
  return `${sentence} (Target: ______)`;
}

export function FlashcardStudio({
  defaultWordbook = "cet6_core",
  defaultShowChinese = true,
  onRefreshParent,
  onAskChat,
}: Props) {
  const [showChinese, setShowChinese] = useState<boolean>(defaultShowChinese);
  const [showChineseOverridden, setShowChineseOverridden] = useState(false);

  useEffect(() => {
    if (!showChineseOverridden) {
      setShowChinese(defaultShowChinese);
    }
  }, [defaultShowChinese, showChineseOverridden]);
  const [decks, setDecks] = useState<FlashcardDeck[]>([]);
  const [wordbooks, setWordbooks] = useState<WordbookCatalogItem[]>([]);
  const [stats, setStats] = useState<FlashcardStats | null>(null);
  const [cards, setCards] = useState<VocabCard[]>([]);
  const [allCards, setAllCards] = useState<VocabCard[]>([]);

  const [selectedDeck, setSelectedDeck] = useState<string>("all");
  const [filterMode, setFilterMode] = useState<FilterMode>("due");
  const [studyMode, setStudyMode] = useState<StudyMode>("flip");
  const [viewTab, setViewTab] = useState<"study" | "play" | "browse" | "manage">("study");

  const [cardIdx, setCardIdx] = useState(0);
  const [revealed, setRevealed] = useState(false);
  const [typedAnswer, setTypedAnswer] = useState("");
  const [checkResult, setCheckResult] = useState<"idle" | "correct" | "wrong">("idle");
  const [quizChoice, setQuizChoice] = useState<string>("");
  const [accent, setAccent] = useState<"en-US" | "en-GB">("en-US");
  const [listeningVoice, setListeningVoice] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");

  // Add / Import form state
  const [newWord, setNewWord] = useState("");
  const [newMeaning, setNewMeaning] = useState("");
  const [newSentence, setNewSentence] = useState("");
  const [newPhonetic, setNewPhonetic] = useState("");
  const [newPos, setNewPos] = useState("");
  const [newMnemonic, setNewMnemonic] = useState("");
  const [csvText, setCsvText] = useState("");

  const loadAll = useCallback(async () => {
    try {
      const [decksRes, statsRes, filteredRes, allRes, wbRes] = await Promise.all([
        api.flashcardsDecks(),
        api.flashcardsStats(),
        api.flashcardsList(selectedDeck, filterMode),
        api.flashcardsList("all", "all"),
        api.flashcardsWordbooks(),
      ]);
      setDecks(decksRes.decks || []);
      setStats(statsRes);
      setCards(filteredRes.cards || []);
      setAllCards(allRes.cards || []);
      setWordbooks(wbRes.wordbooks || []);
    } catch {
      // ignore transient load error
    }
  }, [selectedDeck, filterMode]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  useEffect(() => {
    setCardIdx(0);
    setRevealed(false);
    setTypedAnswer("");
    setCheckResult("idle");
    setQuizChoice("");
  }, [selectedDeck, filterMode, studyMode]);

  const activeCard = cards[cardIdx] || cards[0] || null;

  const quizOptions = useMemo(() => {
    if (!activeCard) return [];
    const targetMeaning = formatCardMeaning(activeCard, showChinese);
    const distractors = allCards
      .filter((c) => c.id !== activeCard.id)
      .map((c) => formatCardMeaning(c, showChinese))
      .filter((m) => m && m !== targetMeaning)
      .slice(0, 12);
    const picked = distractors.slice(0, 3);
    const fallbacks = showChinese
      ? ["临时性的；暂时的", "显著的；引人注目的", "复杂的；错综的"]
      : ["temporary or short-lived", "notably significant or striking", "complex and multifaceted"];
    while (picked.length < 3) {
      picked.push(fallbacks[picked.length] || (showChinese ? "其他释义" : "another definition"));
    }
    const combined = [targetMeaning, ...picked];
    // Deterministic shuffle per card id
    const seed = activeCard.id.split("").reduce((acc, ch) => acc + ch.charCodeAt(0), 0);
    return combined.sort((a, b) => ((a.length * 13 + seed) % 17) - ((b.length * 13 + seed) % 17));
  }, [activeCard, allCards, showChinese]);

  const handleRate = useCallback(
    async (rating: Rating) => {
      if (!activeCard || busy) return;
      setBusy(true);
      try {
        await api.flashcardsReview(activeCard.id, rating);
        setRevealed(false);
        setTypedAnswer("");
        setCheckResult("idle");
        setQuizChoice("");
        if (filterMode === "due" || filterMode === "new") {
          // Rated card leaves the due/new queue; stay at same index (or wrap if at end)
          setCardIdx((i) => (i >= Math.max(0, cards.length - 2) ? 0 : i));
        } else if (cardIdx + 1 < cards.length) {
          setCardIdx((i) => i + 1);
        } else {
          setCardIdx(0);
        }
        await loadAll();
        onRefreshParent();
      } finally {
        setBusy(false);
      }
    },
    [activeCard, busy, cardIdx, cards.length, filterMode, loadAll, onRefreshParent]
  );

  const startVoiceInput = useCallback(() => {
    if (typeof window === "undefined") return;
    const w = window as unknown as {
      SpeechRecognition?: new () => {
        lang: string;
        interimResults: boolean;
        maxAlternatives: number;
        onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
        onerror: (() => void) | null;
        onend: (() => void) | null;
        start: () => void;
      };
      webkitSpeechRecognition?: new () => {
        lang: string;
        interimResults: boolean;
        maxAlternatives: number;
        onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
        onerror: (() => void) | null;
        onend: (() => void) | null;
        start: () => void;
      };
    };
    const Rec = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!Rec) {
      setNotice("Voice input is not supported in this browser — type or tap letter tiles instead.");
      return;
    }
    try {
      const rec = new Rec();
      rec.lang = accent;
      rec.interimResults = false;
      rec.maxAlternatives = 1;
      setListeningVoice(true);
      rec.onresult = (ev) => {
        const transcript = (ev.results?.[0]?.[0]?.transcript || "").trim();
        if (transcript) {
          setTypedAnswer(transcript.replace(/[^a-zA-Z\s-]/g, "").trim());
        }
      };
      rec.onerror = () => setListeningVoice(false);
      rec.onend = () => setListeningVoice(false);
      rec.start();
    } catch {
      setListeningVoice(false);
    }
  }, [accent]);

  const cardLetterTiles = useMemo(() => {
    if (!activeCard) return [];
    const chars = activeCard.word.replace(/[^a-zA-Z]/g, "").toLowerCase().split("");
    const seed = activeCard.id.split("").reduce((acc, ch) => acc + ch.charCodeAt(0), 0);
    return chars
      .map((ch, idx) => ({ ch, idx }))
      .sort((a, b) => ((a.ch.charCodeAt(0) * 17 + a.idx * 7 + seed) % 23) - ((b.ch.charCodeAt(0) * 17 + b.idx * 7 + seed) % 23));
  }, [activeCard]);

  const usedCardTileIndices = useMemo(() => {
    const used: number[] = [];
    const cleaned = typedAnswer.replace(/[^a-zA-Z]/g, "").toLowerCase();
    for (const ch of cleaned) {
      const pos = cardLetterTiles.findIndex((t, idx) => t.ch === ch && !used.includes(idx));
      if (pos !== -1) used.push(pos);
    }
    return new Set(used);
  }, [typedAnswer, cardLetterTiles]);

  // Keyboard shortcuts: Smart Flip (Space + 1-4 rate) & Quick Recall Quiz (1-4 pick option, then 1-4 rate)
  useEffect(() => {
    if (viewTab !== "study" || !activeCard) return;
    if (studyMode !== "flip" && studyMode !== "quiz") return;
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) return;
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (studyMode === "flip" && e.code === "Space") {
        e.preventDefault();
        setRevealed((r) => !r);
        return;
      }
      if (studyMode === "quiz" && !quizChoice && /^[1-4]$/.test(e.key)) {
        const opt = quizOptions[Number(e.key) - 1];
        if (opt) {
          e.preventDefault();
          setQuizChoice(opt);
          setRevealed(true);
        }
        return;
      }
      if (revealed && e.key === "1") {
        void handleRate("again");
      } else if (revealed && e.key === "2") {
        void handleRate("hard");
      } else if (revealed && e.key === "3") {
        void handleRate("good");
      } else if (revealed && e.key === "4") {
        void handleRate("easy");
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [viewTab, studyMode, activeCard, revealed, quizChoice, quizOptions, handleRate]);

  const handleLoadWordbook = async (bookId: string, batchSize: number) => {
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.flashcardsLoadWordbook(bookId, batchSize);
      setWordbooks(res.wordbooks || []);
      setNotice(
        res.added > 0
          ? `Loaded ${res.added} new words from "${res.book_name}" (${res.remaining} remaining).`
          : `All words from "${res.book_name}" are already in your FlashCard decks.`
      );
      await loadAll();
      onRefreshParent();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Failed to load wordbook.");
    } finally {
      setBusy(false);
    }
  };

  const handleImportFile = async (file: File | null) => {
    if (!file) return;
    setBusy(true);
    setNotice(null);
    try {
      const base64 = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => {
          const result = String(reader.result || "");
          const comma = result.indexOf(",");
          resolve(comma >= 0 ? result.slice(comma + 1) : result);
        };
        reader.onerror = () => reject(new Error("Could not read file."));
        reader.readAsDataURL(file);
      });
      const res = await api.flashcardsImportFile({
        filename: file.name,
        content_base64: base64,
        deck_id: "custom",
      });
      setWordbooks(res.wordbooks || []);
      setNotice(
        `Imported ${res.imported} new words from ${file.name} (${res.format.toUpperCase()}, ${res.encoding}; skipped ${res.skipped_duplicates} duplicates).`
      );
      await loadAll();
      onRefreshParent();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "File import failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleSeedCet6 = async () => {
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.flashcardsSeedCet6();
      setNotice(
        res.added > 0
          ? `Loaded ${res.added} CET-6 High-Frequency Core flashcards into your deck.`
          : "All 18 CET-6 High-Frequency Core flashcards are already in your deck."
      );
      setSelectedDeck("cet6_core");
      setFilterMode("due");
      await loadAll();
      onRefreshParent();
    } finally {
      setBusy(false);
    }
  };

  const handleCreateCard = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newWord.trim()) return;
    setBusy(true);
    setNotice(null);
    try {
      await api.flashcardsCreate({
        word: newWord.trim(),
        meaning: newMeaning.trim(),
        source_sentence: newSentence.trim(),
        phonetic: newPhonetic.trim(),
        pos: newPos.trim(),
        mnemonic: newMnemonic.trim(),
        deck_id: "custom",
      });
      setNewWord("");
      setNewMeaning("");
      setNewSentence("");
      setNewPhonetic("");
      setNewPos("");
      setNewMnemonic("");
      setNotice("Flashcard added to My Custom Deck.");
      await loadAll();
      onRefreshParent();
    } finally {
      setBusy(false);
    }
  };

  const handleImportCsv = async () => {
    if (!csvText.trim()) return;
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.flashcardsImportCsv(csvText, "custom");
      setCsvText("");
      setNotice(`Imported ${res.imported} flashcards into My Custom Deck.`);
      await loadAll();
      onRefreshParent();
    } finally {
      setBusy(false);
    }
  };

  const handleExportCsv = () => {
    const header = "word,meaning,source_sentence,phonetic,pos,deck_id,stability,lapses";
    const rows = allCards.map((c) =>
      [c.word, c.meaning, c.source_sentence, c.phonetic || "", c.pos || "", c.deck_id || "context", c.stability ?? 0, c.lapses ?? 0]
        .map((v) => `"${String(v).replace(/"/g, '""')}"`)
        .join(",")
    );
    const blob = new Blob([[header, ...rows].join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "wordrememberwai-flashcards.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleCheckTyped = (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeCard) return;
    const isOk = typedAnswer.trim().toLowerCase() === activeCard.word.trim().toLowerCase();
    setCheckResult(isOk ? "correct" : "wrong");
    setRevealed(true);
  };

  const filteredBrowse = allCards.filter((c) => {
    if (selectedDeck !== "all" && (c.deck_id || "context") !== selectedDeck) return false;
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return c.word.toLowerCase().includes(q) || c.meaning.toLowerCase().includes(q);
  });

  const maxForecast = Math.max(1, ...(stats?.forecast_14d.map((d) => d.due) || [1]));

  return (
    <div className="space-y-4">
      {/* KPI & Exam-Date Pacing Strip */}
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
        <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 p-3">
          <div className="text-[11px] font-semibold text-indigo-700">Due Today</div>
          <div className="text-xl font-extrabold text-indigo-900">{stats?.due_today ?? 0}</div>
        </div>
        <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3">
          <div className="text-[11px] font-semibold text-emerald-700">Avg Retention</div>
          <div className="text-xl font-extrabold text-emerald-900">{stats?.avg_retention_pct ?? 100}%</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-3">
          <div className="text-[11px] font-semibold text-slate-500">Mastered</div>
          <div className="text-xl font-extrabold text-slate-900">
            {stats?.mastered_count ?? 0} <span className="text-xs font-normal text-slate-400">/ {stats?.total ?? 0}</span>
          </div>
        </div>
        <div className="rounded-xl border border-rose-200 bg-rose-50/70 p-3">
          <div className="text-[11px] font-semibold text-rose-700">Leeches (≥4)</div>
          <div className="text-xl font-extrabold text-rose-800">{stats?.leeches_count ?? 0}</div>
        </div>
        <div className="col-span-2 sm:col-span-1 rounded-xl border border-amber-200 bg-amber-50/70 p-3">
          <div className="text-[11px] font-semibold text-amber-800">Exam Pacing</div>
          <div className="text-sm font-extrabold text-amber-950">
            {stats?.recommended_new_per_day ?? 0} new/day
          </div>
          <div className="text-[10px] text-amber-700">{stats?.days_until_exam ?? 30}d to CET-6</div>
        </div>
      </div>

      {/* Deck Bar + View Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-3 shadow-2xs">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setSelectedDeck("all")}
            className={`rounded-lg px-2.5 py-1 text-xs font-semibold ${
              selectedDeck === "all" ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"
            }`}
          >
            All Decks ({stats?.total ?? allCards.length})
          </button>
          {decks.map((d) => (
            <button
              key={d.id}
              type="button"
              onClick={() => setSelectedDeck(d.id)}
              className={`rounded-lg px-2.5 py-1 text-xs font-semibold ${
                selectedDeck === d.id ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {d.name} ({d.due} due / {d.total})
            </button>
          ))}
          <button
            type="button"
            onClick={() => void handleSeedCet6()}
            disabled={busy}
            className="inline-flex items-center gap-1 rounded-lg border border-emerald-300 bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
          >
            <Sparkles className="h-3.5 w-3.5" /> Load CET-6 Core (18)
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            title={showChineseOverridden ? "Local hint language override" : "Inherited from Setup"}
            className="inline-flex items-center gap-0.5 rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs"
          >
            <span className="px-1.5 text-[11px] font-semibold text-slate-500">Hints:</span>
            <button
              type="button"
              onClick={() => {
                setShowChinese(true);
                setShowChineseOverridden(true);
              }}
              className={`rounded-md px-2 py-0.5 font-semibold ${
                showChinese ? "bg-indigo-600 text-white" : "text-slate-600 hover:bg-white"
              }`}
            >
              中文
            </button>
            <button
              type="button"
              onClick={() => {
                setShowChinese(false);
                setShowChineseOverridden(true);
              }}
              className={`rounded-md px-2 py-0.5 font-semibold ${
                !showChinese ? "bg-indigo-600 text-white" : "text-slate-600 hover:bg-white"
              }`}
            >
              EN
            </button>
          </div>
          <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
            {(
              [
                ["study", "Study Modes"],
                ["play", "Fun Play"],
                ["browse", "Deck Cards"],
                ["manage", "Add / Import"],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                onClick={() => setViewTab(id)}
                className={`rounded-md px-2.5 py-1 font-semibold ${
                  viewTab === id ? "bg-white text-indigo-700 shadow-2xs" : "text-slate-600"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {notice && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800">
          {notice}
        </div>
      )}

      {/* FUN PLAY VIEW */}
      {viewTab === "play" && (
        <FunPlayPanel
          deckCards={allCards}
          accent={accent}
          defaultWordbook={defaultWordbook}
          defaultShowChinese={showChinese}
          wordbooks={wordbooks}
          onCardSaved={() => {
            void loadAll();
            onRefreshParent();
          }}
        />
      )}

      {/* STUDY VIEW */}
      {viewTab === "study" && (
        <div className="space-y-4">
          {/* 4 Study Modes + Queue Filter */}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  ["flip", "Smart Flip", Layers],
                  ["cloze", "Context Cloze", BookOpen],
                  ["dictation", "Listening Dictation", Headphones],
                  ["quiz", "Quick Recall Quiz", ListChecks],
                ] as const
              ).map(([id, label, Icon]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setStudyMode(id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
                    studyMode === id
                      ? "bg-slate-900 text-white"
                      : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" /> {label}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-1.5 text-xs">
              {(["due", "all", "new", "leeches", "mastered"] as const).map((fm) => (
                <button
                  key={fm}
                  type="button"
                  onClick={() => setFilterMode(fm)}
                  className={`rounded-md px-2 py-1 text-[11px] font-semibold capitalize ${
                    filterMode === fm ? "bg-indigo-100 text-indigo-800" : "bg-slate-100 text-slate-600"
                  }`}
                >
                  {fm}
                </button>
              ))}
              <button
                type="button"
                onClick={() => setAccent((a) => (a === "en-US" ? "en-GB" : "en-US"))}
                className="rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-semibold text-slate-600"
                title="Switch pronunciation accent"
              >
                {accent === "en-US" ? "US" : "UK"}
              </button>
            </div>
          </div>

          {!activeCard ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center space-y-3">
              <CheckCircle2 className="mx-auto h-8 w-8 text-emerald-500" />
              <div className="text-sm font-bold text-slate-900">
                {allCards.length === 0
                  ? "Your Flashcard deck is empty."
                  : `No cards match "${filterMode}" in this deck right now!`}
              </div>
              <p className="text-xs text-slate-500">
                Load the built-in 18-word CET-6 High-Frequency Core wordbook, switch filter to All, or save words from Reading &amp; AI Coach.
              </p>
              <div className="flex justify-center gap-2">
                <button
                  type="button"
                  onClick={() => void handleSeedCet6()}
                  className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  Load CET-6 Core Wordbook
                </button>
                {allCards.length > 0 && filterMode !== "all" && (
                  <button
                    type="button"
                    onClick={() => setFilterMode("all")}
                    className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700"
                  >
                    Review All ({allCards.length})
                  </button>
                )}
              </div>
            </div>
          ) : (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
              {/* Card Header */}
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-slate-700">
                    Card {cardIdx + 1} / {cards.length}
                  </span>
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase">
                    {activeCard.state || "new"}
                  </span>
                  {activeCard.is_leech && (
                    <span className="inline-flex items-center gap-1 rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-bold text-rose-700">
                      <AlertTriangle className="h-3 w-3" /> Leech ({activeCard.lapses} lapses)
                    </span>
                  )}
                  {(activeCard.stability ?? 0) > 0 && (
                    <span className="text-[11px]">
                      Stability: {activeCard.stability}d · Recall: {activeCard.retrievability_pct}%
                    </span>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() =>
                    onAskChat(
                      `Give me a memorable CET-6 root/affix mnemonic, 2 collocations, and 1 confusable-word tip for "${activeCard.word}".`,
                      { section: "vocab" }
                    )
                  }
                  className="text-xs font-semibold text-indigo-600 hover:underline"
                >
                  Ask AI Coach for Memory Hook →
                </button>
              </div>

              {/* MODE 1: SMART FLIP */}
              {studyMode === "flip" && (
                <div className="space-y-4 text-center py-4">
                  <div className="flex items-center justify-center gap-2">
                    <h3 className="text-3xl font-extrabold tracking-tight text-slate-900">{activeCard.word}</h3>
                    <button
                      type="button"
                      onClick={() => speakText(activeCard.word, accent)}
                      className="rounded-full bg-indigo-50 p-2 text-indigo-700 hover:bg-indigo-100"
                      title="Pronounce word"
                    >
                      <Volume2 className="h-4 w-4" />
                    </button>
                  </div>
                  {(activeCard.phonetic || activeCard.pos) && (
                    <div className="text-xs text-slate-500">
                      {activeCard.pos && <span className="font-semibold text-indigo-600 mr-1.5">{activeCard.pos}</span>}
                      {activeCard.phonetic}
                    </div>
                  )}
                  {!revealed && (
                    <div className="pt-2">
                      <button
                        type="button"
                        onClick={() => setRevealed(true)}
                        className="rounded-xl bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
                      >
                        Reveal Meaning &amp; Context <span className="ml-1.5 opacity-75 text-xs">(Space)</span>
                      </button>
                    </div>
                  )}
                </div>
              )}

              {/* MODE 2: CONTEXT CLOZE */}
              {studyMode === "cloze" && (
                <form onSubmit={handleCheckTyped} className="space-y-3 py-2">
                  <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-sm leading-relaxed text-slate-800">
                    {maskWordInSentence(activeCard.source_sentence, activeCard.word)}
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
                    <span>
                      Hint ({showChinese ? "中文" : "EN"}): <strong>{activeCard.pos}</strong>{" "}
                      {formatCardMeaning(activeCard, showChinese)}
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        setShowChinese((v) => !v);
                        setShowChineseOverridden(true);
                      }}
                      className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-50"
                    >
                      Switch to {showChinese ? "EN" : "中文"} Hint
                    </button>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <input
                      type="text"
                      value={typedAnswer}
                      onChange={(e) => setTypedAnswer(e.target.value)}
                      placeholder="Type, speak, or tap letters below..."
                      className="flex-1 min-w-[180px] rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                    <button
                      type="button"
                      onClick={startVoiceInput}
                      className={`rounded-lg border px-3 py-2 text-xs font-semibold ${
                        listeningVoice
                          ? "border-rose-400 bg-rose-50 text-rose-700"
                          : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                      }`}
                    >
                      {listeningVoice ? "Listening..." : "Speak"}
                    </button>
                    <button
                      type="submit"
                      className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                    >
                      Check
                    </button>
                  </div>
                  {cardLetterTiles.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5">
                      {cardLetterTiles.map((t, pos) => {
                        const used = usedCardTileIndices.has(pos);
                        return (
                          <button
                            key={`${t.idx}-${pos}`}
                            type="button"
                            disabled={used}
                            onClick={() => setTypedAnswer((prev) => `${prev}${t.ch}`)}
                            className={`h-8 w-8 rounded-lg border text-xs font-extrabold uppercase ${
                              used
                                ? "border-slate-200 bg-slate-100 text-slate-300"
                                : "border-slate-300 bg-white text-slate-800 hover:border-indigo-400 hover:bg-indigo-50"
                            }`}
                          >
                            {t.ch}
                          </button>
                        );
                      })}
                      <button
                        type="button"
                        disabled={!typedAnswer}
                        onClick={() => setTypedAnswer((prev) => prev.slice(0, -1))}
                        className="h-8 rounded-lg border border-slate-300 bg-white px-2 text-xs font-bold text-slate-600 disabled:opacity-40"
                      >
                        ⌫
                      </button>
                    </div>
                  )}
                  {checkResult !== "idle" && (
                    <div
                      className={`rounded-lg px-3 py-2 text-xs font-semibold ${
                        checkResult === "correct"
                          ? "bg-emerald-50 text-emerald-800"
                          : "bg-rose-50 text-rose-800"
                      }`}
                    >
                      {checkResult === "correct"
                        ? `Correct! "${activeCard.word}"`
                        : `Expected "${activeCard.word}" (you typed "${typedAnswer || "—"}")`}
                    </div>
                  )}
                </form>
              )}

              {/* MODE 3: LISTENING DICTATION */}
              {studyMode === "dictation" && (
                <form onSubmit={handleCheckTyped} className="space-y-3 py-2 text-center">
                  <div className="flex justify-center gap-2">
                    <button
                      type="button"
                      onClick={() => speakText(activeCard.word, accent)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-indigo-700"
                    >
                      <Volume2 className="h-4 w-4" /> Play Word ({accent === "en-US" ? "US" : "UK"})
                    </button>
                    {activeCard.source_sentence && (
                      <button
                        type="button"
                        onClick={() => speakText(activeCard.source_sentence, accent)}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                      >
                        <Headphones className="h-4 w-4" /> Play Sentence
                      </button>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center justify-center gap-2 text-xs text-slate-600">
                    <span>
                      Hint ({showChinese ? "中文" : "EN"}): <strong>{activeCard.pos}</strong>{" "}
                      {formatCardMeaning(activeCard, showChinese)}
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        setShowChinese((v) => !v);
                        setShowChineseOverridden(true);
                      }}
                      className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-50"
                    >
                      {showChinese ? "EN" : "中文"}
                    </button>
                  </div>
                  <div className="mx-auto flex max-w-md flex-wrap gap-2 pt-1">
                    <input
                      type="text"
                      value={typedAnswer}
                      onChange={(e) => setTypedAnswer(e.target.value)}
                      placeholder="Type, speak, or tap letters below..."
                      className="flex-1 min-w-[180px] rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                    <button
                      type="button"
                      onClick={startVoiceInput}
                      className={`rounded-lg border px-3 py-2 text-xs font-semibold ${
                        listeningVoice
                          ? "border-rose-400 bg-rose-50 text-rose-700"
                          : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                      }`}
                    >
                      {listeningVoice ? "Listening..." : "Speak"}
                    </button>
                    <button
                      type="submit"
                      className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white"
                    >
                      Check
                    </button>
                  </div>
                  {cardLetterTiles.length > 0 && (
                    <div className="mx-auto flex max-w-md flex-wrap items-center justify-center gap-1.5">
                      {cardLetterTiles.map((t, pos) => {
                        const used = usedCardTileIndices.has(pos);
                        return (
                          <button
                            key={`${t.idx}-${pos}`}
                            type="button"
                            disabled={used}
                            onClick={() => setTypedAnswer((prev) => `${prev}${t.ch}`)}
                            className={`h-8 w-8 rounded-lg border text-xs font-extrabold uppercase ${
                              used
                                ? "border-slate-200 bg-slate-100 text-slate-300"
                                : "border-slate-300 bg-white text-slate-800 hover:border-indigo-400 hover:bg-indigo-50"
                            }`}
                          >
                            {t.ch}
                          </button>
                        );
                      })}
                      <button
                        type="button"
                        disabled={!typedAnswer}
                        onClick={() => setTypedAnswer((prev) => prev.slice(0, -1))}
                        className="h-8 rounded-lg border border-slate-300 bg-white px-2 text-xs font-bold text-slate-600 disabled:opacity-40"
                      >
                        ⌫
                      </button>
                    </div>
                  )}
                  {checkResult !== "idle" && (
                    <div
                      className={`mx-auto max-w-md rounded-lg px-3 py-2 text-xs font-semibold ${
                        checkResult === "correct"
                          ? "bg-emerald-50 text-emerald-800"
                          : "bg-rose-50 text-rose-800"
                      }`}
                    >
                      {checkResult === "correct"
                        ? `Exact spelling match: "${activeCard.word}"`
                        : `Correct spelling: "${activeCard.word}"`}
                    </div>
                  )}
                </form>
              )}

              {/* MODE 4: QUICK RECALL QUIZ */}
              {studyMode === "quiz" && (
                <div className="space-y-3 py-2">
                  <div className="flex items-center justify-center gap-2">
                    <h3 className="text-2xl font-extrabold text-slate-900">{activeCard.word}</h3>
                    <button
                      type="button"
                      onClick={() => speakText(activeCard.word, accent)}
                      className="rounded-full bg-indigo-50 p-1.5 text-indigo-700"
                    >
                      <Volume2 className="h-4 w-4" />
                    </button>
                  </div>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {quizOptions.map((opt, idx) => {
                      const picked = quizChoice === opt;
                      const isRight = opt === formatCardMeaning(activeCard, showChinese);
                      return (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => {
                            setQuizChoice(opt);
                            setRevealed(true);
                          }}
                          className={`rounded-xl border px-3 py-2.5 text-left text-xs font-medium transition-colors ${
                            quizChoice
                              ? isRight
                                ? "border-emerald-500 bg-emerald-50 text-emerald-900 font-semibold"
                                : picked
                                ? "border-rose-400 bg-rose-50 text-rose-900"
                                : "border-slate-200 text-slate-500"
                              : "border-slate-200 bg-white hover:bg-indigo-50 hover:border-indigo-300"
                          }`}
                        >
                          <span className="mr-2 inline-flex h-5 w-5 items-center justify-center rounded bg-slate-100 text-[10px] font-extrabold text-slate-500">
                            {idx + 1}
                          </span>
                          {opt}
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* REVEALED RICH MEMORY DETAILS + FSRS RATING BUTTONS */}
              {revealed && (
                <div className="space-y-3 border-t border-slate-200 pt-4">
                  <div className="rounded-xl bg-slate-50 p-3.5 space-y-2 text-xs">
                    <div className="text-sm font-bold text-slate-900">
                      {showChinese ? (
                        <>
                          {activeCard.meaning}
                          {activeCard.meaning_en && (
                            <span className="ml-2 font-normal text-slate-600">— {activeCard.meaning_en}</span>
                          )}
                        </>
                      ) : (
                        formatCardMeaning(activeCard, false)
                      )}
                    </div>
                    {activeCard.source_sentence && (
                      <div className="flex items-start justify-between gap-2 text-slate-700 italic">
                        <span>&ldquo;{activeCard.source_sentence}&rdquo;</span>
                        <button
                          type="button"
                          onClick={() => speakText(activeCard.source_sentence, accent)}
                          className="shrink-0 rounded p-1 text-indigo-600 hover:bg-indigo-100"
                          title="Read sentence"
                        >
                          <Volume2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    )}
                    {activeCard.collocations && (
                      <div>
                        <strong className="text-slate-700">Collocations:</strong>{" "}
                        <span className="text-slate-600">{activeCard.collocations}</span>
                      </div>
                    )}
                    {activeCard.roots_affixes && (
                      <div>
                        <strong className="text-indigo-700">Roots &amp; Affixes:</strong>{" "}
                        <span className="text-slate-700">{activeCard.roots_affixes}</span>
                      </div>
                    )}
                    {activeCard.confusable_words && (
                      <div>
                        <strong className="text-amber-700">Confusable:</strong>{" "}
                        <span className="text-slate-700">{activeCard.confusable_words}</span>
                      </div>
                    )}
                    {activeCard.mnemonic && (
                      <div>
                        <strong className="text-emerald-700">Memory Hook:</strong>{" "}
                        <span className="text-slate-700">{activeCard.mnemonic}</span>
                      </div>
                    )}
                  </div>

                  {/* FSRS Rating Bar with Live Next-Interval Previews */}
                  <div className="grid grid-cols-4 gap-2">
                    {(
                      [
                        ["again", "1 · Again", "bg-rose-600 hover:bg-rose-700"],
                        ["hard", "2 · Hard", "bg-amber-600 hover:bg-amber-700"],
                        ["good", "3 · Good", "bg-indigo-600 hover:bg-indigo-700"],
                        ["easy", "4 · Easy", "bg-emerald-600 hover:bg-emerald-700"],
                      ] as const
                    ).map(([rating, label, cls]) => (
                      <button
                        key={rating}
                        type="button"
                        disabled={busy}
                        onClick={() => void handleRate(rating)}
                        className={`rounded-xl py-2 text-xs font-bold text-white transition-opacity disabled:opacity-50 ${cls}`}
                      >
                        <div>{label}</div>
                        <div className="text-[10px] font-normal opacity-90">
                          {activeCard.interval_previews?.[rating] || ""}
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* 14-Day FlashCard Review Forecast */}
          {stats && stats.forecast_14d.length > 0 && (
            <div className="rounded-xl border border-slate-200 bg-white p-3.5 space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="inline-flex items-center gap-1.5 font-bold text-slate-800">
                  <Flame className="h-3.5 w-3.5 text-amber-500" /> 14-Day FlashCard Review Forecast
                </span>
                <span className="text-[11px] text-slate-500">Target Recall: 90%</span>
              </div>
              <div className="flex items-end gap-1 h-16">
                {stats.forecast_14d.map((d, idx) => (
                  <div key={d.date} className="flex-1 flex flex-col items-center gap-1">
                    <div
                      title={`${d.date}: ${d.due} due`}
                      style={{ height: `${Math.max(8, Math.round((d.due / maxForecast) * 44))}px` }}
                      className={`w-full rounded-t ${idx === 0 ? "bg-indigo-600" : "bg-indigo-200"}`}
                    />
                    <span className="text-[9px] text-slate-400">{d.date.slice(8)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* BROWSE DECK CARDS */}
      {viewTab === "browse" && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search words or meanings..."
              className="w-full sm:w-72 rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <button
              type="button"
              onClick={handleExportCsv}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" /> Export CSV ({allCards.length})
            </button>
          </div>
          <div className="grid gap-2.5 sm:grid-cols-2">
            {filteredBrowse.map((c) => (
              <div key={c.id} className="rounded-xl border border-slate-200 bg-white p-3.5 space-y-1.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-sm font-bold text-slate-900">{c.word}</span>
                    {c.phonetic && <span className="ml-1.5 text-[11px] text-slate-400">{c.phonetic}</span>}
                    {c.is_leech && (
                      <span className="ml-1.5 rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-bold text-rose-700">
                        Leech
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => speakText(c.word, accent)}
                      className="rounded p-1 text-slate-400 hover:text-indigo-600"
                    >
                      <Volume2 className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        await api.flashcardsDelete(c.id);
                        await loadAll();
                        onRefreshParent();
                      }}
                      className="rounded p-1 text-slate-400 hover:text-rose-600"
                      title="Delete flashcard"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
                <div className="text-xs text-slate-700">{formatCardMeaning(c, showChinese)}</div>
                {c.source_sentence && <div className="text-[11px] italic text-slate-500">{c.source_sentence}</div>}
                <div className="flex items-center justify-between text-[10px] text-slate-400 pt-1">
                  <span>
                    Deck: {c.deck_id || "context"} · State: {c.state || "new"} · Reviews: {c.reviews_count}
                  </span>
                  <span>Stability: {c.stability ?? 0}d</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ADD / WORDBOOK LIBRARY / UNIVERSAL IMPORT VIEW */}
      {viewTab === "manage" && (
        <div className="space-y-4">
          {/* 1. Known Wordbook Library */}
          <div className="rounded-xl border border-indigo-200 bg-white p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="flex items-center gap-1.5 text-xs font-extrabold text-slate-900">
                  <BookOpen className="h-4 w-4 text-indigo-600" /> Wordbook Library (Curated &amp; Classic Open Wordlists)
                </div>
                <p className="text-[11px] text-slate-500">
                  Load well-known exam &amp; academic wordbooks in 50-word batches or all at once — duplicates are skipped automatically.
                </p>
              </div>
            </div>
            <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
              {wordbooks.map((wb) => (
                <div
                  key={wb.id}
                  className="flex flex-col justify-between rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-2.5"
                >
                  <div className="space-y-1">
                    <div className="flex items-start justify-between gap-2">
                      <div className="text-xs font-extrabold text-slate-900">{wb.name}</div>
                      <span className="shrink-0 rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-bold text-indigo-800">
                        {wb.loaded_count}/{wb.total_words}
                      </span>
                    </div>
                    <div className="text-[10px] font-semibold text-indigo-700">{wb.source}</div>
                    <p className="text-[11px] text-slate-600">{wb.description}</p>
                  </div>
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {wb.remaining_count > 0 ? (
                      <>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void handleLoadWordbook(wb.id, 50)}
                          className="rounded-lg bg-indigo-600 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
                        >
                          Load {Math.min(50, wb.remaining_count)}
                        </button>
                        {wb.remaining_count > 50 && (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => void handleLoadWordbook(wb.id, 0)}
                            className="rounded-lg border border-indigo-200 bg-white px-2.5 py-1 text-[11px] font-bold text-indigo-700 hover:bg-indigo-50 disabled:opacity-50"
                          >
                            Load All ({wb.remaining_count})
                          </button>
                        )}
                      </>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-700">
                        <CheckCircle2 className="h-3.5 w-3.5" /> Fully Loaded
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* 2. Universal File Import (Anki .apkg, TSV/TXT, CSV, JSON, UTF-8 / GBK / ANSI) */}
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-4 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="flex items-center gap-1.5 text-xs font-extrabold text-slate-900">
                  <Upload className="h-4 w-4 text-emerald-600" /> Import File (Anki `.apkg` · Quizlet / Eudic `.txt / .tsv` · `.csv` · `.json`)
                </div>
                <p className="text-[11px] text-slate-600">
                  Supports Anki deck packages (<code>.apkg</code>), tab/comma/semicolon lists, JSON, and both <strong>UTF-8</strong> &amp; Chinese Windows <strong>GBK / ANSI</strong> encodings.
                </p>
              </div>
              <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-emerald-700">
                <Upload className="h-3.5 w-3.5" /> Choose File
                <input
                  type="file"
                  accept=".apkg,.csv,.tsv,.txt,.json"
                  disabled={busy}
                  onChange={(e) => {
                    const f = e.target.files?.[0] || null;
                    void handleImportFile(f);
                    e.currentTarget.value = "";
                  }}
                  className="hidden"
                />
              </label>
            </div>
          </div>

        <div className="grid gap-4 lg:grid-cols-2">
          <form onSubmit={handleCreateCard} className="rounded-xl border border-slate-200 bg-white p-4 space-y-2.5">
            <div className="flex items-center gap-1.5 text-xs font-bold text-slate-900">
              <Plus className="h-4 w-4 text-indigo-600" /> Add Custom Flashcard
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                required
                value={newWord}
                onChange={(e) => setNewWord(e.target.value)}
                placeholder="Word (e.g., pragmatic) *"
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
              />
              <input
                type="text"
                value={newPos}
                onChange={(e) => setNewPos(e.target.value)}
                placeholder="POS (e.g., adj. / v.)"
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                required
                value={newMeaning}
                onChange={(e) => setNewMeaning(e.target.value)}
                placeholder="Meaning *"
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
              />
              <input
                type="text"
                value={newPhonetic}
                onChange={(e) => setNewPhonetic(e.target.value)}
                placeholder="IPA (optional)"
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
              />
            </div>
            <textarea
              rows={2}
              value={newSentence}
              onChange={(e) => setNewSentence(e.target.value)}
              placeholder="Example sentence (used in Context Cloze & Dictation)"
              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <input
              type="text"
              value={newMnemonic}
              onChange={(e) => setNewMnemonic(e.target.value)}
              placeholder="Memory hook / root tip (optional)"
              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <button
              type="submit"
              disabled={busy}
              className="rounded-lg bg-indigo-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              Add to Flashcard Deck
            </button>
          </form>

          <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-900">
                <Upload className="h-4 w-4 text-emerald-600" /> Bulk CSV Import
              </span>
              <button
                type="button"
                onClick={() =>
                  setCsvText(
                    "word,meaning,source_sentence,phonetic,pos\ncoherent,连贯的；条理清晰的,A coherent essay links every paragraph to its thesis.,/kəʊˈhɪərənt/,adj.\nplausible,似乎合理的；可信的,The researcher offered a plausible explanation for the trend.,/ˈplɔːzəbl/,adj."
                  )
                }
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-600 hover:underline"
              >
                <RotateCcw className="h-3 w-3" /> Load Sample CSV
              </button>
            </div>
            <p className="text-[11px] text-slate-500">
              Format: <code>word,meaning,source_sentence,phonetic,pos</code> (one card per line).
            </p>
            <textarea
              rows={5}
              value={csvText}
              onChange={(e) => setCsvText(e.target.value)}
              placeholder="word,meaning,source_sentence,phonetic,pos"
              className="w-full rounded-lg border border-slate-300 p-2 font-mono text-[11px]"
            />
            <button
              type="button"
              disabled={busy || !csvText.trim()}
              onClick={() => void handleImportCsv()}
              className="rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              Import CSV into Custom Deck
            </button>
          </div>
        </div>
        </div>
      )}
    </div>
  );
}
