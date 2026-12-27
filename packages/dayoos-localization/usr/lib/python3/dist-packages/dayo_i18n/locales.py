"""Language registry + regional formatting (Phase 24, §3/§10).

CLDR-subset data for the supported locale set: date/time
patterns, month/weekday names, number grouping (western
and Indian lakh/crore), currency symbols/patterns, week
start, measurement preference, numbering-system digits,
and per-language plural categories. This is formatting
data, not translation claims: coverage is computed from
catalogs separately (catalog.coverage).
"""

import datetime as _dt

# ------------------------------------------------------------------ #
# Language registry: code -> metadata

# plural groups: "one_other" (en-style), "other_only",
# "french" (fr), "slavic" (ru), "arabic" (ar), "hebrew" (he)
LANGUAGES = {
    "en": ("English", "ltr", ["Latn"], "US", "one_other"),
    "fil": ("Filipino", "ltr", ["Latn"], "PH", "one_other"),
    "es": ("Español", "ltr", ["Latn"], "ES", "one_other"),
    "fr": ("Français", "ltr", ["Latn"], "FR", "french"),
    "de": ("Deutsch", "ltr", ["Latn"], "DE", "one_other"),
    "ja": ("日本語", "ltr", ["Jpan"], "JP", "other_only"),
    "ko": ("한국어", "ltr", ["Kore"], "KR", "other_only"),
    "zh": ("简体中文", "ltr", ["Hans"], "CN", "other_only"),
    "ar": ("العربية", "rtl", ["Arab"], "EG", "arabic"),
    "pt": ("Português", "ltr", ["Latn"], "BR", "one_other"),
    "hi": ("हिन्दी", "ltr", ["Deva"], "IN", "one_other"),
    "id": ("Bahasa Indonesia", "ltr", ["Latn"], "ID",
           "other_only"),
    "nl": ("Nederlands", "ltr", ["Latn"], "NL", "one_other"),
    "ru": ("Русский", "ltr", ["Cyrl"], "RU", "slavic"),
    "th": ("ไทย", "ltr", ["Thai"], "TH", "other_only"),
    "vi": ("Tiếng Việt", "ltr", ["Latn"], "VN", "other_only"),
    "he": ("עברית", "rtl", ["Hebr"], "IL", "hebrew"),
}


def language_info(code):
    base = str(code).split("_")[0].split("-")[0]
    info = LANGUAGES.get(base)
    if info is None:
        return {"code": base, "endonym": base,
                "english_name": base, "direction": "ltr",
                "scripts": [], "default_region": "",
                "plural_group": "one_other",
                "known": False}
    endonym, direction, scripts, region, group = info
    return {"code": base, "endonym": endonym,
            "english_name": _ENGLISH_NAMES.get(base, base),
            "direction": direction, "scripts": scripts,
            "default_region": region, "plural_group": group,
            "known": True}


_ENGLISH_NAMES = {
    "en": "English", "fil": "Filipino", "es": "Spanish",
    "fr": "French", "de": "German", "ja": "Japanese",
    "ko": "Korean", "zh": "Chinese (Simplified)",
    "ar": "Arabic", "pt": "Portuguese", "hi": "Hindi",
    "id": "Indonesian", "nl": "Dutch", "ru": "Russian",
    "th": "Thai", "vi": "Vietnamese", "he": "Hebrew",
}


# PO msgstr[] order per plural group (contributor contract):
PLURAL_ORDERS = {
    "one_other": ["one", "other"],
    "other_only": ["other"],
    "french": ["one", "many", "other"],
    "slavic": ["one", "few", "many", "other"],
    "arabic": ["zero", "one", "two", "few", "many", "other"],
    "hebrew": ["one", "two", "many", "other"],
}


def plural_index(lang_code, category):
    group = language_info(lang_code)["plural_group"]
    order = PLURAL_ORDERS.get(group, ["one", "other"])
    return order.index(category) if category in order else 0


