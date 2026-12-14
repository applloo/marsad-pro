# -*- coding: utf-8 -*-
"""🎬 ورشة يوتيوب (من نسخة 9.18).

الفكرة: موضوع اتثار ← نجمع فيديوهات القنوات المصرية والعربية عنه ← برومبت لجيميناي يلخص كل فيديو بالتفصيل
(واقعة / تصريح / رأي المذيع + المصادر اللي اتقالت) ← خريطة المواضيع والزوايا ← التأكد من المصادر ← أسلوب السكريبت.

مفيش أي تكلفة ذكاء اصطناعي من التطبيق: كل البرومبتات بتتنسخ وتتلزق في جيميناي (اشتراك صاحب التطبيق).
جمع الفيديوهات:
  • قنوات بعينها: من «خلاصة القناة» العامة في يوتيوب (مش محتاجة أي مفتاح) — آخر ~15 فيديو لكل قناة.
  • بحث عام في كل يوتيوب: محتاج YOUTUBE_API_KEY في Secrets (مجاني، حوالي 100 بحث في اليوم).
    من غيره: التطبيق بيفتحلك بحث يوتيوب جاهز، وتلزق اللينكات اللي عاجباك.
الملف ده مفيهوش Streamlit عشان يتختبر لوحده؛ الشاشة في app.py.
"""
import re
import uuid
from collections.abc import MutableMapping
from datetime import datetime, timedelta, timezone
from urllib.parse import quote_plus, urlparse, parse_qs
import xml.etree.ElementTree as ET

import requests

TIMEOUT = 12
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
      "Accept-Language": "ar,en;q=0.8"}
API = "https://www.googleapis.com/youtube/v3/"

# القنوات الافتراضية (تقدر تضيف وتشيل من الشاشة). اسم الحساب بيتأكد منه التطبيق أول مرة ويقولك لقاه ولا لأ.
DEFAULT_CHANNELS = [
    {"name": "القاهرة الإخبارية", "handle": "@AlQaheraNews", "country": "مصر", "group": "مصرية"},
    {"name": "اليوم السابع", "handle": "@youm7", "country": "مصر", "group": "مصرية"},
    {"name": "الجزيرة", "handle": "@aljazeera", "country": "قطر", "group": "عربية"},
    {"name": "الجزيرة مباشر", "handle": "@aljazeeramubasher", "country": "قطر", "group": "عربية"},
    {"name": "العربية", "handle": "@AlArabiya", "country": "السعودية", "group": "عربية"},
    {"name": "الحدث", "handle": "@AlHadath", "country": "السعودية", "group": "عربية"},
    {"name": "الشرق للأخبار", "handle": "@AsharqNews", "country": "السعودية", "group": "عربية"},
    {"name": "سكاي نيوز عربية", "handle": "@skynewsarabia", "country": "الإمارات", "group": "عربية"},
    {"name": "بي بي سي عربي", "handle": "@bbcnewsarabic", "country": "بريطانيا", "group": "دولية بالعربي"},
    {"name": "فرانس 24 عربي", "handle": "@France24_ar", "country": "فرنسا", "group": "دولية بالعربي"},
    {"name": "دويتشه فيله عربية", "handle": "@dwarabic", "country": "ألمانيا", "group": "دولية بالعربي"},
    {"name": "آر تي عربي", "handle": "@RTarabic", "country": "روسيا", "group": "دولية بالعربي"},
]

PERIODS = {"آخر 24 ساعة": 1, "آخر 3 أيام": 3, "آخر أسبوع": 7, "آخر أسبوعين": 14, "آخر شهر": 30}
# فلتر «تاريخ الرفع» في صفحة بحث يوتيوب نفسها
_YT_SP = {1: "EgIIAg%253D%253D", 3: "EgIIAw%253D%253D", 7: "EgIIAw%253D%253D", 14: "EgIIBA%253D%253D", 30: "EgIIBA%253D%253D"}

SCRIPT_STYLES = {
    "حكاية سياسية مبسطة": "احكي الموضوع كأنه حكاية فيها أبطال ودوافع وأحداث متتالية، بلغة القهوة البسيطة، من غير ما تخترع أي حاجة.",
    "تحليل هادي": "اشرح الموضوع خطوة بخطوة: إيه اللي حصل، ليه، مين المستفيد، وإيه اللي ممكن يحصل بعد كده، مع فصل الواقعة عن الرأي.",
    "الحقيقة ورا الكلام": "خد أهم الادعاءات اللي اتقالت في القنوات، وقول لكل واحد: اتأكدنا منه ولا لأ، ومصدره الأصلي قال إيه بالظبط.",
    "مقارنة القنوات": "قارن إزاي كل قناة غطّت الموضوع: بتركز على إيه، بتتجاهل إيه، وخطها ليه كده، من غير ما تنحاز.",
    "رد هادي على رواية معينة": "خد الرواية الأشهر اللي اتقالت ورد عليها بالمعلومات اللي اتأكدنا منها بس، بأدب ومن غير هجوم شخصي.",
    "ملخص سريع للي فاته الموضوع": "اختصر الموضوع للي ماتابعش: حصل إيه، ليه مهم، والناس مختلفة على إيه، في نقط واضحة.",
    "ما وراء الخبر (الطبقات الأربعة)": "ابدأ باللي اتقال رسمي، وبعدين التوقيت وليه دلوقتي، وبعدين اللي ما اتقالش، وبعدين مين المستفيد "
                                       "وإيه اللي ممكن يحصل بعده — كل حاجة بدليلها، والاستنتاج تقوله إنه استنتاج.",
}


class QuotaExceeded(Exception):
    """حصة المفتاح المجانية بتاعة النهاردة خلصت — نقلب على المفتاح اللي بعده"""


def _is_quota(resp):
    try:
        err = resp.json().get("error") or {}
        reasons = {e.get("reason") for e in err.get("errors") or []}
        return resp.status_code == 403 and bool(reasons & {"quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"})
    except Exception:
        return False


def with_keys(keys, fn, on_quota=None, diag=None):
    """بيجرب fn(key) بالمفاتيح بالترتيب. لو حصة مفتاح خلصت بيقلب على اللي بعده لوحده.
    keys: [(id, key, name)] — بيرجع (النتيجة، اسم المفتاح اللي اشتغل) أو (None, None) لو كلهم خلصوا"""
    diag = diag if diag is not None else []
    for kid, key, name in keys or []:
        try:
            return fn(key), name
        except QuotaExceeded:
            diag.append(f"🔑 حصة مفتاح «{name}» خلصت النهاردة، قلبت على اللي بعده")
            if on_quota:
                on_quota(kid)
    if keys:
        diag.append("🔑 كل المفاتيح خلصت حصة النهاردة. هترجع بكرة (الساعة 10 الصبح بتوقيت القاهرة تقريباً).")
    return None, None


# ───────── أدوات صغيرة ─────────

