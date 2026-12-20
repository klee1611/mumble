from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from mumble.structure import _said, count_words, resolve_when

TZ = ZoneInfo("America/Toronto")
# Saturday, Oct 24 2026, 5:18 AM in Toronto
RECORDED = datetime(2026, 10, 24, 5, 18, tzinfo=TZ)


def local(dt):
    return dt.astimezone(TZ).replace(tzinfo=None)


@pytest.mark.parametrize("phrase, transcript, expected", [
    ("明天早上", "明天早上打電話給媽媽", datetime(2026, 10, 25, 9, 0)),
    ("下週二", "下週二要交報告", datetime(2026, 10, 27, 9, 0)),
    ("星期四晚上六點", "星期四晚上六點在圖書館聚會", datetime(2026, 10, 29, 18, 0)),
    ("後天", "後天下班後去拿衣服", datetime(2026, 10, 26, 18, 0)),   # part of day said right after
    ("下午三點", "下午三點開會", datetime(2026, 10, 24, 15, 0)),
    ("三點半", "三點半接小孩", datetime(2026, 10, 24, 15, 30)),       # a bare 3:30 means the afternoon
    ("10月30日", "10月30日繳房租", datetime(2026, 10, 30, 9, 0)),
    ("十月三十日", "十月三十日繳房租", datetime(2026, 10, 30, 9, 0)),
    ("週六前", "週六前買好禮物", datetime(2026, 10, 24, 9, 0)),       # "before Saturday": that day
    ("明天下午3点", "明天下午3点去牙医", datetime(2026, 10, 25, 15, 0)),  # Simplified
    ("下周二", "下周二交报告", datetime(2026, 10, 27, 9, 0)),
    ("今晚", "今晚記得倒垃圾", datetime(2026, 10, 24, 20, 0)),
])
def test_chinese(phrase, transcript, expected):
    assert local(resolve_when(phrase, transcript, RECORDED, "zh")) == expected


@pytest.mark.parametrize("phrase, transcript, expected", [
    ("jeudi à 18h", "rencontre jeudi à 18h à la bibliothèque", datetime(2026, 10, 29, 18, 0)),
    ("mardi à 10h", "dentiste mardi à 10h", datetime(2026, 10, 27, 10, 0)),
    ("demain matin", "appeler maman demain matin", datetime(2026, 10, 25, 9, 0)),
    ("avant samedi", "acheter le cadeau avant samedi", datetime(2026, 10, 24, 9, 0)),
    ("le 30 octobre", "payer le loyer le 30 octobre", datetime(2026, 10, 30, 9, 0)),
    ("lundi prochain", "commencer lundi prochain", datetime(2026, 10, 26, 9, 0)),
    ("ce soir", "sortir les poubelles ce soir", datetime(2026, 10, 24, 19, 0)),
    ("après-demain", "réserver le garage après-demain", datetime(2026, 10, 26, 9, 0)),
    ("demain à 6 heures du soir", "souper demain à 6 heures du soir", datetime(2026, 10, 25, 18, 0)),
    ("vendredi 15h30", "coiffeur vendredi 15h30", datetime(2026, 10, 30, 15, 30)),
])
def test_french(phrase, transcript, expected):
    assert local(resolve_when(phrase, transcript, RECORDED, "fr")) == expected


# 十二點 after a night or early-morning word is midnight, not noon. With no day
# it is the next midnight; 晚上/半夜/今晚... end the day they name (明天晚上十二點
# is the midnight after tomorrow evening), while 凌晨 starts it.
@pytest.mark.parametrize("phrase, expected", [
    ("晚上十二點", datetime(2026, 10, 25, 0, 0)),
    ("凌晨十二點", datetime(2026, 10, 25, 0, 0)),
    ("半夜十二點", datetime(2026, 10, 25, 0, 0)),
    ("夜裡十二點", datetime(2026, 10, 25, 0, 0)),
    ("晚上十二點半", datetime(2026, 10, 25, 0, 30)),
    ("今晚十二點", datetime(2026, 10, 25, 0, 0)),
    ("明天晚上十二點", datetime(2026, 10, 26, 0, 0)),
    ("明天凌晨十二點", datetime(2026, 10, 25, 0, 0)),
    ("星期一晚上十二點", datetime(2026, 10, 27, 0, 0)),
    ("夜里十二点", datetime(2026, 10, 25, 0, 0)),               # Simplified
    ("晚上十二点", datetime(2026, 10, 25, 0, 0)),
    ("晚上十二点半", datetime(2026, 10, 25, 0, 30)),
    ("半夜12点", datetime(2026, 10, 25, 0, 0)),
    ("中午十二點", datetime(2026, 10, 24, 12, 0)),              # noon stays noon
    ("中午十二点", datetime(2026, 10, 24, 12, 0)),
    ("十二點", datetime(2026, 10, 24, 12, 0)),                  # bare: unchanged
    ("晚上六點", datetime(2026, 10, 24, 18, 0)),
])
def test_chinese_midnight(phrase, expected):
    assert local(resolve_when(phrase, f"{phrase}提醒我", RECORDED, "zh")) == expected


