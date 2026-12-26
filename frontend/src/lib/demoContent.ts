import type { MainTab } from "./types";

export interface DemoScenario {
  id: "s1" | "s2" | "s3" | "s4";
  code: string;
  title: string;
  duration: string;
  videoUrl: string;
  targetTab: MainTab;
  targetLabel: string;
  summary: string;
  bestPractices: { doText: string; avoidText: string }[];
  quickTips: string[];
  coachPrompts: string[];
}

export const DEMO_SCENARIOS: DemoScenario[] = [
  {
    id: "s1",
    code: "S1",
    title: "Smart Start: PDCA & ROI Plan",
    duration: "25s",
    videoUrl: "/demo/videos/scenario1-smart-start.mp4",
    targetTab: "dashboard",
    targetLabel: "PDCA & Plan",
    summary:
      "Start every study session by checking your 710-scale score gap, top ROI focus area, and today's weekday-budgeted plan.",
    bestPractices: [
      {
        doText: "Set your real exam date and 425+ target first so ROI weights match your timeline.",
        avoidText: "Don't pick random sections — follow the #1 ROI focus for maximum points per hour.",
      },
      {
        doText: "Check off each daily task after finishing to keep your PDCA stage accurate.",
        avoidText: "Don't overload busy weekdays; keep weekday tasks short and save heavy sets for weekends.",
      },
    ],
    quickTips: [
      "Click 'Start Next Focus' on the ROI card to jump directly into the highest-yield drill.",
      "Use Score Analytics to inspect section-by-section gaps before adjusting your plan.",
    ],
    coachPrompts: [
      "How should I structure my first week to reach 425+?",
      "Explain why my current #1 ROI focus gives the fastest score gain",
    ],
  },
  {
    id: "s2",
    code: "S2",
    title: "Multi-Voice Listening & Q# Evidence Audio Chat",
    duration: "57s",
    videoUrl: "/demo/videos/scenario2-listening-audio-chat.mp4",
    targetTab: "listening",
    targetLabel: "Listening",
    summary:
      "Practice with distinct speaker voices in Long Conversations, then use Review Audio in Chat and clickable Q# Evidence pills to master missed answers.",
    bestPractices: [
      {
        doText: "Listen once at 1.0x without the transcript, submit answers, then open 'Review Audio in Chat'.",
        avoidText: "Don't replay the entire 3-minute lecture when you only missed one question.",
      },
      {
        doText: "Click the Q# Evidence pills in AI Coach to loop the exact answer-bearing sentence.",
        avoidText: "Don't ignore contrast signposts (however, actually, yet) — they mark most CET-6 answers.",
      },
    ],
    quickTips: [
      "Use Pause/Resume to hold your exact timestamp instead of resetting with Stop.",
      "Switch voice personas (Helen, Arthur, Clara, Peter, etc.) or customize M:/W: cast in Long Conversations.",
    ],
    coachPrompts: [
      "Replay the key answer evidence line and explain why other options are distractors",
      "What listening signposts should I watch for in CET-6 lectures?",
    ],
  },
  {
    id: "s3",
    code: "S3",
    title: "Reading Highlight-to-Ask, SRS & Workspace UX",
    duration: "24s",
    videoUrl: "/demo/videos/scenario3-reading-srs-ux.mp4",
    targetTab: "reading",
    targetLabel: "Reading",
    summary:
      "Highlight any tricky sentence or word in a passage to ask AI Coach immediately, copy excerpts, and save weak words into your SRS Wordbook.",
    bestPractices: [
      {
        doText: "Highlight long complex sentences and click 'Ask Chat' for clause-by-clause breakdown.",
        avoidText: "Don't look up every unknown word while timing yourself — add them to Flashcards after submitting.",
      },
      {
        doText: "Review Mistakes & SRS for 5 minutes daily so recurring error tags actually drop.",
        avoidText: "Don't leave Mistake Book items unreviewed before moving to new passages.",
      },
    ],
    quickTips: [
      "Minimize AI Coach and Demo panels when you want 100% full-width reading focus.",
      "Use the top-bar S / M / L / XL font picker for comfortable long-passage reading.",
    ],
    coachPrompts: [
      "How do I quickly locate evidence sentences in CET-6 Careful Reading?",
      "Help me turn my recent reading mistakes into a 3-minute micro-drill",
    ],
  },
  {
    id: "s4",
    code: "S4",
    title: "AI Writing/Translation Rubric Diff & Progress",
    duration: "63s",
    videoUrl: "/demo/videos/scenario4-writing-rubric-progress.mp4",
    targetTab: "writing",
    targetLabel: "Writing & Trans.",
    summary:
      "Submit your CET-6 essay or translation for live Kimi /106.5 rubric scoring, inline original-vs-improved diffs, and a 550-band upgrade sample.",
    bestPractices: [
      {
        doText: "Draft 150–200 words first, submit for rubric grading, then study the inline sentence diffs.",
        avoidText: "Don't just read the 550-band sample — copy 2–3 reusable expressions and rewrite one paragraph.",
      },
      {
        doText: "Check Score Analytics after each submission to confirm your 710-scale trend is moving up.",
        avoidText: "Don't skip Translation — it's 15% (106.5 pts) and responds fast to structured phrasing drills.",
      },
    ],
    quickTips: [
      "Click 'Copy Sample' or 'Copy' on improved sentences to build your personal template notes.",
      "Ask AI Coach to explain why a rubric dimension lost points and give a targeted rewrite.",
    ],
    coachPrompts: [
      "What are the fastest ways to raise my CET-6 Writing score from 65 to 80+?",
      "Give me 5 high-frequency sentence patterns for CET-6 Chinese-to-English Translation",
    ],
  },
];

