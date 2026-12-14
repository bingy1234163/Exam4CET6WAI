"use client";

import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";

interface AudioState {
  activeSource: string | null;
  isPlaying: boolean;
  isLoading: boolean;
  isLooping: boolean;
  speed: number;
  currentTime: number;
  duration: number;
  error: string | null;
  speak: (sourceId: string, text: string, opts?: { rate?: number; loop?: boolean }) => void;
  setPlaybackRate: (rate: number) => void;
  seek: (seconds: number) => void;
  stop: () => void;
}

const AudioCoordinatorContext = createContext<AudioState | null>(null);

function splitIntoChunks(text: string, maxLen = 160): string[] {
  const sentences = text
    .split(/(?<=[.!?。！？])\s+|\n+/)
    .map((s) => s.trim())
    .filter(Boolean);
  const chunks: string[] = [];
  for (const s of sentences) {
    if (s.length <= maxLen) {
      chunks.push(s);
    } else {
      for (let i = 0; i < s.length; i += maxLen) {
        chunks.push(s.slice(i, i + maxLen));
      }
    }
  }
  return chunks.length > 0 ? chunks : [text.trim()];
}

/**
 * Coordinates audio playback across the Main Panel Listening Studio
 * and Function-Area Chat so they never overlap (FR-19 & FR-26).
 *
 * Uses the backend `/api/audio/tts` HTML5 audio endpoint first (reliable in
 * iframes and all browsers, with real duration/progress/looping), and falls
 * back to sentence-chunked browser `speechSynthesis` if server TTS is unavailable.
 */
