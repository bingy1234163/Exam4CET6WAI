"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Bot,
  CheckCircle2,
  Copy,
  Flame,
  Link2,
  Play,
  RefreshCw,
  Swords,
  Trophy,
  Users,
  Zap,
} from "lucide-react";
import { api } from "@/lib/api";
import type {
  MpChallengeState,
  MpLeaderboardResponse,
  MpOpenRoom,
  MpRoomState,
  WordbookCatalogItem,
} from "@/lib/types";

interface Props {
  defaultDisplayName?: string;
  defaultWordbook?: string;
  defaultShowChinese?: boolean;
  wordbooks?: WordbookCatalogItem[];
}

function formatArenaText(text: string, showChinese: boolean): string {
  if (showChinese || !text) return text;
  const cleaned = text
    .replace(/[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+/g, "")
    .replace(/\s{2,}/g, " ")
    .replace(/:\s*([.—-]|$)/g, "$1")
    .trim();
  return cleaned || "Choose the matching English word";
}

type ArenaTab = "word_battle" | "mcq_duel" | "challenge" | "leaderboard";

const WORD_TOPICS = [
  "AI & Tech",
  "Finance & Business",
  "Movies & Gaming",
  "Food & Travel",
  "Health & Medicine",
  "Campus & Career",
];

export function MultiplayerArenaPanel({
  defaultDisplayName = "Player",
  defaultWordbook = "cet6_core",
  defaultShowChinese = true,
  wordbooks = [],
}: Props) {
  const [tab, setTab] = useState<ArenaTab>("word_battle");
  const [displayName, setDisplayName] = useState(defaultDisplayName || "Player");
  const [showChinese, setShowChinese] = useState<boolean>(defaultShowChinese);
  const [showChineseOverridden, setShowChineseOverridden] = useState(false);

  useEffect(() => {
    if (!showChineseOverridden) {
      setShowChinese(defaultShowChinese);
    }
  }, [defaultShowChinese, showChineseOverridden]);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Room Battle / MCQ Duel state
  const [wordbookId, setWordbookId] = useState<string>(defaultWordbook || "cet6_core");
  const [wordbookOverridden, setWordbookOverridden] = useState(false);
  const [topic, setTopic] = useState("AI & Tech");

  useEffect(() => {
    if (!wordbookOverridden && defaultWordbook) {
      setWordbookId(defaultWordbook);
    }
  }, [defaultWordbook, wordbookOverridden]);
  const [duelSection, setDuelSection] = useState<"Reading C Speed Duel" | "Listening Speed Duel">(
    "Reading C Speed Duel"
  );
  const [includeBot, setIncludeBot] = useState(true);
  const [joinCode, setJoinCode] = useState("");
  const [openRooms, setOpenRooms] = useState<MpOpenRoom[]>([]);
  const [room, setRoom] = useState<MpRoomState | null>(null);
  const [currentQIdx, setCurrentQIdx] = useState(0);
  const [qStartTs, setQStartTs] = useState<number>(() => Date.now());
  const [lastAnswerFeedback, setLastAnswerFeedback] = useState<{
    is_correct: boolean;
    points_earned: number;
    explanation: string;
  } | null>(null);

  // Async Challenge state
  const [challengeCodeInput, setChallengeCodeInput] = useState("");
  const [challenge, setChallenge] = useState<MpChallengeState | null>(null);
  const [challengeAnswers, setChallengeAnswers] = useState<Record<string, string>>({});
  const [challengeStartTs, setChallengeStartTs] = useState<number>(() => Date.now());
  const [challengeResult, setChallengeResult] = useState<{
    score: number;
    correct: number;
    total: number;
    accuracy: number;
    review: { index: number; picked: string; answer: string; is_correct: boolean; explanation: string }[];
  } | null>(null);

  // Leaderboard & Squads state
  const [lbData, setLbData] = useState<MpLeaderboardResponse | null>(null);
  const [squadName, setSquadName] = useState("");
  const [squadGoal, setSquadGoal] = useState(1200);
  const [squadJoinCode, setSquadJoinCode] = useState("");

  useEffect(() => {
    if (defaultDisplayName && displayName === "Player") {
      setDisplayName(defaultDisplayName);
    }
  }, [defaultDisplayName, displayName]);

  const loadRooms = useCallback(async () => {
    try {
      const res = await api.mpListRooms();
      setOpenRooms(res.rooms);
    } catch {
      // ignore
    }
  }, []);

  const loadLeaderboard = useCallback(async () => {
    try {
      const res = await api.mpLeaderboard();
      setLbData(res);
    } catch {
      // ignore
    }
  }, []);

  // Deep-link support: ?tab=arena&challenge=CODE or &room=CODE
  useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const ch = params.get("challenge");
    const rm = params.get("room");
    if (ch) {
      setTab("challenge");
      setChallengeCodeInput(ch.toUpperCase());
      api
        .mpGetChallenge(ch)
        .then((c) => {
          setChallenge(c);
          setChallengeAnswers({});
          setChallengeResult(null);
          setChallengeStartTs(Date.now());
        })
        .catch(() => {});
    } else if (rm) {
      setJoinCode(rm.toUpperCase());
    }
  }, []);

  useEffect(() => {
    void loadRooms();
    void loadLeaderboard();
  }, [loadRooms, loadLeaderboard]);

  // Live 2s polling while inside a room
  useEffect(() => {
    if (!room || room.status === "finished") return;
    const id = window.setInterval(() => {
      api
        .mpGetRoom(room.code)
        .then((r) => setRoom(r))
        .catch(() => {});
    }, 2000);
    return () => window.clearInterval(id);
  }, [room]);

  const handleCreateRoom = async (mode: "word_battle" | "mcq_duel") => {
    setError(null);
    setNotice(null);
    try {
      const created = await api.mpCreateRoom({
        mode,
        topic: mode === "mcq_duel" ? duelSection : topic,
        display_name: displayName.trim() || "Player",
        include_bot: includeBot,
        wordbook_id: mode === "word_battle" && wordbookId ? wordbookId : undefined,
      });
      setRoom(created);
      setCurrentQIdx(0);
      setLastAnswerFeedback(null);
      setQStartTs(Date.now());
      void loadRooms();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to create room");
    }
  };

  const handleJoinRoom = async (code: string) => {
    const clean = code.trim().toUpperCase();
    if (!clean) return;
    setError(null);
    try {
      const joined = await api.mpJoinRoom(clean, displayName.trim() || "Player");
      setRoom(joined);
      setCurrentQIdx(Object.keys(joined.my_answers || {}).length);
      setLastAnswerFeedback(null);
      setQStartTs(Date.now());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not join room");
    }
  };

  const handleStartRoom = async () => {
    if (!room) return;
    const started = await api.mpStartRoom(room.code);
    setRoom(started);
    setCurrentQIdx(0);
    setQStartTs(Date.now());
  };

  const handleRoomAnswer = async (choice: string) => {
    if (!room) return;
    const elapsed = Date.now() - qStartTs;
    const res = await api.mpAnswerRoom(room.code, {
      question_index: currentQIdx,
      choice,
      elapsed_ms: elapsed,
    });
    setRoom(res.room);
    setLastAnswerFeedback({
      is_correct: res.is_correct,
      points_earned: res.points_earned,
      explanation: res.explanation,
    });
    if (currentQIdx + 1 < res.room.total_questions) {
      window.setTimeout(() => {
        setCurrentQIdx((i) => i + 1);
        setQStartTs(Date.now());
      }, 650);
    } else {
      void loadLeaderboard();
    }
  };

  const copyShareUrl = (param: "room" | "challenge", code: string) => {
    if (typeof window === "undefined") return;
    const url = `${window.location.origin}/cet6?tab=arena&${param}=${code}`;
    navigator.clipboard?.writeText(url).catch(() => {});
    setNotice(`Copied share link (${code}) to clipboard!`);
  };

  const handleCreateChallenge = async (mode: "word_battle" | "mcq_duel") => {
    setError(null);
    try {
      const c = await api.mpCreateChallenge({
        mode,
        topic: mode === "mcq_duel" ? duelSection : topic,
        display_name: displayName.trim() || "Challenger",
        wordbook_id: mode === "word_battle" && wordbookId ? wordbookId : undefined,
      });
      setChallenge(c);
      setChallengeAnswers({});
      setChallengeResult(null);
      setChallengeStartTs(Date.now());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to create challenge");
    }
  };

  const handleLoadChallenge = async () => {
    const clean = challengeCodeInput.trim().toUpperCase();
    if (!clean) return;
    setError(null);
    try {
      const c = await api.mpGetChallenge(clean);
      setChallenge(c);
      setChallengeAnswers({});
      setChallengeResult(null);
      setChallengeStartTs(Date.now());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Challenge not found");
    }
  };

  const handleSubmitChallenge = async () => {
    if (!challenge) return;
    const durationSec = Math.max(1, Math.round((Date.now() - challengeStartTs) / 1000));
    const res = await api.mpSubmitChallenge(challenge.code, {
      display_name: displayName.trim() || "Player",
      answers: challengeAnswers,
      duration_sec: durationSec,
    });
    setChallenge(res.challenge);
    setChallengeResult({
      score: res.score,
      correct: res.correct,
      total: res.total,
      accuracy: res.accuracy,
      review: res.review,
    });
  };

  const handleCreateSquad = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!squadName.trim()) return;
    setError(null);
    const res = await api.mpCreateSquad({
      name: squadName.trim(),
      display_name: displayName.trim() || "Captain",
      weekly_goal_points: squadGoal,
    });
    setLbData(res);
    setSquadName("");
    setNotice("Created Study Squad! Share its 6-character code with classmates.");
  };

  const handleJoinSquad = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!squadJoinCode.trim()) return;
    setError(null);
    try {
      const res = await api.mpJoinSquad(squadJoinCode.trim(), displayName.trim() || "Member");
      setLbData(res);
      setSquadJoinCode("");
      setNotice("Joined Study Squad!");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Squad code not found");
    }
  };

  const activeQuestion = room && room.questions[currentQIdx] ? room.questions[currentQIdx] : null;
  const iFinished = room ? Object.keys(room.my_answers || {}).length >= room.total_questions : false;

  useEffect(() => {
    if (!room || room.status === "waiting" || iFinished || !activeQuestion) return;
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const keys = Object.keys(activeQuestion.options);
      if (/^[1-4]$/.test(e.key)) {
        const letter = keys[Number(e.key) - 1];
        if (letter) {
          e.preventDefault();
          void handleRoomAnswer(letter);
        }
      } else if (/^[a-dA-D]$/.test(e.key)) {
        const upper = e.key.toUpperCase();
        if (activeQuestion.options[upper]) {
          e.preventDefault();
          void handleRoomAnswer(upper);
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [room, iFinished, activeQuestion]);

  return (
    <div className="space-y-5">
      {/* Header & Mode Switcher */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-extrabold text-slate-900 flex items-center gap-2">
              <Swords className="h-5 w-5 text-indigo-600" />
              Multiplayer Arena · Live Battles, Challenges &amp; Study Squads
            </h2>
            <p className="text-xs text-slate-500">
              Compete with friends or an AI Bot rival on CET-6 words, Reading/Listening MCQs, async
              &ldquo;Beat My Score&rdquo; links, and weekly squad leaderboards.
            </p>
          </div>
          <div className="flex items-center gap-2 text-xs">
            <span className="font-semibold text-slate-500">Nickname:</span>
            <input
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              className="w-36 rounded-lg border border-slate-300 px-2.5 py-1 font-bold text-slate-800"
            />
          </div>
        </div>

        <div className="flex flex-wrap gap-1.5 text-xs">
          {(
            [
              ["word_battle", "Word Battle Room", Flame],
              ["mcq_duel", "Reading / Listening Duel", Zap],
              ["challenge", "Async Challenge Link", Link2],
              ["leaderboard", "Squads & Weekly Board", Trophy],
            ] as const
          ).map(([id, label, Icon]) => (
            <button
              key={id}
              type="button"
              onClick={() => {
                setTab(id);
                if (id === "word_battle" || id === "mcq_duel") {
                  if (room && room.mode !== id) setRoom(null);
                }
              }}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 font-bold transition-colors ${
                tab === id
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
              }`}
            >
              <Icon className="h-3.5 w-3.5" /> {label}
            </button>
          ))}
        </div>
      </div>

      {notice && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-bold text-emerald-800">
          <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
          <span>{notice}</span>
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-bold text-rose-700">
          {error}
        </div>
      )}

      {/* ========== MODES 1 & 2: LIVE ROOMS (WORD BATTLE & MCQ SPEED DUEL) ========== */}
      {(tab === "word_battle" || tab === "mcq_duel") && (
        <div className="space-y-4">
          {!room ? (
            <div className="grid gap-4 lg:grid-cols-2">
              {/* Create Room */}
              <div className="rounded-2xl border border-indigo-200 bg-indigo-50/40 p-5 space-y-3">
                <h3 className="text-sm font-extrabold text-slate-900">
                  {tab === "word_battle"
                    ? "Create a Word Battle Room (2–8 Players)"
                    : "Create a CET-6 MCQ Speed Duel Room"}
                </h3>
                {tab === "word_battle" ? (
                  <div className="space-y-2">
                    <label className="block text-[11px] font-bold text-slate-600">
                      Wordbook Scope {wordbookOverridden ? "(Local Override)" : "(From Setup)"}
                    </label>
                    <select
                      value={wordbookId}
                      onChange={(e) => {
                        setWordbookId(e.target.value);
                        setWordbookOverridden(true);
                      }}
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-800"
                    >
                      <option value="">Use Interest Area Topic Below</option>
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
                    {!wordbookId && (
                      <>
                        <label className="block text-[11px] font-bold text-slate-600">
                          Word Topic / Interest Area
                        </label>
                        <div className="flex flex-wrap gap-1.5">
                          {WORD_TOPICS.map((t) => (
                            <button
                              key={t}
                              type="button"
                              onClick={() => setTopic(t)}
                              className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${
                                topic === t
                                  ? "bg-indigo-600 text-white"
                                  : "border border-slate-200 bg-white text-slate-700"
                              }`}
                            >
                              {t}
                            </button>
                          ))}
                        </div>
                      </>
                    )}
                    <label
                      title={showChineseOverridden ? "Local override" : "Inherited from Setup"}
                      className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-700 cursor-pointer select-none"
                    >
                      <input
                        type="checkbox"
                        checked={showChinese}
                        onChange={(e) => {
                          setShowChinese(e.target.checked);
                          setShowChineseOverridden(true);
                        }}
                        className="h-3.5 w-3.5 rounded border-slate-300 text-indigo-600"
                      />
                      Show Chinese clues in battle
                    </label>
                  </div>
                ) : (
                  <div className="space-y-2">
                    <label className="block text-[11px] font-bold text-slate-600">
                      Duel Exam Section
                    </label>
                    <div className="flex gap-2">
                      {(["Reading C Speed Duel", "Listening Speed Duel"] as const).map((sec) => (
                        <button
                          key={sec}
                          type="button"
                          onClick={() => setDuelSection(sec)}
                          className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                            duelSection === sec
                              ? "bg-indigo-600 text-white"
                              : "border border-slate-200 bg-white text-slate-700"
                          }`}
                        >
                          {sec}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={includeBot}
                    onChange={(e) => setIncludeBot(e.target.checked)}
                  />
                  <Bot className="h-3.5 w-3.5 text-indigo-600" />
                  Add CET-6 AI Bot Rival (play immediately even solo)
                </label>

                <div>
                  <button
                    type="button"
                    onClick={() => void handleCreateRoom(tab)}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700"
                  >
                    <Swords className="h-3.5 w-3.5" /> Create Room &amp; Get Code
                  </button>
                </div>
              </div>

              {/* Join Room by Code + Open Rooms */}
              <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
                <h3 className="text-sm font-extrabold text-slate-900">Join Room by 6-Char Code</h3>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={joinCode}
                    onChange={(e) => setJoinCode(e.target.value.toUpperCase())}
                    placeholder="e.g., A7K9PQ"
                    maxLength={8}
                    className="flex-1 rounded-xl border border-slate-300 px-3 py-2 font-mono text-sm font-bold uppercase"
                  />
                  <button
                    type="button"
                    onClick={() => void handleJoinRoom(joinCode)}
                    className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-bold text-white hover:bg-slate-800"
                  >
                    Join Room
                  </button>
                </div>

                {openRooms.length > 0 && (
                  <div className="space-y-1.5 pt-2">
                    <div className="flex items-center justify-between text-[11px] font-bold text-slate-500">
                      <span>Recent Rooms</span>
                      <button
                        type="button"
                        onClick={() => void loadRooms()}
                        className="inline-flex items-center gap-1 text-indigo-600 hover:underline"
                      >
                        <RefreshCw className="h-3 w-3" /> Refresh
                      </button>
                    </div>
                    <div className="space-y-1.5 max-h-44 overflow-y-auto">
                      {openRooms.slice(0, 6).map((r) => (
                        <div
                          key={r.code}
                          className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs"
                        >
                          <div>
                            <span className="font-mono font-extrabold text-indigo-700">{r.code}</span>
                            <span className="ml-2 text-slate-700">{r.topic}</span>
                            <span className="ml-2 text-[10px] text-slate-500">
                              ({r.player_count} players · {r.status})
                            </span>
                          </div>
                          <button
                            type="button"
                            onClick={() => void handleJoinRoom(r.code)}
                            className="rounded-md border border-indigo-200 bg-white px-2 py-0.5 text-[11px] font-bold text-indigo-700 hover:bg-indigo-50"
                          >
                            Join
                          </button>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ) : (
            /* Active Room View */
            <div className="grid gap-4 lg:grid-cols-3">
              <div className="lg:col-span-2 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded-lg bg-indigo-100 px-2.5 py-0.5 font-mono text-sm font-black text-indigo-800">
                        {room.code}
                      </span>
                      <span className="text-sm font-bold text-slate-900">{room.topic}</span>
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-bold uppercase text-slate-600">
                        {room.status}
                      </span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => copyShareUrl("room", room.code)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      <Copy className="h-3.5 w-3.5" /> Invite Link
                    </button>
                    <button
                      type="button"
                      onClick={() => setRoom(null)}
                      className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                    >
                      Leave
                    </button>
                  </div>
                </div>

                {room.status === "waiting" && (
                  <div className="rounded-xl border border-dashed border-indigo-300 bg-indigo-50/40 p-6 text-center space-y-3">
                    <div className="text-sm font-bold text-slate-800">
                      Lobby Ready ({room.players.length} player{room.players.length > 1 ? "s" : ""})
                    </div>
                    <p className="text-xs text-slate-500">
                      Share room code <strong>{room.code}</strong> with friends or click Start Match now.
                    </p>
                    <button
                      type="button"
                      onClick={() => void handleStartRoom()}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-bold text-white hover:bg-indigo-700"
                    >
                      <Play className="h-4 w-4" /> Start Match ({room.total_questions} Questions)
                    </button>
                  </div>
                )}

                {room.status !== "waiting" && !iFinished && activeQuestion && (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between text-xs font-bold text-slate-500">
                      <span>
                        Question {currentQIdx + 1} / {room.total_questions}{" "}
                        <span className="font-normal text-slate-400">(Keys 1–4 or A–D)</span>
                      </span>
                      {activeQuestion.sub_hint && <span>{activeQuestion.sub_hint}</span>}
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm font-bold text-slate-900">
                      {formatArenaText(activeQuestion.prompt, showChinese)}
                    </div>
                    <div className="grid gap-2 sm:grid-cols-2">
                      {Object.entries(activeQuestion.options).map(([letter, text]) => (
                        <button
                          key={letter}
                          type="button"
                          onClick={() => void handleRoomAnswer(letter)}
                          className="flex items-center gap-2 rounded-xl border-2 border-slate-200 bg-white px-4 py-3 text-left text-xs font-bold text-slate-800 hover:border-indigo-500 hover:bg-indigo-50 transition-all"
                        >
                          <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-indigo-800">
                            {letter}
                          </span>
                          <span>{text}</span>
                        </button>
                      ))}
                    </div>
                    {lastAnswerFeedback && (
                      <div
                        className={`rounded-xl px-3.5 py-2 text-xs font-semibold ${
                          lastAnswerFeedback.is_correct
                            ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                            : "bg-rose-50 text-rose-800 border border-rose-200"
                        }`}
                      >
                        {lastAnswerFeedback.is_correct
                          ? `Correct! +${lastAnswerFeedback.points_earned} pts — `
                          : "Missed! "}
                        {formatArenaText(lastAnswerFeedback.explanation, showChinese)}
                      </div>
                    )}
                  </div>
                )}

                {iFinished && (
                  <div className="space-y-3">
                    <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-center">
                      <div className="text-base font-extrabold text-emerald-900 flex items-center justify-center gap-2">
                        <Trophy className="h-5 w-5 text-amber-500" /> Match Complete!
                      </div>
                      <div className="text-xs text-emerald-800 mt-1">
                        Check the live scoreboard on the right and review any missed explanations below.
                      </div>
                    </div>
                    <div className="space-y-2 max-h-60 overflow-y-auto">
                      {room.questions.map((q) => {
                        const mine = room.my_answers[String(q.index)];
                        return (
                          <div
                            key={q.index}
                            className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs"
                          >
                            <div className="font-bold text-slate-800">
                              Q{q.index + 1}. {formatArenaText(q.prompt, showChinese)}
                            </div>
                            <div className="mt-1 text-[11px] text-slate-600">
                              Your choice: <strong>{mine?.choice || "-"}</strong> · Answer:{" "}
                              <strong className="text-emerald-700">{q.answer}</strong>
                              {q.explanation ? ` — ${formatArenaText(q.explanation, showChinese)}` : ""}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>

              {/* Live Scoreboard */}
              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                    Live Scoreboard
                  </h4>
                  <span className="text-[10px] font-semibold text-emerald-600">Auto-sync 2s</span>
                </div>
                <div className="space-y-2">
                  {room.players.map((p) => (
                    <div
                      key={p.user_id}
                      className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                    >
                      <div>
                        <div className="font-bold text-slate-900 flex items-center gap-1.5">
                          <span className="text-indigo-700">#{p.rank}</span>
                          <span>{p.display_name}</span>
                          {p.is_bot && (
                            <span className="rounded bg-indigo-100 px-1 text-[9px] font-bold text-indigo-700">
                              BOT
                            </span>
                          )}
                        </div>
                        <div className="text-[10px] text-slate-500">
                          {p.answered_count}/{room.total_questions} answered · {p.correct_count} right
                          {p.streak >= 2 ? ` · 🔥${p.streak}` : ""}
                        </div>
                      </div>
                      <div className="text-sm font-black text-indigo-700">{p.score}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ========== MODE 3: ASYNC "BEAT MY SCORE" CHALLENGE LINK ========== */}
      {tab === "challenge" && (
        <div className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-2xl border border-indigo-200 bg-indigo-50/40 p-5 space-y-3">
              <h3 className="text-sm font-extrabold text-slate-900">
                Create a Shareable &ldquo;Beat My Score&rdquo; Challenge
              </h3>
              <p className="text-xs text-slate-600">
                Generate a fixed word or CET-6 MCQ set, play it, and send the link so friends play the
                exact same questions anytime.
              </p>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => void handleCreateChallenge("word_battle")}
                  className="rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-indigo-700"
                >
                  New Word Challenge ({topic})
                </button>
                <button
                  type="button"
                  onClick={() => void handleCreateChallenge("mcq_duel")}
                  className="rounded-xl border border-indigo-300 bg-white px-3.5 py-2 text-xs font-bold text-indigo-800 hover:bg-indigo-50"
                >
                  New CET-6 MCQ Challenge
                </button>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
              <h3 className="text-sm font-extrabold text-slate-900">Open a Friend&apos;s Challenge Code</h3>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={challengeCodeInput}
                  onChange={(e) => setChallengeCodeInput(e.target.value.toUpperCase())}
                  placeholder="Enter 6-char challenge code"
                  className="flex-1 rounded-xl border border-slate-300 px-3 py-2 font-mono text-sm font-bold uppercase"
                />
                <button
                  type="button"
                  onClick={() => void handleLoadChallenge()}
                  className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-bold text-white hover:bg-slate-800"
                >
                  Open
                </button>
              </div>
            </div>
          </div>

          {challenge && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div>
                  <span className="rounded-lg bg-amber-100 px-2.5 py-0.5 font-mono text-xs font-black text-amber-900">
                    {challenge.code}
                  </span>
                  <span className="ml-2 text-sm font-bold text-slate-900">
                    {challenge.topic} · by {challenge.creator_name}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => copyShareUrl("challenge", challenge.code)}
                  className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-bold text-indigo-700 hover:bg-indigo-100"
                >
                  <Copy className="h-3.5 w-3.5" /> Copy Challenge Link
                </button>
              </div>

              {!challengeResult ? (
                <div className="space-y-3">
                  {challenge.questions.map((q) => (
                    <div key={q.index} className="rounded-xl border border-slate-200 p-3.5 space-y-2 text-xs">
                      <div className="font-bold text-slate-900">
                        {q.index + 1}. {formatArenaText(q.prompt, showChinese)}
                      </div>
                      <div className="grid gap-1.5 sm:grid-cols-2">
                        {Object.entries(q.options).map(([letter, text]) => {
                          const picked = challengeAnswers[String(q.index)] === letter;
                          return (
                            <button
                              key={letter}
                              type="button"
                              onClick={() =>
                                setChallengeAnswers((prev) => ({ ...prev, [String(q.index)]: letter }))
                              }
                              className={`rounded-lg border px-3 py-2 text-left font-semibold ${
                                picked
                                  ? "border-indigo-600 bg-indigo-50 text-indigo-900"
                                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                              }`}
                            >
                              {letter}. {text}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                  <button
                    type="button"
                    onClick={() => void handleSubmitChallenge()}
                    className="rounded-xl bg-emerald-600 px-5 py-2.5 text-xs font-bold text-white hover:bg-emerald-700"
                  >
                    Submit Challenge Score
                  </button>
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-xs font-bold text-emerald-900">
                    Your Score: {challengeResult.score} pts · {challengeResult.correct}/
                    {challengeResult.total} ({challengeResult.accuracy}%)
                  </div>
                </div>
              )}

              {challenge.attempts.length > 0 && (
                <div className="space-y-1.5 pt-2">
                  <div className="text-xs font-extrabold text-slate-700">Challenge Leaderboard</div>
                  {challenge.attempts.map((a, i) => (
                    <div
                      key={`${a.user_id}-${i}`}
                      className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                    >
                      <span className="font-bold text-slate-800">
                        #{i + 1} {a.display_name} ({a.correct}/{a.total} · {a.accuracy}% · {a.duration_sec}s)
                      </span>
                      <span className="font-black text-indigo-700">{a.score} pts</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* ========== MODE 4: STUDY SQUADS & WEEKLY LEADERBOARD ========== */}
      {tab === "leaderboard" && lbData && (
        <div className="grid gap-5 lg:grid-cols-2">
          {/* Weekly Action + Arena Leaderboard */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-extrabold text-slate-900 flex items-center gap-1.5">
                <Trophy className="h-4 w-4 text-amber-500" /> Weekly Action &amp; Arena Leaderboard
              </h3>
              <button
                type="button"
                onClick={() => void loadLeaderboard()}
                className="text-xs font-semibold text-indigo-600 hover:underline"
              >
                Refresh
              </button>
            </div>
            <div className="space-y-2">
              {lbData.leaderboard.map((row) => (
                <div
                  key={row.user_id}
                  className={`flex items-center justify-between rounded-xl border px-3.5 py-2.5 text-xs ${
                    row.is_me
                      ? "border-indigo-400 bg-indigo-50/70"
                      : "border-slate-200 bg-slate-50/60"
                  }`}
                >
                  <div>
                    <div className="font-bold text-slate-900">
                      #{row.rank} {row.display_name}{" "}
                      {row.is_me && (
                        <span className="ml-1 rounded bg-indigo-600 px-1.5 py-0.5 text-[10px] text-white">
                          You
                        </span>
                      )}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {row.level} · Arena: {row.arena_points} pts ({row.arena_games} games)
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-sm font-black text-indigo-700">{row.weekly_points} pts</div>
                    <div className="text-[10px] text-slate-400">7-day score</div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Study Squads */}
          <div className="space-y-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
              <h3 className="text-sm font-extrabold text-slate-900 flex items-center gap-1.5">
                <Users className="h-4 w-4 text-indigo-600" /> Study Squads (Co-op Weekly Goals)
              </h3>
              <form onSubmit={handleCreateSquad} className="grid gap-2 sm:grid-cols-3 text-xs">
                <input
                  type="text"
                  value={squadName}
                  onChange={(e) => setSquadName(e.target.value)}
                  placeholder="New squad name"
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 sm:col-span-2"
                />
                <input
                  type="number"
                  min={200}
                  step={100}
                  value={squadGoal}
                  onChange={(e) => setSquadGoal(Number(e.target.value))}
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5"
                />
                <button
                  type="submit"
                  className="sm:col-span-3 rounded-xl bg-indigo-600 py-2 font-bold text-white hover:bg-indigo-700"
                >
                  Create Study Squad
                </button>
              </form>

              <form onSubmit={handleJoinSquad} className="flex gap-2 pt-2 border-t border-slate-100 text-xs">
                <input
                  type="text"
                  value={squadJoinCode}
                  onChange={(e) => setSquadJoinCode(e.target.value.toUpperCase())}
                  placeholder="Join squad by 6-char code"
                  className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 font-mono uppercase"
                />
                <button
                  type="submit"
                  className="rounded-lg bg-slate-900 px-3.5 py-1.5 font-bold text-white hover:bg-slate-800"
                >
                  Join Squad
                </button>
              </form>
            </div>

            {lbData.squads.map((sq) => (
              <div
                key={sq.code}
                className="rounded-2xl border border-emerald-200 bg-emerald-50/40 p-4 space-y-2 text-xs"
              >
                <div className="flex items-center justify-between">
                  <div className="font-extrabold text-slate-900">
                    {sq.name}{" "}
                    <span className="ml-1 rounded bg-white px-2 py-0.5 font-mono text-[11px] text-emerald-800 border border-emerald-200">
                      {sq.code}
                    </span>
                  </div>
                  <span className="font-bold text-emerald-800">
                    {sq.team_points} / {sq.weekly_goal_points} pts ({sq.progress_pct}%)
                  </span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-emerald-100">
                  <div
                    className="h-full rounded-full bg-emerald-600"
                    style={{ width: `${sq.progress_pct}%` }}
                  />
                </div>
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {sq.members.map((m) => (
                    <span
                      key={m.user_id}
                      className="rounded-full border border-emerald-200 bg-white px-2.5 py-0.5 text-[11px] font-semibold text-slate-700"
                    >
                      {m.display_name}: {m.weekly_points} pts
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