def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def video_id(text):
    """بيطلع رقم الفيديو من أي شكل لينك يوتيوب (watch / youtu.be / shorts / live / embed) أو من الرقم نفسه"""
    s = str(text or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", s):
        return s
    try:
        u = urlparse(s if "://" in s else "https://" + s)
    except Exception:
        return None
    host = (u.hostname or "").lower().replace("www.", "").replace("m.", "", 1)
    if host == "youtu.be":
        cand = u.path.strip("/").split("/")[0]
    elif host.endswith("youtube.com") or host.endswith("youtube-nocookie.com"):
        if u.path == "/watch":
            cand = (parse_qs(u.query).get("v") or [""])[0]
        else:
            m = re.match(r"^/(?:shorts|live|embed|v)/([A-Za-z0-9_-]{11})", u.path)
            cand = m.group(1) if m else ""
    else:
        return None
    return cand if re.fullmatch(r"[A-Za-z0-9_-]{11}", cand or "") else None


def links_from_text(text):
    """كل لينكات يوتيوب في نص ملزوق (من غير تكرار وبنفس الترتيب)"""
    out = []
    for tok in re.findall(r"(?:https?://)?(?:www\.|m\.)?(?:youtube\.com|youtu\.be)/\S+", str(text or "")):
        vid = video_id(tok.rstrip(").,،;"))
        if vid and vid not in out:
            out.append(vid)
    return out


def watch_url(vid):
    return f"https://www.youtube.com/watch?v={vid}"


def thumb_url(vid):
    return f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"


def norm_ar(s):
    """9.31: كل أشكال الحرف الواحد بتبقى شكل واحد: أ إ آ ٱ ← ا، ة ← ه، ى ← ي، ؤ ← و، ئ ← ي،
    والتشكيل والتطويل بيتشالوا، والأرقام الهندي (١٢٣) بتبقى 123"""
    s = str(s or "").lower()
    s = re.sub("[إأآٱ]", "ا", s)
    s = s.replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي").replace("ـ", "")
    s = s.replace("ی", "ي").replace("ک", "ك")
    s = s.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"))
    return re.sub("[ً-ْٰ]", "", s)


def split_terms(text):
    """الكلمات بتتفصل بالفاصلة (عربي أو إنجليزي) أو النقطة أو الشرطة المايلة أو سطر جديد —
    عشان لو الكتابة بالصوت حطت نقطة بدل الفاصلة، كل كلمة تتحسب لوحدها"""
    return [t.strip(" .-_|") for t in re.split(r"[,،;؛\n.|/]+", str(text or "")) if t.strip(" .-_|")]


# كلمات بتتقال بأكتر من شكل في عناوين الأخبار — لو كتبت واحدة منهم بندوّر على الباقيين كمان
SYNONYMS = [
    "ارتفاع رفع يرفع ترفع زياده زيادات زيادة يزيد تزيد غلاء تحريك صعود قفزه قفزة",
    "انخفاض خفض تخفيض تراجع هبوط نزول يتراجع تنخفض",
    "اسعار سعر الاسعار تسعير تسعيره",
    "البنزين بنزين الوقود وقود المحروقات محروقات السولار سولار",
    "الدولار دولار",
    "الجنيه جنيه العمله",
    "الكهرباء كهرباء",
    "الغاز غاز",
    "الدعم دعم",
    "الحكومه حكومه الحكومة",
    "صندوق النقد",
]
_SYN = {}
for _line in SYNONYMS:
    _grp = {norm_ar(w) for w in _line.split()}
    for _w in _grp:
        _SYN.setdefault(_w, set()).update(_grp)

_PREFIX = re.compile(r"^(?:و|ف|ب|ل|ك)?(?:ال)?")


def word_forms(word):
    """كل الأشكال اللي هندوّر بيها على الكلمة: من غير «ال»، ومن غير «و/ب/ل/ف/ك» في أولها، ومرادفاتها"""
    w = norm_ar(word).strip(" .,،-_|\"'«»()[]")
    if not w:
        return set()
    out = {w}
    bare = _PREFIX.sub("", w) if len(w) > 4 else w
    if len(bare) >= 3:
        out.add(bare)
    for x in list(out):
        out |= _SYN.get(x, set()) | _SYN.get("ال" + x, set())
    return {x for x in out if len(x) >= 2}


def term_forms(term):
    """كلمة البحث (ولو أكتر من كلمة) ← أشكال كل كلمة فيها"""
    return [word_forms(w) for w in norm_ar(term).split() if word_forms(w)]


def matches(text, terms, mode="any"):
    """الفيديو عن الموضوع لو عنوانه/وصفه فيه كلمة (أو كل الكلمات) من كلمات الموضوع.
    بيتسامح في الهمزات والتاء المربوطة والياء و«ال» وحروف الأول (و ب ل ف ك) والمرادفات المشهورة"""
    if not terms:
        return True
    t = norm_ar(text)

    def one(term):
        forms = term_forms(term)
        return bool(forms) and all(any(f in t for f in fs) for fs in forms)

    hits = [one(x) for x in terms]
    return all(hits) if mode == "all" else any(hits)


def iso_minutes(dur):
    """PT1H2M10S ← 62"""
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", str(dur or ""))
    if not m:
        return None
    d, h, mi, se = (int(x or 0) for x in m.groups())
    return round(d * 1440 + h * 60 + mi + se / 60)


def fmt_date(iso):
    try:
        dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=2)))
        return dt.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(iso or "")[:16]


def youtube_search_link(query, days):
    d = int(days or 7)
    # بحث يوتيوب نفسه فيه فلاتر جاهزة بس (النهاردة / الأسبوع / الشهر / السنة)، فبناخد أقرب فلتر أكبر من الفترة
    sp = _YT_SP.get(d) or ("EgIIAw%253D%253D" if d <= 7 else "EgIIBA%253D%253D" if d <= 31 else "EgIIBQ%253D%253D")
    return f"https://www.youtube.com/results?search_query={quote_plus(query)}" + (f"&sp={sp}" if sp else "")


def batches(items, size=5):
    return [items[i:i + size] for i in range(0, len(items), size)]


# ───────── جمع الفيديوهات ─────────

def resolve_channel(handle_or_url, api_key=None, diag=None):
    """بيرجع رقم القناة (UC…) من @اسم_الحساب أو لينك القناة. None لو ملقاهاش"""
    diag = diag if diag is not None else []
    s = str(handle_or_url or "").strip()
    m = re.search(r"(UC[A-Za-z0-9_-]{22})", s)
    if m:
        return m.group(1)
    h = re.search(r"@([A-Za-z0-9._-]{3,})", s)
    handle = "@" + h.group(1) if h else (s if s.startswith("@") else "")
    if not handle:
        diag.append(f"«{s}»: مش لينك قناة ولا اسم حساب يبدأ بـ @")
        return None
    if api_key:
        try:
            r = requests.get(API + "channels", params={"part": "id", "forHandle": handle, "key": api_key}, timeout=TIMEOUT)
            items = r.json().get("items") or []
            if items:
                return items[0]["id"]
            diag.append(f"{handle}: مفتاح يوتيوب قال مفيش قناة بالاسم ده ({r.status_code})")
        except Exception as e:
            diag.append(f"{handle}: مفتاح يوتيوب تعذّر ({type(e).__name__})")
    try:
        r = requests.get(f"https://www.youtube.com/{handle}", headers=UA, timeout=TIMEOUT)
        m = (re.search(r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[A-Za-z0-9_-]{22})"', r.text)
             or re.search(r'"externalId":"(UC[A-Za-z0-9_-]{22})"', r.text)
             or re.search(r'"channelId":"(UC[A-Za-z0-9_-]{22})"', r.text))
        if m:
            return m.group(1)
        diag.append(f"{handle}: صفحة القناة اتفتحت ({r.status_code}) بس مفيهاش رقم القناة")
    except Exception as e:
        diag.append(f"{handle}: صفحة القناة مافتحتش ({type(e).__name__})")
    return None


_NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
       "media": "http://search.yahoo.com/mrss/"}


def parse_feed(xml_text, channel_name="", country=""):
    out = []
    root = ET.fromstring(xml_text)
    feed_author = (root.findtext("a:author/a:name", default="", namespaces=_NS) or "").strip()
    for e in root.findall("a:entry", _NS):
        vid = e.findtext("yt:videoId", default="", namespaces=_NS)
        if not vid:
            continue
        out.append({
            "id": vid, "url": watch_url(vid),
            "title": (e.findtext("a:title", default="", namespaces=_NS) or "").strip(),
            "channel": channel_name or (e.findtext("a:author/a:name", default="", namespaces=_NS) or feed_author).strip(),
            "channel_id": e.findtext("yt:channelId", default="", namespaces=_NS),
            "country": country,
            "published": e.findtext("a:published", default="", namespaces=_NS),
            "desc": (e.findtext("media:group/media:description", default="", namespaces=_NS) or "")[:600],
            "views": None, "minutes": None, "via": "قناة من القايمة",
        })
    return out


def channel_videos(channel_id, channel_name="", country="", diag=None):
    diag = diag if diag is not None else []
    try:
        r = requests.get(f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}", headers=UA, timeout=TIMEOUT)
        if r.status_code != 200:
            diag.append(f"{channel_name}: خلاصة القناة رجعت {r.status_code}")
            return []
        return parse_feed(r.text, channel_name, country)
    except Exception as e:
        diag.append(f"{channel_name}: خلاصة القناة تعذّرت ({type(e).__name__})")
        return []


CAIRO = timezone(timedelta(hours=2))


def date_range(d_from, d_to=None):
    """9.25: من تاريخ لتاريخ (أيام القاهرة) ← (بداية، نهاية) بتوقيت عالمي، وعدد الأيام"""
    from datetime import date as _date, time as _time
    d_to = d_to or datetime.now(CAIRO).date()
    if isinstance(d_from, datetime):
        d_from = d_from.date()
    if d_from > d_to:
        d_from, d_to = d_to, d_from
    since = datetime.combine(d_from, _time(0, 0), CAIRO).astimezone(timezone.utc)
    until = datetime.combine(d_to, _time(23, 59, 59), CAIRO).astimezone(timezone.utc)
    return since, until, (d_to - d_from).days + 1


def _recent(v, days, since=None, until=None):
    try:
        dt = datetime.fromisoformat(str(v.get("published")).replace("Z", "+00:00"))
    except Exception:
        return True
    since = since or datetime.now(timezone.utc) - timedelta(days=int(days))
    return dt >= since and (until is None or dt <= until)


def from_channels(channels, terms, days, mode="any", api_key=None, cache=None, since=None, until=None):
    """فيديوهات القنوات المختارة اللي عن الموضوع في الفترة. cache: dict بيحفظ أرقام القنوات اللي اتعرفت"""
    cache = cache if cache is not None else {}
    found, diag, status = [], [], {}
    for ch in channels:
        key = ch.get("handle") or ch.get("url") or ch.get("name")
        cid = ch.get("channel_id") or cache.get(key)
        if not cid:
            cid = resolve_channel(ch.get("handle") or ch.get("url"), api_key, diag)
            if cid:
                cache[key] = cid
        if not cid:
            status[ch.get("name", key)] = "❌ مش لاقي القناة — الزق لينكها الصح"
            continue
        vids = channel_videos(cid, ch.get("name", ""), ch.get("country", ""), diag)
        hit = [v for v in vids if _recent(v, days, since, until) and matches(v["title"] + " " + v["desc"], terms, mode)]
        status[ch.get("name", key)] = f"✅ {len(hit)} فيديو عن الموضوع (من آخر {len(vids)})"
        found += hit
    return found, status, diag


def api_search(query, api_key, days, max_results=25, region="EG", lang="ar", diag=None, since=None, until=None):
    """بحث عام في كل يوتيوب بمفتاح يوتيوب (100 وحدة من الـ10,000 اليومية المجانية). since/until: فترة بالظبط"""
    diag = diag if diag is not None else []
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    after = (since or (datetime.now(timezone.utc) - timedelta(days=int(days)))).astimezone(timezone.utc).strftime(fmt)
    params = {"part": "snippet", "q": query, "type": "video", "order": "relevance", "maxResults": int(max_results),
              "publishedAfter": after, "regionCode": region, "relevanceLanguage": lang, "key": api_key}
    if until is not None:
        params["publishedBefore"] = until.astimezone(timezone.utc).strftime(fmt)
    try:
        r = requests.get(API + "search", params=params, timeout=TIMEOUT)
        if _is_quota(r):
            raise QuotaExceeded()
        js = r.json()
        if r.status_code != 200:
            msg = ((js.get("error") or {}).get("message") or "")[:160]
            diag.append(f"بحث يوتيوب العام رجع {r.status_code}: {msg}")
            return []
    except QuotaExceeded:
        raise
    except Exception as e:
        diag.append(f"بحث يوتيوب العام تعذّر ({type(e).__name__})")
        return []
    out = []
    for it in js.get("items") or []:
        vid = (it.get("id") or {}).get("videoId")
        sn = it.get("snippet") or {}
        if vid:
            out.append({"id": vid, "url": watch_url(vid), "title": sn.get("title", ""), "channel": sn.get("channelTitle", ""),
                        "channel_id": sn.get("channelId", ""), "country": "", "published": sn.get("publishedAt", ""),
                        "desc": (sn.get("description") or "")[:600], "views": None, "minutes": None, "via": "بحث عام"})
    return out


def api_details(videos, api_key, diag=None):
    """المدة وعدد المشاهدات (وحدة واحدة لكل 50 فيديو). للفيديوهات اللي جاية من لينكات يدوية بيجيب العنوان والقناة كمان"""
    diag = diag if diag is not None else []
    ids = [v["id"] for v in videos if v.get("id")]
    by = {v["id"]: v for v in videos}
    for i in range(0, len(ids), 50):
        try:
            r = requests.get(API + "videos", params={"part": "snippet,contentDetails,statistics", "id": ",".join(ids[i:i + 50]),
                                                     "key": api_key}, timeout=TIMEOUT)
            if _is_quota(r):
                raise QuotaExceeded()
            for it in r.json().get("items") or []:
                v = by.get(it.get("id"))
                if not v:
                    continue
                sn, cd, stt = it.get("snippet") or {}, it.get("contentDetails") or {}, it.get("statistics") or {}
                v["minutes"] = iso_minutes(cd.get("duration"))
                v["views"] = int(stt["viewCount"]) if str(stt.get("viewCount", "")).isdigit() else None
                for k_src, k_dst in (("title", "title"), ("channelTitle", "channel"), ("channelId", "channel_id"), ("publishedAt", "published")):
                    if not v.get(k_dst) and sn.get(k_src):
                        v[k_dst] = sn[k_src]
                if not v.get("desc"):
                    v["desc"] = (sn.get("description") or "")[:600]
        except QuotaExceeded:
            raise
        except Exception as e:
            diag.append(f"تفاصيل الفيديوهات تعذّرت ({type(e).__name__})")
    return videos


