"""Real local-LLM implementation of plain-language summary drafting.

apps/review/app/services/llm_drafting.py (a documented placeholder that
raises NotImplementedError) explicitly defers the real implementation to
whichever package owns ingestion -- this module is that implementation. It
copies that placeholder's @traceable_llm_call wrapping convention exactly
(same run_type/name arguments), via drafting.llm_tracing (see that module's
docstring for why it's a copy, not an import, of
apps/review/app/services/llm_tracing.py).

Targets a LOCAL Ollama instance (http://localhost:11434 by default), not a
hosted API -- this is the user's explicit choice (relayed via the
review-workstream session mid-build): no cloud LLM account, an
open-source instruction-tuned model run locally instead. No API key is
used or needed; the gate is "is Ollama reachable", checked explicitly and
raised clearly (never silently) if not, since there's no SDK auth error to
surface the problem for us.

Per docs/mvp-tech-spec.md §6.1:
    1. LLM drafts a summary from statute_version.raw_text.
    2. Automated Flesch-Kincaid scoring; drafts outside grade 4-6 are
       flagged for rewrite, not auto-rejected -- the score gates the
       review queue, it doesn't replace it.
    3. Human editor reviews, edits, approves -> human_reviewed = true.
    4. No draft is ever shown to end users before step 3 completes.

This module only ever implements step 1 plus the step-2 self-check (asking
the model to simplify once more if the first draft misses the 4th-6th
grade band). It NEVER sets human_reviewed; that is apps/review's "approve"
action alone (step 3), unchanged by this module.
"""
import re
from dataclasses import dataclass

import httpx

from drafting.config import settings
from drafting.flesch_kincaid_source import flesch_kincaid_grade, in_target_band
from drafting.llm_tracing import traceable_llm_call

DEFAULT_MODEL = "llama3.1:8b"
MAX_DRAFT_ATTEMPTS = 2
REQUEST_TIMEOUT_SECONDS = 180.0

SYSTEM_PROMPT = """You rewrite US statute text into plain language for a general \
public audience reading at a 4th-6th grade level (per the Flesch-Kincaid Grade \
Level formula), for a free public legal-explainer website.

Rules:
- Preserve the statute's actual legal meaning. Do not add requirements, \
exceptions, or examples that are not in the source text.
- Do not give legal advice, and do not tell the reader what to do.
- Use short sentences and common words. Define any term an average 6th grader \
would not know, in plain words, inline.
- Keep section/subsection cross-references by number if the source text has them, \
but do not quote large verbatim blocks of the original legal language.
- Output ONLY the plain-language summary text itself -- no preamble, no \
markdown headers, no "Here is a summary:" framing.
- This is a draft for human editorial review, not a final publication. If the \
statute text given to you is clearly incomplete, fragmentary, or not \
substantive statutory text, say so plainly in one sentence instead of \
inventing content to fill the gap."""

RETRY_FEEDBACK_TEMPLATE = (
    "Your previous draft of this statute scored a Flesch-Kincaid grade level of "
    "{grade}, outside the required 4th-6th grade band. Rewrite it again, simpler "
    "this time: shorter sentences, more common everyday words, and define any "
    "remaining uncommon term inline. Keep all the same legal meaning and "
    "cross-references."
)


class DraftingError(RuntimeError):
    pass


_PREAMBLE_RE = re.compile(r"^(here(?:'s| is)|below is)[^\n]*:\s*\n+", re.IGNORECASE)
_BOLD_RE = re.compile(r"\*\*(.*?)\*\*")
_BULLET_RE = re.compile(r"^[*\-]\s+", re.MULTILINE)


def _clean_draft_text(text: str) -> str:
    """Strips framing/formatting llama3.1:8b adds despite SYSTEM_PROMPT's
    explicit "no preamble, no markdown" instruction -- confirmed on the
    first real pilot batch against this project's live data: every one of
    5 drafts opened with a "Here is the rewritten text...:" lead-in, and
    several used markdown bullets/bold for definition lists. Neither
    belongs in a plain-language summary served to a reader, so this strips
    them before scoring or returning the draft -- a smaller instruction-
    following model than Claude needs this cleanup where the Claude-API
    version of this module didn't.
    """
    text = _PREAMBLE_RE.sub("", text.strip())
    text = _BOLD_RE.sub(r"\1", text)
    text = _BULLET_RE.sub("", text)
    return text.strip()


