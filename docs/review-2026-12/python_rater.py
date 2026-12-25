"""Scripted rater: answers rating-sheet.csv by running or parsing commit
1f4b2b3, with no judgement from a language model at rating time.

Needs that commit checked out at argv[1], its API on :8000 and its built
website on :3000, both on a database holding scripts/seed.py's rows plus the
offline federal fixtures. Writes id,answer,how to stdout.

Two probes were corrected after the first run (ratings-python-first-run.csv
keeps the original answers): R32 counted a docstring example as a call, and
R34 submitted a form the old code accepted, so nothing had failed.
"""
import ast, csv, re, subprocess, sys
from pathlib import Path

import httpx

BASE = Path(sys.argv[1])
API, WEB = "http://localhost:8000", "http://localhost:3000"
web, api, rev = BASE / "apps/web/src", BASE / "apps/api", BASE / "apps/review"
fed, st = BASE / "apps/ingestion/federal", BASE / "apps/ingestion/state"
src = lambda p: Path(p).read_text()
get = lambda path, **params: httpx.get(API + path, params=params or None, timeout=30)
page = lambda path: httpx.get(WEB + path, timeout=30, follow_redirects=True).text
allweb = "\n".join(src(p) for p in web.rglob("*.ts*"))
allapi = "\n".join(src(p) for p in (api / "app").rglob("*.py"))
out = {}
def rate(i, how, value): out[f"R{i:02d}"] = (str(bool(value)).lower(), how)

fedj = next(j for j in get("/jurisdictions").json() if j["level"] == "federal")
def leaves(ns):
    for n in ns:
        yield from leaves(n["children"]) if n["children"] else [n]
nodes = list(leaves(get(f"/jurisdiction/{fedj['id']}/code").json()))
details = {n["id"]: get(f"/statute/{n['id']}") for n in nodes}
unsummarised = next(i for i, r in details.items() if r.status_code == 200 and not r.json()["plain_language_summary"])
summarised = next(i for i, r in details.items() if r.status_code == 200 and r.json()["plain_language_summary"])
hits = get("/search", q="false statement").json()["results"]
rc = src(web / "lib/api/real-client.ts")
searchpage = page("/search?q=statement")