def plural_category(lang_code, n):
    """CLDR plural category for integer-ish n (subset)."""
    group = language_info(lang_code)["plural_group"]
    value = abs(n)
    is_int = float(value).is_integer()
    ivalue = int(value)
    if group == "other_only":
        return "other"
    if group == "one_other":
        return "one" if (is_int and ivalue == 1) else "other"
    if group == "french":
        if is_int and ivalue in (0, 1):
            return "one"
        if is_int and ivalue != 0 and ivalue % 1000000 == 0:
            return "many"
        return "other"
    if group == "slavic":
        if not is_int:
            return "other"
        mod10, mod100 = ivalue % 10, ivalue % 100
        if mod10 == 1 and mod100 != 11:
            return "one"
        if 2 <= mod10 <= 4 and not (12 <= mod100 <= 14):
            return "few"
        if mod10 == 0 or 5 <= mod100 <= 19:
            return "many"
        return "other"
    if group == "arabic":
        if not is_int:
            return "other"
        if ivalue == 0:
            return "zero"
        if ivalue == 1:
            return "one"
        if ivalue == 2:
            return "two"
        mod100 = ivalue % 100
        if 3 <= mod100 <= 10:
            return "few"
        if 11 <= mod100 <= 99:
            return "many"
        return "other"
    if group == "hebrew":
        if not is_int:
            return "other"
        if ivalue == 1:
            return "one"
        if ivalue == 2:
            return "two"
        if ivalue > 10 and ivalue % 10 == 0:
            return "many"
        return "other"
    return "other"


# ------------------------------------------------------------------ #
# Regional format data (CLDR subset)

_MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
              "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_MONTHS_FULL_EN = ["January", "February", "March", "April",
                   "May", "June", "July", "August",
                   "September", "October", "November",
                   "December"]
_WEEKDAYS_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat",
                "Sun"]
_WEEKDAYS_FULL_EN = ["Monday", "Tuesday", "Wednesday",
                     "Thursday", "Friday", "Saturday",
                     "Sunday"]

# tag: dict(date pattern, time24, months, months_full,
# weekdays, weekdays_full, group sep, decimal sep,
# indian grouping?, currency (code, symbol, digits,
# prefix-pattern), week_start, measurement, digits,
# buddhist year?)
def _loc(date="yyyy-MM-dd", time24=False, group=",",
         decimal=".", currency=("USD", "$", 2, True),
         week_start="monday", measurement="metric",
         digits="latn", buddhist=False, months=None,
         months_full=None, weekdays=None, weekdays_full=None,
         am="AM", pm="PM"):
    return {"date": date, "time24": time24,
            "group": group, "decimal": decimal,
            "currency": currency, "week_start": week_start,
            "measurement": measurement, "digits": digits,
            "buddhist": buddhist,
            "months": months or _MONTHS_EN,
            "months_full": months_full or _MONTHS_FULL_EN,
            "weekdays": weekdays or _WEEKDAYS_EN,
            "weekdays_full": weekdays_full or _WEEKDAYS_FULL_EN,
            "am": am, "pm": pm}


_MONTHS_ES = ["ene", "feb", "mar", "abr", "may", "jun",
              "jul", "ago", "sept", "oct", "nov", "dic"]
_MONTHS_ES_F = ["enero", "febrero", "marzo", "abril",
                "mayo", "junio", "julio", "agosto",
                "septiembre", "octubre", "noviembre",
                "diciembre"]
_WD_ES = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
_WD_ES_F = ["lunes", "martes", "miércoles", "jueves",
            "viernes", "sábado", "domingo"]
_MONTHS_DE = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun",
              "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]
_MONTHS_DE_F = ["Januar", "Februar", "März", "April",
                "Mai", "Juni", "Juli", "August",
                "September", "Oktober", "November",
                "Dezember"]
_MONTHS_FR = ["janv.", "févr.", "mars", "avr.", "mai",
              "juin", "juil.", "août", "sept.", "oct.",
              "nov.", "déc."]
_MONTHS_PT = ["jan", "fev", "mar", "abr", "mai", "jun",
              "jul", "ago", "set", "out", "nov", "dez"]
_MONTHS_NL = ["jan", "feb", "mrt", "apr", "mei", "jun",
              "jul", "aug", "sep", "okt", "nov", "dec"]