# An explicit month word gives that month's day, even if it is already past.
@pytest.mark.parametrize("recorded, phrase, expected", [
    (datetime(2026, 10, 1, 9, 0), "下個月三號", datetime(2026, 11, 3, 9, 0)),
    (datetime(2026, 10, 1, 9, 0), "下个月三号", datetime(2026, 11, 3, 9, 0)),
    (datetime(2026, 10, 1, 9, 0), "下個月的十五號下午三點", datetime(2026, 11, 15, 15, 0)),
    (datetime(2026, 12, 20, 9, 0), "下個月五號", datetime(2027, 1, 5, 9, 0)),    # into next year
    (datetime(2026, 10, 20, 9, 0), "這個月三號", datetime(2026, 10, 3, 9, 0)),   # not rolled to Nov
    (datetime(2026, 10, 20, 9, 0), "这个月二十五号", datetime(2026, 10, 25, 9, 0)),
    (datetime(2026, 10, 20, 9, 0), "本月三十一號", datetime(2026, 10, 31, 9, 0)),
    (datetime(2026, 10, 20, 9, 0), "上個月三號", datetime(2026, 9, 3, 9, 0)),
    (datetime(2027, 1, 10, 9, 0), "上个月二十号", datetime(2026, 12, 20, 9, 0)),  # into last year
    (datetime(2026, 10, 1, 9, 0), "三號", datetime(2026, 10, 3, 9, 0)),           # unchanged
    (datetime(2026, 10, 20, 9, 0), "三號", datetime(2026, 11, 3, 9, 0)),
])
def test_chinese_relative_month(recorded, phrase, expected):
    got = resolve_when(phrase, f"{phrase}繳費", recorded.replace(tzinfo=TZ), "zh")
    assert local(got) == expected


# A day the month does not have, or a month word with no day: no date at all.
@pytest.mark.parametrize("recorded, phrase", [
    (datetime(2027, 1, 15, 9, 0), "下個月三十號"),        # February 2027
    (datetime(2027, 1, 15, 9, 0), "下个月三十号下午三点"),  # not today at 15:00 either
    (datetime(2026, 10, 1, 9, 0), "二月三十號"),
    (datetime(2026, 10, 1, 9, 0), "這個月三十二號"),
    (datetime(2026, 10, 1, 9, 0), "下個月"),
    (datetime(2026, 10, 1, 9, 0), "上个月"),
])
def test_chinese_impossible_date_is_dropped(recorded, phrase):
    assert resolve_when(phrase, f"{phrase}繳費", recorded.replace(tzinfo=TZ), "zh") is None


def test_chinese_phrase_never_said_is_dropped():
    assert resolve_when("星期一下午三點", "記得打電話給牙醫", RECORDED, "zh") is None


def test_codes_are_not_times_in_any_language():
    assert resolve_when("4471", "大門密碼是4471", RECORDED, "zh") is None
    assert resolve_when("4471", "le code de la porte est 4471", RECORDED, "fr") is None


def test_chinese_said_ignores_spaces_and_punctuation():
    assert _said("明天 早上", "嗯，明天早上，打給媽媽")


def test_word_count_counts_chinese_characters():
    assert count_words("明天早上打電話給媽媽") == 10
    assert count_words("hello world 42") == 3
    assert count_words("買 milk 兩瓶") == 4


def test_english_is_unchanged():
    t = "I have a meeting with Priya on Tuesday at 10am about the hackathon."
    assert local(resolve_when("Tuesday at 10am", t, RECORDED)) == datetime(2026, 10, 27, 10, 0)
