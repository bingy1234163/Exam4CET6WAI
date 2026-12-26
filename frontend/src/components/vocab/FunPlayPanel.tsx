"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  BookOpen,
  CheckCircle2,
  Flame,
  Gamepad2,
  Grid3X3,
  Heart,
  HelpCircle,
  Loader2,
  Plus,
  RefreshCw,
  Shuffle,
  Sparkles,
  Timer,
  Trophy,
  Volume2,
  Zap,
} from "lucide-react";
import { api } from "@/lib/api";
import type { FunPackWord, VocabCard } from "@/lib/types";

type GameType = "timed_rush" | "crossword" | "match" | "blitz" | "scramble" | "story";

interface Props {
  deckCards: VocabCard[];
  accent: "en-US" | "en-GB";
  onCardSaved: () => void;
}

const DEFAULT_PRESETS = [
  { id: "ai-tech", label: "AI & Tech" },
  { id: "finance", label: "Finance & Business" },
  { id: "movies-gaming", label: "Movies & Gaming" },
  { id: "food-travel", label: "Food & Travel" },
  { id: "health", label: "Health & Medicine" },
  { id: "sports", label: "Sports & Fitness" },
  { id: "campus", label: "Campus & Career" },
  { id: "space-nature", label: "Space & Nature" },
];

function speak(text: string, lang: "en-US" | "en-GB") {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  try {
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = lang;
    u.rate = 0.95;
    window.speechSynthesis.speak(u);
  } catch {
    // ignore
  }
}

