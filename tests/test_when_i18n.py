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
