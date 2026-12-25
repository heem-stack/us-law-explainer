"use client";

import { useState } from "react";

export function CopyCitationButton({ citation }: { citation: string }) {
  const [message, setMessage] = useState("");

  async function copy() {
    try {
      await navigator.clipboard.writeText(`${citation}, ${window.location.href}`);
      setMessage("Copied.");
    } catch {
      setMessage("Your browser blocked copying. Select the citation and copy it by hand.");
    }
  }

  return (
    <>
      <button
        type="button"
        onClick={copy}
        className="link"
      >
        Copy citation and link
      </button>
      <span role="status" className="ml-1">
        {message}
      </span>
    </>
  );
}
