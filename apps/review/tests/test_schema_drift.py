"""Guards against apps/review/app/models.py drifting from the real schema in
apps/api/app/models/*.

apps/review intentionally keeps a parallel mirror of the schema rather than
importing apps/api's models directly (the two services should stay
independently deployable, and apps/api's models module is also named `app`,
which would collide with apps/review's own `app` package on sys.path). That
tradeoff means schema drift has to be caught some other way -- this test
statically parses apps/api's model source files with `ast` (no import, so no
pgvector/apps-api-config dependency and no package-name collision) and
compares each table's declared column names, and each CheckConstraint's
allowed enum values, against what app/models.py actually declares.

This is a best-effort structural check, not a full type-equality proof: it
will NOT catch a column that changed type without changing name (e.g. Text ->
Integer), only added/removed/renamed columns and changed CHECK-constraint
enum values. That is still the overwhelming majority of real schema drift for
this kind of table, and it needs no shared tooling or coupling between the
two apps to run.
"""
import ast
import re
from pathlib import Path

from app.models import (
    CaseStatuteImpact,
    CodeNode,
    DemographicImpactAnnotation,
    Jurisdiction,
    PlainLanguageSummary,
    StatuteVersion,
)

API_MODELS_DIR = Path(__file__).resolve().parent.parent.parent / "api" / "app" / "models"

# These columns are intentionally omitted from app/models.py (owned by
# apps/api's ingestion/search services; this app never reads or writes them) --
# see the module docstring in app/models.py.
OMITTED_COLUMNS = {
    "code_node": {"source_identifier", "section_number", "breadcrumb"},
    "statute_version": {"embedding", "source_id", "effective_date_basis", "end_reason"},
}

TABLE_SOURCE_FILES = {
    "jurisdiction": (Jurisdiction, "jurisdiction.py"),
    "code_node": (CodeNode, "code_node.py"),
    "statute_version": (StatuteVersion, "statute_version.py"),
    "case_statute_impact": (CaseStatuteImpact, "case_statute_impact.py"),
    "plain_language_summary": (PlainLanguageSummary, "plain_language_summary.py"),
    "demographic_impact_annotation": (DemographicImpactAnnotation, "demographic_impact_annotation.py"),
}


def _column_names_from_class_def(class_node: ast.ClassDef) -> set[str]:
    names = set()
    for stmt in class_node.body:
        if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            if isinstance(stmt.value, ast.Call):
                func = stmt.value.func
                is_mapped_column = (isinstance(func, ast.Name) and func.id == "mapped_column") or (
                    isinstance(func, ast.Attribute) and func.attr == "mapped_column"
                )
                if is_mapped_column:
                    names.add(stmt.target.id)
    return names


def _check_constraint_enum_values(source: str) -> list[set[str]]:
    """Extract the quoted values inside every `col IN ('a', 'b', ...)` CHECK
    constraint string found in the source file."""
    enums = []
    for match in re.finditer(r"IN\s*\(([^)]*)\)", source):
        values = set(re.findall(r"'([^']*)'", match.group(1)))
        if values:
            enums.append(values)
    return enums


def _parse_table_file(filename: str) -> tuple[set[str], list[set[str]]]:
    path = API_MODELS_DIR / filename
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    class_node = next(n for n in ast.walk(tree) if isinstance(n, ast.ClassDef))
    return _column_names_from_class_def(class_node), _check_constraint_enum_values(source)


def test_api_models_directory_exists():
    # If this ever fails, apps/api's layout changed and every test below is
    # vacuously skipped-looking rather than meaningfully passing -- fail loud.
    assert API_MODELS_DIR.is_dir(), (
        f"Expected to find apps/api's model files at {API_MODELS_DIR} -- "
        "if apps/api's layout moved, update API_MODELS_DIR above."
    )


def _mirror_columns(model_cls) -> set[str]:
    return set(model_cls.__table__.columns.keys())


def _mirror_check_constraint_enums(model_cls) -> list[set[str]]:
    enums = []
    for constraint in model_cls.__table__.constraints:
        sqltext = getattr(constraint, "sqltext", None)
        if sqltext is None:
            continue
        values = set(re.findall(r"'([^']*)'", str(sqltext)))
        if values:
            enums.append(values)
    return enums


def test_mirrored_columns_match_apps_api():
    for table_name, (model_cls, filename) in TABLE_SOURCE_FILES.items():
        api_columns, _ = _parse_table_file(filename)
        mirror_columns = _mirror_columns(model_cls)
        omitted = OMITTED_COLUMNS.get(table_name, set())

        missing_from_mirror = (api_columns - omitted) - mirror_columns
        extra_in_mirror = mirror_columns - api_columns

        assert not missing_from_mirror, (
            f"apps/api/app/models/{filename} has column(s) {missing_from_mirror} "
            f"that app/models.py's {model_cls.__name__} does not mirror. If these "
            "are intentionally unmirrored, add them to OMITTED_COLUMNS above; "
            "otherwise app/models.py has drifted and needs updating."
        )
        assert not extra_in_mirror, (
            f"app/models.py's {model_cls.__name__} declares column(s) "
            f"{extra_in_mirror} that apps/api/app/models/{filename} does not have. "
            "Either apps/api's schema moved on without this mirror, or this mirror "
            "has a typo/stale column."
        )


def test_mirrored_check_constraint_enums_match_apps_api():
    for table_name, (model_cls, filename) in TABLE_SOURCE_FILES.items():
        _, api_enums = _parse_table_file(filename)
        mirror_enums = _mirror_check_constraint_enums(model_cls)

        # Compare as a set of frozensets so constraint ordering doesn't matter.
        api_set = {frozenset(e) for e in api_enums}
        mirror_set = {frozenset(e) for e in mirror_enums}

        assert api_set == mirror_set, (
            f"CHECK-constraint enum values differ between apps/api/app/models/{filename} "
            f"({api_set}) and app/models.py's {model_cls.__name__} ({mirror_set}) -- "
            "one of them changed its allowed values without the other being updated."
        )


def test_population_studied_is_required_like_the_real_column():
    # Made NOT NULL by apps/api's migration 0003.
    assert DemographicImpactAnnotation.__table__.columns["population_studied"].nullable is False