export interface AreaAssistConfig {
  areaLabel: string;
  scenario: DemoScenario;
  extraChecklist?: string[];
}

export function getAreaAssistConfig(tab: MainTab): AreaAssistConfig {
  const byId = Object.fromEntries(DEMO_SCENARIOS.map((s) => [s.id, s])) as Record<
    DemoScenario["id"],
    DemoScenario
  >;

  switch (tab) {
    case "listening":
      return { areaLabel: "Listening", scenario: byId.s2 };
    case "reading":
      return { areaLabel: "Reading", scenario: byId.s3 };
    case "writing":
      return { areaLabel: "Writing & Translation", scenario: byId.s4 };
    case "errors":
      return {
        areaLabel: "Error Replay",
        scenario: byId.s3,
        extraChecklist: [
          "Replay original missed questions with your previous error highlighted.",
          "Use Hint for analysis & skills cues, then Mark Resolved once mastered.",
        ],
      };
    case "vocab":
      return {
        areaLabel: "FlashCard",
        scenario: byId.s3,
        extraChecklist: [
          "Clear due FlashCard reviews first before starting new mock sections.",
          "Use Smart Flip, Context Cloze, Listening Dictation, and Quick Recall modes.",
        ],
      };
    case "analytics":
      return {
        areaLabel: "Score Analytics",
        scenario: byId.s1,
        extraChecklist: [
          "Compare your latest vs. previous attempt to spot sections that regressed.",
          "Click any weak subsection bar to drill down directly with AI Coach.",
        ],
      };
    case "mock":
      return {
        areaLabel: "Simulate Exam (Whole-Exam PDCA)",
        scenario: byId.s1,
        extraChecklist: [
          "Run a full 4-section simulation (Timed 130m or Flexible) to benchmark all 710 points together.",
          "Use the 5-part Feedback Report (Analysis, Priority, Material, Methodology, Target) to launch micro-drills.",
        ],
      };
    case "arena":
      return {
        areaLabel: "Multiplayer Arena",
        scenario: byId.s1,
      };
    case "scoring":
      return {
        areaLabel: "Scoring & Self-Scoring",
        scenario: byId.s1,
      };
    case "custom_exam":
      return {
        areaLabel: "Custom Exam Generator",
        scenario: byId.s1,
      };
    case "dashboard":
    case "demo":
    default:
      return { areaLabel: "PDCA & Study Plan", scenario: byId.s1 };
  }
}

export const WORKSPACE_QUICK_TIPS: { title: string; detail: string }[] = [
  {
    title: "3-Panel Focus Workspace",
    detail:
      "AI Coach and Demo & Assist start minimized so your practice area gets 100% width. Restore any panel in 1 click, drag separators to resize, or minimize the others to go full-screen on one panel.",
  },
  {
    title: "Priority Q# Evidence Audio",
    detail:
      "In Listening, 'Review Audio in Chat' jumps straight to the exact answer-bearing sentence (asked Q# → missed Q# → highest-ROI Q#) with clickable Q# pills.",
  },
  {
    title: "Multi-Voice Dialog Cast",
    detail:
      "Long Conversations automatically match speaker identities to distinct voices (Helen, Arthur, John, Clara, Anna, Peter, Mia, Morgan) with Pause/Resume and Seek.",
  },
  {
    title: "Highlight-to-Ask & Copy Anywhere",
    detail:
      "Drag-select any passage sentence to Ask AI Coach or Copy to clipboard. Copy buttons also work over plain HTTP on prompts, diffs, transcripts, and chat replies.",
  },
  {
    title: "Global Font Size (S / M / L / XL)",
    detail:
      "Adjust comfortable reading size in the top bar; your choice and panel layout are saved automatically in your browser.",
  },
];
