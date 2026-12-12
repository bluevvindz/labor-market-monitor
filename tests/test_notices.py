"""Audit 30 (Dec 2026): credits and licence text must travel with downloaded files, without breaking
the CSV/JSON contracts. These notices list what each source's terms ask for; they are not a claim that
any permission was granted."""
from lmm.export import ATLANTA_FED, BLS, EXPOSURE, INDEED, OEWS, notice_text


def test_public_domain_only_has_no_notice():
    assert notice_text(BLS) is None
    assert notice_text(OEWS) is None


def test_mit_notice_carries_full_licence_text():
    t = notice_text({**OEWS, "also": EXPOSURE})
    assert "MIT License" in t and "Copyright (c) 2024 OpenAI" in t
    assert "The above copyright notice and this permission notice shall be included" in t
    assert "github.com/openai/GPTs-are-GPTs" in t


def test_atlanta_fed_notice_has_credit_and_terms():
    t = notice_text(ATLANTA_FED)
    assert "Wage Growth Tracker: Federal Reserve Bank of Atlanta" in t
    assert "https://www.atlantafed.org/en/terms-of-use" in t
    assert "non-commercial" in t
    assert "permission" not in t.lower()  # never claims permission was obtained


def test_cc_by_notice_names_the_credit():
    t = notice_text({**BLS, "also": INDEED})
    assert "Job postings data: Indeed Hiring Lab" in t and "CC BY 4.0" in t
