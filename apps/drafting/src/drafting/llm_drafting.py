"""Real Claude API implementation of plain-language summary drafting.

apps/review/app/services/llm_drafting.py (a documented placeholder that
raises NotImplementedError) explicitly defers the real implementation to
whichever package owns ingestion -- this module is that implementation. It
copies that placeholder's @traceable_llm_call wrapping convention exactly
(same run_type/name arguments), via drafting.llm_tracing (see that module's
docstring for why it's a copy, not an import, of
apps/review/app/services/llm_tracing.py).

Per docs/mvp-tech-spec.md §6.1:
    1. LLM (Claude API) drafts a summary from statute_version.raw_text.
    2. Automated Flesch-Kincaid scoring; drafts outside grade 4-6 are
       flagged for rewrite, not auto-rejected -- the score gates the
       review queue, it doesn't replace it.
    3. Human editor reviews, edits, approves -> human_reviewed = true.
    4. No draft is ever shown to end users before step 3 completes.

This module only ever implements step 1 plus the step-2 self-check (asking
Claude to simplify once more if the first draft misses the 4th-6th grade
band). It NEVER sets human_reviewed; that is apps/review's "approve" action
alone (step 3), unchanged by this module.
"""
from dataclasses import dataclass

import anthropic

from drafting.config import settings
from drafting.flesch_kincaid_source import flesch_kincaid_grade, in_target_band
from drafting.llm_tracing import traceable_llm_call

DEFAULT_MODEL = "claude-sonnet-5-6"
MAX_DRAFT_ATTEMPTS = 2
MAX_OUTPUT_TOKENS = 1024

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
    "Your previous draft scored a Flesch-Kincaid grade level of {grade}, outside "
    "the required 4th-6th grade band. Rewrite it again, simpler this time: shorter "
    "sentences, more common everyday words, and define any remaining uncommon term "
    "inline. Keep all the same legal meaning and cross-references."
)


class DraftingError(RuntimeError):
    pass


@dataclass
class DraftResult:
    summary_text: str
    reading_grade_level: float
    model_used: str
    in_band: bool
    attempts: int


def _client() -> anthropic.Anthropic:
    if not settings.anthropic_api_key:
        raise DraftingError(
            "ANTHROPIC_API_KEY is not set in the repo-root .env -- cannot call the Claude API."
        )
    return anthropic.Anthropic(api_key=settings.anthropic_api_key)


def _extract_text(response: anthropic.types.Message) -> str:
    parts = [block.text for block in response.content if getattr(block, "type", None) == "text"]
    return "".join(parts).strip()


@traceable_llm_call(run_type="llm", name="draft_plain_language_summary")
def draft_plain_language_summary(
    statute_text: str,
    *,
    model: str = DEFAULT_MODEL,
    max_attempts: int = MAX_DRAFT_ATTEMPTS,
    client: anthropic.Anthropic | None = None,
) -> DraftResult:
    """Drafts a plain-language summary of `statute_text` via the Claude API.

    Self-checks each draft with flesch_kincaid_grade (reusing
    apps/review's scorer -- see drafting/flesch_kincaid_source.py) and, if
    the first draft misses the 4th-6th grade target band, asks the model to
    simplify once more (mvp-tech-spec.md §6.1 step 2: "flagged for rewrite,
    not auto-rejected"). Returns whatever the last attempt produced even if
    it never lands in-band -- `in_band=False` on the result is the signal
    for a human reviewer to look harder, not a reason to withhold the draft
    from the queue. Caller (batch.py) is responsible for everything after
    this: inserting the row with human_reviewed=False and reading_grade_level
    set from this result.

    Raises DraftingError if the Claude API key isn't configured or a
    response comes back with no text content (never silently returns an
    empty/placeholder summary).
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")

    anthropic_client = client or _client()

    last_text = ""
    last_grade = 0.0
    attempt = 0
    for attempt in range(1, max_attempts + 1):
        user_message = statute_text
        if attempt > 1:
            user_message = (
                f"{RETRY_FEEDBACK_TEMPLATE.format(grade=last_grade)}\n\n"
                f"Original statute text:\n{statute_text}\n\n"
                f"Your previous draft:\n{last_text}"
            )

        response = anthropic_client.messages.create(
            model=model,
            max_tokens=MAX_OUTPUT_TOKENS,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )
        last_text = _extract_text(response)
        if not last_text:
            raise DraftingError("Claude API returned no text content for this draft.")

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
