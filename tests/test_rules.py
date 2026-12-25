from remote_truth import geo, rules
from remote_truth.conflicts import detect
from remote_truth.evidence import location_evidence
from remote_truth.extract import Extractor, merge
from remote_truth.stale import static_flags
from datetime import datetime, timezone


def test_countries_and_states():
    assert geo.find_countries("Remote - US") == {"US"}
    assert geo.find_countries("Austin, TX") == {"US"}
    assert geo.find_countries("London, UK") == {"GB"}
    assert geo.find_countries("Toronto, ON") == {"CA"}
    assert geo.find_countries("Remote (Canada or United States)") == {"US", "CA"}
    assert "US" not in geo.find_countries("Our focus is user experience")


def test_regions_and_tz():
    assert geo.find_regions("Remote - EMEA") == {"EMEA"}
    assert geo.find_regions("anywhere in Europe") == {"EUROPE"}
    assert geo.find_regions("South Africa") == set()
    assert geo.find_tz_bands("overlap with PST hours") == {"AMERICAS"}
    assert geo.find_tz_bands("between UTC-5 and UTC+2") == {"AMERICAS", "EMEA"}
    assert geo.find_tz_bands("we work in CET") == {"EMEA"}


def test_parse_location():
    assert rules.parse_location("Remote")["bare_remote"]
    l = rules.parse_location("Remote - United States")
    assert l["mode"] == "remote" and l["countries"] == {"US"} and not l["bare_remote"]
    assert rules.parse_location("Anywhere")["worldwide"]
    assert rules.parse_location("San Francisco, CA")["mode"] == "onsite"
    assert rules.parse_location("Hybrid - NYC")["mode"] == "hybrid"


def test_text_rules_restrict_and_ignore_hq():
    t = rules.text_rules(["We are headquartered in London.", "You must be based in the US or Canada."])
    assert t["countries"] == {"US", "CA"}
    t = rules.text_rules(["Our team spans 30 countries including Germany and Brazil."])
    assert t["countries"] == set()
    t = rules.text_rules(["We are not able to sponsor visas at this time."])
    assert t["visa"] == "no_sponsorship"
    t = rules.text_rules(["This is a hybrid role, 3 days a week in our NYC office."])
    assert t["mode"] == "hybrid"


def test_evidence_drops_eeo_boilerplate():
    text = "We are an equal opportunity employer and value diversity in all locations.\nThis role is remote in Canada."
    ev = location_evidence(text)
    assert ev == ["This role is remote in Canada."]


def posting(**kw):
    p = {"id": "t:1", "source": "ashby", "board": "x", "company": "x", "title": "Engineer", "url": "",
         "ats_location": "Remote", "ats_locations": ["Remote"], "workplace_type": "remote",
         "ats_country": None, "description": "", "posted_at": None, "valid_through": None, "jsonld": None}
    p.update(kw)
    return p


def test_says_remote_actually_us_only_rules_only():
    p = posting(description="About us.\nThis position is open to candidates based in the United States only.")
    ex = Extractor(use_llm=False)
    out = ex.run(p)
    assert out["countries"] == ["US"] and out["scope"] == "restricted"
    c = detect(p, out)
    assert c["conflict"] and c["kinds"] == ["says_open_but_region_locked"]


def test_bare_remote_no_text_is_unspecified_not_conflict():
    p = posting(description="Build things with us.")
    out = Extractor(use_llm=False).run(p)
    assert out["scope"] == "unspecified"
    assert not detect(p, out)["conflict"]


def test_merge_keeps_structured_restriction_over_llm_worldwide():
    p = posting(ats_location="Remote - US", ats_locations=["Remote - US"])
    cl = rules.claims(p, [])
    m = merge({}, {"work_mode": "remote", "scope": "worldwide", "countries": set(), "regions": set(),
                   "tz_bands": set()}, cl)
    assert m["scope"] == "restricted" and m["countries"] == ["US"]


def test_stale_flags():
    now = datetime(2026, 12, 25, tzinfo=timezone.utc)
    p = posting(valid_through="2026-11-09", posted_at="2026-08-11T00:00:00+00:00")
    f = static_flags(p, now)
    assert "valid_through_passed" in f and "posted_over_60_days_ago" in f


def test_no_split_inside_parentheses_and_worldwide_list():
    from remote_truth.rules import parse_location, split_locations
    assert split_locations(["REMOTE (Worldwide: US / Canada / Europe)"]) == ["REMOTE (Worldwide: US / Canada / Europe)"]
    loc = parse_location("REMOTE (Worldwide: US / Canada / Europe)")
    assert loc["worldwide"] and not loc["countries"] and not loc["regions"]
    assert split_locations(["NYC / Remote (US)"]) == ["NYC", "Remote (US)"]
