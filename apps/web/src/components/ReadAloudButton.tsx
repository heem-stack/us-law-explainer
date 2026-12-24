"use client";

import { useEffect, useState } from "react";

/**
 * Reads the given text aloud using the browser's built-in Web Speech API
 * (no external TTS service/API key required). Degrades to a disabled,
 * explained button if the browser doesn't support it.
 */
export function ReadAloudButton({ text, label }: { text: string; label: string }) {
  const [supported, setSupported] = useState(false);
  const [speaking, setSpeaking] = useState(false);

  useEffect(() => {
    setSupported(typeof window !== "undefined" && "speechSynthesis" in window);
    return () => {
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  function handleClick() {
    if (!supported) return;

    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
      return;
    }

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
    setSpeaking(true);
  }

  return (
    <button
      type="button"
      onClick={handleClick}
      disabled={!supported}
      aria-pressed={speaking}
      className="inline-flex items-center gap-2 rounded-md border border-slate-400 px-3 py-1.5 text-sm font-medium text-slate-800 hover:border-blue-700 hover:text-blue-700 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
    >
      <span aria-hidden="true">{speaking ? "⏹" : "🔊"}</span>
      {supported ? (speaking ? `Stop reading ${label}` : `Read ${label} aloud`) : "Read aloud not supported in this browser"}
    </button>
  );
}
