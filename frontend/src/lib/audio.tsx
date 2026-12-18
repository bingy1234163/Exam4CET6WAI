"use client";

import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";

export interface VoicePreset {
  id: string;
  name: string;
  sex: string;
  age: string;
  accent: string;
  characteristics: string;
}

export const VOICE_PRESETS: VoicePreset[] = [
  { id: "helen", name: "Helen", sex: "Female", age: "Adult", accent: "US", characteristics: "Clear, steady exam narrator" },
  { id: "arthur", name: "Arthur", sex: "Male", age: "Senior", accent: "UK", characteristics: "Calm, authoritative British professor" },
  { id: "john", name: "John", sex: "Male", age: "Adult", accent: "US", characteristics: "Warm, encouraging mentor" },
  { id: "clara", name: "Clara", sex: "Female", age: "Adult", accent: "UK", characteristics: "Sharp, articulate British narrator" },
  { id: "anna", name: "Anna", sex: "Female", age: "Young", accent: "US", characteristics: "Bright, energetic campus peer" },
  { id: "peter", name: "Peter", sex: "Male", age: "Young", accent: "US", characteristics: "Casual, friendly podcast host" },
  { id: "mia", name: "Mia", sex: "Female", age: "Adult", accent: "AU", characteristics: "Upbeat Australian accent" },
  { id: "morgan", name: "Morgan", sex: "Male", age: "Deep", accent: "US", characteristics: "Deep, cinematic film narrator" },
];

const VOICE_STORAGE_KEY = "exam4cet6wai_voice_preset";

export interface SpeakOptions {
  rate?: number;
  loop?: boolean;
  voicePreset?: string;
  dialogueMode?: boolean;
  speakerVoices?: Record<string, string>;
}