def oembed(vid, diag=None):
    """عنوان الفيديو واسم القناة من غير أي مفتاح (للينكات اللي بتلزقها بإيدك)"""
    diag = diag if diag is not None else []
    try:
        r = requests.get("https://www.youtube.com/oembed", params={"url": watch_url(vid), "format": "json"}, headers=UA, timeout=TIMEOUT)
        if r.status_code == 200:
            js = r.json()
            return {"title": js.get("title", ""), "channel": js.get("author_name", "")}
        diag.append(f"{vid}: بيانات الفيديو رجعت {r.status_code} (ممكن يكون خاص أو اتمسح)")
    except Exception as e:
        diag.append(f"{vid}: بيانات الفيديو تعذّرت ({type(e).__name__})")
    return {}


def from_links(text, api_key=None, diag=None):
    diag = diag if diag is not None else []
    out = []
    for vid in links_from_text(text):
        v = {"id": vid, "url": watch_url(vid), "title": "", "channel": "", "channel_id": "", "country": "",
             "published": "", "desc": "", "views": None, "minutes": None, "via": "لينك إنت لزقته"}
        if not api_key:
            v.update(oembed(vid, diag))
        out.append(v)
    if api_key and out:
        try:
            api_details(out, api_key, diag)
        except QuotaExceeded:
            for v in out:
                v.update(oembed(v["id"], diag))
    return out


def merge_videos(*lists):
    seen, out = set(), []
    for lst in lists:
        for v in lst or []:
            if v.get("id") and v["id"] not in seen:
                seen.add(v["id"])
                out.append(v)
    out.sort(key=lambda v: str(v.get("published") or ""), reverse=True)
    return out


MINE = "لينك إنت لزقته"


def is_mine(v):
    return bool(v.get("mine")) or v.get("via") == MINE


def arrange(new, old, pasted_ids=(), keep_old_order=False):
    """9.28: الفيديوهات اللي إنت لزقت لينكاتها بإيدك بتفضل مجموعة واحدة مع بعض (فوق، بنفس ترتيب ما لزقتها)،
    وباقي الفيديوهات تحتهم مترتبة من الأحدث. لو الفيديو لقيناه في البحث وإنت كمان لزقته، بيتحسب من بتوعك.
    keep_old_order: لو فيه ردود جيميناي اتحفظت، الفيديوهات القديمة بتفضل في أماكنها (عشان كل دفعة تفضل
    على نفس فيديوهاتها) والجديد بيتحط في الآخر — بتوعك الأول."""
    pasted_ids = list(dict.fromkeys(pasted_ids or []))
    allv = {}
    for v in list(old or []) + list(new or []):
        if not v.get("id"):
            continue
        cur = allv.get(v["id"])
        if cur is None:
            allv[v["id"]] = v
        else:  # نفس الفيديو جه مرتين: نكمّل البيانات الناقصة من غير ما نغيّر الاختيار
            for k, val in v.items():
                if val not in (None, "", [], {}) and cur.get(k) in (None, "", [], {}):
                    cur[k] = val
    for vid in pasted_ids:
        if vid in allv:
            allv[vid]["via"] = MINE
            allv[vid]["mine"] = True
    for v in allv.values():
        if v.get("via") == MINE:
            v["mine"] = True

    def by_date(vs):
        return sorted(vs, key=lambda v: str(v.get("published") or ""), reverse=True)

    old_ids = [v["id"] for v in old or [] if v.get("id")]
    if keep_old_order:
        rest = [allv[i] for i in allv if i not in set(old_ids)]
        mine_new = [allv[i] for i in pasted_ids if i in allv and i not in set(old_ids)]
        mine_new += [v for v in rest if is_mine(v) and v not in mine_new]
        others = by_date([v for v in rest if not is_mine(v)])
        return [allv[i] for i in old_ids] + mine_new + others
    mine_old = [allv[i] for i in old_ids if is_mine(allv[i])]
    mine = mine_old + [allv[i] for i in pasted_ids if i in allv and allv[i] not in mine_old]
    mine += [v for v in allv.values() if is_mine(v) and v not in mine]
    others = by_date([v for v in allv.values() if not is_mine(v)])
    return mine + others


# ───────── 9.29: مسارين منفصلين جوه الورشة ─────────
# 📌 «فيديوهاتي» = اللي إنت لزقت لينكاتها بإيدك، و🔎 «البحث» = اللي جه من القنوات والبحث العام.
# كل مسار ليه دفعاته وبرومبتاته وردود جيميناي بتاعته لوحده، ومفيش خلط بينهم.
TRACKS = ("mine", "search")
TRACKED = ("summaries", "map_text", "verify_text", "layers_text", "script_text", "checks", "style", "minutes",
           "batch_ids", "saved_marks")


def _sfx(track):
    return "_mine" if track == "mine" else ""


class TrackView(MutableMapping):
    """شباك على الورشة بيشوف مسار واحد بس: الحقول بتاعة المسار بتتقري وتتكتب في الورشة الحقيقية بأسمائها الخاصة،
    والفيديوهات هي فيديوهات المسار ده بس بترتيب الدفعات."""

    def __init__(self, real, track, videos):
        self.real, self.track, self._videos = real, track, list(videos)
        self.sfx = _sfx(track)

    def rk(self, k):
        return k + self.sfx if (self.sfx and k in TRACKED) else k

    def __getitem__(self, k):
        if k == "videos":
            return self._videos
        if k == "track":
            return self.track
        return self.real[self.rk(k)]

    def __setitem__(self, k, v):
        if k == "videos":
            self._videos = list(v)
        else:
            self.real[self.rk(k)] = v

    def __delitem__(self, k):
        del self.real[self.rk(k)]

    def __iter__(self):
        return iter(self.real)

    def __len__(self):
        return len(self.real)


def _filled(d):
    return {str(k): v for k, v in (d or {}).items() if str(v or "").strip()}


def freeze_legacy(ws, size=5):
    """ورش قديمة: ردود اتحفظت قبل ما نسجل كل دفعة كان فيها أنهي فيديوهات. بنثبّتها على الترتيب القديم (الكل مع بعض)
    عشان الردود القديمة ماتتلخبطش. بترجع True لو اتغير حاجة."""
    done = _filled(ws.get("summaries"))
    ids = ws.setdefault("batch_ids", {})
    miss = [k for k in done if k not in ids]
    if not miss:
        return False
    old = batches(picked(ws), size)
    for k in miss:
        i = int(k) - 1
        if 0 <= i < len(old):
            ids[k] = [v["id"] for v in old[i]]
    return True