_MONTHS_ID = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
              "Jul", "Agt", "Sep", "Okt", "Nov", "Des"]
_MONTHS_VI = ["thg 1", "thg 2", "thg 3", "thg 4", "thg 5",
              "thg 6", "thg 7", "thg 8", "thg 9", "thg 10",
              "thg 11", "thg 12"]
_MONTHS_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو",
              "يونيو", "يوليو", "أغسطس", "سبتمبر",
              "أكتوبر", "نوفمبر", "ديسمبر"]
_MONTHS_HI = ["जन", "फ़र", "मार्च", "अप्रै", "मई", "जून",
              "जुला", "अग", "सित", "अक्टू", "नव", "दिस"]
_MONTHS_RU = ["янв", "февр", "мар", "апр", "мая", "июн",
              "июл", "авг", "сент", "окт", "нояб", "дек"]
_MONTHS_HE = ["ינו׳", "פבר׳", "מרץ", "אפר׳", "מאי", "יונ׳",
              "יול׳", "אוג׳", "ספט׳", "אוק׳", "נוב׳", "דצמ׳"]
_MONTHS_JA = ["1月", "2月", "3月", "4月", "5月", "6月", "7月",
              "8月", "9月", "10月", "11月", "12月"]
_WD_JA = ["月", "火", "水", "木", "金", "土", "日"]
_MONTHS_KO = ["1월", "2월", "3월", "4월", "5월", "6월",
              "7월", "8월", "9월", "10월", "11월", "12월"]
_MONTHS_ZH = ["1月", "2月", "3月", "4月", "5月", "6月", "7月",
              "8月", "9月", "10月", "11月", "12月"]
_MONTHS_TH = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.",
              "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.",
              "พ.ย.", "ธ.ค."]