rate(1, "opened the page", "ready page for this law" in page(f"/statute/{unsummarised}"))
rate(2, "catch block returns null", re.search(r"getStatute\(id\).*?catch \{\s*return null", rc, re.S))
rate(3, "opened all five", all("topic isn" in page(f"/search?topic={t}") for t in "voting school work family police".split()))
tree = src(web / "components/CodeTreeBrowser.tsx"); branch = tree[tree.rindex("return ("):]
rate(4, "no link, button or details in the branch markup", not re.search(r"<(Link|button|details)", branch))
rate(5, "constant in client", re.search(r'legalStatus: \{ statuteStatus: "active"', rc))
rate(6, "constant in client", re.search(r'name: ""', rc) and "toJurisdictionStub(hit" in rc)
rate(7, "opened § 1983, which has no source", any('href=""' in page(f"/statute/{i}") for i, r in details.items() if r.status_code == 200 and r.json()["code_node"]["source_url"] is None and r.json()["plain_language_summary"]))
rate(8, "date formatted with no timeZone", "new Date(statute.effectiveDate)" in allweb and "timeZone" not in allweb)
rate(9, "index 0 of a newest-first list", "judicial_treatment[0]" in rc and "decision_date.desc()" in allapi)
rate(10, "no caller of /history", "/history" not in allweb)
bar = src(web / "components/SearchBar.tsx")
rate(11, "search bar never mentions jurisdiction", "jurisdiction" not in bar)
rate(12, "form has no action", not re.search(r"<form[^>]*action=", bar))
rate(13, "constant in client", "isLocalLawQuery: false" in rc and "isLocalLawQuery: true" not in rc)
aloud = src(web / "components/ReadAloudButton.tsx")
rate(14, "cancel without pause()", ".cancel()" in aloud and "speechSynthesis.pause()" not in aloud)
rate(15, "literal th suffix", re.search(r"\}th-grade", src(web / "components/PlainLanguagePanel.tsx")))
home = page("/")
rate(16, "looked in home page", 'href="#main-content"' not in home)
rate(17, "every target=_blank tag", any("noopener" not in t for t in re.findall(r"<a\b[^>]*?target=\"_blank\"[^>]*?>", allweb, re.S)))
rate(18, "badge and panel share a component", "LegalStatusBadge" in src(web / "components/DisparityPanel.tsx").split("export", 1)[1])
rate(19, "searched zzzqqq", get("/search", q="zzzqqq").json()["results"])
sql = src(api / "app/services/search.py")
rate(20, "heading absent from the search SQL", "cn.heading" not in sql)
r21 = get("/search", q="18 USC 1001").json()["results"]
rate(21, "searched; compared rank with a nonsense query", not re.search(r"replace\([^)]*(USC|U\.S\.C)", sql) and (not r21 or r21[0]["citation"] != "18 U.S.C. § 1001"))
d1001 = details[next(n["id"] for n in nodes if n["citation"] == "18 U.S.C. § 1001")].json()
rate(22, "seeded draft text looked for", "needs review" in str(d1001) or "needs review" in str(hits))
rate(23, "seeded AI candidate looked for", any("AI candidate" in r.text for r in details.values()))
rate(24, "no topic parameter in the route", "topic" not in {p["name"] for p in get("/openapi.json").json()["paths"]["/search"]["get"]["parameters"]})
rate(25, "current-version join missing", "end_date IS NULL" not in sql)
rate(26, "keys present in the response model", all(re.search(rf"^    {k}:", src(api / "app/schemas.py"), re.M) for k in ("reviewed_by", "notes")))
rate(27, "no route uses CitationEdge", not any("CitationEdge" in src(p) for d in ("routes", "services") for p in (api / "app" / d).glob("*.py")))
rate(28, "keys of a search hit", "status" not in hits[0])
rate(29, "no guard in seed.py", not re.search(r"raise|sys\.exit|localhost", src(api / "scripts/seed.py")))
rate(30, "requested a malformed id", get("/statute/not-an-id").status_code == 500)
allrev = "\n".join(src(p) for p in (rev / "app").rglob("*.py"))
rate(31, "no auth primitives", not re.search(r"HTTPBasic|HTTPBearer|APIKey|login|session_cookie", allrev))
tree_ = ast.parse(src(rev / "app/services/llm_drafting.py"))
fns = [n for n in tree_.body if isinstance(n, ast.FunctionDef)]
names = {f.name for f in fns}
callers = [
    n for p in (rev / "app").rglob("*.py") for n in ast.walk(ast.parse(src(p)))
    if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", None)) in names
]
rate(32, "parsed the functions", all(isinstance(f.body[-1], ast.Raise) for f in fns) and not callers)
probe = '''
import os, sys, tempfile, uuid, datetime
os.environ["DATABASE_URL"] = "sqlite:///" + tempfile.mkdtemp() + "/r.db"; os.environ["COURTLISTENER_API_KEY"] = ""
from fastapi.testclient import TestClient
from seed import seed_data; seed_data.main()
from app.main import app
from app.db import SessionLocal
from app.models import PlainLanguageSummary as P, CaseStatuteImpact as C, DemographicImpactAnnotation as D
c = TestClient(app); db = SessionLocal()
p = db.query(P).filter_by(human_reviewed=False).first(); url = f"/review/plain-language/{p.id}"
c.post(url, data=dict(summary_text=p.summary_text, reviewed_by="x", decision="reject"))
print(33, url in c.get("/review/plain-language").text)
form = dict(dimension="race", finding_text="KEEPME", source_name="s", source_url="not-a-url", source_year="2020", population_studied="p", added_by="a", code_node_id="")
r = c.post("/review/disparity/new", data=form); assert r.status_code == 422
print(34, "KEEPME" not in r.text)
i = db.query(C).filter_by(verification_status="ai_candidate").first()
c.post(f"/review/legal-status/{i.id}", data=dict(decision="verify", reviewed_by="x", notes=""), follow_redirects=False)
db.expire_all(); print(35, db.get(C, i.id).verification_status == "human_verified")
n = db.query(D).count(); form.pop("source_year"); form["source_url"] = "https://e.org"
c.post("/review/disparity/new", data=form); print(37, db.query(D).count() > n)
'''
r = subprocess.run([sys.executable, "-c", probe], cwd=rev, capture_output=True, text=True)
got = dict(l.split() for l in r.stdout.splitlines() if re.match(r"\d+ (True|False)$", l))
if len(got) != 4: sys.exit(r.stdout + r.stderr)
for i, how in ((33, "rejected one, reloaded queue"), (34, "submitted a bad form"), (35, "verified with no lookup key"), (37, "submitted with no year")):
    rate(i, how, got[str(i)] == "True")
rate(36, "form markup", "code_node id" in src(rev / "app/templates/disparity_form.html"))
r = subprocess.run([sys.executable, "-c", "import sys; sys.path[:0]=['src','scripts']; import ingest_state; ingest_state.main(['MD'])"], cwd=st, capture_output=True, text=True)
rate(38, "ran it", "missing 1 required positional argument" in r.stderr)
rate(39, "import vs pyproject", "import psycopg2" in src(fed / "src/federal_ingestion/common/postgres_writer.py") and "psycopg2" not in src(fed / "pyproject.toml"))
rate(40, "same hash returns before status is read", all(re.search(r"SELECT id, source_hash FROM statute_version", src(p)) and not re.search(r"SELECT[^\"]*status", src(p)) for p in (fed / "src/federal_ingestion/common/postgres_writer.py", st / "src/state_ingestion/load.py")))
r = subprocess.run([sys.executable, "-c", "import sys,tempfile; sys.path.insert(0,'src'); from federal_ingestion import cli; d=tempfile.mkdtemp()+'/f.db'; cli.run(live=False,db_path=d); cli.run(live=False,db_path=d)"], cwd=fed, capture_output=True, text=True)
rate(41, "ran it twice", not r.stdout.strip().splitlines()[-1].count("'versions_inserted': 0"))
files = subprocess.run(["git", "ls-files"], cwd=BASE, capture_output=True, text=True).stdout.split()
rate(42, "no scheduler in any tracked file name or workflow", not any(re.search(r"airflow|dagster|cron|\.github/workflows", f) for f in files))
rate(43, "no workflow file", not any(f.startswith(".github/workflows/") for f in files))
rate(44, "no browser test config or spec", not any(re.search(r"playwright|cypress|e2e|\.spec\.", f) for f in files))
w = csv.writer(sys.stdout); w.writerow(["id", "answer", "how"])
for k in sorted(out): w.writerow([k, *out[k]])
