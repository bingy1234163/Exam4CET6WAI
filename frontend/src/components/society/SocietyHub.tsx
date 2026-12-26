"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowLeftRight,
  CheckCircle2,
  Coins,
  Globe2,
  Heart,
  LayoutGrid,
  MessageSquare,
  Package,
  Plus,
  Search,
  Send,
  ShoppingBag,
  Sparkles,
  Wallet,
} from "lucide-react";
import { api } from "@/lib/api";
import type {
  SocietyChatResponse,
  SocietyListing,
  SocietyPost,
  SocietyWallet,
} from "@/lib/types";

type SocietyTab = "marketplace" | "chat" | "plaza" | "wallet";

const CATEGORY_LABELS: Record<string, string> = {
  all: "All Categories",
  flashcard_deck: "FlashCard Deck",
  custom_exam: "Custom Exam",
  utility: "Study Utility / Tool",
  gaming_item: "Gaming Boost / Badge",
  score_bounty: "Score Bounty / Review",
  other: "Other",
};

const TRADE_MODE_LABELS: Record<string, string> = {
  all: "All Modes",
  free: "Free Share",
  coins: "WAI Coins",
  exchange: "Exchange / Barter",
  cash: "Cash (CNY / USD)",
};

export function SocietyHub() {
  const [tab, setTab] = useState<SocietyTab>("marketplace");
  const [displayName, setDisplayName] = useState("WAI Member");
  const [wallet, setWallet] = useState<SocietyWallet | null>(null);
  const [listings, setListings] = useState<SocietyListing[]>([]);
  const [category, setCategory] = useState("all");
  const [tradeMode, setTradeMode] = useState("all");
  const [searchQ, setSearchQ] = useState("");
  const [showCreateListing, setShowCreateListing] = useState(false);

  // Create listing form
  const [newTitle, setNewTitle] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newCat, setNewCat] = useState<SocietyListing["category"]>("utility");
  const [newMode, setNewMode] = useState<SocietyListing["trade_mode"]>("coins");
  const [newCoins, setNewCoins] = useState(50);
  const [newCash, setNewCash] = useState(9.9);
  const [newCurrency, setNewCurrency] = useState<"CNY" | "USD">("CNY");
  const [newExchangeWant, setNewExchangeWant] = useState("");
  const [newPayloadNote, setNewPayloadNote] = useState("");

  // Per-listing exchange offer & cash payment method
  const [exchangeOffers, setExchangeOffers] = useState<Record<string, string>>({});
  const [cashMethod, setCashMethod] = useState<"wechat_sandbox" | "alipay_sandbox">(
    "wechat_sandbox"
  );

  // Chat state
  const [channel, setChannel] = useState("plaza");
  const [chatData, setChatData] = useState<SocietyChatResponse | null>(null);
  const [chatInput, setChatInput] = useState("");

  // Plaza Feed state
  const [posts, setPosts] = useState<SocietyPost[]>([]);
  const [postTitle, setPostTitle] = useState("");
  const [postBody, setPostBody] = useState("");
  const [postTag, setPostTag] = useState("study");

  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadWallet = useCallback(async () => {
    try {
      const w = await api.societyWallet();
      setWallet(w);
    } catch {
      // ignore
    }
  }, []);

  const loadListings = useCallback(async () => {
    try {
      const res = await api.societyListings({ category, trade_mode: tradeMode, q: searchQ });
      setListings(res.listings);
    } catch {
      // ignore
    }
  }, [category, tradeMode, searchQ]);

  const loadChat = useCallback(async () => {
    try {
      const res = await api.societyChatList(channel);
      setChatData(res);
    } catch {
      // ignore
    }
  }, [channel]);

  const loadPosts = useCallback(async () => {
    try {
      const res = await api.societyPostsList();
      setPosts(res.posts);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    api
      .getAuthMe()
      .then((me) => {
        if (me.user?.name) setDisplayName(me.user.name);
      })
      .catch(() => {});
    void loadWallet();
    void loadPosts();
  }, [loadWallet, loadPosts]);

  useEffect(() => {
    void loadListings();
  }, [loadListings]);

  useEffect(() => {
    void loadChat();
    const id = window.setInterval(() => {
      void loadChat();
    }, 3000);
    return () => window.clearInterval(id);
  }, [loadChat]);

  const handleCreateListing = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const res = await api.societyCreateListing({
        seller_name: displayName.trim() || "WAI Member",
        app_scope: "all",
        category: newCat,
        trade_mode: newMode,
        title: newTitle.trim(),
        description: newDesc.trim(),
        price_coins: newCoins,
        price_cash: newCash,
        cash_currency: newCurrency,
        exchange_want: newExchangeWant.trim(),
        payload_note: newPayloadNote.trim(),
      });
      setListings(res.listings);
      setNewTitle("");
      setNewDesc("");
      setNewExchangeWant("");
      setNewPayloadNote("");
      setShowCreateListing(false);
      setNotice(`Published "${res.listing.title}" to the WAI Society Marketplace!`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to publish listing");
    }
  };

  const handleAcquire = async (item: SocietyListing) => {
    setError(null);
    setNotice(null);
    try {
      const res = await api.societyAcquireListing(item.id, {
        buyer_name: displayName.trim() || "WAI Member",
        exchange_offer: exchangeOffers[item.id] || "",
        payment_method: item.trade_mode === "cash" ? cashMethod : "coins",
      });
      setWallet(res.wallet);
      setListings(res.listings);
      setNotice(`Added "${item.title}" to your WAI Society Inventory!`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Transaction failed");
    }
  };

  const handleSendChat = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chatInput.trim()) return;
    setError(null);
    try {
      const res = await api.societyChatPost({
        channel,
        display_name: displayName.trim() || "WAI Member",
        content: chatInput.trim(),
      });
      setChatData(res);
      setChatInput("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send message");
    }
  };

  const handleCreatePost = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!postTitle.trim() || !postBody.trim()) return;
    const res = await api.societyCreatePost({
      display_name: displayName.trim() || "WAI Member",
      tag: postTag,
      title: postTitle.trim(),
      body: postBody.trim(),
    });
    setPosts(res.posts);
    setPostTitle("");
    setPostBody("");
    setNotice("Posted to the Society Plaza!");
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Top Bar */}
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <Link
              href="/"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-100"
            >
              <LayoutGrid className="h-3.5 w-3.5" /> WAI Hub
            </Link>
            <Link
              href="/cet6"
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-xs font-bold text-indigo-700 hover:bg-indigo-100"
            >
              Exam4CET6WAI
            </Link>
            <div className="flex items-center gap-1.5 font-extrabold text-slate-900">
              <Globe2 className="h-5 w-5 text-indigo-600" />
              <span>WAI Society &amp; Ecosystem</span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs">
            <div className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 font-extrabold text-amber-900">
              <Coins className="h-3.5 w-3.5 text-amber-600" />
              {wallet ? wallet.balance_coins : "..."} WAI Coins
            </div>
            <input
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              className="w-32 rounded-lg border border-slate-300 px-2.5 py-1 font-semibold text-slate-800"
              title="Your Society Display Name"
            />
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-5 px-4 py-6">
        {/* Hero & Sub-Tabs */}
        <div className="rounded-2xl border border-indigo-200 bg-gradient-to-r from-indigo-600 via-indigo-700 to-sky-700 p-6 text-white shadow-sm space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <div className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-0.5 text-[11px] font-bold">
                <Sparkles className="h-3.5 w-3.5" /> Cross-App Ecosystem · Share · Exchange · Sell · Chat
              </div>
              <h1 className="mt-2 text-2xl font-black">WAI Society Hub</h1>
              <p className="mt-1 max-w-2xl text-xs text-indigo-100">
                Share FlashCard decks, exchange custom exams &amp; study utilities, trade gaming items &amp;
                score bounties using WAI Coins (earned from Action Points &amp; Arena) or CNY/USD, and hang
                out in live community channels.
              </p>
            </div>
            <button
              type="button"
              onClick={() => {
                setTab("marketplace");
                setShowCreateListing((v) => !v);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl bg-white px-4 py-2.5 text-xs font-extrabold text-indigo-700 shadow-sm hover:bg-indigo-50"
            >
              <Plus className="h-4 w-4" /> Share / Sell Item
            </button>
          </div>

          <div className="flex flex-wrap gap-1.5 text-xs">
            {(
              [
                ["marketplace", "Marketplace", ShoppingBag],
                ["chat", "Live Society Chat", MessageSquare],
                ["plaza", "Society Plaza Feed", Globe2],
                ["wallet", `Wallet & Inventory (${wallet?.inventory.length ?? 0})`, Wallet],
              ] as const
            ).map(([id, label, Icon]) => (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id)}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 font-bold transition-colors ${
                  tab === id
                    ? "bg-white text-indigo-800 shadow-sm"
                    : "bg-white/15 text-white hover:bg-white/25"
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

        {/* ========== TAB 1: MARKETPLACE ========== */}
        {tab === "marketplace" && (
          <div className="space-y-4">
            {showCreateListing && (
              <form
                onSubmit={handleCreateListing}
                className="rounded-2xl border border-indigo-200 bg-white p-5 shadow-sm space-y-3 text-xs"
              >
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-extrabold text-slate-900">
                    Publish to Marketplace (Share · Exchange · Sell)
                  </h3>
                  <button
                    type="button"
                    onClick={() => setShowCreateListing(false)}
                    className="text-slate-400 hover:text-slate-600"
                  >
                    Close
                  </button>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <input
                    type="text"
                    required
                    value={newTitle}
                    onChange={(e) => setNewTitle(e.target.value)}
                    placeholder="Item title (e.g., CET-6 Reading C Paraphrase Sheet)"
                    className="rounded-lg border border-slate-300 px-3 py-2"
                  />
                  <div className="grid grid-cols-2 gap-2">
                    <select
                      value={newCat}
                      onChange={(e) => setNewCat(e.target.value as SocietyListing["category"])}
                      className="rounded-lg border border-slate-300 px-2.5 py-2"
                    >
                      {Object.entries(CATEGORY_LABELS)
                        .filter(([k]) => k !== "all")
                        .map(([k, v]) => (
                          <option key={k} value={k}>
                            {v}
                          </option>
                        ))}
                    </select>
                    <select
                      value={newMode}
                      onChange={(e) => setNewMode(e.target.value as SocietyListing["trade_mode"])}
                      className="rounded-lg border border-slate-300 px-2.5 py-2"
                    >
                      {Object.entries(TRADE_MODE_LABELS)
                        .filter(([k]) => k !== "all")
                        .map(([k, v]) => (
                          <option key={k} value={k}>
                            {v}
                          </option>
                        ))}
                    </select>
                  </div>
                </div>
                <textarea
                  rows={2}
                  required
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                  placeholder="Describe your item, utility, score bounty, or deck..."
                  className="w-full rounded-lg border border-slate-300 px-3 py-2"
                />
                <div className="grid gap-3 sm:grid-cols-2">
                  {newMode === "coins" && (
                    <input
                      type="number"
                      min={1}
                      value={newCoins}
                      onChange={(e) => setNewCoins(Number(e.target.value))}
                      placeholder="Price in WAI Coins"
                      className="rounded-lg border border-slate-300 px-3 py-2"
                    />
                  )}
                  {newMode === "cash" && (
                    <div className="flex gap-2">
                      <input
                        type="number"
                        min={0.5}
                        step={0.5}
                        value={newCash}
                        onChange={(e) => setNewCash(Number(e.target.value))}
                        className="flex-1 rounded-lg border border-slate-300 px-3 py-2"
                      />
                      <select
                        value={newCurrency}
                        onChange={(e) => setNewCurrency(e.target.value as "CNY" | "USD")}
                        className="rounded-lg border border-slate-300 px-2.5 py-2"
                      >
                        <option value="CNY">CNY (¥)</option>
                        <option value="USD">USD ($)</option>
                      </select>
                    </div>
                  )}
                  {newMode === "exchange" && (
                    <input
                      type="text"
                      value={newExchangeWant}
                      onChange={(e) => setNewExchangeWant(e.target.value)}
                      placeholder="What do you want in exchange?"
                      className="rounded-lg border border-slate-300 px-3 py-2"
                    />
                  )}
                  <input
                    type="text"
                    value={newPayloadNote}
                    onChange={(e) => setNewPayloadNote(e.target.value)}
                    placeholder="Unlock note / link / deck code delivered to buyer"
                    className="rounded-lg border border-slate-300 px-3 py-2"
                  />
                </div>
                <button
                  type="submit"
                  className="rounded-xl bg-indigo-600 px-4 py-2 font-bold text-white hover:bg-indigo-700"
                >
                  Publish Listing
                </button>
              </form>
            )}

            {/* Filters */}
            <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-slate-200 bg-white p-3.5 text-xs">
              <div className="relative flex-1 min-w-[180px]">
                <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
                <input
                  type="text"
                  value={searchQ}
                  onChange={(e) => setSearchQ(e.target.value)}
                  placeholder="Search decks, utilities, exams, badges..."
                  className="w-full rounded-lg border border-slate-300 py-1.5 pl-8 pr-3"
                />
              </div>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-1.5"
              >
                {Object.entries(CATEGORY_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
              <select
                value={tradeMode}
                onChange={(e) => setTradeMode(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-1.5"
              >
                {Object.entries(TRADE_MODE_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
              <select
                value={cashMethod}
                onChange={(e) =>
                  setCashMethod(e.target.value as "wechat_sandbox" | "alipay_sandbox")
                }
                className="rounded-lg border border-slate-300 px-2.5 py-1.5"
                title="Sandbox checkout method for cash listings"
              >
                <option value="wechat_sandbox">Cash: WeChat Pay</option>
                <option value="alipay_sandbox">Cash: Alipay</option>
              </select>
            </div>

            {/* Listings Grid */}
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {listings.map((item) => (
                <div
                  key={item.id}
                  className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-3"
                >
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-1 text-[10px] font-bold uppercase">
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-slate-600">
                        {CATEGORY_LABELS[item.category] || item.category}
                      </span>
                      <span
                        className={`rounded-full px-2 py-0.5 ${
                          item.trade_mode === "free"
                            ? "bg-emerald-100 text-emerald-800"
                            : item.trade_mode === "coins"
                            ? "bg-amber-100 text-amber-900"
                            : item.trade_mode === "exchange"
                            ? "bg-sky-100 text-sky-800"
                            : "bg-indigo-100 text-indigo-800"
                        }`}
                      >
                        {item.trade_mode === "free"
                          ? "FREE SHARE"
                          : item.trade_mode === "coins"
                          ? `${item.price_coins} WAI Coins`
                          : item.trade_mode === "exchange"
                          ? "EXCHANGE"
                          : `${item.cash_currency === "USD" ? "$" : "¥"}${item.price_cash.toFixed(2)}`}
                      </span>
                    </div>
                    <h4 className="text-sm font-extrabold text-slate-900">{item.title}</h4>
                    <p className="text-xs text-slate-600">{item.description}</p>
                    {item.trade_mode === "exchange" && item.exchange_want && (
                      <div className="rounded-lg bg-sky-50 px-2.5 py-1.5 text-[11px] text-sky-900">
                        <strong>Wants:</strong> {item.exchange_want}
                      </div>
                    )}
                    <div className="text-[11px] text-slate-400">
                      By {item.seller_name} · {item.claims_count} claimed
                    </div>
                  </div>

                  <div className="space-y-2 pt-2 border-t border-slate-100">
                    {item.trade_mode === "exchange" && (
                      <input
                        type="text"
                        value={exchangeOffers[item.id] || ""}
                        onChange={(e) =>
                          setExchangeOffers((prev) => ({ ...prev, [item.id]: e.target.value }))
                        }
                        placeholder="Your barter offer (e.g., My CET-6 Vocab Deck)"
                        className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                      />
                    )}
                    <button
                      type="button"
                      onClick={() => void handleAcquire(item)}
                      className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-slate-900 px-3 py-2 text-xs font-bold text-white hover:bg-slate-800"
                    >
                      {item.trade_mode === "exchange" ? (
                        <>
                          <ArrowLeftRight className="h-3.5 w-3.5" /> Propose Exchange
                        </>
                      ) : item.trade_mode === "free" ? (
                        "Claim Free Item"
                      ) : item.trade_mode === "coins" ? (
                        `Buy for ${item.price_coins} WAI Coins`
                      ) : (
                        `Checkout (${item.cash_currency === "USD" ? "$" : "¥"}${item.price_cash.toFixed(2)})`
                      )}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* ========== TAB 2: LIVE MULTI-CHANNEL CHAT ========== */}
        {tab === "chat" && (
          <div className="grid gap-4 lg:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-3 space-y-1">
              <div className="px-2 py-1 text-[11px] font-extrabold uppercase text-slate-400">
                Channels
              </div>
              {(chatData?.channels || []).map((ch) => (
                <button
                  key={ch.id}
                  type="button"
                  onClick={() => setChannel(ch.id)}
                  className={`w-full rounded-xl px-3 py-2 text-left text-xs transition-colors ${
                    channel === ch.id
                      ? "bg-indigo-600 text-white font-bold"
                      : "text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  <div>{ch.label}</div>
                  <div
                    className={`text-[10px] ${
                      channel === ch.id ? "text-indigo-100" : "text-slate-400"
                    }`}
                  >
                    {ch.desc}
                  </div>
                </button>
              ))}
            </div>

            <div className="lg:col-span-3 flex flex-col rounded-2xl border border-slate-200 bg-white p-4 shadow-sm h-[480px]">
              <div className="border-b border-slate-100 pb-2 text-xs font-extrabold text-slate-800">
                #{channel} · Live Community Chat (auto-sync 3s)
              </div>
              <div className="flex-1 overflow-y-auto space-y-2.5 py-3">
                {(chatData?.messages || []).map((m) => (
                  <div key={m.id} className="rounded-xl bg-slate-50 px-3.5 py-2 text-xs">
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="font-extrabold text-indigo-700">{m.display_name}</span>
                      <span className="text-slate-400">{m.created_at.slice(11, 19)} UTC</span>
                    </div>
                    <div className="mt-1 text-slate-800">{m.content}</div>
                  </div>
                ))}
              </div>
              <form onSubmit={handleSendChat} className="flex gap-2 pt-2 border-t border-slate-100">
                <input
                  type="text"
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  placeholder={`Message #${channel}... (share room codes, decks, or trade offers)`}
                  className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2 text-xs"
                />
                <button
                  type="submit"
                  className="inline-flex items-center gap-1 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700"
                >
                  <Send className="h-3.5 w-3.5" /> Send
                </button>
              </form>
            </div>
          </div>
        )}

        {/* ========== TAB 3: SOCIETY PLAZA FEED ========== */}
        {tab === "plaza" && (
          <div className="space-y-4">
            <form
              onSubmit={handleCreatePost}
              className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-2.5 text-xs"
            >
              <div className="font-extrabold text-slate-900">Share with the WAI Society Plaza</div>
              <div className="grid gap-2 sm:grid-cols-4">
                <input
                  type="text"
                  value={postTitle}
                  onChange={(e) => setPostTitle(e.target.value)}
                  placeholder="Post headline..."
                  className="sm:col-span-3 rounded-lg border border-slate-300 px-3 py-2"
                />
                <select
                  value={postTag}
                  onChange={(e) => setPostTag(e.target.value)}
                  className="rounded-lg border border-slate-300 px-2.5 py-2"
                >
                  <option value="study">Study Tip</option>
                  <option value="trade">Trade / Bounty</option>
                  <option value="arena">Arena LFG</option>
                  <option value="utility">Utility Showcase</option>
                </select>
              </div>
              <textarea
                rows={2}
                value={postBody}
                onChange={(e) => setPostBody(e.target.value)}
                placeholder="Share a CET-6 breakthrough, tool, custom exam review, or gaming challenge..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2"
              />
              <button
                type="submit"
                className="rounded-xl bg-indigo-600 px-4 py-2 font-bold text-white hover:bg-indigo-700"
              >
                Publish Post
              </button>
            </form>

            <div className="space-y-3">
              {posts.map((p) => (
                <div
                  key={p.id}
                  className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-2"
                >
                  <div className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2">
                      <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-bold uppercase text-indigo-800">
                        {p.tag}
                      </span>
                      <span className="font-bold text-slate-700">{p.display_name}</span>
                      <span className="text-[11px] text-slate-400">{p.created_at.slice(0, 10)}</span>
                    </div>
                    <button
                      type="button"
                      onClick={async () => {
                        const res = await api.societyLikePost(p.id);
                        setPosts(res.posts);
                      }}
                      className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-bold text-rose-700 hover:bg-rose-100"
                    >
                      <Heart className="h-3.5 w-3.5" /> {p.likes}
                    </button>
                  </div>
                  <h4 className="text-sm font-extrabold text-slate-900">{p.title}</h4>
                  <p className="text-xs text-slate-600 whitespace-pre-wrap">{p.body}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* ========== TAB 4: WALLET & INVENTORY ========== */}
        {tab === "wallet" && wallet && (
          <div className="grid gap-5 lg:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
              <h3 className="text-sm font-extrabold text-slate-900 flex items-center gap-1.5">
                <Coins className="h-4 w-4 text-amber-500" /> WAI Coins Wallet Breakdown
              </h3>
              <div className="grid grid-cols-2 gap-2.5 text-xs">
                <div className="rounded-xl bg-amber-50 border border-amber-200 p-3">
                  <div className="text-[10px] font-bold uppercase text-amber-700">Available Balance</div>
                  <div className="text-xl font-black text-amber-900">{wallet.balance_coins} WAI</div>
                </div>
                <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                  <div className="text-[10px] font-bold uppercase text-slate-500">From Action Points</div>
                  <div className="text-xl font-black text-indigo-700">+{wallet.action_points_coins}</div>
                </div>
                <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                  <div className="text-[10px] font-bold uppercase text-slate-500">From Arena Games</div>
                  <div className="text-xl font-black text-emerald-700">+{wallet.arena_coins}</div>
                </div>
                <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                  <div className="text-[10px] font-bold uppercase text-slate-500">Sales / Spent</div>
                  <div className="text-sm font-extrabold text-slate-800">
                    +{wallet.marketplace_earned} / -{wallet.marketplace_spent}
                  </div>
                </div>
              </div>

              <div className="space-y-1.5">
                <div className="text-xs font-bold text-slate-600">Recent Ledger</div>
                {wallet.ledger.length === 0 ? (
                  <p className="text-xs text-slate-400">No marketplace transactions yet.</p>
                ) : (
                  wallet.ledger.map((l) => (
                    <div
                      key={l.id}
                      className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs"
                    >
                      <span className="text-slate-700">{l.reason}</span>
                      <span className="font-bold text-indigo-700">
                        {l.currency === "WAI"
                          ? `${l.delta_coins >= 0 ? "+" : ""}${l.delta_coins} WAI`
                          : l.cash_amount !== 0
                          ? `${l.currency} ${l.cash_amount}`
                          : l.currency}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
              <h3 className="text-sm font-extrabold text-slate-900 flex items-center gap-1.5">
                <Package className="h-4 w-4 text-indigo-600" /> My Acquired Items ({wallet.inventory.length})
              </h3>
              {wallet.inventory.length === 0 ? (
                <p className="text-xs text-slate-500">
                  Claim a free FlashCard deck or buy/exchange an item in the Marketplace to see it here.
                </p>
              ) : (
                <div className="space-y-2">
                  {wallet.inventory.map((inv) => (
                    <div
                      key={inv.id}
                      className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs space-y-1"
                    >
                      <div className="font-bold text-slate-900">{inv.title}</div>
                      <div className="text-[11px] text-slate-500">
                        From {inv.seller_name} · {inv.trade_mode.toUpperCase()}
                      </div>
                      {inv.payload_note && (
                        <div className="rounded bg-white border border-indigo-100 px-2 py-1 text-[11px] font-semibold text-indigo-800">
                          {inv.payload_note}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