LOCALES = {
    "en_US": _loc(date="MM/dd/yyyy", time24=False,
                  currency=("USD", "$", 2, True),
                  week_start="sunday",
                  measurement="imperial"),
    "en_PH": _loc(date="MM/dd/yyyy", time24=False,
                  currency=("PHP", "₱", 2, True),
                  week_start="sunday"),
    "en_GB": _loc(date="dd/MM/yyyy", time24=True,
                  currency=("GBP", "£", 2, True)),
    "fil_PH": _loc(date="MM/dd/yyyy", time24=False,
                   currency=("PHP", "₱", 2, True),
                   week_start="sunday",
                   months=_MONTHS_EN,
                   weekdays=["Lun", "Mar", "Miy", "Huw",
                             "Biy", "Sab", "Lin"]),
    "es_ES": _loc(date="dd/MM/yyyy", time24=True,
                  group=".", decimal=",",
                  currency=("EUR", "€", 2, False),
                  months=_MONTHS_ES,
                  months_full=_MONTHS_ES_F,
                  weekdays=_WD_ES, weekdays_full=_WD_ES_F,
                  am="a. m.", pm="p. m."),
    "es_MX": _loc(date="dd/MM/yyyy", time24=False,
                  currency=("MXN", "$", 2, True),
                  months=_MONTHS_ES,
                  months_full=_MONTHS_ES_F,
                  weekdays=_WD_ES, weekdays_full=_WD_ES_F,
                  am="a. m.", pm="p. m."),
    "de_DE": _loc(date="dd.MM.yyyy", time24=True,
                  group=".", decimal=",",
                  currency=("EUR", "€", 2, False),
                  months=_MONTHS_DE,
                  months_full=_MONTHS_DE_F),
    "fr_FR": _loc(date="dd/MM/yyyy", time24=True,
                  group=" ", decimal=",",
                  currency=("EUR", "€", 2, False),
                  months=_MONTHS_FR),
    "ja_JP": _loc(date="yyyy/MM/dd", time24=True,
                  currency=("JPY", "¥", 0, True),
                  months=_MONTHS_JA, weekdays=_WD_JA),
    "ko_KR": _loc(date="yyyy. MM. dd.", time24=True,
                  currency=("KRW", "₩", 0, True),
                  months=_MONTHS_KO),
    "zh_CN": _loc(date="yyyy年M月d日", time24=True,
                  currency=("CNY", "¥", 2, True),
                  months=_MONTHS_ZH),
    "zh_TW": _loc(date="yyyy年M月d日", time24=False,
                  currency=("TWD", "NT$", 2, True),
                  months=_MONTHS_ZH),
    "ar_EG": _loc(date="dd/MM/yyyy", time24=False,
                  group="٬", decimal="٫",
                  currency=("EGP", "E£", 2, False),
                  digits="arab", months=_MONTHS_AR,
                  am="ص", pm="م"),
    "ar_SA": _loc(date="dd/MM/yyyy", time24=False,
                  currency=("SAR", "ر.س", 2, False),
                  digits="arab", months=_MONTHS_AR,
                  am="ص", pm="م"),
    "pt_BR": _loc(date="dd/MM/yyyy", time24=False,
                  group=".", decimal=",",
                  currency=("BRL", "R$", 2, True),
                  months=_MONTHS_PT, am="AM", pm="PM"),
    "hi_IN": _loc(date="dd-MM-yyyy", time24=False,
                  currency=("INR", "₹", 2, True),
                  months=_MONTHS_HI, am="पूर्वाह्न",
                  pm="अपराह्न"),
    "id_ID": _loc(date="dd/MM/yyyy", time24=False,
                  group=".", decimal=",",
                  currency=("IDR", "Rp", 0, True),
                  months=_MONTHS_ID),
    "nl_NL": _loc(date="dd-MM-yyyy", time24=True,
                  group=" ", decimal=",",
                  currency=("EUR", "€", 2, False),
                  months=_MONTHS_NL),
    "ru_RU": _loc(date="dd.MM.yyyy", time24=True,
                  group=" ", decimal=",",
                  currency=("RUB", "₽", 2, False),
                  months=_MONTHS_RU, am="AM", pm="PM"),
    "th_TH": _loc(date="dd/MM/yyyy", time24=False,
                  currency=("THB", "฿", 2, True),
                  digits="latn", buddhist=True,
                  months=_MONTHS_TH),
    "vi_VN": _loc(date="dd/MM/yyyy", time24=False,
                  group=".", decimal=",",
                  currency=("VND", "₫", 0, False),
                  months=_MONTHS_VI),
    "he_IL": _loc(date="dd/MM/yyyy", time24=False,
                  currency=("ILS", "₪", 2, False),
                  months=_MONTHS_HE, am="AM", pm="PM"),
}

_ARAB_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def resolve_locale(tag):
    """fil_PH -> fil_PH; fil -> fil_PH; xx -> en_US data."""
    if not tag:
        return "en_US", LOCALES["en_US"]
    normalized = str(tag).replace("-", "_")
    if normalized in LOCALES:
        return normalized, LOCALES[normalized]
    lang, _, region = normalized.partition("_")
    if region:
        candidate = f"{lang}_{region.upper()}"
        if candidate in LOCALES:
            return candidate, LOCALES[candidate]
    info = language_info(lang)
    if info["default_region"]:
        candidate = f"{lang}_{info['default_region']}"
        if candidate in LOCALES:
            return candidate, LOCALES[candidate]
    return "en_US", LOCALES["en_US"]


def _localize_digits(text, digits):
    if digits == "arab":
        return text.translate(_ARAB_DIGITS)
    return text


def _group_digits(int_part, locale_data, tag):
    group_sep = locale_data["group"]
    if tag == "hi_IN":
        # Indian grouping: last 3, then pairs.
        if len(int_part) <= 3:
            return int_part
        head, tail = int_part[:-3], int_part[-3:]
        pairs = []
        while len(head) > 2:
            pairs.append(head[-2:])
            head = head[:-2]
        if head:
            pairs.append(head)
        return group_sep.join(reversed(pairs)) + group_sep + tail
    chunks = []
    while len(int_part) > 3:
        chunks.append(int_part[-3:])
        int_part = int_part[:-3]
    chunks.append(int_part)
    return group_sep.join(reversed(chunks))