function shuffleArray<T>(arr: T[]): T[] {
  const copy = [...arr];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

/* ---------------- Mini Crossword Builder ---------------- */

interface CrosswordEntry {
  number: number;
  direction: "across" | "down";
  word: string;
  meaning: string;
  pos?: string;
  row: number;
  col: number;
}

interface CrosswordGrid {
  rows: number;
  cols: number;
  cells: (string | null)[][];
  numbers: (number | null)[][];
  entries: CrosswordEntry[];
}

function buildCrossword(sourceWords: FunPackWord[]): CrosswordGrid {
  const candidates = sourceWords
    .map((w) => ({
      clean: w.word.replace(/[^a-zA-Z]/g, "").toUpperCase(),
      meaning: w.meaning || w.meaning_en || w.word,
      pos: w.pos,
    }))
    .filter((w) => w.clean.length >= 4 && w.clean.length <= 12)
    .filter((w, idx, arr) => arr.findIndex((x) => x.clean === w.clean) === idx)
    .sort((a, b) => b.clean.length - a.clean.length)
    .slice(0, 7);

  if (candidates.length === 0) {
    return { rows: 0, cols: 0, cells: [], numbers: [], entries: [] };
  }

  const SIZE = 25;
  const board: (string | null)[][] = Array.from({ length: SIZE }, () => Array(SIZE).fill(null));
  const placed: Omit<CrosswordEntry, "number">[] = [];

  const canPlace = (word: string, r: number, c: number, dir: "across" | "down"): boolean => {
    const dr = dir === "down" ? 1 : 0;
    const dc = dir === "across" ? 1 : 0;
    if (r < 1 || c < 1 || r + dr * word.length >= SIZE - 1 || c + dc * word.length >= SIZE - 1) {
      return false;
    }
    // Cell before start and after end must be empty
    if (board[r - dr][c - dc] !== null) return false;
    if (board[r + dr * word.length][c + dc * word.length] !== null) return false;

    let intersections = 0;
    for (let i = 0; i < word.length; i++) {
      const rr = r + dr * i;
      const cc = c + dc * i;
      const cur = board[rr][cc];
      if (cur !== null) {
        if (cur !== word[i]) return false;
        intersections++;
      } else {
        // Adjacent perpendicular cells must be empty to avoid unintended 2-letter words
        if (dir === "across") {
          if (board[rr - 1][cc] !== null || board[rr + 1][cc] !== null) return false;
        } else {
          if (board[rr][cc - 1] !== null || board[rr][cc + 1] !== null) return false;
        }
      }
    }
    return placed.length === 0 || intersections > 0;
  };

  const place = (
    item: { clean: string; meaning: string; pos?: string },
    r: number,
    c: number,
    dir: "across" | "down"
  ) => {
    const dr = dir === "down" ? 1 : 0;
    const dc = dir === "across" ? 1 : 0;
    for (let i = 0; i < item.clean.length; i++) {
      board[r + dr * i][c + dc * i] = item.clean[i];
    }
    placed.push({
      direction: dir,
      word: item.clean,
      meaning: item.meaning,
      pos: item.pos,
      row: r,
      col: c,
    });
  };

  // Place first word across in the middle
  const first = candidates[0];
  place(first, Math.floor(SIZE / 2), Math.floor((SIZE - first.clean.length) / 2), "across");

  // Greedily intersect remaining words
  for (let idx = 1; idx < candidates.length; idx++) {
    const cand = candidates[idx];
    let didPlace = false;
    outer: for (let i = 0; i < cand.clean.length; i++) {
      const ch = cand.clean[i];
      for (const p of placed) {
        const tryDir: "across" | "down" = p.direction === "across" ? "down" : "across";
        for (let j = 0; j < p.word.length; j++) {
          if (p.word[j] !== ch) continue;
          const intersectR = p.row + (p.direction === "down" ? j : 0);
          const intersectC = p.col + (p.direction === "across" ? j : 0);
          const startR = tryDir === "down" ? intersectR - i : intersectR;
          const startC = tryDir === "across" ? intersectC - i : intersectC;
          if (canPlace(cand.clean, startR, startC, tryDir)) {
            place(cand, startR, startC, tryDir);
            didPlace = true;
            break outer;
          }
        }
      }
    }
    if (!didPlace && placed.length < 4) {
      // Fallback: place below existing grid as a separate row so puzzle always has several clues
      const maxR = Math.max(...placed.map((p) => p.row + (p.direction === "down" ? p.word.length : 1)));
      const fallbackR = maxR + 2;
      const fallbackC = Math.max(2, Math.floor((SIZE - cand.clean.length) / 2));
      if (fallbackR < SIZE - 2) {
        for (let i = 0; i < cand.clean.length; i++) {
          board[fallbackR][fallbackC + i] = cand.clean[i];
        }
        placed.push({
          direction: "across",
          word: cand.clean,
          meaning: cand.meaning,
          pos: cand.pos,
          row: fallbackR,
          col: fallbackC,
        });
      }
    }
  }

  // Crop bounding box
  let minR = SIZE,
    maxR = 0,
    minC = SIZE,
    maxC = 0;
  for (let r = 0; r < SIZE; r++) {
    for (let c = 0; c < SIZE; c++) {
      if (board[r][c] !== null) {
        minR = Math.min(minR, r);
        maxR = Math.max(maxR, r);
        minC = Math.min(minC, c);
        maxC = Math.max(maxC, c);
      }
    }
  }

  const rows = maxR - minR + 1;
  const cols = maxC - minC + 1;
  const cells: (string | null)[][] = Array.from({ length: rows }, (_, r) =>
    Array.from({ length: cols }, (_, c) => board[minR + r][minC + c])
  );
  const numbers: (number | null)[][] = Array.from({ length: rows }, () => Array(cols).fill(null));

  // Assign clue numbers in reading order
  const shifted = placed
    .map((p) => ({ ...p, row: p.row - minR, col: p.col - minC }))
    .sort((a, b) => (a.row !== b.row ? a.row - b.row : a.col - b.col));

  let num = 1;
  const entries: CrosswordEntry[] = [];
  for (const p of shifted) {
    let assigned = numbers[p.row][p.col];
    if (assigned === null) {
      assigned = num++;
      numbers[p.row][p.col] = assigned;
    }
    entries.push({ ...p, number: assigned });
  }

  return { rows, cols, cells, numbers, entries };
}

/* ---------------- Main Component ---------------- */

export function FunPlayPanel({ deckCards, accent, onCardSaved }: Props) {
  const [sourceMode, setSourceMode] = useState<"topic" | "deck">("topic");
  const [topicInput, setTopicInput] = useState("AI & Tech");
  const [activeTopic, setActiveTopic] = useState("AI & Tech");
  const [packWords, setPackWords] = useState<FunPackWord[]>([]);
  const [packStory, setPackStory] = useState<string>("");
  const [presets, setPresets] = useState(DEFAULT_PRESETS);
  const [loadingPack, setLoadingPack] = useState(false);
  const [savedWords, setSavedWords] = useState<Record<string, boolean>>({});
  const [game, setGame] = useState<GameType>("crossword");

  const loadTopicPack = useCallback(async (topic: string) => {
    setLoadingPack(true);
    try {
      const res = await api.flashcardsFunPack(topic, 8);
      setActiveTopic(res.topic);
      setTopicInput(res.topic);
      setPackWords(res.words || []);
      setPackStory(res.story || "");
      if (res.presets?.length) setPresets(res.presets);
    } catch {
      // ignore transient error
    } finally {
      setLoadingPack(false);
    }
  }, []);

  useEffect(() => {
    void loadTopicPack("AI & Tech");
  }, [loadTopicPack]);

  const activeWords: FunPackWord[] = useMemo(() => {
    if (sourceMode === "deck" && deckCards.length >= 4) {
      return deckCards.slice(0, 12).map((c) => ({
        word: c.word,
        phonetic: c.phonetic,
        pos: c.pos,
        meaning: c.meaning,
        meaning_en: c.meaning_en,
        sentence: c.source_sentence,
      }));
    }
    return packWords;
  }, [sourceMode, deckCards, packWords]);

  const handleSaveWord = async (w: FunPackWord) => {
    if (savedWords[w.word]) return;
    try {
      await api.flashcardsCreate({
        word: w.word,
        meaning: w.meaning || w.meaning_en || w.word,
        meaning_en: w.meaning_en || "",
        phonetic: w.phonetic || "",
        pos: w.pos || "",
        source_sentence: w.sentence || "",
        deck_id: "custom",
      });
      setSavedWords((prev) => ({ ...prev, [w.word]: true }));
      onCardSaved();
    } catch {
      // ignore
    }
  };

  /* ===== 1. CROSSWORD STATE ===== */
  const [cwSeed, setCwSeed] = useState(0);
  const crossword = useMemo(() => {
    const pool = cwSeed === 0 ? activeWords : shuffleArray(activeWords);
    return buildCrossword(pool);
  }, [activeWords, cwSeed]);
  const [cwInputs, setCwInputs] = useState<Record<string, string>>({});
  const [cwChecked, setCwChecked] = useState(false);

  useEffect(() => {
    setCwInputs({});
    setCwChecked(false);
  }, [crossword]);

  const cwSolvedCount = useMemo(() => {
    let total = 0;
    let correct = 0;
    crossword.cells.forEach((row, r) =>
      row.forEach((ch, c) => {
        if (ch) {
          total++;
          if ((cwInputs[`${r}-${c}`] || "").toUpperCase() === ch) correct++;
        }
      })
    );
    return { total, correct };
  }, [crossword, cwInputs]);

  const handleCwHint = () => {
    for (let r = 0; r < crossword.rows; r++) {
      for (let c = 0; c < crossword.cols; c++) {
        const ch = crossword.cells[r][c];
        const key = `${r}-${c}`;
        if (ch && (cwInputs[key] || "").toUpperCase() !== ch) {
          setCwInputs((prev) => ({ ...prev, [key]: ch }));
          return;
        }
      }
    }
  };

  const handleCwReveal = () => {
    const next: Record<string, string> = {};
    crossword.cells.forEach((row, r) =>
      row.forEach((ch, c) => {
        if (ch) next[`${r}-${c}`] = ch;
      })
    );
    setCwInputs(next);
    setCwChecked(true);
  };

  /* ===== 2. SPEED MATCH STATE ===== */
  const [matchRound, setMatchRound] = useState(0);
  const matchPairs = useMemo(() => shuffleArray(activeWords).slice(0, 6), [activeWords, matchRound]);
  const matchLeft = useMemo(() => shuffleArray(matchPairs), [matchPairs]);
  const matchRight = useMemo(() => shuffleArray(matchPairs), [matchPairs]);
  const [selectedWord, setSelectedWord] = useState<string | null>(null);
  const [matchedSet, setMatchedSet] = useState<Record<string, boolean>>({});
  const [matchWrong, setMatchWrong] = useState<string | null>(null);
  const [matchStreak, setMatchStreak] = useState(0);
  const [matchStartMs, setMatchStartMs] = useState<number | null>(null);
  const [matchElapsedSec, setMatchElapsedSec] = useState(0);
  const [bestMatchSec, setBestMatchSec] = useState<number | null>(null);

  useEffect(() => {
    setSelectedWord(null);
    setMatchedSet({});
    setMatchWrong(null);
    setMatchStreak(0);
    setMatchStartMs(null);
    setMatchElapsedSec(0);
  }, [matchPairs]);

  const matchDone = matchPairs.length > 0 && Object.keys(matchedSet).length === matchPairs.length;

  useEffect(() => {
    if (!matchStartMs || matchDone) return;
    const id = window.setInterval(() => {
      setMatchElapsedSec(Number(((Date.now() - matchStartMs) / 1000).toFixed(1)));
    }, 100);
    return () => window.clearInterval(id);
  }, [matchStartMs, matchDone]);

  const handleMatchMeaning = (targetWord: string) => {
    if (!selectedWord || matchedSet[targetWord]) return;
    const start = matchStartMs ?? Date.now();
    if (!matchStartMs) setMatchStartMs(start);
    if (selectedWord === targetWord) {
      const nextMatched = { ...matchedSet, [targetWord]: true };
      setMatchedSet(nextMatched);
      setSelectedWord(null);
      setMatchWrong(null);
      setMatchStreak((s) => s + 1);
      speak(targetWord, accent);
      if (Object.keys(nextMatched).length === matchPairs.length) {
        const finalSec = Number(((Date.now() - start) / 1000).toFixed(1));
        setMatchElapsedSec(finalSec);
        setBestMatchSec((prev) => (prev === null ? finalSec : Math.min(prev, finalSec)));
      }
    } else {
      setMatchWrong(targetWord);
      setMatchStreak(0);
      window.setTimeout(() => setMatchWrong(null), 500);
    }
  };

  /* ===== 3. 60-SECOND BLITZ STATE ===== */
  const [blitzActive, setBlitzActive] = useState(false);
  const [blitzTime, setBlitzTime] = useState(60);
  const [blitzHearts, setBlitzHearts] = useState(3);
  const [blitzScore, setBlitzScore] = useState(0);
  const [blitzBest, setBlitzBest] = useState(0);
  const [blitzStreak, setBlitzStreak] = useState(0);
  const [blitzIdx, setBlitzIdx] = useState(0);
  const [blitzFeedback, setBlitzFeedback] = useState<"idle" | "hit" | "miss">("idle");

  useEffect(() => {
    if (!blitzActive) return;
    if (blitzTime <= 0 || blitzHearts <= 0) {
      setBlitzActive(false);
      setBlitzBest((b) => Math.max(b, blitzScore));
      return;
    }
    const id = window.setInterval(() => setBlitzTime((t) => Math.max(0, t - 1)), 1000);
    return () => window.clearInterval(id);
  }, [blitzActive, blitzTime, blitzHearts, blitzScore]);

  const blitzWord = activeWords.length > 0 ? activeWords[blitzIdx % activeWords.length] : null;
  const blitzOptions = useMemo(() => {
    if (!blitzWord) return [];
    const others = shuffleArray(activeWords.filter((w) => w.word !== blitzWord.word))
      .slice(0, 3)
      .map((w) => w.meaning);
    while (others.length < 3) others.push("其他释义");
    return shuffleArray([blitzWord.meaning, ...others]);
  }, [blitzWord, activeWords, blitzIdx]);

  const startBlitz = () => {
    setBlitzActive(true);
    setBlitzTime(60);
    setBlitzHearts(3);
    setBlitzScore(0);
    setBlitzStreak(0);
    setBlitzIdx(Math.floor(Math.random() * Math.max(1, activeWords.length)));
    setBlitzFeedback("idle");
  };

  const handleBlitzAnswer = (choice: string) => {
    if (!blitzActive || !blitzWord) return;
    if (choice === blitzWord.meaning) {
      const nextStreak = blitzStreak + 1;
      const mult = nextStreak >= 6 ? 5 : nextStreak >= 4 ? 3 : nextStreak >= 2 ? 2 : 1;
      const nextScore = blitzScore + 10 * mult;
      setBlitzStreak(nextStreak);
      setBlitzScore(nextScore);
      setBlitzBest((b) => Math.max(b, nextScore));
      setBlitzFeedback("hit");
    } else {
      setBlitzStreak(0);
      setBlitzHearts((h) => Math.max(0, h - 1));
      setBlitzFeedback("miss");
    }
    setBlitzIdx((i) => i + 1);
  };

  /* ===== 4. WORD SCRAMBLE STATE ===== */
  const [scrambleIdx, setScrambleIdx] = useState(0);
  const [scramblePicked, setScramblePicked] = useState<number[]>([]);
  const [scrambleStreak, setScrambleStreak] = useState(0);
  const [scrambleStatus, setScrambleStatus] = useState<"idle" | "correct" | "wrong">("idle");

  const scrambleItem = activeWords.length > 0 ? activeWords[scrambleIdx % activeWords.length] : null;
  const scrambleTarget = (scrambleItem?.word || "").replace(/[^a-zA-Z]/g, "").toLowerCase();
  const scrambleTiles = useMemo(() => {
    const chars = scrambleTarget.split("");
    return shuffleArray(chars.map((ch, idx) => ({ ch, idx })));
  }, [scrambleTarget, scrambleIdx]);

  useEffect(() => {
    setScramblePicked([]);
    setScrambleStatus("idle");
  }, [scrambleIdx, activeWords]);

  const scrambleBuilt = scramblePicked.map((tilePos) => scrambleTiles[tilePos]?.ch || "").join("");

  const handlePickTile = (tilePos: number) => {
    if (scramblePicked.includes(tilePos) || scrambleStatus === "correct") return;
    const next = [...scramblePicked, tilePos];
    setScramblePicked(next);
    const built = next.map((p) => scrambleTiles[p]?.ch || "").join("");
    if (built.length === scrambleTarget.length) {
      if (built === scrambleTarget) {
        setScrambleStatus("correct");
        setScrambleStreak((s) => s + 1);
        speak(scrambleTarget, accent);
      } else {
        setScrambleStatus("wrong");
        setScrambleStreak(0);
      }
    } else {
      setScrambleStatus("idle");
    }
  };

  /* ===== 5. FUNNY STORY BLANKS STATE ===== */
  const storyTemplate = useMemo(() => {
    if (sourceMode === "topic" && packStory) return packStory;
    const pick = activeWords.slice(0, 5);
    if (pick.length < 3) return "";
    return (
      `Yesterday on campus, Mia tried to show off her secret {${pick[0].word}} skills right before a surprise quiz. ` +
      `Things got hilarious when a sudden {${pick[1].word}} turned the classroom into a comedy show, ` +
      `forcing everyone to rely on pure {${pick[2].word}}` +
      (pick[3] ? ` and a daring bit of {${pick[3].word}}` : "") +
      (pick[4] ? ` until they finally achieved {${pick[4].word}}!` : "!")
    );
  }, [sourceMode, packStory, activeWords]);

  const storyParts = useMemo(() => {
    const regex = /\{([a-zA-Z]+)\}/g;
    const tokens: { type: "text" | "blank"; value: string; blankIdx?: number }[] = [];
    const answers: string[] = [];
    let last = 0;
    let m: RegExpExecArray | null;
    while ((m = regex.exec(storyTemplate)) !== null) {
      if (m.index > last) {
        tokens.push({ type: "text", value: storyTemplate.slice(last, m.index) });
      }
      tokens.push({ type: "blank", value: m[1].toLowerCase(), blankIdx: answers.length });
      answers.push(m[1].toLowerCase());
      last = m.index + m[0].length;
    }
    if (last < storyTemplate.length) {
      tokens.push({ type: "text", value: storyTemplate.slice(last) });
    }
    return { tokens, answers, bank: shuffleArray(answers) };
  }, [storyTemplate]);

  const [storyFills, setStoryFills] = useState<Record<number, string>>({});
  const [storyChecked, setStoryChecked] = useState(false);

  useEffect(() => {
    setStoryFills({});
    setStoryChecked(false);
  }, [storyTemplate]);

  const handleStoryWordClick = (word: string) => {
    const nextBlank = storyParts.answers.findIndex((_, i) => !storyFills[i]);
    if (nextBlank === -1) return;
    setStoryFills((prev) => ({ ...prev, [nextBlank]: word }));
    setStoryChecked(false);
  };

  const storyAllCorrect =
    storyParts.answers.length > 0 &&
    storyParts.answers.every((ans, i) => (storyFills[i] || "").toLowerCase() === ans);

  return (
    <div className="space-y-4">
      {/* Top Source & Interest Area Bar */}
      <div className="rounded-2xl border border-indigo-200 bg-gradient-to-br from-indigo-50/70 via-white to-emerald-50/50 p-4 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-indigo-600 text-white">
              <Gamepad2 className="h-4 w-4" />
            </span>
            <div>
              <h2 className="text-sm font-extrabold text-slate-900">Fun Play Arena</h2>
              <p className="text-[11px] text-slate-600">
                Play games with your FlashCard deck or type any interest area to unlock common words.
              </p>
            </div>
          </div>

          <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setSourceMode("topic")}
              className={`rounded-md px-2.5 py-1 font-semibold ${
                sourceMode === "topic" ? "bg-indigo-600 text-white" : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              Interest Area Pack
            </button>
            <button
              type="button"
              onClick={() => setSourceMode("deck")}
              disabled={deckCards.length < 4}
              title={deckCards.length < 4 ? "Save at least 4 cards in your deck first" : "Play with your saved FlashCards"}
              className={`rounded-md px-2.5 py-1 font-semibold disabled:opacity-40 ${
                sourceMode === "deck" ? "bg-indigo-600 text-white" : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              My FlashCards ({deckCards.length})
            </button>
          </div>
        </div>

        {sourceMode === "topic" && (
          <div className="space-y-2">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (topicInput.trim()) void loadTopicPack(topicInput.trim());
              }}
              className="flex flex-wrap gap-2"
            >
              <input
                type="text"
                value={topicInput}
                onChange={(e) => setTopicInput(e.target.value)}
                placeholder="Type any interest area (e.g. Robotics, Basketball, Cooking, K-Pop)..."
                className="flex-1 min-w-[220px] rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none"
              />
              <button
                type="submit"
                disabled={loadingPack}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {loadingPack ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                Generate Area Words
              </button>
            </form>

            <div className="flex flex-wrap gap-1.5">
              {presets.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => void loadTopicPack(p.label)}
                  className={`rounded-full px-2.5 py-1 text-[11px] font-semibold transition-colors ${
                    activeTopic.toLowerCase() === p.label.toLowerCase()
                      ? "bg-slate-900 text-white"
                      : "border border-slate-200 bg-white text-slate-700 hover:bg-indigo-50 hover:text-indigo-700"
                  }`}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Active Word Chips with 1-Click Save to FlashCard */}
        {activeWords.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 pt-1 border-t border-slate-200/70">
            <span className="text-[11px] font-semibold text-slate-500 mr-1">
              Active Words ({activeWords.length}):
            </span>
            {activeWords.map((w) => (
              <span
                key={w.word}
                className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-2 py-0.5 text-[11px] text-slate-700"
              >
                <button
                  type="button"
                  onClick={() => speak(w.word, accent)}
                  className="font-semibold text-slate-900 hover:text-indigo-700"
                  title={`${w.meaning} — click to hear`}
                >
                  {w.word}
                </button>
                {sourceMode === "topic" && (
                  <button
                    type="button"
                    onClick={() => void handleSaveWord(w)}
                    disabled={savedWords[w.word]}
                    title="Save word to your FlashCard deck"
                    className={`rounded-full p-0.5 ${
                      savedWords[w.word]
                        ? "text-emerald-600"
                        : "text-indigo-600 hover:bg-indigo-50"
                    }`}
                  >
                    {savedWords[w.word] ? (
                      <CheckCircle2 className="h-3 w-3" />
                    ) : (
                      <Plus className="h-3 w-3" />
                    )}
                  </button>
                )}
              </span>
            ))}
          </div>
        )}
      </div>

      {/* 6 Game Tabs */}
      <div className="flex flex-wrap gap-1.5">
        {(
          [
            ["timed_rush", "Timed Word Rush", Timer],
            ["crossword", "Mini Crossword", Grid3X3],
            ["match", "Speed Match", Zap],
            ["blitz", "60s Blitz", Flame],
            ["scramble", "Word Scramble", Shuffle],
            ["story", "Funny Story", BookOpen],
          ] as const
        ).map(([id, label, Icon]) => (
          <button
            key={id}
            type="button"
            onClick={() => setGame(id)}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
              game === id
                ? "bg-slate-900 text-white shadow-sm"
                : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
            }`}
          >
            <Icon className="h-3.5 w-3.5" /> {label}
          </button>
        ))}
      </div>

      {/* ========== GAME 0: TIMED WORD RUSH ========== */}
      {game === "timed_rush" && (
        <TimedWordRushGame
          words={activeWords}
          accent={accent}
          topicLabel={sourceMode === "topic" ? activeTopic : "My FlashCards"}
        />
      )}

      {/* ========== GAME 1: MINI CROSSWORD ========== */}
      {game === "crossword" && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-slate-900">
                Mini Crossword · {sourceMode === "topic" ? activeTopic : "My FlashCards"}
              </h3>
              <p className="text-xs text-slate-500">
                Fill each letter from the Across &amp; Down meaning clues ({cwSolvedCount.correct}/{cwSolvedCount.total} letters matched).
              </p>
            </div>
            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                onClick={handleCwHint}
                className="inline-flex items-center gap-1 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100"
              >
                <HelpCircle className="h-3.5 w-3.5" /> Hint Letter
              </button>
              <button
                type="button"
                onClick={() => setCwChecked(true)}
                className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                Check Grid
              </button>
              <button
                type="button"
                onClick={handleCwReveal}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Reveal
              </button>
              <button
                type="button"
                onClick={() => setCwSeed((s) => s + 1)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <RefreshCw className="h-3.5 w-3.5" /> New Layout
              </button>
            </div>
          </div>

          {cwSolvedCount.total > 0 && cwSolvedCount.correct === cwSolvedCount.total && (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-bold text-emerald-800 flex items-center gap-2">
              <Trophy className="h-4 w-4 text-emerald-600" />
              Crossword Complete! Every word in this puzzle is solved!
            </div>
          )}

          <div className="grid gap-5 lg:grid-cols-[auto_1fr] items-start">
            <div className="overflow-x-auto pb-2">
              <div
                className="inline-grid gap-1 rounded-xl bg-slate-100 p-2.5 border border-slate-200"
                style={{ gridTemplateColumns: `repeat(${Math.max(1, crossword.cols)}, 2rem)` }}
              >
                {crossword.cells.map((row, r) =>
                  row.map((ch, c) => {
                    const key = `${r}-${c}`;
                    if (!ch) {
                      return <div key={key} className="h-8 w-8 rounded bg-slate-200/50" />;
                    }
                    const val = (cwInputs[key] || "").toUpperCase();
                    const isRight = cwChecked && val === ch;
                    const isWrong = cwChecked && val !== "" && val !== ch;
                    const clueNum = crossword.numbers[r][c];
                    return (
                      <div key={key} className="relative h-8 w-8">
                        {clueNum && (
                          <span className="pointer-events-none absolute left-0.5 top-0 text-[9px] font-bold text-slate-500">
                            {clueNum}
                          </span>
                        )}
                        <input
                          type="text"
                          maxLength={1}
                          value={val}
                          onChange={(e) => {
                            const letter = e.target.value.replace(/[^a-zA-Z]/g, "").slice(-1).toUpperCase();
                            setCwInputs((prev) => ({ ...prev, [key]: letter }));
                            setCwChecked(false);
                          }}
                          aria-label={`Crossword row ${r + 1} col ${c + 1}`}
                          className={`h-8 w-8 rounded border text-center text-sm font-extrabold uppercase focus:border-indigo-500 focus:outline-none ${
                            isRight
                              ? "border-emerald-400 bg-emerald-50 text-emerald-900"
                              : isWrong
                              ? "border-rose-400 bg-rose-50 text-rose-800"
                              : "border-slate-300 bg-white text-slate-900"
                          }`}
                        />
                      </div>
                    );
                  })
                )}
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              {(["across", "down"] as const).map((dir) => {
                const list = crossword.entries.filter((e) => e.direction === dir);
                return (
                  <div key={dir} className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 space-y-2">
                    <div className="text-xs font-extrabold uppercase tracking-wide text-indigo-700">
                      {dir === "across" ? "Across" : "Down"} ({list.length})
                    </div>
                    {list.length === 0 ? (
                      <div className="text-xs text-slate-400">No {dir} clues in this layout.</div>
                    ) : (
                      <ul className="space-y-1.5 text-xs">
                        {list.map((entry) => (
                          <li key={`${dir}-${entry.number}-${entry.word}`} className="flex items-start justify-between gap-2">
                            <span>
                              <strong className="text-slate-900">{entry.number}.</strong>{" "}
                              {entry.pos && <span className="text-slate-400">({entry.pos}) </span>}
                              <span className="text-slate-700">{entry.meaning}</span>{" "}
                              <span className="text-[10px] text-slate-400">[{entry.word.length}]</span>
                            </span>
                            <button
                              type="button"
                              onClick={() => speak(entry.word, accent)}
                              title="Audio hint"
                              className="shrink-0 rounded p-0.5 text-slate-400 hover:text-indigo-600"
                            >
                              <Volume2 className="h-3.5 w-3.5" />
                            </button>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {/* ========== GAME 2: SPEED MATCH ========== */}
      {game === "match" && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-slate-900">Speed Match Grid</h3>
              <p className="text-xs text-slate-500">Tap an English word, then tap its matching meaning to clear pairs!</p>
            </div>
            <div className="flex items-center gap-3 text-xs font-bold">
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 text-slate-700">
                <Timer className="h-3.5 w-3.5 text-indigo-600" /> {matchElapsedSec.toFixed(1)}s
              </span>
              <span className="rounded-full bg-amber-50 px-2.5 py-1 text-amber-800">
                Combo: {matchStreak}x
              </span>
              {bestMatchSec !== null && (
                <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-emerald-700">
                  Best: {bestMatchSec.toFixed(1)}s
                </span>
              )}
              <button
                type="button"
                onClick={() => setMatchRound((r) => r + 1)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <RefreshCw className="h-3.5 w-3.5" /> New Board
              </button>
            </div>
          </div>

          {matchDone ? (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-6 text-center space-y-2">
              <Trophy className="mx-auto h-8 w-8 text-emerald-600" />
              <div className="text-base font-extrabold text-emerald-950">
                Board Cleared in {matchElapsedSec.toFixed(1)}s!
              </div>
              <button
                type="button"
                onClick={() => setMatchRound((r) => r + 1)}
                className="rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
              >
                Play Faster Round
              </button>
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <div className="text-[11px] font-bold uppercase text-slate-400">Words</div>
                {matchLeft.map((item) => {
                  const done = matchedSet[item.word];
                  const active = selectedWord === item.word;
                  return (
                    <button
                      key={item.word}
                      type="button"
                      disabled={done}
                      onClick={() => {
                        if (!matchStartMs) setMatchStartMs(Date.now());
                        setSelectedWord(item.word);
                      }}
                      className={`w-full rounded-xl border px-3.5 py-2.5 text-left text-sm font-bold transition-all ${
                        done
                          ? "border-emerald-200 bg-emerald-50 text-emerald-400 line-through opacity-50"
                          : active
                          ? "border-indigo-500 bg-indigo-50 text-indigo-900 ring-2 ring-indigo-200"
                          : "border-slate-200 bg-white text-slate-900 hover:border-indigo-300"
                      }`}
                    >
                      {item.word}
                    </button>
                  );
                })}
              </div>
              <div className="space-y-2">
                <div className="text-[11px] font-bold uppercase text-slate-400">Meanings</div>
                {matchRight.map((item) => {
                  const done = matchedSet[item.word];
                  const wrong = matchWrong === item.word;
                  return (
                    <button
                      key={item.word}
                      type="button"
                      disabled={done || !selectedWord}
                      onClick={() => handleMatchMeaning(item.word)}
                      className={`w-full rounded-xl border px-3.5 py-2.5 text-left text-xs font-semibold transition-all ${
                        done
                          ? "border-emerald-200 bg-emerald-50 text-emerald-400 line-through opacity-50"
                          : wrong
                          ? "border-rose-400 bg-rose-50 text-rose-800"
                          : "border-slate-200 bg-white text-slate-800 hover:border-indigo-300 disabled:opacity-70"
                      }`}
                    >
                      {item.meaning}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      )}

      {/* ========== GAME 3: 60-SECOND BLITZ ========== */}
      {game === "blitz" && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-slate-900">60-Second Combo Blitz</h3>
              <p className="text-xs text-slate-500">3 hearts, rapid-fire meanings, combo multipliers up to x5!</p>
            </div>
            <div className="flex items-center gap-3 text-xs font-bold">
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1">
                <Timer className="h-3.5 w-3.5 text-indigo-600" /> {blitzTime}s
              </span>
              <span className="inline-flex items-center gap-0.5 text-rose-500">
                {[0, 1, 2].map((i) => (
                  <Heart
                    key={i}
                    className={`h-4 w-4 ${i < blitzHearts ? "fill-rose-500 text-rose-500" : "text-slate-300"}`}
                  />
                ))}
              </span>
              <span className="rounded-full bg-indigo-50 px-2.5 py-1 text-indigo-700">
                Score: {blitzScore}
              </span>
              <span className="rounded-full bg-amber-50 px-2.5 py-1 text-amber-800">
                Best: {blitzBest}
              </span>
            </div>
          </div>

          {!blitzActive ? (
            <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-6 text-center space-y-3">
              <Flame className="mx-auto h-8 w-8 text-indigo-600" />
              <div className="text-base font-extrabold text-slate-900">
                {blitzScore > 0 ? `Run Over! Final Score: ${blitzScore}` : "Ready for a 60-Second Vocab Sprint?"}
              </div>
              <button
                type="button"
                onClick={startBlitz}
                className="rounded-lg bg-indigo-600 px-5 py-2 text-xs font-bold text-white hover:bg-indigo-700"
              >
                {blitzScore > 0 ? "Play Again" : "Start 60s Blitz"}
              </button>
            </div>
          ) : (
            blitzWord && (
              <div className="space-y-4">
                <div
                  className={`rounded-xl border p-5 text-center transition-colors ${
                    blitzFeedback === "hit"
                      ? "border-emerald-300 bg-emerald-50/40"
                      : blitzFeedback === "miss"
                      ? "border-rose-300 bg-rose-50/40"
                      : "border-slate-200 bg-slate-50"
                  }`}
                >
                  <div className="text-[11px] font-bold uppercase text-indigo-600">
                    Streak {blitzStreak} {blitzStreak >= 2 ? `· x${blitzStreak >= 6 ? 5 : blitzStreak >= 4 ? 3 : 2} Multiplier` : ""}
                  </div>
                  <div className="mt-1 flex items-center justify-center gap-2">
                    <span className="text-2xl font-extrabold text-slate-900">{blitzWord.word}</span>
                    <button
                      type="button"
                      onClick={() => speak(blitzWord.word, accent)}
                      className="rounded-full p-1 text-slate-500 hover:bg-white hover:text-indigo-600"
                    >
                      <Volume2 className="h-4 w-4" />
                    </button>
                  </div>
                  {blitzWord.phonetic && (
                    <div className="text-xs text-slate-500">{blitzWord.phonetic}</div>
                  )}
                </div>

                <div className="grid gap-2.5 sm:grid-cols-2">
                  {blitzOptions.map((opt) => (
                    <button
                      key={opt}
                      type="button"
                      onClick={() => handleBlitzAnswer(opt)}
                      className="rounded-xl border border-slate-200 bg-white px-4 py-3 text-left text-xs font-semibold text-slate-800 hover:border-indigo-400 hover:bg-indigo-50/50"
                    >
                      {opt}
                    </button>
                  ))}
                </div>
              </div>
            )
          )}
        </div>
      )}

      {/* ========== GAME 4: WORD SCRAMBLE ========== */}
      {game === "scramble" && scrambleItem && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-slate-900">Word Scramble Builder</h3>
              <p className="text-xs text-slate-500">Tap the scrambled letter tiles in order to spell the word.</p>
            </div>
            <span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-bold text-amber-800">
              Streak: {scrambleStreak}
            </span>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-center space-y-2">
            <div className="text-xs font-semibold text-slate-500">
              {scrambleItem.pos ? `(${scrambleItem.pos}) ` : ""}Meaning Clue
            </div>
            <div className="text-base font-extrabold text-slate-900">{scrambleItem.meaning}</div>
            {scrambleItem.meaning_en && (
              <div className="text-xs text-slate-500">{scrambleItem.meaning_en}</div>
            )}
            <button
              type="button"
              onClick={() => speak(scrambleItem.word, accent)}
              className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-50"
            >
              <Volume2 className="h-3.5 w-3.5" /> Hear Pronunciation Hint
            </button>
          </div>

          {/* Answer Slots */}
          <div className="flex flex-wrap justify-center gap-1.5">
            {Array.from({ length: scrambleTarget.length }).map((_, i) => {
              const ch = scrambleBuilt[i] || "";
              return (
                <button
                  key={i}
                  type="button"
                  onClick={() => {
                    if (i < scramblePicked.length && scrambleStatus !== "correct") {
                      setScramblePicked((prev) => prev.filter((_, idx) => idx !== i));
                      setScrambleStatus("idle");
                    }
                  }}
                  className={`h-10 w-10 rounded-lg border-2 text-base font-extrabold uppercase ${
                    scrambleStatus === "correct"
                      ? "border-emerald-400 bg-emerald-50 text-emerald-800"
                      : scrambleStatus === "wrong"
                      ? "border-rose-400 bg-rose-50 text-rose-800"
                      : ch
                      ? "border-indigo-400 bg-indigo-50 text-indigo-900"
                      : "border-dashed border-slate-300 bg-white text-slate-300"
                  }`}
                >
                  {ch || "_"}
                </button>
              );
            })}
          </div>

          {/* Scrambled Tiles */}
          <div className="flex flex-wrap justify-center gap-2">
            {scrambleTiles.map((t, pos) => {
              const used = scramblePicked.includes(pos);
              return (
                <button
                  key={`${t.idx}-${pos}`}
                  type="button"
                  disabled={used}
                  onClick={() => handlePickTile(pos)}
                  className={`h-10 w-10 rounded-xl border text-sm font-extrabold uppercase shadow-2xs transition-all ${
                    used
                      ? "border-slate-200 bg-slate-100 text-slate-300"
                      : "border-slate-300 bg-white text-slate-900 hover:-translate-y-0.5 hover:border-indigo-400 hover:bg-indigo-50"
                  }`}
                >
                  {t.ch}
                </button>
              );
            })}
          </div>

          <div className="flex items-center justify-center gap-2 pt-1">
            {scrambleStatus === "correct" ? (
              <button
                type="button"
                onClick={() => setScrambleIdx((i) => i + 1)}
                className="rounded-lg bg-emerald-600 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-700"
              >
                Awesome! Next Word →
              </button>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => {
                    setScramblePicked([]);
                    setScrambleStatus("idle");
                  }}
                  className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Clear
                </button>
                <button
                  type="button"
                  onClick={() => setScrambleIdx((i) => i + 1)}
                  className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Skip Word
                </button>
              </>
            )}
          </div>
        </div>
      )}

      {/* ========== GAME 5: FUNNY MICRO-STORY ========== */}
      {game === "story" && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-slate-900">
                Funny Micro-Story · {sourceMode === "topic" ? activeTopic : "My FlashCards"}
              </h3>
              <p className="text-xs text-slate-500">
                Tap words from the bank below to complete the funny story (click a filled blank to clear it).
              </p>
            </div>
            <div className="flex gap-1.5">
              <button
                type="button"
                onClick={() => {
                  const fullText = storyParts.tokens
                    .map((t) => (t.type === "blank" ? t.value : t.value))
                    .join("");
                  speak(fullText, accent);
                }}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <Volume2 className="h-3.5 w-3.5" /> Read Story
              </button>
              <button
                type="button"
                onClick={() => setStoryChecked(true)}
                className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                Check Story
              </button>
              <button
                type="button"
                onClick={() => {
                  const all: Record<number, string> = {};
                  storyParts.answers.forEach((a, i) => {
                    all[i] = a;
                  });
                  setStoryFills(all);
                  setStoryChecked(true);
                }}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Reveal
              </button>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm leading-8 text-slate-800">
            {storyParts.tokens.map((tok, i) => {
              if (tok.type === "text") return <span key={i}>{tok.value}</span>;
              const bIdx = tok.blankIdx ?? 0;
              const filled = storyFills[bIdx];
              const isRight = storyChecked && filled === tok.value;
              const isWrong = storyChecked && filled && filled !== tok.value;
              return (
                <button
                  key={i}
                  type="button"
                  onClick={() => {
                    if (filled) {
                      setStoryFills((prev) => {
                        const copy = { ...prev };
                        delete copy[bIdx];
                        return copy;
                      });
                      setStoryChecked(false);
                    }
                  }}
                  className={`mx-1 inline-flex min-w-[84px] items-center justify-center rounded-lg border-2 px-2.5 py-0.5 text-xs font-extrabold transition-colors ${
                    isRight
                      ? "border-emerald-400 bg-emerald-50 text-emerald-800"
                      : isWrong
                      ? "border-rose-400 bg-rose-50 text-rose-800"
                      : filled
                      ? "border-indigo-400 bg-indigo-50 text-indigo-800"
                      : "border-dashed border-slate-400 bg-white text-slate-400"
                  }`}
                >
                  {filled || `blank ${bIdx + 1}`}
                </button>
              );
            })}
          </div>

          {storyChecked && storyAllCorrect && (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-bold text-emerald-800 flex items-center gap-2">
              <Trophy className="h-4 w-4 text-emerald-600" />
              Perfect Story! Every word fits right into place!
            </div>
          )}

          <div className="flex flex-wrap gap-2">
            {storyParts.bank.map((w, idx) => {
              const used = Object.values(storyFills).includes(w);
              const meta = activeWords.find((x) => x.word.toLowerCase() === w);
              return (
                <button
                  key={`${w}-${idx}`}
                  type="button"
                  disabled={used}
                  onClick={() => handleStoryWordClick(w)}
                  className={`rounded-xl border px-3 py-1.5 text-xs font-bold transition-all ${
                    used
                      ? "border-slate-200 bg-slate-100 text-slate-400 line-through"
                      : "border-indigo-200 bg-white text-indigo-900 hover:bg-indigo-50"
                  }`}
                >
                  {w}
                  {meta?.meaning && (
                    <span className="ml-1.5 font-normal text-slate-500">({meta.meaning})</span>
                  )}
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

/* ---------------- Timed Word Rush Sub-Component ---------------- */

const RUSH_BEST_KEY = "exam4cet6wai_timed_word_rush_best";
const WORD_FUSE_SECS = 10;

function TimedWordRushGame({
  words,
  accent,
  topicLabel,
}: {
  words: FunPackWord[];
  accent: "en-US" | "en-GB";
  topicLabel: string;
}) {
  const [duration, setDuration] = useState<30 | 60 | 90>(60);
  const [running, setRunning] = useState(false);
  const [finished, setFinished] = useState(false);
  const [timeLeft, setTimeLeft] = useState<number>(60);
  const [fuseLeft, setFuseLeft] = useState<number>(WORD_FUSE_SECS);
  const [queue, setQueue] = useState<FunPackWord[]>([]);
  const [idx, setIdx] = useState(0);
  const [typed, setTyped] = useState("");
  const [revealedCount, setRevealedCount] = useState(1);
  const [score, setScore] = useState(0);
  const [cleared, setCleared] = useState(0);
  const [attempts, setAttempts] = useState(0);
  const [streak, setStreak] = useState(0);
  const [bestStreak, setBestStreak] = useState(0);
  const [feedback, setFeedback] = useState<{ text: string; tone: "good" | "warn" | "bad" } | null>(
    null
  );
  const [bestScore, setBestScore] = useState<number>(() => {
    if (typeof window === "undefined") return 0;
    const raw = window.localStorage.getItem(RUSH_BEST_KEY);
    return raw ? Number(raw) || 0 : 0;
  });

  const playable = useMemo(
    () => words.filter((w) => w.word.replace(/[^a-zA-Z]/g, "").length >= 3),
    [words]
  );

  const currentWord = queue.length > 0 ? queue[idx % queue.length] : null;
  const cleanTarget = currentWord ? currentWord.word.replace(/[^a-zA-Z]/g, "").toLowerCase() : "";

  const startRound = useCallback(
    (secs: 30 | 60 | 90 = duration) => {
      if (playable.length === 0) return;
      setDuration(secs);
      setQueue(shuffleArray(playable));
      setIdx(0);
      setTyped("");
      setRevealedCount(1);
      setScore(0);
      setCleared(0);
      setAttempts(0);
      setStreak(0);
      setBestStreak(0);
      setTimeLeft(secs);
      setFuseLeft(WORD_FUSE_SECS);
      setFeedback(null);
      setFinished(false);
      setRunning(true);
    },
    [duration, playable]
  );

  const advanceWord = useCallback(
    (nextIdx: number) => {
      setIdx(nextIdx);
      setTyped("");
      setRevealedCount(1);
      setFuseLeft(WORD_FUSE_SECS);
      if (nextIdx > 0 && nextIdx % Math.max(queue.length, 1) === 0 && playable.length > 0) {
        setQueue(shuffleArray(playable));
      }
    },
    [playable, queue.length]
  );

  useEffect(() => {
    if (!running) return;
    const id = window.setInterval(() => {
      setTimeLeft((t) => {
        if (t <= 0.1) {
          setRunning(false);
          setFinished(true);
          return 0;
        }
        return Math.max(0, Number((t - 0.1).toFixed(1)));
      });
      setFuseLeft((f) => {
        if (f <= 0.1) {
          setStreak(0);
          setAttempts((a) => a + 1);
          setFeedback({
            text: `Time's up on "${currentWord?.word ?? ""}"! Next word ->`,
            tone: "bad",
          });
          setIdx((prev) => prev + 1);
          setTyped("");
          setRevealedCount(1);
          return WORD_FUSE_SECS;
        }
        return Math.max(0, Number((f - 0.1).toFixed(1)));
      });
    }, 100);
    return () => window.clearInterval(id);
  }, [running, currentWord?.word]);

  useEffect(() => {
    if (!finished) return;
    if (score > bestScore) {
      setBestScore(score);
      if (typeof window !== "undefined") {
        window.localStorage.setItem(RUSH_BEST_KEY, String(score));
      }
    }
  }, [finished, score, bestScore]);

  const handleInputChange = (val: string) => {
    if (!running || !currentWord) return;
    setTyped(val);
    const cleaned = val.replace(/[^a-zA-Z]/g, "").toLowerCase();
    if (cleaned === cleanTarget && cleanTarget.length > 0) {
      const nextStreak = streak + 1;
      const mult = nextStreak >= 6 ? 5 : nextStreak >= 4 ? 3 : nextStreak >= 2 ? 2 : 1;
      const fastBonus = fuseLeft >= WORD_FUSE_SECS * 0.5 ? 3 : 0;
      const streakBonus = nextStreak % 3 === 0 ? 5 : 0;
      const totalBonusSecs = fastBonus + streakBonus;
      const gainedPts = Math.round((100 + fuseLeft * 10) * mult);

      setScore((s) => s + gainedPts);
      setCleared((c) => c + 1);
      setAttempts((a) => a + 1);
      setStreak(nextStreak);
      setBestStreak((b) => Math.max(b, nextStreak));
      if (totalBonusSecs > 0) {
        setTimeLeft((t) => Math.min(duration + 30, Number((t + totalBonusSecs).toFixed(1))));
      }
      setFeedback({
        text: `+${gainedPts} pts (x${mult})${totalBonusSecs > 0 ? ` · +${totalBonusSecs}s bonus!` : ""}`,
        tone: "good",
      });
      speak(currentWord.word, accent);
      advanceWord(idx + 1);
    }
  };

  const handleHintLetter = () => {
    if (!running || !cleanTarget) return;
    setRevealedCount((r) => Math.min(cleanTarget.length - 1, r + 1));
    setTimeLeft((t) => Math.max(1, Number((t - 2).toFixed(1))));
    setFeedback({ text: "Revealed 1 letter (-2s)", tone: "warn" });
  };

  const handleSkip = () => {
    if (!running || !currentWord) return;
    setStreak(0);
    setAttempts((a) => a + 1);
    setFeedback({ text: `Skipped "${currentWord.word}"`, tone: "bad" });
    advanceWord(idx + 1);
  };

  const maskedPattern = useMemo(() => {
    if (!cleanTarget) return "";
    return cleanTarget
      .split("")
      .map((ch, i) => (i < revealedCount || i === cleanTarget.length - 1 && revealedCount >= 3 ? ch.toUpperCase() : "_"))
      .join(" ");
  }, [cleanTarget, revealedCount]);

  const timePct = Math.min(100, Math.round((timeLeft / duration) * 100));
  const fusePct = Math.min(100, Math.round((fuseLeft / WORD_FUSE_SECS) * 100));
  const accuracy = attempts > 0 ? Math.round((cleared / attempts) * 100) : 100;
  const wpm = duration > 0 ? Number(((cleared / duration) * 60).toFixed(1)) : 0;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
            <Timer className="h-4 w-4 text-rose-600" />
            Timed Word Rush · {topicLabel}
          </h3>
          <p className="text-xs text-slate-500">
            Beat both the round clock and the 10s per-word fuse. Fast answers add +3s; every 3-streak adds +5s!
          </p>
        </div>

        <div className="flex items-center gap-1.5">
          {([30, 60, 90] as const).map((secs) => (
            <button
              key={secs}
              type="button"
              onClick={() => {
                setDuration(secs);
                if (!running) setTimeLeft(secs);
              }}
              className={`rounded-lg px-2.5 py-1 text-xs font-bold ${
                duration === secs
                  ? "bg-rose-600 text-white"
                  : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
              }`}
            >
              {secs}s
            </button>
          ))}
          <button
            type="button"
            onClick={() => startRound(duration)}
            className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-slate-800"
          >
            <RefreshCw className="h-3.5 w-3.5" /> {running ? "Restart" : "Start Rush"}
          </button>
        </div>
      </div>

      {/* Live Score & Clock Bar */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
        <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2">
          <div className="text-[10px] font-semibold uppercase text-slate-500">Time Left</div>
          <div
            className={`text-lg font-extrabold ${
              timeLeft <= 5 ? "text-rose-600" : timeLeft <= 15 ? "text-amber-600" : "text-slate-900"
            }`}
          >
            {timeLeft.toFixed(1)}s
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2">
          <div className="text-[10px] font-semibold uppercase text-slate-500">Score</div>
          <div className="text-lg font-extrabold text-indigo-700">{score}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2">
          <div className="text-[10px] font-semibold uppercase text-slate-500">Streak / Cleared</div>
          <div className="text-lg font-extrabold text-emerald-700">
            {streak} <span className="text-xs font-semibold text-slate-400">/ {cleared}</span>
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2">
          <div className="text-[10px] font-semibold uppercase text-slate-500">Personal Best</div>
          <div className="text-lg font-extrabold text-amber-600">{bestScore}</div>
        </div>
      </div>

      {/* Global Timer Bar */}
      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
        <div
          className={`h-full transition-all duration-100 ${
            timeLeft <= 5 ? "bg-rose-500" : timeLeft <= 15 ? "bg-amber-500" : "bg-indigo-600"
          }`}
          style={{ width: `${timePct}%` }}
        />
      </div>

      {!running && !finished && (
        <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50/70 p-8 text-center space-y-3">
          <div className="text-sm font-bold text-slate-800">
            Ready for a {duration}-second Word Timing Challenge?
          </div>
          <p className="text-xs text-slate-500">
            Type each English word from its meaning before the 10-second word fuse burns out.
          </p>
          <button
            type="button"
            disabled={playable.length === 0}
            onClick={() => startRound(duration)}
            className="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-5 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-rose-700 disabled:opacity-50"
          >
            <Timer className="h-4 w-4" /> Start {duration}s Timed Rush
          </button>
        </div>
      )}

      {running && currentWord && (
        <div className="rounded-2xl border border-indigo-200 bg-indigo-50/40 p-5 space-y-4">
          <div className="flex items-center justify-between text-xs">
            <span className="font-semibold text-indigo-800">
              Word Fuse: <span className="font-bold">{fuseLeft.toFixed(1)}s</span>
            </span>
            <button
              type="button"
              onClick={() => speak(currentWord.word, accent)}
              className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-white px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-50"
            >
              <Volume2 className="h-3.5 w-3.5" /> Hear Word
            </button>
          </div>
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-indigo-100">
            <div
              className={`h-full transition-all duration-100 ${
                fuseLeft <= 3 ? "bg-rose-500" : fuseLeft <= 5 ? "bg-amber-500" : "bg-emerald-500"
              }`}
              style={{ width: `${fusePct}%` }}
            />
          </div>

          <div className="text-center space-y-2 py-2">
            <div className="text-base font-bold text-slate-900">
              {currentWord.meaning || currentWord.meaning_en}
            </div>
            {currentWord.pos && (
              <div className="text-xs font-semibold text-slate-500">({currentWord.pos})</div>
            )}
            <div className="font-mono text-xl font-extrabold tracking-widest text-indigo-700">
              {maskedPattern}
            </div>
            <div className="text-[11px] text-slate-400">{cleanTarget.length} letters</div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              autoFocus
              value={typed}
              onChange={(e) => handleInputChange(e.target.value)}
              placeholder="Type the English word fast..."
              className="flex-1 min-w-[200px] rounded-xl border-2 border-indigo-300 bg-white px-4 py-2.5 text-sm font-bold text-slate-900 focus:border-indigo-600 focus:outline-none"
            />
            <button
              type="button"
              onClick={handleHintLetter}
              className="rounded-xl border border-amber-300 bg-amber-50 px-3 py-2.5 text-xs font-bold text-amber-800 hover:bg-amber-100"
            >
              +Letter (-2s)
            </button>
            <button
              type="button"
              onClick={handleSkip}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-xs font-bold text-slate-600 hover:bg-slate-50"
            >
              Skip
            </button>
          </div>

          {feedback && (
            <div
              className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                feedback.tone === "good"
                  ? "bg-emerald-100 text-emerald-800"
                  : feedback.tone === "warn"
                  ? "bg-amber-100 text-amber-800"
                  : "bg-rose-100 text-rose-800"
              }`}
            >
              {feedback.text}
            </div>
          )}
        </div>
      )}

      {finished && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-6 text-center space-y-3">
          <div className="inline-flex items-center gap-2 text-lg font-extrabold text-emerald-900">
            <Trophy className="h-5 w-5 text-amber-500" /> Time&apos;s Up! Final Score: {score}
          </div>
          <div className="flex flex-wrap justify-center gap-4 text-xs font-semibold text-slate-700">
            <span>Words Cleared: {cleared}</span>
            <span>Accuracy: {accuracy}%</span>
            <span>Pace: {wpm} words/min</span>
            <span>Best Streak: {bestStreak}</span>
          </div>
          <button
            type="button"
            onClick={() => startRound(duration)}
            className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-5 py-2 text-xs font-bold text-white hover:bg-slate-800"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Play Again ({duration}s)
          </button>
        </div>
      )}
    </div>
  );
}
