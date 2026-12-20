"""Chinese and French time phrases, turned into a day and a time.

dateparser is good at English but misses most everyday Chinese (明天早上,
下週二, 晚上六點) and misreads some French ("jeudi à 18h" came back as the
18th). So these two languages are parsed here, with small explicit rules.

parse() returns (day, hour, minute, day_given), or None if nothing in the
phrase is a time. hour is None when the phrase names a day but no time; the
caller picks one. Traditional and Simplified Chinese are both accepted.
"""

import re
from datetime import date, datetime, timedelta

CJK = re.compile(r"[㐀-鿿]")

# ---------- Chinese ----------

_DIGIT = {"零": 0, "〇": 0, "一": 1, "二": 2, "兩": 2, "两": 2, "三": 3, "四": 4,
          "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_NUM = r"[0-9０-９零〇一二兩两三四五六七八九十]+"
_FULLWIDTH = str.maketrans("０１２３４５６７８９：", "0123456789:")


def cn_number(s: str) -> int | None:
    """'6', '六', '十二', '二十五', '三十' -> int."""
    s = s.translate(_FULLWIDTH)
    if s.isdigit():
        return int(s)
    try:
        if "十" in s:
            tens, _, ones = s.partition("十")
            return (_DIGIT[tens] if tens else 1) * 10 + (_DIGIT[ones] if ones else 0)
        n = 0
        for ch in s:
            n = n * 10 + _DIGIT[ch]
        return n
    except KeyError:
        return None


_ZH_REL = [(r"大後天|大后天", 3), (r"後天|后天", 2), (r"明天|明日|明早|明晚", 1), (r"今天|今日|今晚|今早|今夜", 0)]
_ZH_WEEKDAY = re.compile(r"(下下|下個|下个|下|這個|这个|這|这|本)?(?:星期|週|周|禮拜|礼拜)([一二三四五六日天])")
_ZH_DAYNUM = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6}
# 10月30日, 三號, 下個月三號 (next month), 上個月 (last month), 這個月/本月 (this month)
_ZH_DATE = re.compile(rf"(?:(上|下|這|这|本)(?:個|个)?月的?|({_NUM})月)?({_NUM})[日號号]")
_ZH_MONTH_SHIFT = {"上": -1, "這": 0, "这": 0, "本": 0, "下": 1}
# (pattern, hour when no clock time is given, does a clock time here mean PM?)
_ZH_PART = [
    (r"凌晨", 5, False), (r"早上|上午|早晨|明早|今早|一早", 9, False), (r"中午", 12, True),
    (r"下午", 14, True), (r"傍晚|下班後|下班后", 18, True), (r"晚上|今晚|明晚|晚間|晚间|夜裡|夜里|今夜", 20, True),
]
# 十二點 after these words is midnight, not noon. 凌晨 starts the day it names;
# the others end it (明天晚上十二點 is the midnight after tomorrow evening).
_ZH_NIGHT = re.compile(r"凌晨|半夜|晚上|今晚|明晚|晚間|晚间|夜裡|夜里|今夜")
_ZH_CLOCK = re.compile(rf"({_NUM})\s*[點点時时](?:\s*(半|{_NUM})\s*分?)?|(\d{{1,2}})[:：](\d{{2}})")

# ---------- French ----------

_FR_REL = [(r"apr[eè]s[- ]demain", 2), (r"demain", 1),
           (r"aujourd[’']hui|ce soir|ce matin|cet apr[eè]s-midi|cette nuit", 0)]
_FR_DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_FR_WEEKDAY = re.compile(r"\b(" + "|".join(_FR_DAYS) + r")\b(\s+prochain)?")
_FR_MONTHS = ["janvier", "f[ée]vrier", "mars", "avril", "mai", "juin", "juillet",
              "ao[ûu]t", "septembre", "octobre", "novembre", "d[ée]cembre"]
_FR_DATE = re.compile(r"\b(1er|\d{1,2})\s+(" + "|".join(_FR_MONTHS) + r")\b")
_FR_PART = [
    (r"\bmatin\b|\bmatinée\b", 9, False), (r"\bmidi\b", 12, True), (r"apr[eè]s-midi", 14, True),
    (r"apr[eè]s le travail", 18, True), (r"\bsoir\b|\bsoirée\b", 19, True), (r"\bnuit\b", 21, True),
]
_FR_CLOCK = re.compile(r"\b(\d{1,2})\s*h\s*(\d{2})?\b|\b(\d{1,2})\s*heures?(?:\s*(\d{2}))?\b|\b(\d{1,2}):(\d{2})\b")


def _part(rules, text: str):
    for rx, hour, pm in rules:
        if re.search(rx, text):
            return hour, pm
    return None


def part_of_day_hour(text: str, lang: str) -> int | None:
    """The hour a part-of-day word implies ('晚上' -> 20, 'matin' -> 9), if any."""
    found = _part(_ZH_PART if lang == "zh" else _FR_PART, text.lower())
    return found[0] if found else None


def _next_weekday(base: date, wd: int, strictly_after: bool) -> date:
    ahead = (wd - base.weekday()) % 7
    if ahead == 0 and strictly_after:
        ahead = 7
    return base + timedelta(days=ahead)