def track_batches(ws, track, size=5):
    """دفعات مسار واحد: الدفعات اللي ليها رد محفوظ ثابتة بفيديوهاتها، والفيديوهات الباقية بتتقسم دفعات جديدة بعدها.
    بترجع [(رقم الدفعة، [فيديوهات])]"""
    sfx = _sfx(track)
    byid = {v["id"]: v for v in ws.get("videos") or [] if v.get("id")}
    done = _filled(ws.get("summaries" + sfx))
    saved = {k: ids for k, ids in (ws.get("batch_ids" + sfx) or {}).items() if k in done}
    other_sfx = _sfx("search" if track == "mine" else "mine")
    other_done = _filled(ws.get("summaries" + other_sfx))
    taken = {i for k, ids in saved.items() for i in ids}
    taken |= {i for k, ids in (ws.get("batch_ids" + other_sfx) or {}).items() if k in other_done for i in ids}
    out = [(int(k), [byid[i] for i in ids if i in byid and byid[i].get("picked", True)]) for k, ids in saved.items()]
    pool = [v for v in picked(ws) if is_mine(v) == (track == "mine") and v["id"] not in taken]
    used_nums = {n for n, _ in out}
    n = 1
    for chunk in batches(pool, size):
        while n in used_nums:
            n += 1
        out.append((n, chunk))
        used_nums.add(n)
    return sorted([b for b in out if b[1]], key=lambda b: b[0])


def track_view(ws, track, size=5):
    bs = track_batches(ws, track, size)
    return TrackView(ws, track, [v for _, b in bs for v in b]), bs


def track_counts(ws):
    """كام فيديو مختار في كل مسار"""
    mine = sum(1 for v in picked(ws) if is_mine(v))
    return mine, len(picked(ws)) - mine


# ───────── الورشة نفسها (بتتحفظ في التخزين الدائم) ─────────

def new_workshop(topic, terms_text=""):
    return {"id": "yt_" + uuid.uuid4().hex[:10], "created_at": now_iso(), "updated_at": now_iso(),
            "topic": str(topic or "").strip(), "terms": str(terms_text or "").strip(), "videos": [],
            "summaries": {}, "map_text": "", "verify_text": "", "checks": [], "style": "", "minutes": 7,
            "script_text": "", "diag": []}


def picked(ws):
    return [v for v in ws.get("videos") or [] if v.get("picked", True)]


def _video_lines(videos, start=1):
    rows = []
    for n, v in enumerate(videos, start):
        extra = []
        if v.get("minutes"):
            extra.append(f"{v['minutes']} دقيقة")
        if v.get("views"):
            extra.append(f"{v['views']:,} مشاهدة")
        rows.append(f"{n}) {v.get('title') or 'بدون عنوان'}\n   القناة: {v.get('channel') or 'غير معروفة'}"
                    + (f" ({v['country']})" if v.get("country") else "")
                    + f" · التاريخ: {fmt_date(v.get('published')) or 'غير معروف'}"
                    + (f" · {' · '.join(extra)}" if extra else "")
                    + f"\n   اللينك: {v.get('url')}")
    return "\n".join(rows)


VERIFY_RULES = """قواعد مهمة جداً:
- فرّق دايماً بين 3 حاجات، وحط جنب كل نقطة علامتها:
  [واقعة] = حاجة حصلت وليها دليل في الفيديو (صورة، وثيقة، تصريح رسمي متسجل).
  [تصريح] = كلام منسوب لشخص أو جهة (اكتب مين قاله بالظبط).
  [رأي] = رأي المذيع أو الضيف أو تحليله أو توقعه. رأي المذيع يفضل رأي، حتى لو قاله بثقة.
- أي مصدر اتذكر في الفيديو (جريدة، وكالة، مسؤول، دراسة، مركز أبحاث، تقرير، تغريدة) اكتبه في قايمة «المصادر اللي اتذكرت»
  باسمه زي ما اتقال، والدقيقة اللي اتقال فيها، والكلام اللي اتنسب له.
- اكتب الدقيقة (مثلاً 04:35) جنب كل نقطة مهمة عشان أرجعلها.
- ماتألفش ولا كلمة. لو مقدرتش تفتح الفيديو أو تسمعه، قول «مقدرتش أفتح الفيديو ده» وماتخمنش من العنوان.
- لو الفيديو مش عن الموضوع أصلاً، قول كده في سطر واحد وكمّل."""


def build_summary_prompt(ws, batch, batch_no, total, start_no=1):
    topic = ws.get("topic") or "الموضوع"
    return f"""انت محلل إعلامي شاطر بتتفرج على فيديوهات يوتيوب وتلخصها بدقة. عندي موضوع اتثار: «{topic}».
دي الدفعة {batch_no} من {total}، وفيها {len(batch)} فيديو من قنوات مصرية وعربية. اتفرج على كل فيديو من اللينك بتاعه ولخّصه تلخيص **تفصيلي**.

الفيديوهات:
{_video_lines(batch, start_no)}

لكل فيديو اكتب بالشكل ده بالظبط (عشان هلزق ردك في برنامج):
### فيديو رقم [الرقم] — [اسم القناة]
- المذيع/الضيوف: (الأسماء وصفاتهم لو اتقالت)
- الفكرة الأساسية في سطرين:
- النقط بالتفصيل (كل نقطة بعلامتها [واقعة] / [تصريح] / [رأي] والدقيقة):
- المصادر اللي اتذكرت في الفيديو: (المصدر — الكلام المنسوب له — الدقيقة)
- أرقام وتواريخ وأسماء اتقالت:
- زاوية القناة: بتركز على إيه وبتتجاهل إيه، ونبرتها (مؤيدة / معارضة / محايدة) لمين وليه — من الفيديو نفسه مش من سمعة القناة.
- أسئلة مفتوحة أو حاجات محتاجة تأكيد:

{VERIFY_RULES}
اكتب بالعامية المصرية البسيطة."""


def build_map_prompt(ws):
    topic = ws.get("topic") or "الموضوع"
    parts = [f"--- ملخصات الدفعة {k} ---\n{v.strip()}" for k, v in sorted((ws.get("summaries") or {}).items(), key=lambda kv: int(kv[0]))
             if str(v).strip()]
    body = "\n\n".join(parts) or "(لسه مفيش ملخصات)"
    mine = "\nالفيديوهات دي أنا اللي اخترتها بنفسي (مش من بحث عام)." if ws.get("track") == "mine" else ""
    return f"""انت محرر أخبار شاطر. معايا ملخصات تفصيلية لفيديوهات يوتيوب من قنوات مصرية وعربية عن موضوع واحد: «{topic}».{mine}
عايز منك «خريطة الموضوع» بالعامية المصرية البسيطة:

1) الموضوع ده جواه كام موضوع فرعي أو زاوية؟ لكل زاوية: اسمها، وأنهي قنوات اتكلمت فيها، وأهم اللي اتقال.
2) فين القنوات متفقة (على الوقائع)، وفين مختلفة، وإيه بالظبط سبب الاختلاف (معلومة مختلفة ولا تفسير مختلف).
3) معلومات اتقالت في قناة واحدة بس ومحدش أكدها.
4) جدول القنوات: القناة — بلدها — زاويتها — نبرتها — أهم ادعاء عندها.
5) قايمة مرقّمة «محتاجة تأكيد»: كل ادعاء مهم أو رقم أو اقتباس، ومصدره زي ما اتقال في الفيديو، وأنهي فيديو والدقيقة.
6) الآراء: رأي مين في إيه، ومتعلّم عليها إنها [رأي] — ماتخليش رأي مذيع يتحول لمعلومة.
7) الحاجات اللي محدش اتكلم فيها وكان المفروض تتقال (فجوات التغطية).

ماتضيفش معلومات من عندك. لو حاجة مش في الملخصات قول «مش موجودة في الملخصات».

الملخصات:
{body}"""


