"use client";

import { useEffect, useState } from "react";

/**
 * Topic names for the browser's own list under the search box. They load when
 * someone first goes to the box, and the search works the same without them.
 */
export function TopicSuggestions({ id, inputId }: { id: string; inputId: string }) {
  const [names, setNames] = useState<string[]>([]);

  useEffect(() => {
    const input = document.getElementById(inputId);
    if (!input) return;
    const load = () => {
      input.removeEventListener("focus", load);
      fetch("/topics/names")
        .then((response) => (response.ok ? response.json() : []))
        .then(setNames)
        .catch(() => {});
    };
    if (document.activeElement === input) load();
    else input.addEventListener("focus", load);
    return () => input.removeEventListener("focus", load);
  }, [inputId]);

  return (
    <datalist id={id}>
      {names.map((name) => (
        <option key={name} value={name} />
      ))}
    </datalist>
  );
}
