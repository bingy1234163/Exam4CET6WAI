export interface PortalAppItem {
  id: string;
  name: string;
  shortName: string;
  tagline: string;
  description: string;
  href: string;
  status: "live" | "beta" | "coming_soon";
  category: string;
  badge?: string;
  highlights: string[];
  accent: "indigo" | "emerald" | "amber" | "slate";
}

export const PORTAL_META = {
  brandName: "WAI Study Hub",
  tagline: "AI-Powered Learning & Exam Preparation Suite",
  subtitle:
    "One unified account, Pro entitlement, and AI Coach across every focused learning app.",
};

/**
 * Central App Registry.
 * Add new internal routes (e.g. "/words", "/cet4") or external/proxied app URLs here
 * to publish additional apps on the Portal Home Page.
 */
export const PORTAL_APPS: PortalAppItem[] = [
  {
    id: "exam4cet6wai",
    name: "Exam4CET6WAI",
    shortName: "CET-6",
    tagline: "Score-ROI PDCA CET-6 Preparation Platform",
    description:
      "Full CET-6 simulation (710 scale), Listening & Reading with neural read-aloud audio, Evidence & Search Strategy breakdowns, Error Replay with 1-week spaced recheck, FlashCard Studio, and context-aware AI Coach.",
    href: "/cet6",
    status: "live",
    category: "University English Exam",
    badge: "App #1 · Live",
    highlights: [
      "Authentic Listening, Reading A/B/C, Writing & Translation",
      "Error Replay with Hints, 1-Week Recheck & Takeaways",
      "Built-in FlashCard Studio & Context-Aware AI Coach",
    ],
    accent: "indigo",
  },
  {
    id: "wordrememberwai",
    name: "WordRememberWAI",
    shortName: "Words",
    tagline: "Active-Recall Vocabulary & Memory Trainer",
    description:
      "Dedicated standalone vocabulary trainer featuring Smart Flip, Context Cloze, Listening Dictation, Quick Recall Quiz, leech tracking, and exam-date pacing — currently available inside Exam4CET6WAI's FlashCard tab.",
    href: "/cet6?tab=vocab",
    status: "beta",
    category: "Vocabulary",
    badge: "Integrated · Standalone Next",
    highlights: [
      "4 Active-Recall Study Modes + US/UK/AU Audio",
      "CET-6 High-Frequency Core Deck & CSV Import/Export",
      "14-Day Review Forecast & Exam-Date Pacing",
    ],
    accent: "emerald",
  },
  {
    id: "wai-society",
    name: "WAI Society & Marketplace",
    shortName: "Society",
    tagline: "Cross-App Community, Marketplace & WAI Coins Economy",
    description:
      "Share FlashCard decks, exchange custom exams & study utilities, sell score bounties & gaming items using WAI Coins or CNY/USD, and chat live across community channels.",
    href: "/society",
    status: "live",
    category: "Community & Ecosystem",
    badge: "Ecosystem · Live",
    highlights: [
      "Unified WAI Coins Wallet synced with Action Points & Arena",
      "Marketplace supporting Free Share, WAI Coins, Barter & Cash",
      "Multi-Channel Live Society Chat & Plaza Feed",
    ],
    accent: "amber",
  },
  {
    id: "future-app-slot",
    name: "More WAI Apps Coming Soon",
    shortName: "Next",
    tagline: "Expandable Multi-App Platform",
    description:
      "Future apps (such as CET-4, IELTS/TOEFL, or specialized study tools) plug directly into this portal with shared authentication, RBAC permissions, Pro billing, and Admin Console.",
    href: "#",
    status: "coming_soon",
    category: "Roadmap",
    badge: "Coming Soon",
    highlights: [
      "Shared Single Sign-On & Pro Subscription",
      "Unified /admin Console & Analytics",
      "Drop-in Next.js route or Nginx container routing",
    ],
    accent: "slate",
  },
];