interface AudioState {
  activeSource: string | null;
  isPlaying: boolean;
  isPaused: boolean;
  isLoading: boolean;
  isLooping: boolean;
  speed: number;
  currentTime: number;
  duration: number;
  error: string | null;
  voicePreset: string;
  voices: VoicePreset[];
  setVoicePreset: (id: string) => void;
  previewVoice: (id: string) => void;
  speak: (sourceId: string, text: string, opts?: SpeakOptions) => void;
  pause: () => void;
  resume: () => void;
  togglePause: () => void;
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

export function AudioCoordinatorProvider({ children }: { children: React.ReactNode }) {
  const [activeSource, setActiveSource] = useState<string | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [isLooping, setIsLooping] = useState(false);
  const [speed, setSpeed] = useState(1.0);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [voicePreset, setVoicePresetState] = useState<string>("helen");

  const audioRef = useRef<HTMLAudioElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const tokenRef = useRef(0);
  const usingSpeechSynthRef = useRef(false);
  const urlCacheRef = useRef<Map<string, string>>(new Map());
  const synthLoopRef = useRef<{ sourceId: string; text: string; rate: number } | null>(null);

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(VOICE_STORAGE_KEY);
      if (saved && VOICE_PRESETS.some((v) => v.id === saved)) {
        setVoicePresetState(saved);
      }
    } catch {
      // Ignore storage access errors
    }
  }, []);

  const setVoicePreset = useCallback((id: string) => {
    const valid = VOICE_PRESETS.some((v) => v.id === id) ? id : "helen";
    setVoicePresetState(valid);
    try {
      window.localStorage.setItem(VOICE_STORAGE_KEY, valid);
    } catch {
      // Ignore storage access errors
    }
  }, []);

  const stopInternal = useCallback(() => {
    tokenRef.current += 1;
    synthLoopRef.current = null;
    usingSpeechSynthRef.current = false;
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
    setIsPaused(false);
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

  const pause = useCallback(() => {
    if (!activeSource || isLoading) return;
    if (usingSpeechSynthRef.current) {
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.pause();
      }
      setIsPlaying(false);
      setIsPaused(true);
      return;
    }
    if (audioRef.current && !audioRef.current.paused) {
      audioRef.current.pause();
      setIsPlaying(false);
      setIsPaused(true);
    }
  }, [activeSource, isLoading]);

  const resume = useCallback(() => {
    if (!activeSource || !isPaused) return;
    if (usingSpeechSynthRef.current) {
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.resume();
      }
      setIsPaused(false);
      setIsPlaying(true);
      return;
    }
    if (audioRef.current) {
      void audioRef.current.play().then(() => {
        setIsPaused(false);
        setIsPlaying(true);
      }).catch(() => {
        setError("Unable to resume audio playback.");
      });
    }
  }, [activeSource, isPaused]);

  const togglePause = useCallback(() => {
    if (isPaused) {
      resume();
    } else if (isPlaying) {
      pause();
    }
  }, [isPaused, isPlaying, pause, resume]);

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
        setIsPaused(false);
        setActiveSource(null);
        setError("Audio playback is not supported in this browser.");
        return;
      }
      usingSpeechSynthRef.current = true;
      const chunks = splitIntoChunks(text);
      synthLoopRef.current = loop ? { sourceId, text, rate } : null;
      setIsLoading(false);
      setIsPaused(false);
      setIsPlaying(true);

      const speakChunk = (idx: number) => {
        if (tokenRef.current !== token) return;
        if (idx >= chunks.length) {
          if (synthLoopRef.current && synthLoopRef.current.sourceId === sourceId) {
            speakChunk(0);
          } else {
            usingSpeechSynthRef.current = false;
            setIsPlaying(false);
            setIsPaused(false);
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
          usingSpeechSynthRef.current = false;
          setIsPlaying(false);
          setIsPaused(false);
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
    (sourceId: string, text: string, opts?: SpeakOptions) => {
      const trimmed = (text || "").trim();
      if (!trimmed) {
        setError("No audio script available for this item.");
        return;
      }

      stopInternal();
      const token = tokenRef.current;
      const rate = opts?.rate ?? 1.0;
      const loop = Boolean(opts?.loop);
      const chosenVoice = opts?.voicePreset ?? voicePreset;
      const dialogueMode = opts?.dialogueMode ?? true;
      const speakerVoices = opts?.speakerVoices;

      setActiveSource(sourceId);
      setIsLooping(loop);
      setSpeed(rate);
      setError(null);
      setIsPaused(false);
      setIsLoading(true);

      if (!audioRef.current) {
        audioRef.current = new Audio();
      }
      const el = audioRef.current;

      const cacheKey = JSON.stringify({
        t: trimmed,
        v: chosenVoice,
        d: dialogueMode,
        s: speakerVoices || null,
      });

      const startHtmlAudio = async () => {
        try {
          let objectUrl = urlCacheRef.current.get(cacheKey);
          if (!objectUrl) {
            const controller = new AbortController();
            abortRef.current = controller;
            const apiBase = (process.env.NEXT_PUBLIC_API_BASE || "").replace(/\/$/, "");
            const res = await fetch(`${apiBase}/api/audio/tts`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                text: trimmed,
                base_wpm: 160,
                voice_preset: chosenVoice,
                dialogue_mode: dialogueMode,
                speaker_voices: speakerVoices,
              }),
              signal: controller.signal,
            });
            if (!res.ok) {
              throw new Error(`TTS HTTP ${res.status}`);
            }
            const blob = await res.blob();
            if (tokenRef.current !== token) return;
            objectUrl = URL.createObjectURL(blob);
            urlCacheRef.current.set(cacheKey, objectUrl);
          }

          if (tokenRef.current !== token) return;
          usingSpeechSynthRef.current = false;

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
              setIsPaused(false);
              setActiveSource(null);
              setCurrentTime(0);
            }
          };
          el.onerror = () => {
            if (tokenRef.current !== token) return;
            setIsLoading(false);
            setIsPlaying(false);
            setIsPaused(false);
            setActiveSource(null);
            setError("Failed to decode generated audio.");
          };

          await el.play();
          if (tokenRef.current !== token) return;
          setIsLoading(false);
          setIsPaused(false);
          setIsPlaying(true);
        } catch (err) {
          if (tokenRef.current !== token) return;
          if (err instanceof DOMException && err.name === "AbortError") return;
          playWithSpeechSynthesisFallback(token, sourceId, trimmed, rate, loop);
        }
      };

      void startHtmlAudio();
    },
    [playWithSpeechSynthesisFallback, stopInternal, voicePreset]
  );

  const previewVoice = useCallback(
    (id: string) => {
      const p = VOICE_PRESETS.find((v) => v.id === id) ?? VOICE_PRESETS[0];
      speak(
        `voice-preview-${p.id}`,
        `Hi, I'm ${p.name}. Let's practice CET-6 listening together with clear pacing and natural tone.`,
        { rate: 1.0, voicePreset: p.id, dialogueMode: false }
      );
    },
    [speak]
  );

  return (
    <AudioCoordinatorContext.Provider
      value={{
        activeSource,
        isPlaying,
        isPaused,
        isLoading,
        isLooping,
        speed,
        currentTime,
        duration,
        error,
        voicePreset,
        voices: VOICE_PRESETS,
        setVoicePreset,
        previewVoice,
        speak,
        pause,
        resume,
        togglePause,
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
