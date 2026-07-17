from services.generator_quality import build_quality_report


KEYWORDS = [
    {
        "keyword_name": "Open Login Page",
        "arguments": [],
        "argument_count": 0,
        "source": "web_keywords.resource",
    },
    {
        "keyword_name": "Submit Login Credentials",
        "arguments": ["${username}", "${password}"],
        "argument_count": 2,
        "source": "web_keywords.resource",
    },
]


def test_quality_report_passes_known_keywords():
    script = """*** Settings ***
Documentation    Demo

*** Test Cases ***
Login
    [Documentation]    Source item 1
    [Tags]    source_id_1
    Open Login Page
    Submit Login Credentials    user    password
"""
    report = build_quality_report(
        script,
        KEYWORDS,
        expected_test_count=1,
        test_items=[{"id": 1}],
    )

    assert report.status == "pass"
    assert report.valid is True
    assert report.missing_keywords == []
    assert report.score == 100


def test_quality_report_flags_missing_keyword():
    script = """*** Settings ***
Documentation    Demo

*** Test Cases ***
Login
    [Documentation]    Source item 1
    [Tags]    source_id_1
    Open Login Page
    Invented Project Keyword
"""
    report = build_quality_report(
        script,
        KEYWORDS,
        expected_test_count=1,
        test_items=[{"id": 1}],
    )

    assert report.status == "fail"
    assert report.valid is False
    assert "Invented Project Keyword" in report.missing_keywords
    assert report.score < 100
