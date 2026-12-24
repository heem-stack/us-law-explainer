"use client";

import { useEffect, useState, useSyncExternalStore } from "react";
import { PauseIcon, SpeakerIcon } from "./icons";

/**
 * Reads the given text aloud using the browser's built-in Web Speech API
 * (no external TTS service/API key required). Degrades to a disabled,
 * explained button if the browser doesn't support it.
 *
 * Per docs/design-system.md §7.3: plain outline speaker icon + "Listen"
 * label (secondary-button styling); becomes "Pause" with a filled pause
 * icon while speaking. No waveform animation, no AI-voice branding.
 */
function subscribeNever() {
  return () => {};
}

/**
 * Support never changes after mount, so this never needs to re-render on
 * its own — useSyncExternalStore just gives us a hydration-safe way to
 * read `false` on the server and the real value on the client without a
 * setState-in-effect render cascade.
 */
function useSpeechSynthesisSupported() {
  return useSyncExternalStore(
    subscribeNever,
    () => "speechSynthesis" in window,
    () => false,
  );
}

export function ReadAloudButton({ text }: { text: string }) {
  const supported = useSpeechSynthesisSupported();
  const [speaking, setSpeaking] = useState(false);

  useEffect(() => {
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
      aria-label={speaking ? "Pause reading the summary aloud" : "Read summary aloud"}
      title={!supported ? "Read aloud isn't supported in this browser" : undefined}
      className="inline-flex h-9 items-center gap-2 rounded-md border border-border-strong bg-surface-0 px-3 text-[14px] font-medium text-ink-900 hover:bg-surface-2 disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600"
    >
      {speaking ? <PauseIcon className="h-4 w-4 shrink-0" /> : <SpeakerIcon className="h-4 w-4 shrink-0" />}
      {speaking ? "Pause" : "Listen"}
    </button>
  );
}
