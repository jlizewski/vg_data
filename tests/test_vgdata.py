"""The tools: the repository's records validate, and bad records are caught."""
import datetime as dt
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import vgdata  # noqa: E402


def test_the_records_validate():
    records = vgdata.load()
    errors, warnings = vgdata.problems(records)
    assert errors == []
    assert warnings == []
    assert len(records["taxa"]) >= 30


@pytest.fixture
def copy(tmp_path: Path) -> Path:
    """A copy of the repository's schema and records to break."""
    for d in ("schema", "sources", "taxa"):
        shutil.copytree(ROOT / d, tmp_path / d)
    return tmp_path


def errors_in(root: Path) -> list[str]:
    return vgdata.problems(vgdata.load(root), root)[0]


def rewrite(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_a_fact_citing_a_missing_source(copy: Path):
    rewrite(copy / "taxa" / "solanum-lycopersicum.yaml", "- vce-426-331", "- nowhere-1")
    assert any("no source nowhere-1" in e for e in errors_in(copy))


def test_a_fact_without_sources(copy: Path):
    rewrite(copy / "taxa" / "solanum-lycopersicum.yaml",
            "frost:\n  class: very_tender\n  sources:\n  - csu-gardennotes-720",
            "frost:\n  class: very_tender\n  sources: []")
    assert any("frost/sources" in e for e in errors_in(copy))


def test_a_range_high_to_low_a_bad_class_and_a_misnamed_file(copy: Path):
    rewrite(copy / "taxa" / "solanum-lycopersicum.yaml", "- 0.457\n  - 0.914", "- 0.914\n  - 0.457")
    rewrite(copy / "taxa" / "capsicum-annuum.yaml", "class: very_tender", "class: frosty")
    (copy / "taxa" / "daucus-carota.yaml").rename(copy / "taxa" / "carrot.yaml")
    errors = errors_in(copy)
    assert any("spacing_m/in_row" in e and "high to low" in e for e in errors)
    assert any("capsicum-annuum" in e and "frost/class" in e for e in errors)
    assert any("should be named daucus-carota.yaml" in e for e in errors)


def test_an_unknown_field(copy: Path):
    rewrite(copy / "taxa" / "pisum-sativum.yaml", "family: Fabaceae", "family: Fabaceae\ncolour: green")
    assert any("colour" in e for e in errors_in(copy))


def test_an_unused_source_warns(copy: Path):
    (copy / "sources" / "extra-1.yaml").write_text(
        "id: extra-1\nkind: website\ntitle: T\npublisher: P\nurl: https://example.org\n"
        "accessed: '2026-12-07'\nlicense_note: n\n", encoding="utf-8")
    errors, warnings = vgdata.problems(vgdata.load(copy), copy)
    assert errors == []
    assert warnings == ["sources/extra-1.yaml: cited by nothing"]


def test_the_release(tmp_path: Path):
    out = vgdata.build(vgdata.load(), "2026.12.0", dt.date(2026, 12, 7))
    assert out["meta"]["dataset_version"] == "2026.12.0"
    assert out["meta"]["schema_version"] == vgdata.SCHEMA_VERSION
    assert out["meta"]["built"] == "2026-12-07"
    assert out["meta"]["counts"]["taxa"] == len(out["taxa"])
    ids = [t["id"] for t in out["taxa"]]
    assert ids == sorted(ids)
    tomato = next(t for t in out["taxa"] if t["id"] == "solanum-lycopersicum")
    assert "_file" not in tomato
    assert tomato["light"]["min_hours"] == 6
    json.dumps(out)  # Plain JSON throughout (dates as text).
    assert vgdata.main(["build", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "vg_data-2026.12.0.json").is_file()