def build_verify_prompt(ws, extra_claims=""):
    topic = ws.get("topic") or "الموضوع"
    base = (ws.get("map_text") or "").strip()
    claims = (extra_claims or "").strip()
    more = ("ادعاءات زيادة عايز أتأكد منها:\n" + claims) if claims else ""
    if base:
        src = "خريطة الموضوع (فيها قايمة «محتاجة تأكيد»):\n" + base
    else:
        src = "ملخصات الفيديوهات:\n" + "\n\n".join(str(v) for v in (ws.get("summaries") or {}).values())
    return f"""انت مدقق معلومات (Fact-checker) شاطر وعندك بحث على النت. الموضوع: «{topic}».
قدامك ادعاءات ومصادر اتقالت في فيديوهات يوتيوب لقنوات مصرية وعربية. عايزك تتأكد من كل واحد فيهم:

لكل ادعاء أو مصدر:
1) دوّر على **المصدر الأصلي** نفسه (الجريدة / الوكالة / البيان الرسمي / الدراسة / التغريدة الأصلية) مش اللي نقل عنه.
2) المصدر قال إيه بالظبط؟ (اقتباس قصير + الرابط + التاريخ)
3) الحكم: [صح زي ما اتقال] / [صح بس متحرّف أو ناقص] / [غلط] / [ملوش أصل لقيته] / [رأي مش معلومة].
4) لو متحرّف: إيه اللي اتغير بالظبط بين الأصل واللي اتقال في الفيديو.
5) قد إيه متأكد (عالي / متوسط / ضعيف) وليه.

وفي الآخر: جدول مختصر (الادعاء — القناة — الحكم — الرابط)، وقايمة بالحاجات اللي ينفع تتقال في سكريبت وإنت مطمّن.
ماتحكمش من غير مصدر. اللي ملقيتش أصله قول ملقيتوش ودوّرت فين.

{src}
{more}"""


def build_script_prompt(ws, style, minutes=7, audience="الجمهور المصري العادي"):
    topic = ws.get("topic") or "الموضوع"
    words = int(minutes) * 140
    return f"""انت كاتب سكريبتات يوتيوب شاطر بالعامية المصرية. اكتب سكريبت فيديو عن: «{topic}».
- المدة: حوالي {minutes} دقايق (تقريباً {words} كلمة).
- الجمهور: {audience}.
- الأسلوب: {style} — {SCRIPT_STYLES.get(style, style)}

المادة اللي معاك (من قنوات يوتيوب مصرية وعربية، وبعد التأكد من المصادر):
═══ خريطة الموضوع ═══
{(ws.get('map_text') or '(مفيش)').strip()}

═══ نتيجة التأكد من المصادر ═══
{(ws.get('verify_text') or '(لسه ماتأكدناش — استخدم بس الحاجات المتعلّم عليها [واقعة] وقول إنها محتاجة تأكيد)').strip()}

═══ ما وراء الخبر (الطبقات الأربعة) ═══
{(ws.get('layers_text') or '(مفيش)').strip()}

قواعد السكريبت:
- استخدم بس المعلومات اللي حكمها [صح زي ما اتقال] أو [صح بس ناقص] (وقول الناقص). الغلط أو اللي ملوش أصل: لو هتذكره، قوله إنه اتقال ومتأكدش.
- أي رأي (رأي مذيع أو ضيف) قوله إنه رأي وانسبه لصاحبه: «المذيع الفلاني شايف إن…».
- اذكر مصدر كل معلومة مهمة في الكلام نفسه («حسب رويترز…»، «في بيان الخارجية…»).
- ماتهاجمش أشخاص، وماتألفش أرقام أو اقتباسات.
- الشكل: [المقدمة — خطّاف أول 10 ثواني] ثم [الأجزاء بعناوين] ثم [الخلاصة] ثم [سؤال للجمهور]،
  وجنب كل جزء اقتراح صورة أو لقطة تتحط على الشاشة.
- في الآخر: قايمة المصادر اللي اعتمدت عليها بالروابط."""


def workshop_text(ws):
    """الورشة كلها في ملف نصي واحد (للتنزيل) — كل مسار في جزء لوحده"""
    if not isinstance(ws, TrackView):
        head = [f"🎬 ورشة يوتيوب: {ws.get('topic')}", f"الكلمات: {ws.get('terms')}", f"اتعملت: {fmt_date(ws.get('created_at'))}", ""]
        parts = []
        for tr, title in (("mine", "📌 الفيديوهات اللي اخترتها بنفسي"), ("search", "🔎 فيديوهات القنوات والبحث")):
            view, _ = track_view(ws, tr)
            if view["videos"] or _filled(view.get("summaries")):
                parts += [f"████████ {title} ████████", workshop_text(view), ""]
        return "\n".join(head + parts)
    out = ["═══ الفيديوهات ═══", _video_lines(picked(ws)), ""]
    for k, v in sorted((ws.get("summaries") or {}).items(), key=lambda kv: int(kv[0])):
        out += [f"═══ ملخص الدفعة {k} ═══", str(v).strip(), ""]
    for title, key in (("خريطة الموضوع", "map_text"), ("التأكد من المصادر", "verify_text"), ("ما وراء الخبر (الطبقات الأربعة)", "layers_text"),
                       ("السكريبت", "script_text")):
        if (ws.get(key) or "").strip():
            out += [f"═══ {title} ═══", ws[key].strip(), ""]
    if ws.get("checks"):
        out.append("═══ بحث المرصد عن المصادر ═══")
        for c in ws["checks"]:
            out.append(f"- {c.get('claim')} ← {c.get('result')}")
    return "\n".join(out)


