import json

from remote_truth import llm
from remote_truth.digest import eligible
from remote_truth.evaluate import score
from remote_truth.extract import Extractor, _clean_llm, needs_llm
from remote_truth.pipeline import dedupe


def test_parse_json_object_tolerates_fences():
    assert llm.parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}


def test_cache_key_changes_with_prompt(tmp_path, monkeypatch):
    p = tmp_path / "prompt.md"
    p.write_text("v1")
    monkeypatch.setattr(llm, "PROMPT_PATH", p)
    k1 = llm.Cache.key("same input")
    p.write_text("v2")
    assert llm.Cache.key("same input") != k1


def test_clean_llm_normalizes():
    d = _clean_llm({"work_mode": "On-site", "scope": "restricted", "countries": ["UK", "Germany", "us"],
                    "regions": ["europe", "Mars"], "tz_bands": ["emea"]})
    assert d["work_mode"] == "onsite" and d["countries"] == {"GB", "DE", "US"}
    assert d["regions"] == {"EUROPE"} and d["tz_bands"] == {"EMEA"}


class FakeClient:
    def __init__(self, data):
        self.data, self.calls = data, 0

    def complete_json(self, system, user):
        self.calls += 1
        return {"data": self.data, "ms": 5, "prompt_tokens": 10, "completion_tokens": 5}


def test_llm_only_called_when_needed_and_cached(tmp_path):
    cache = llm.Cache(tmp_path / "c.jsonl")
    fake = FakeClient({"work_mode": "remote", "scope": "restricted", "countries": ["CA"], "regions": [], "tz_bands": []})
    ex = Extractor(cache=cache, client=fake)
    p = {"id": "x", "source": "ashby", "title": "Eng", "ats_location": "Remote", "ats_locations": ["Remote"],
         "workplace_type": "remote", "description": "You must be based in Canada.", "jsonld": None}
    assert ex.run(p)["countries"] == ["CA"]
    assert ex.run(p)["countries"] == ["CA"]
    assert fake.calls == 1 and ex.stats["llm_cached"] == 1
    q = dict(p, id="y", description="We build databases.")
    assert not needs_llm([]) and ex.run(q)["method"] == "rules"


def test_score_counts():
    labels = [{"id": "a", "work_mode": "remote", "scope": "restricted", "countries": ["US"], "regions": [],
               "tz_bands": [], "visa": "unspecified", "contractor_or_eor": False, "conflict": True}]
    preds = {"a": {"work_mode": "remote", "scope": "restricted", "countries": ["US", "CA"], "regions": [],
                   "tz_bands": [], "visa": "unspecified", "contractor_or_eor": False, "conflict": True,
                   "conflict_kinds": ["says_open_but_region_locked"]}}
    r = score(labels, preds)
    assert r["countries"]["precision"] == 0.5 and r["countries"]["recall"] == 1.0
    assert r["conflict"]["recall"] == 1.0 and r["reclassified_region_locked"] == 1


def test_digest_filters_us_only():
    base = {"work_mode": "remote", "scope": "restricted", "countries": ["US"], "regions": [], "stale_flags": []}
    assert not eligible(base)[0]
    assert eligible(dict(base, regions=["EUROPE"], countries=[]))[0]
    assert eligible(dict(base, scope="worldwide", countries=[]))[0]


def test_dedupe_same_title_same_board():
    ps = [{"id": "ashby:n8n:1", "source": "ashby", "board": "n8n", "title": "Engineer"},
          {"id": "ashby:n8n:2", "source": "ashby", "board": "n8n", "title": "Engineer "},
          {"id": "ashby:n8n:3", "source": "ashby", "board": "n8n", "title": "Designer"}]
    c = dedupe(ps)
    assert c["ashby:n8n:2"] == "ashby:n8n:1" and c["ashby:n8n:3"] == "ashby:n8n:3"
