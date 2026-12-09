from datetime import time

import pytest

from guide import opening_hours as oh
from tests.fakes import MONDAY, SATURDAY


def t(s: str) -> time:
    return time.fromisoformat(s)


def test_24_7():
    assert oh.check("24/7", MONDAY, t("03:00"), t("04:00"))[0] is True


def test_day_off_overrides():
    hours = "Tu-Su 10:00-18:00; Mo off"
    assert oh.check(hours, MONDAY, t("11:00"), t("12:00"))[0] is False
    assert oh.check(hours, SATURDAY, t("11:00"), t("12:00"))[0] is True


def test_visit_must_fit_whole_window():
    assert oh.check("Mo-Su 10:00-18:00", SATURDAY, t("17:00"), t("18:30"))[0] is False


def test_no_days_means_every_day():
    assert oh.check("09:00-21:00", MONDAY, t("09:00"), t("21:00"))[0] is True


def test_split_hours():
    hours = "Mo-Fr 10:00-13:00,14:00-19:00"
    assert oh.check(hours, MONDAY, t("13:15"), t("13:45"))[0] is False
    assert oh.check(hours, MONDAY, t("14:00"), t("15:00"))[0] is True


def test_past_midnight():
    hours = "Mo-Su 18:00-02:00"
    assert oh.check(hours, SATURDAY, t("23:00"), t("01:00"))[0] is True
    # Sunday 01:00 is covered by Saturday's interval
    assert oh.parse(hours).is_open(SATURDAY.replace(day=20), t("00:30"), t("01:30"))


def test_wrapping_day_range():
    assert oh.check("Sa-Mo 10:00-12:00", MONDAY, t("10:00"), t("11:00"))[0] is True


@pytest.mark.parametrize("value", [None, "", "sunrise-sunset", "Jan-Mar 10:00-17:00"])
def test_unknown_is_none_not_guess(value):
    assert oh.check(value, MONDAY, t("10:00"), t("11:00"))[0] is None