def _month_day(base: date, month: int | None, day: int) -> date | None:
    """The next such date: '10月30日' this year or next; '3號' this month or next."""
    if month:
        for year in (base.year, base.year + 1):
            try:
                d = date(year, month, day)
            except ValueError:
                return None
            if d >= base:
                return d
        return None
    y, m = base.year, base.month
    for _ in range(2):
        try:
            if (d := date(y, m, day)) >= base:
                return d
        except ValueError:
            pass
        m = m % 12 + 1
        y += m == 1
    return None


def _shifted_month_day(base: date, months: int, day: int) -> date | None:
    """'下個月三號': that day of the month `months` away, or None if it has no such day."""
    m = base.month - 1 + months
    try:
        return date(base.year + m // 12, m % 12 + 1, day)
    except ValueError:
        return None


def _zh(text: str, base: datetime):
    today = base.date()
    text = re.sub(r"(之前|以前|前)$", "", text.strip())  # 週六前: the deadline is that day
    day = None
    for rx, n in _ZH_REL:
        if re.search(rx, text):
            day = today + timedelta(days=n)
            break
    if day is None and (m := _ZH_WEEKDAY.search(text)):
        prefix, wd = m.group(1) or "", _ZH_DAYNUM[m.group(2)]
        monday = today - timedelta(days=today.weekday())
        if prefix == "下下":
            day = monday + timedelta(days=14 + wd)
        elif prefix.startswith("下"):
            day = monday + timedelta(days=7 + wd)
        elif prefix:
            day = monday + timedelta(days=wd)
        else:
            day = _next_weekday(today, wd, strictly_after=False)
    if day is None and (m := _ZH_DATE.search(text)):
        dom = cn_number(m.group(3))
        if dom and m.group(1):
            day = _shifted_month_day(today, _ZH_MONTH_SHIFT[m.group(1)], dom)
        elif dom:
            day = _month_day(today, cn_number(m.group(2)) if m.group(2) else None, dom)
        if day is None:
            return None, None, None, None  # 二月三十號: no such day, so no guess at all

    part = _part(_ZH_PART, text)
    hour = minute = None
    if m := _ZH_CLOCK.search(text):
        if m.group(3):
            hour, minute = int(m.group(3)), int(m.group(4))
        else:
            hour = cn_number(m.group(1))
            minute = 30 if m.group(2) == "半" else (cn_number(m.group(2)) if m.group(2) else 0)
        if hour is None or minute is None or hour > 24 or minute > 59:
            hour = minute = None
        elif hour == 12 and (night := _ZH_NIGHT.search(text)):
            hour = 0  # 晚上十二點 is midnight
            if day is not None and night.group() != "凌晨":
                day += timedelta(days=1)
        elif part and part[1] and hour < 12:
            hour += 12  # 晚上六點 is 18:00
        elif not part and 1 <= hour <= 7:
            hour += 12  # a bare 六點 means the evening, like "at 6"
    return day, hour, minute, part


def _fr(text: str, base: datetime):
    today = base.date()
    text = re.sub(r"^(avant|d[’']ici|au plus tard)\s+", "", text.strip().lower())
    day = None
    for rx, n in _FR_REL:
        if re.search(rx, text):
            day = today + timedelta(days=n)
            break
    if day is None and (m := _FR_WEEKDAY.search(text)):
        day = _next_weekday(today, _FR_DAYS.index(m.group(1)), strictly_after=bool(m.group(2)))
    if day is None and (m := _FR_DATE.search(text)):
        month = next(i + 1 for i, rx in enumerate(_FR_MONTHS) if re.fullmatch(rx, m.group(2)))
        dom = 1 if m.group(1) == "1er" else int(m.group(1))
        day = _month_day(today, month, dom)

    part = _part(_FR_PART, text)
    hour = minute = None
    if m := _FR_CLOCK.search(text):
        h, mi = next((m.group(i), m.group(i + 1)) for i in (1, 3, 5) if m.group(i))
        hour, minute = int(h), int(mi or 0)
        if hour > 24 or minute > 59:
            hour = minute = None
        elif part and part[1] and hour < 12:
            hour += 12  # 6 heures du soir is 18:00; French otherwise says 18h
    elif re.search(r"\bmidi\b", text):
        hour, minute = 12, 0
    elif re.search(r"\bminuit\b", text):
        hour, minute = 0, 0
    return day, hour, minute, part


def parse(phrase: str, base: datetime, lang: str):
    """lang is 'zh' or 'fr'. base is the naive local time the memo was recorded."""
    day, hour, minute, part = (_zh if lang == "zh" else _fr)(phrase, base)
    if day is None and hour is None and part is None:
        return None
    day_given = day is not None
    if hour is None and part is not None:
        hour, minute = part[0], 0
    if day is None:
        day = base.date()
        # A time with no day ("晚上八點", "à 18h") means the next one of those.
        if hour is not None and datetime(day.year, day.month, day.day, hour % 24, minute or 0) < base:
            day += timedelta(days=1)
    return day, hour, minute or 0, day_given