# ───────── 🔥 مواضيع بتسخن: نفس الموضوع في قنوات كتير مرة واحدة (من غير ذكاء اصطناعي) ─────────
# كلمات بتتكرر في عناوين الفيديوهات ومالهاش علاقة بالموضوع نفسه
HOT_STOP = set(norm_ar(w) for w in """عاجل مباشر بث البث لايف live الان الآن اليوم امس أمس غدا اخبار أخبار الاخبار الأخبار نشرة النشرة
موجز تقرير برنامج حلقة الحلقة لقاء حوار مع على في من عن الى إلى هل ما ماذا كيف لماذا ليه ازاي ايه بعد قبل خلال حول بين ضد
هذا هذه ذلك تلك التي الذي الذين كل بعض جديد جديدة اول أول اخر آخر يكشف تكشف يرد ترد يعلق تعلق مصدر مصادر قناة القاهرة الإخبارية
الجزيرة العربية الحدث الشرق سكاي نيوز عربية بي سي عربي فرانس دويتشه فيله آر تي اليوم السابع مصراوي official news breaking video full
episode the of and in on to for with""".split())


def title_words(title):
    out = set()
    for w in re.findall(r"[\w؀-ۿ]+", norm_ar(title)):
        if len(w) < 3 or w.isdigit() or w in HOT_STOP:
            continue
        if w.startswith("ال") and len(w) > 4:
            w = w[2:]
        if w.startswith(("وال", "بال", "فال")) and len(w) > 5:
            w = w[3:]
        if w not in HOT_STOP and len(w) >= 3:
            out.add(w)
    return out


def _display_forms(videos):
    """الكلمة زي ما اتكتبت في العناوين (سفينة مش سفينه) عشان تتعرض للمستخدم"""
    from collections import Counter
    forms = {}
    for v in videos:
        for raw in re.findall(r"[\w\u0600-\u06FF]+", str(v.get("title") or "")):
            for nw in title_words(raw):
                r = re.sub("[\u064B-\u0652]", "", raw)
                r = r[2:] if r.startswith("ال") and len(r) > 4 else r
                r = r[3:] if r.startswith(("وال", "بال", "فال")) and len(r) > 5 else r
                forms.setdefault(nw, Counter())[r] += 1
    return {k: c.most_common(1)[0][0] for k, c in forms.items()}


def hot_topics(videos, min_channels=3, max_topics=8):
    """المواضيع اللي ظهرت في عناوين فيديوهات {min_channels} قنوات مختلفة أو أكتر. بيرجع أقوى موضوع الأول"""
    by_word, chans_of = {}, {}
    shown = _display_forms(videos)
    for i, v in enumerate(videos):
        ch = v.get("channel") or v.get("channel_id") or "?"
        for w in title_words(v.get("title")):
            by_word.setdefault(w, set()).add(i)
            chans_of.setdefault(w, set()).add(ch)
    cands = sorted((w for w, cs in chans_of.items() if len(cs) >= min_channels),
                   key=lambda w: (len(chans_of[w]), len(by_word[w])), reverse=True)
    topics, covered = [], []
    for w in cands:
        vids = by_word[w]
        if any(len(vids & c) >= 0.7 * len(vids) for c in covered):
            continue
        related = [x for x in cands if x != w and len(by_word[x] & vids) >= 0.5 * min(len(by_word[x]), len(vids))]
        words = [w] + related[:3]
        idx = set(vids)
        chans = sorted({videos[i].get("channel") or "?" for i in idx})
        topics.append({"words": [shown.get(x, x) for x in words], "keys": words, "channels": chans, "n_channels": len(chans),
                       "videos": sorted((videos[i] for i in idx), key=lambda v: str(v.get("published") or ""), reverse=True)[:12]})
        covered.append(idx)
        if len(topics) >= max_topics:
            break
    topics.sort(key=lambda t: (t["n_channels"], len(t["videos"])), reverse=True)
    return topics


def all_channel_videos(channels, hours=24, api_key=None, cache=None, workers=6):
    """أحدث فيديوهات كل القنوات (بالتوازي) في آخر {hours} ساعة — من غير فلترة بموضوع"""
    from concurrent.futures import ThreadPoolExecutor
    cache = cache if cache is not None else {}
    diag, status = [], {}

    def one(ch):
        d = []
        key = ch.get("handle") or ch.get("url") or ch.get("name")
        cid = ch.get("channel_id") or cache.get(key) or resolve_channel(ch.get("handle") or ch.get("url"), api_key, d)
        if not cid:
            return ch, key, None, [], d
        return ch, key, cid, channel_videos(cid, ch.get("name", ""), ch.get("country", ""), d), d

    out = []
    cutoff = datetime.now(timezone.utc) - timedelta(hours=int(hours))
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for ch, key, cid, vids, d in ex.map(one, channels):
            diag += d
            if not cid:
                status[ch.get("name", key)] = "❌ مش لاقي القناة"
                continue
            cache[key] = cid
            fresh = []
            for v in vids:
                try:
                    if datetime.fromisoformat(str(v["published"]).replace("Z", "+00:00")) >= cutoff:
                        fresh.append(v)
                except Exception:
                    pass
            status[ch.get("name", key)] = f"✅ {len(fresh)} فيديو في آخر {hours} ساعة"
            out += fresh
    return out, status, diag


def topic_name(topic):
    return " / ".join(topic.get("words", [])[:3])


# ───────── 📤 نتيجة الورشة ← «الملفات والخيوط» ─────────

def split_summaries(ws):
    """ملخص كل فيديو لوحده من ردود جيميناي (### فيديو رقم N — …). المفتاح = رقم الفيديو في القايمة المختارة"""
    out = {}
    for _k, txt in sorted((ws.get("summaries") or {}).items(), key=lambda kv: int(kv[0])):
        parts = re.split(r"^\s*#{2,4}\s*فيديو\s*(?:رقم)?\s*\[?(\d+)\]?", str(txt or ""), flags=re.M)
        for i in range(1, len(parts) - 1, 2):
            body = parts[i + 1].strip(" —-\n")
            if body:
                out[int(parts[i])] = body
    return out


def to_posts(ws, scope="pol"):
    """كل فيديو مختار بيبقى «منشور» من منصة يوتيوب في الملفات والخيوط (بيتعامل كادعاءات محتاجة تحقق، مش أخبار مؤكدة)"""
    if not isinstance(ws, TrackView):
        return [p for tr in TRACKS for p in to_posts(track_view(ws, tr)[0], scope)]
    per = split_summaries(ws)
    out = []
    for n, v in enumerate(picked(ws), 1):
        summ = per.get(n) or v.get("desc") or ""
        day = str(v.get("published") or now_iso())[:10]
        text = f"[ورشة يوتيوب: {ws.get('topic', '')}] {v.get('title', '')}"
        if summ:
            text += "\n" + summ[:3000]
        out.append({"date": day, "platform": "يوتيوب", "author": v.get("channel") or "قناة يوتيوب", "text": text.strip(),
                    "url": v.get("url", ""), "country": v.get("country", ""), "scope": scope,
                    "yt_ws": ws.get("id"), "yt_vid": v.get("id")})
    return out


