"""Drafts a plain-language summary of one statute with a free, open model that
we run ourselves.

Called from app/routers/missing_summaries.py when an editor presses "Draft
with AI". The result is only ever a draft: the caller stores it with
human_reviewed = false, and it goes through the same review queue as any other
summary (mvp-tech-spec.md §6.1).

A model that is handed a whole law gets conditions wrong or leaves them out, so it
works on one part at a time (law_parts.py):

1. It rewrites the part, with everyday wording for the legal terms from a list
   written by hand (legal_words.py).
2. Rules that need no model (summary_rules.py), and then the model in a separate
   request, compare the rewrite with the part. The model complains too easily, so it
   is then asked which of its complaints would really mislead a reader.
3. What is wrong goes back to the writer, up to MAX_TRIES versions. A right version
   that is hard to read is reworded once, and kept as it was if that spoils it.
4. A part that still does not pass is written once more, closer to the law's wording.
   If that fails too, the part is shown in the law's own words, marked as such.

Code, not the model, puts the parts together, with their "(a)" and "(1)", and adds
the meaning of the legal terms that stayed.

DRAFT_MODEL_URL is the address of a model server on a computer of ours, such as
Ollama, llama.cpp or LM Studio; they all speak the same "chat completions"
format. No key or password is ever sent, so this cannot call a paid service.

Case links are deliberately not drafted here. A model asked which cases affect
a statute answers from memory, which is how invented citations get in; editors
add cases by hand and the CourtListener check confirms they exist.
"""
import re
from dataclasses import dataclass

import httpx

from app.config import settings
from app.services import draft_prompts, law_parts, legal_words, summary_rules
from app.services.llm_tracing import traceable_llm_call

# Longer laws are refused rather than cut off, because a summary of half a law
# reads as if it covered all of it. With the instructions, this is what fits in the
# 8,192 tokens of context the README asks for.
MAX_STATUTE_CHARS = 12_000
MAX_TRIES = 3
LONG_SENTENCE = 30  # words
LAWS_OWN_WORDS = "In the law's own words: "


class DraftingError(Exception):
    """No usable draft was produced. The message is safe to show to an editor."""


@dataclass
class Draft:
    text: str
    model: str


def drafting_available() -> bool:
    return bool(settings.draft_model_url.strip() and settings.draft_model.strip())


def _client() -> httpx.Client:
    # A model on an ordinary computer can take minutes over one request.
    return httpx.Client(timeout=httpx.Timeout(900.0, connect=10.0))