export function AudioCoordinatorProvider({ children }: { children: React.ReactNode }) {
  const [activeSource, setActiveSource] = useState<string | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [isLooping, setIsLooping] = useState(false);
  const [speed, setSpeed] = useState(1.0);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const audioRef = useRef<HTMLAudioElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const tokenRef = useRef(0);
  const urlCacheRef = useRef<Map<string, string>>(new Map());
  const synthLoopRef = useRef<{ sourceId: string; text: string; rate: number } | null>(null);

  const stopInternal = useCallback(() => {
    tokenRef.current += 1;
    synthLoopRef.current = null;
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setActiveSource(null);
    setIsPlaying(false);
    setIsLoading(false);
    setIsLooping(false);
    setCurrentTime(0);
    setDuration(0);
    setError(null);
  }, []);

  useEffect(() => {
    const cache = urlCacheRef.current;
    return () => {
      stopInternal();
      cache.forEach((url) => URL.revokeObjectURL(url));
      cache.clear();
    };
  }, [stopInternal]);

  const setPlaybackRate = useCallback((rate: number) => {
    setSpeed(rate);
    if (audioRef.current) {
      audioRef.current.playbackRate = rate;
    }
  }, []);

  const seek = useCallback((seconds: number) => {
    if (audioRef.current && Number.isFinite(seconds)) {
      audioRef.current.currentTime = Math.max(0, Math.min(seconds, audioRef.current.duration || seconds));
      setCurrentTime(audioRef.current.currentTime);
    }
  }, []);

  const playWithSpeechSynthesisFallback = useCallback(
    (token: number, sourceId: string, text: string, rate: number, loop: boolean) => {
      if (typeof window === "undefined" || !("speechSynthesis" in window)) {
        setIsLoading(false);
        setIsPlaying(false);
        setActiveSource(null);
        setError("Audio playback is not supported in this browser.");
        return;
      }
      const chunks = splitIntoChunks(text);
      synthLoopRef.current = loop ? { sourceId, text, rate } : null;
      setIsLoading(false);
      setIsPlaying(true);

      const speakChunk = (idx: number) => {
        if (tokenRef.current !== token) return;
        if (idx >= chunks.length) {
          if (synthLoopRef.current && synthLoopRef.current.sourceId === sourceId) {
            speakChunk(0);
          } else {
            setIsPlaying(false);
            setActiveSource(null);
          }
          return;
        }
        const utter = new SpeechSynthesisUtterance(chunks[idx]);
        utter.lang = /[\u4e00-\u9fff]/.test(chunks[idx]) ? "zh-CN" : "en-US";
        utter.rate = rate;
        utter.onend = () => speakChunk(idx + 1);
        utter.onerror = () => {
          if (tokenRef.current !== token) return;
          synthLoopRef.current = null;
          setIsPlaying(false);
          setActiveSource(null);
          setError("Browser speech synthesis failed. Please check audio permissions.");
        };
        window.speechSynthesis.speak(utter);
      };

      window.speechSynthesis.cancel();
      speakChunk(0);
    },
    []
  );

  const speak = useCallback(
    (sourceId: string, text: string, opts?: { rate?: number; loop?: boolean }) => {
      const trimmed = (text || "").trim();
      if (!trimmed) {
        setError("No audio script available for this item.");
        return;
      }

      stopInternal();
      const token = tokenRef.current;
      const rate = opts?.rate ?? 1.0;
      const loop = Boolean(opts?.loop);

      setActiveSource(sourceId);
      setIsLooping(loop);
      setSpeed(rate);
      setError(null);
      setIsLoading(true);

      // Instantiate the Audio element synchronously inside the user gesture
      // so Safari/Chrome iframe autoplay policies preserve audio activation.
      if (!audioRef.current) {
        audioRef.current = new Audio();
      }
      const el = audioRef.current;

      const startHtmlAudio = async () => {
        try {
          let objectUrl = urlCacheRef.current.get(trimmed);
          if (!objectUrl) {
            const controller = new AbortController();
            abortRef.current = controller;
            const apiBase = (process.env.NEXT_PUBLIC_API_BASE || "").replace(/\/$/, "");
            const res = await fetch(`${apiBase}/api/audio/tts`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ text: trimmed, base_wpm: 160 }),
              signal: controller.signal,
            });
            if (!res.ok) {
              throw new Error(`TTS HTTP ${res.status}`);
            }
            const blob = await res.blob();
            if (tokenRef.current !== token) return;
            objectUrl = URL.createObjectURL(blob);
            urlCacheRef.current.set(trimmed, objectUrl);
          }

          if (tokenRef.current !== token) return;

          el.src = objectUrl;
          el.loop = loop;
          el.playbackRate = rate;

          el.onloadedmetadata = () => {
            if (tokenRef.current !== token) return;
            setDuration(Number.isFinite(el.duration) ? el.duration : 0);
          };
          el.ontimeupdate = () => {
            if (tokenRef.current !== token) return;
            setCurrentTime(el.currentTime);
          };
          el.onended = () => {
            if (tokenRef.current !== token) return;
            if (!el.loop) {
              setIsPlaying(false);
              setActiveSource(null);
              setCurrentTime(0);
            }
          };
          el.onerror = () => {
            if (tokenRef.current !== token) return;
            setIsLoading(false);
            setIsPlaying(false);
            setActiveSource(null);
            setError("Failed to decode generated audio.");
          };

          await el.play();
          if (tokenRef.current !== token) return;
          setIsLoading(false);
          setIsPlaying(true);
        } catch (err) {
          if (tokenRef.current !== token) return;
          if (err instanceof DOMException && err.name === "AbortError") return;
          // Fall back to chunked browser speechSynthesis if server TTS is unavailable
          playWithSpeechSynthesisFallback(token, sourceId, trimmed, rate, loop);
        }
      };

      void startHtmlAudio();
    },
    [playWithSpeechSynthesisFallback, stopInternal]
  );

  return (
    <AudioCoordinatorContext.Provider
      value={{
        activeSource,
        isPlaying,
        isLoading,
        isLooping,
        speed,
        currentTime,
        duration,
        error,
        speak,
        setPlaybackRate,
        seek,
        stop: stopInternal,
      }}
    >
      {children}
    </AudioCoordinatorContext.Provider>
  );
}

export function useAudioCoordinator() {
  const ctx = useContext(AudioCoordinatorContext);
  if (!ctx) throw new Error("useAudioCoordinator must be used inside AudioCoordinatorProvider");
  return ctx;
}
