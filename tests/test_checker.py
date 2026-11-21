import pytest

from gguf_gate import NeedMoreData, check
from gguf_gate.crafted import all_cases, invalid_cases, valid_cases


@pytest.mark.parametrize("name,data,rule,note", valid_cases(), ids=lambda c: c if isinstance(c, str) and c.startswith("ok-") else "")
def test_valid_files_are_accepted(name, data, rule, note):
    report = check(data)
    assert report.accepted, [(v.rule, v.message) for v in report.violations]


@pytest.mark.parametrize("name,data,rule,note", invalid_cases(), ids=lambda c: c if isinstance(c, str) and c.startswith("bad-") else "")
def test_invalid_files_break_exactly_the_expected_rule(name, data, rule, note):
    assert check(data).rules == [rule]


def test_case_names_are_unique():
    names = [c[0] for c in all_cases()]
    assert len(names) == len(set(names))


@pytest.mark.parametrize("name,data,rule,note", all_cases(), ids=lambda c: c if isinstance(c, str) and c[:3] in ("ok-", "bad") else "")
def test_any_prefix_gives_the_same_verdict_or_asks_for_more(name, data, rule, note):
    """Feeding a prefix plus the true file size must never change the answer."""
    full = check(data).rules
    for cut in range(len(data)):
        try:
            assert check(data[:cut], file_size=len(data)).rules == full
        except NeedMoreData as e:
            assert cut < e.needed <= len(data)
