"use client";

import React, { createContext, useCallback, useContext, useRef, useState } from "react";

interface AudioState {
  activeSource: string | null;
  isPlaying: boolean;
  isLooping: boolean;
  speed: number;
  speak: (sourceId: string, text: string, opts?: { rate?: number; loop?: boolean }) => void;
  stop: () => void;
}

const AudioCoordinatorContext = createContext<AudioState | null>(null);

/**
 * Coordinates browser speech/audio playback across the Main Panel Listening Studio
 * and Function-Area Chat so they never overlap (FR-19 & FR-26).
 */
export function AudioCoordinatorProvider({ children }: { children: React.ReactNode }) {
  const [activeSource, setActiveSource] = useState<string | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [isLooping, setIsLooping] = useState(false);
  const [speed, setSpeed] = useState(1.0);
  const loopRef = useRef<{ sourceId: string; text: string; rate: number } | null>(null);

  const stop = useCallback(() => {
    loopRef.current = null;
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setActiveSource(null);
    setIsPlaying(false);
    setIsLooping(false);
  }, []);

  const speak = useCallback(
    (sourceId: string, text: string, opts?: { rate?: number; loop?: boolean }) => {
      if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
      window.speechSynthesis.cancel();
      const rate = opts?.rate ?? 1.0;
      const loop = Boolean(opts?.loop);
      setActiveSource(sourceId);
      setIsPlaying(true);
      setIsLooping(loop);
      setSpeed(rate);
      loopRef.current = loop ? { sourceId, text, rate } : null;

      const playOnce = () => {
        const utter = new SpeechSynthesisUtterance(text);
        utter.lang = /[\u4e00-\u9fff]/.test(text) ? "zh-CN" : "en-US";
        utter.rate = rate;
        utter.onend = () => {
          if (loopRef.current && loopRef.current.sourceId === sourceId) {
            playOnce();
          } else {
            setIsPlaying(false);
            setActiveSource(null);
          }
        };
        utter.onerror = () => {
          loopRef.current = null;
          setIsPlaying(false);
          setActiveSource(null);
        };
        window.speechSynthesis.speak(utter);
      };
      playOnce();
    },
    []
  );

  return (
    <AudioCoordinatorContext.Provider value={{ activeSource, isPlaying, isLooping, speed, speak, stop }}>
      {children}
    </AudioCoordinatorContext.Provider>
  );
}

export function useAudioCoordinator() {
  const ctx = useContext(AudioCoordinatorContext);
  if (!ctx) throw new Error("useAudioCoordinator must be used inside AudioCoordinatorProvider");
  return ctx;
}
