"""The checks that sit between the model's answer and the output."""
from remote_truth import rules
from remote_truth.extract import _clean_llm, merge


def _run(p, llm_answer, evidence):
    cl = rules.claims(p, evidence)
    base = rules.rules_answer(p, cl)
    return merge(base, _clean_llm(llm_answer), cl, p, evidence)


def _posting(locs, workplace="remote", desc=""):
    return {"id": "t", "source": "ashby", "title": "Engineer", "ats_location": locs[0], "ats_locations": locs,
            "workplace_type": workplace, "description": desc, "jsonld": None}


def test_model_worldwide_does_not_erase_structured_place():
    p = _posting(["London"])
    out = _run(p, {"work_mode": "remote", "scope": "worldwide", "countries": [], "regions": [], "tz_bands": []},
               ["We are a remote-first team."])
    assert out["scope"] == "restricted" and out["countries"] == ["GB"]


def test_ungrounded_country_is_dropped():
    p = _posting(["Remote"])
    out = _run(p, {"work_mode": "remote", "scope": "restricted", "countries": ["US", "FR"], "regions": [],
                   "tz_bands": []}, ["You must be based in the United States."])
    assert out["countries"] == ["US"]


def test_parent_region_is_dropped():
    p = _posting(["Germany"])
    out = _run(p, {"work_mode": "remote", "scope": "restricted", "countries": ["DE"], "regions": ["EUROPE"],
                   "tz_bands": []}, ["This role is remote within Germany, Europe."])
    assert out["countries"] == ["DE"] and out["regions"] == []


def test_tz_needs_hours_in_the_text():
    p = _posting(["Remote - US"])
    out = _run(p, {"work_mode": "remote", "scope": "restricted", "countries": ["US"], "regions": [],
                   "tz_bands": ["AMERICAS"]}, ["You must live in the US."])
    assert out["tz_bands"] == []


def test_vague_hybrid_line_does_not_overrule_remote_ats():
    p = _posting(["Remote - Canada"])
    out = _run(p, {"work_mode": "hybrid", "scope": "restricted", "countries": ["CA"], "regions": [],
                   "tz_bands": []}, ["We operate a hybrid workplace with offices in Toronto."])
    assert out["work_mode"] == "remote"