@dataclass
class DraftResult:
    summary_text: str
    reading_grade_level: float
    model_used: str
    in_band: bool
    attempts: int


class OllamaClient:
    """Thin wrapper over Ollama's local HTTP API (/api/tags, /api/chat).
    Not the `ollama` pip package -- a plain httpx client keeps this
    package's dependency footprint the same as its siblings (apps/review
    and apps/ingestion/federal both already depend on httpx for exactly
    this kind of small HTTP client)."""

    def __init__(self, base_url: str | None = None, timeout: float = REQUEST_TIMEOUT_SECONDS):
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.timeout = timeout

    def check_reachable(self) -> None:
        """Raises DraftingError immediately (not on the first chat call) if
        Ollama isn't running -- "fail clearly, not silently" per the brief,
        since there's no API-key error to surface this for us."""
        try:
            response = httpx.get(f"{self.base_url}/api/tags", timeout=5.0)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise DraftingError(
                f"Ollama is not reachable at {self.base_url} ({exc}). "
                "Start it (e.g. `ollama serve`) and make sure the model is pulled "
                "(`ollama pull llama3.1:8b`) before drafting."
            ) from exc

    def chat(self, *, model: str, system: str, user_message: str) -> str:
        try:
            response = httpx.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user_message},
                    ],
                    "stream": False,
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise DraftingError(f"Ollama request failed: {exc}") from exc

        data = response.json()
        try:
            return data["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise DraftingError(f"Unexpected Ollama response shape: {data!r}") from exc


def _default_client() -> OllamaClient:
    client = OllamaClient()
    client.check_reachable()
    return client


@traceable_llm_call(run_type="llm", name="draft_plain_language_summary")
def draft_plain_language_summary(
    statute_text: str,
    *,
    model: str = DEFAULT_MODEL,
    max_attempts: int = MAX_DRAFT_ATTEMPTS,
    client: OllamaClient | None = None,
) -> DraftResult:
    """Drafts a plain-language summary of `statute_text` via a local Ollama
    model.

    Self-checks each draft with flesch_kincaid_grade (reusing
    apps/review's scorer -- see drafting/flesch_kincaid_source.py) and, if
    the first draft misses the 4th-6th grade target band, asks the model to
    simplify once more (mvp-tech-spec.md §6.1 step 2: "flagged for rewrite,
    not auto-rejected"). Returns whatever the last attempt produced even if
    it never lands in-band -- `in_band=False` on the result is the signal
    for a human reviewer to look harder, not a reason to withhold the draft
    from the queue. Caller (batch.py) is responsible for everything after
    this: inserting the row with human_reviewed=False, model_used=model,
    and reading_grade_level set from this result.

    Raises DraftingError if Ollama isn't reachable (checked explicitly up
    front when no client is passed in) or a response comes back with no
    text content (never silently returns an empty/placeholder summary).
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")

    ollama_client = client or _default_client()

    last_text = ""
    last_grade = 0.0
    attempt = 0
    for attempt in range(1, max_attempts + 1):
        user_message = statute_text
        if attempt > 1:
            # Deliberately does NOT re-send the previous draft: each retry is
            # a fresh attempt from the original text plus feedback, not an
            # edit-in-place of the last draft. The model doesn't need its own
            # prior output restated to try again simpler, and on real statute
            # text (pilot data) the previous draft was often as long as the
            # original text itself -- including it roughly doubled the
            # retry call's prompt size, and thus its latency, on this
            # CPU-only local model, for no measured benefit (the retry never
            # salvaged an out-of-band draft in the pilot except for one
            # trivially short section).
            user_message = (
                f"{RETRY_FEEDBACK_TEMPLATE.format(grade=last_grade)}\n\n"
                f"Original statute text:\n{statute_text}"
            )

        raw_text = ollama_client.chat(
            model=model, system=SYSTEM_PROMPT, user_message=user_message
        )
        last_text = _clean_draft_text(raw_text)
        if not last_text:
            raise DraftingError("Ollama returned no text content for this draft.")

        last_grade = flesch_kincaid_grade(last_text)
        if in_target_band(last_grade):
            break

    return DraftResult(
        summary_text=last_text,
        reading_grade_level=last_grade,
        model_used=model,
        in_band=in_target_band(last_grade),
        attempts=attempt,
    )
