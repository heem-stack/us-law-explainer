"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { PauseIcon, SpeakerIcon } from "./icons";

const BUTTON =
  "inline-flex h-9 items-center gap-2 rounded-md border border-border-strong bg-surface-0 px-3 text-[14px] font-medium text-ink-900 hover:bg-surface-2 disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-600";

const LABELS = { idle: "Listen", speaking: "Pause", paused: "Resume" } as const;

/** False on the server and until the page is ready, then the real answer. */
function useSpeechSupported() {
  return useSyncExternalStore(
    () => () => {},
    () => "speechSynthesis" in window,
    () => false,
  );
}

/**
 * Reads the summary aloud with the browser's own voices, one sentence at a
 * time. Pausing stops the voice and remembers the sentence, instead of using
 * speechSynthesis.pause(), which some phones treat as a full stop. Short
 * pieces also avoid browsers cutting off long readings.
 */
export function ReadAloudButton({ text }: { text: string }) {
  const supported = useSpeechSupported();
  const [state, setState] = useState<keyof typeof LABELS>("idle");
  const sentence = useRef(0);
  // Goes up whenever speech is stopped, so a late event from the old reading is ignored.
  const reading = useRef(0);

  useEffect(
    () => () => {
      reading.current++;
      window.speechSynthesis?.cancel();
    },
    [],
  );

  function stopVoice() {
    reading.current++;
    window.speechSynthesis.cancel();
  }

  function start() {
    stopVoice();
    const current = reading.current;
    const sentences = text.match(/[^.!?]+[.!?]*["”’)]*\s*/g) ?? [text];
    const next = () => {
      if (reading.current !== current) return;
      if (sentence.current >= sentences.length) {
        reset();
        return;
      }
      const utterance = new SpeechSynthesisUtterance(sentences[sentence.current]);
      utterance.lang = "en-US";
      utterance.onend = () => {
        if (reading.current !== current) return;
        sentence.current++;
        next();
      };
      utterance.onerror = () => {
        if (reading.current === current) reset();
      };
      window.speechSynthesis.speak(utterance);
    };
    setState("speaking");
    next();
  }

  function reset() {
    sentence.current = 0;
    setState("idle");
  }

  return (
    <>
      <button
        type="button"
        onClick={() => {
          if (state !== "speaking") return start();
          stopVoice();
          setState("paused");
        }}
        disabled={!supported}
        aria-label={`${LABELS[state]}: read summary aloud`}
        title={supported ? undefined : "Read aloud isn't available in this browser"}
        className={BUTTON}
      >
        {state === "speaking" ? (
          <PauseIcon className="h-4 w-4 shrink-0" />
        ) : (
          <SpeakerIcon className="h-4 w-4 shrink-0" />
        )}
        {LABELS[state]}
      </button>
      {state !== "idle" && (
        <button
          type="button"
          onClick={() => {
            stopVoice();
            reset();
          }}
          className={BUTTON}
        >
          Stop
        </button>
      )}
    </>
  );
}