def format_number(value, locale_tag="en_US", decimals=None,
                  digits=None):
    _resolved, data = resolve_locale(locale_tag)
    digits = digits or data["digits"]
    sign = "-" if value < 0 else ""
    magnitude = abs(value)
    if decimals is None:
        text = ("%f" % magnitude).rstrip("0").rstrip(".")
        if "." in text:
            int_part, frac_part = text.split(".")
        else:
            int_part, frac_part = text, ""
    else:
        text = f"{magnitude:.{decimals}f}"
        if "." in text:
            int_part, frac_part = text.split(".")
        else:
            int_part, frac_part = text, ""
    grouped = _group_digits(int_part, data, _resolved)
    result = sign + grouped
    if frac_part:
        result += data["decimal"] + frac_part
    return _localize_digits(result, digits)


def format_currency(amount, locale_tag="en_US", code=None,
                    digits=None):
    _resolved, data = resolve_locale(locale_tag)
    digits = digits or data["digits"]
    cur_code, symbol, cur_digits, prefix = data["currency"]
    if code and code != cur_code:
        symbol = code
        cur_digits = data["currency"][2]
    sign = "-" if amount < 0 else ""
    number = format_number(abs(amount), _resolved,
                           decimals=cur_digits,
                           digits=digits)
    if prefix:
        body = f"{symbol}{number}"
    else:
        body = f"{number} {symbol}"
    return sign + body


_DATE_TOKEN_RE = None


def format_date(value, locale_tag="en_US", pattern=None,
                digits=None):
    global _DATE_TOKEN_RE
    if _DATE_TOKEN_RE is None:
        import re as _re
        _DATE_TOKEN_RE = _re.compile(
            "yyyy|MMMM|MMM|yy|MM|dd|EEEE|EEE|M|d")
    _resolved, data = resolve_locale(locale_tag)
    digits = digits or data["digits"]
    pattern = pattern or data["date"]
    year = value.year + (543 if data["buddhist"] else 0)
    table = {
        "yyyy": f"{year:04d}",
        "yy": f"{year % 100:02d}",
        "MMMM": data["months_full"][value.month - 1],
        "MMM": data["months"][value.month - 1],
        "MM": f"{value.month:02d}",
        "M": str(value.month),
        "dd": f"{value.day:02d}",
        "d": str(value.day),
        "EEEE": data["weekdays_full"][value.weekday()],
        "EEE": data["weekdays"][value.weekday()],
    }
    result = _DATE_TOKEN_RE.sub(
        lambda m: table[m.group(0)], pattern)
    return _localize_digits(result, digits)


def format_time(value, locale_tag="en_US", force24=None,
                digits=None, with_seconds=False):
    _resolved, data = resolve_locale(locale_tag)
    digits = digits or data["digits"]
    use24 = data["time24"] if force24 is None else force24
    hour = value.hour
    suffix = ""
    if not use24:
        suffix = " " + (data["am"] if hour < 12 else data["pm"])
        hour = hour % 12 or 12
    text = f"{hour:02d}:{value.minute:02d}"
    if with_seconds:
        text += f":{value.second:02d}"
    return _localize_digits(text + suffix, digits)


def format_datetime(value, locale_tag="en_US", **kw):
    return (format_date(value, locale_tag) + " "
            + format_time(value, locale_tag, **kw))


def week_start(locale_tag="en_US"):
    _r, data = resolve_locale(locale_tag)
    return data["week_start"]


def measurement_system(locale_tag="en_US"):
    _r, data = resolve_locale(locale_tag)
    return data["measurement"]


def example_formats(locale_tag):
    """Live previews for the Center/docs (real 'now')."""
    now = _dt.datetime.now()
    resolved, _data = resolve_locale(locale_tag)
    return {
        "locale": resolved,
        "date": format_date(now, resolved),
        "time": format_time(now, resolved),
        "time24": format_time(now, resolved, force24=True),
        "number": format_number(1234567.89, resolved),
        "currency": format_currency(1234.5, resolved),
        "week_start": week_start(resolved),
        "measurement": measurement_system(resolved),
    }