def _ask(client: httpx.Client, system: str, user: str, *, max_tokens: int) -> str:
    """The model's reply, or "" if it was empty or not finished."""
    request = {
        "model": settings.draft_model.strip(),
        "temperature": 0,
        "max_tokens": max_tokens,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    try:
        response = client.post(f"{settings.draft_model_url.strip().rstrip('/')}/chat/completions", json=request)
        response.raise_for_status()
        reply = response.json()
        choice = reply["choices"][0]
        text, finished = choice["message"]["content"] or "", choice["finish_reason"]
        tokens_read = (reply.get("usage") or {}).get("prompt_tokens")
    except httpx.TimeoutException as exc:
        raise DraftingError("The model took too long. Nothing was saved.") from exc
    except httpx.HTTPStatusError as exc:
        raise DraftingError(f"The model server returned an error ({exc.response.status_code}). Nothing was saved.") from exc
    except httpx.HTTPError as exc:
        raise DraftingError("Could not reach the model server. Check that it is running. Nothing was saved.") from exc
    except (ValueError, LookupError, TypeError) as exc:
        raise DraftingError("The model server sent a reply we could not read. Nothing was saved.") from exc

    # Some servers silently drop the start of a text that is too long for the model.
    # English runs at 3 to 5 characters a token, so far fewer tokens means a cut.
    if tokens_read is not None and tokens_read < (len(system) + len(user)) / 8:
        raise DraftingError("The model server read only part of this law. Give the model a larger context size. Nothing was saved.")
    # Thinking, or the empty thought Gemma writes when thinking is off.
    text = re.sub(r"<think>.*?</think>|<\|channel>.*?<channel\|>", "", text, flags=re.S).replace("**", "").strip()
    return text if finished == "stop" and "<think>" not in text else ""


def _wrong(client: httpx.Client, law: tuple[str, str, str], part: str, rewrite: str) -> list[str]:
    """What the rewrite gets wrong. Empty when nothing was found."""
    if not rewrite:
        return ["nothing was written"]
    question = draft_prompts.check(law, part, rewrite)
    verdict = _ask(client, draft_prompts.CHECKER, question + "\n\nCompare them.", max_tokens=400)
    lines = [line.strip(" -*") for line in verdict.split("\n")]
    complaints = [line[len("PROBLEM"):].strip(" :*") for line in lines if line.upper().startswith("PROBLEM")]
    if not complaints and "SAME" not in verdict:
        complaints = [f"unclear answer: {verdict[:300]}"]  # no clear "same" is not a pass
    elif complaints:
        complaints = _real(client, question, complaints)
    return summary_rules.problems(part, rewrite) + complaints


def _real(client: httpx.Client, question: str, complaints: list[str]) -> list[str]:
    """The complaints that the model does not take back when it looks at each again."""
    numbered = "\n".join(f"{n}. {complaint}" for n, complaint in enumerate(complaints, 1))
    verdict = _ask(client, draft_prompts.JUDGE, f"{question}\n\nComplaints:\n{numbered}", max_tokens=600)
    withdrawn = {int(n) for n in re.findall(r"(?m)^\W*(\d+)\..*\bNOT REAL\W*$", verdict)}
    return [complaint for n, complaint in enumerate(complaints, 1) if n not in withdrawn]


def _hard_to_read(part: str, rewrite: str) -> list[str]:
    legalese = [w for w in legal_words.legalese(rewrite) if w in part.lower()]
    return (["hard words that need everyday wording: " + ", ".join(legalese)] if legalese else []) + _long_sentences(rewrite)


def _plain(text: str) -> str:
    return re.sub(r"\W+", " ", text).lower().strip()


def _write(client: httpx.Client, law: tuple[str, str, str], part: str, rejected: str = "", problems: list[str] | None = None,
           *, system: str = draft_prompts.WRITER) -> str:
    rewrite = _ask(client, system, draft_prompts.write(law, part, rejected, problems), max_tokens=1500)
    return rewrite.removeprefix(law_parts.label(part)).strip()  # _put_together adds the label


def _long_sentences(rewrite: str) -> list[str]:
    sentences = re.split(r"(?<=[.:;?!])\s+|\n", rewrite)
    return [
        "this sentence is long; say the same thing in two or more short sentences, and keep every condition and "
        f'exception in the same sentence as the rule it limits: "{s}"'
        for s in sentences if len(s.split()) > LONG_SENTENCE
    ]


def _best_version(client: httpx.Client, law: tuple[str, str, str], part: str, rewrite: str) -> str | None:
    """`rewrite`, corrected until nothing is wrong and then made easier to read. Failing
    that, a version closer to the law's wording, or None if that is wrong too."""
    tried = set()
    while problems := _wrong(client, law, part, rewrite):
        tried.add(_plain(rewrite))
        if len(tried) < MAX_TRIES:
            rewrite = _write(client, law, part, rewrite, problems)
        if _plain(rewrite) in tried:  # no tries left, or the writer is going round in circles
            close = _write(client, law, part, system=draft_prompts.CLOSE_WRITER)
            return None if _wrong(client, law, part, close) else close
    if hard := _hard_to_read(part, rewrite):
        easier = _write(client, law, part, rewrite, hard)
        if len(_hard_to_read(part, easier)) < len(hard) and not _wrong(client, law, part, easier):
            return easier
    return rewrite


def _put_together(parts: list[str], rewrites: list[str | None]) -> str:
    paragraphs, last_label = [], ""
    for part, rewrite in zip(parts, rewrites):
        label = law_parts.label(part)
        text = rewrite if rewrite is not None else LAWS_OWN_WORDS + part[len(label):].strip()
        # A long list is rewritten in pieces that repeat its label.
        paragraphs.append(f"{label} {text}" if label and label != last_label and len(parts) > 1 else text)
        last_label = label
    if words := legal_words.words_to_know("\n".join(paragraphs)):
        paragraphs.append("Words to know:\n" + "\n".join(f"- {term}: {meaning}" for term, meaning in words))
    return "\n\n".join(paragraphs)


@traceable_llm_call(run_type="llm", name="draft_plain_language_summary")
def draft_plain_language_summary(statute_text: str, *, citation: str, heading: str = "") -> Draft:
    if not drafting_available():
        raise DraftingError("AI drafting is not set up. Set DRAFT_MODEL_URL and DRAFT_MODEL, or write the summary by hand.")
    if len(statute_text) > MAX_STATUTE_CHARS:
        raise DraftingError("This law is too long to draft in one go. Write the summary by hand.")
    parts = law_parts.split(statute_text, heading)
    if not parts:
        raise DraftingError("This law has no text on file, so there is nothing to summarize.")

    law = (statute_text, citation, heading)
    with _client() as client:
        # Every part is written before any is checked: a server that remembers the start
        # of the last request then reads the law twice, not twice for each part.
        first = [_write(client, law, part) for part in parts]
        rewrites = [_best_version(client, law, part, rewrite) for part, rewrite in zip(parts, first)]
    if not any(rewrites):
        raise DraftingError("No rewrite of this law passed the checks. Write the summary by hand. Nothing was saved.")
    return Draft(text=_put_together(parts, rewrites), model=settings.draft_model.strip())