def test_api_key(api_key):
    """بيجرب مفتاح يوتيوب بطلب صغير (وحدة واحدة من الـ10,000 اليومية). بيرجع (شغال؟، رسالة بالعامية)"""
    key = str(api_key or "").strip()
    if not key:
        return False, "مفيش مفتاح."
    try:
        r = requests.get(API + "channels", params={"part": "id", "forHandle": "@youm7", "key": key}, timeout=TIMEOUT)
    except Exception as e:
        return False, f"مقدرتش أوصل ليوتيوب ({type(e).__name__}). جرّب تاني كمان شوية."
    if r.status_code == 200:
        return True, "✅ المفتاح شغال، والبحث العام في كل يوتيوب بقى متاح."
    try:
        err = (r.json().get("error") or {})
        reason = ((err.get("errors") or [{}])[0].get("reason") or "")
        msg = err.get("message") or ""
    except Exception:
        reason, msg = "", ""
    if reason in ("keyInvalid", "badRequest") or "API key not valid" in msg:
        return False, "❌ المفتاح ده غلط. اتأكد إنك نسخته كله من غير مسافات."
    if reason in ("accessNotConfigured", "SERVICE_DISABLED") or "has not been used" in msg or "disabled" in msg:
        return False, "❌ المفتاح سليم، بس «YouTube Data API v3» مش متفعّلة في مشروع جوجل بتاعه. فعّلها واستنى دقيقتين."
    if reason in ("quotaExceeded", "dailyLimitExceeded"):
        return False, "⚠️ المفتاح سليم، بس خلّص حصة النهاردة المجانية. هيرجع يشتغل بكرة."
    if r.status_code == 403:
        return False, f"❌ يوتيوب رفض المفتاح ({reason or msg[:80] or 403}). لو حاطط عليه قيود (مواقع/تطبيقات معينة) شيلها."
    return False, f"❌ يوتيوب رجّع {r.status_code}: {msg[:120]}"


# ───────── 🧅 ما وراء الخبر: الطبقات الأربعة (من 9.22) ─────────
LAYERS_RULES = """قواعد مهمة عشان التحليل يبقى قوي ومحدش يقدر يطعن فيه:
- حط جنب كل جملة مهمة علامتها: [معلومة موثقة + المصدر والتاريخ] / [استنتاج + الدليل اللي بنيته عليه] / [تخمين ضعيف].
- التوقيت: ماتربطش بين حدثين غير لما يكون معاك تاريخ كل واحد فيهم من مصدر. ولو التوقيت ممكن يكون صدفة أو موعد ثابت، قول كده.
- اللي ما اتقالش: قول إزاي عرفت إنه كان «المفروض» يتقال (بيان سابق لنفس الجهة، بيان جهة تانية في نفس الموقف، مطلب معلن قبلها).
- المستفيد: اعرض أكتر من تفسير، وماتفترضش إن أي طرف بيكذب أو متآمر من غير دليل. اعرض الرواية الرسمية بإنصاف الأول وبعدين ناقشها بالأرقام والوقائع.
- ماتألفش أرقام ولا اقتباسات ولا تواريخ. اللي مش لاقيه قول مش لاقيه ودوّرت فين.
- اكتب بالعامية المصرية البسيطة، كأنك بتشرح لحد قاعد معاك على القهوة."""


def build_layers_prompt(topic, material, statement="", focus=""):
    """برومبت «ما وراء الخبر»: اللي مكتوب ← التوقيت ← اللي ما اتقالش ← مين المستفيد ← إيه اللي ممكن يحصل بعده + زاوية كل قناة/جريدة"""
    st_part = f"\n═══ البيان أو الخبر اللي عايز أفصّصه ═══\n{statement.strip()}\n" if str(statement or "").strip() else ""
    focus_part = f"\nسؤالي بالتحديد: {focus.strip()}\n" if str(focus or "").strip() else ""
    return f"""انت محلل سياسي واقتصادي شاطر وعندك بحث على النت، وبتقرا الأخبار بعين ناقدة. الموضوع: «{topic}».
القاعدة: مفيش خبر بيطلع سالك. كل خبر أو بيان وراه طبقات، وعايزك تقشّرها واحدة واحدة زي البصلة.
{focus_part}{st_part}
═══ المادة اللي معاك ═══
{str(material or "(مفيش مادة — دوّر على الموضوع بنفسك)").strip()}

عايز التحليل بالترتيب ده:

🧅 الطبقة الأولى: اللي مكتوب
- الرواية الرسمية أو المعلنة بالظبط: مين قالها، وإمتى، وبأي ألفاظ.
- الكلمات اللي اختاروها والكلمات اللي اتجنبوها (مثلاً «تحريك» بدل «زيادة»)، والأرقام اللي اتقالت وإزاي اتعرضت.

⏰ الطبقة التانية: التوقيت
- طلع إمتى بالظبط؟ وإيه اللي حصل قبله وبعده بأسبوعين: جلسات، زيارات، قرارات، مواعيد صندوق النقد أو أقساط الديون، انتخابات، أزمات.
- اعملها «خط زمني» بالتاريخ والمصدر لكل حدث، وقول التوقيت ده بيحكي إيه — أو إنه ممكن يكون صدفة.

🤐 الطبقة التالتة: اللي ما اتقالش
- إيه اللي كان متوقع يتقال وما اتقالش؟ (طلبات، أسماء، أرقام، قضايا مرتبطة)، وإزاي عرفت إنه كان متوقع.
- إيه الأسئلة اللي البيان هرب منها؟

💰 الطبقة الرابعة: مين المستفيد
- كل طرف (الحكومة، المعارضة، دول، مؤسسات دولية، شركات، إعلام): يكسب إيه ويخسر إيه.
- مين اللي اتكلم أو مضى، ومين اللي سكت، وليه.
- مين يستفيد لو الطرف الأساسي اتضغط وقبل؟ ومين يستفيد لو رفض؟

📌 الأسئلة الأربعة في سطور:
1) طلع ليه دلوقتي؟  2) مين وراه؟  3) إيه اللي متقالش فيه؟  4) إيه اللي ممكن يحصل بعده؟
(لـ«بعده»: 2–3 سيناريوهات، ولكل واحد علامات نراقبها تقول إنه بيحصل، من غير نسب مئوية متألفة)

📺 زاوية كل قناة أو جريدة:
جدول: المصدر — الرواية اللي بيتبناها — بيركز على إيه — بيسكت عن إيه — نبرته — مصلحته أو تمويله المعروف (لو ليه مصدر).

🧾 الخلاصة في 5 سطور، وبعدها «الحكاية ببساطة» في فقرة واحدة كأنك بتحكيها لحد مش متابع.

{LAYERS_RULES}"""


def build_ws_layers_prompt(ws, statement="", focus=""):
    """الطبقات الأربعة على مادة الورشة كلها (الخريطة + التحقق، أو الملخصات لو الخريطة لسه)"""
    parts = []
    if (ws.get("map_text") or "").strip():
        parts.append("خريطة الموضوع من فيديوهات القنوات:\n" + ws["map_text"].strip())
    else:
        parts += [f"ملخصات الدفعة {k}:\n{str(v).strip()}" for k, v in sorted((ws.get("summaries") or {}).items(), key=lambda kv: int(kv[0]))
                  if str(v).strip()]
    if (ws.get("verify_text") or "").strip():
        parts.append("نتيجة التأكد من المصادر:\n" + ws["verify_text"].strip())
    return build_layers_prompt(ws.get("topic") or "الموضوع", "\n\n".join(parts), statement, focus)
