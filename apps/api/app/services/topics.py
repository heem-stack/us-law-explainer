"""Curated queries behind the home page's topic cards.

No statute carries a topic tag, so a topic is a search: any law that mentions
one of these words or phrases. Editing a list here is the whole job of
tuning a topic. `OR` and quoted phrases are websearch_to_tsquery syntax.
"""

TOPIC_QUERIES: dict[str, str] = {
    "voting": 'voting OR voter OR ballot OR "polling place" OR elections',
    "school": 'school OR pupil OR student OR "public education" OR teacher',
    "work": 'employer OR employee OR wages OR overtime OR "minimum wage"',
    "family": 'marriage OR divorce OR "child custody" OR "child support" OR adoption OR parent',
    "police": '"peace officer" OR "police officer" OR arrest OR "search warrant" OR "law enforcement officer"',
}
