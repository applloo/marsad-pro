"""💬 ورشة فيس وتويتر (9.32) — نفس فكرة ورشة يوتيوب بس للمنشورات.

فيس بوك مش بيسمح لأي برنامج يدوّر في المنشورات، وتويتر بيحاسب على كل تغريدة، فالتجميع هنا:
- برومبت جاهز لـ Grok (ببلاش جوه تطبيق X) يدوّر في تويتر ويرجّع التغريدات بشكل ثابت، والمرصد يقسّمها لوحده.
- لينكات تويتر تتلزق، والمرصد يجيب نصها من غير مفتاح ولا فلوس.
- نص منشورات الفيس يتلزق بالإيد.
- زراير بحث جاهزة في تويتر وفيس وجوجل.
والتحليل بعد كده برومبتات جيميناي نسخ ولزق — مفيش أي صرف لوحده.

المنشورات بتتحفظ في نفس شكل ورشة يوتيوب (ws["videos"]) عشان الدفعات والمسارين والحفظ التلقائي يشتغلوا زي ما هم.
"""
import hashlib
import html as _html
import re
import uuid
from urllib.parse import quote, quote_plus

import requests

import youtube_workshop as yw

GROK = "من Grok"
MINE = yw.MINE  # «إنت جبته بإيدك» — نفس علامة يوتيوب عشان المسارين يشتغلوا
PLATFORMS = ["تويتر / X", "فيسبوك", "تيك توك", "إنستجرام", "تليجرام", "تاني"]
SEP = "---"
UA = {"User-Agent": "Mozilla/5.0 (MarsadPro social workshop)"}

STYLES = dict(yw.SCRIPT_STYLES)
STYLES.update({
    "الناس بتقول إيه": "احكي اللي الناس بتقوله على السوشيال بأمانة: الحكايات اللي ماشية، والغضب أو التريقة، ومين بيدافع، "
                       "وبعدين قول إيه اللي طلع صح وإيه اللي طلع إشاعة.",
    "إشاعة ولا حقيقة": "خد أشهر الكلام اللي اتنشر وقول لكل واحد: صح ولا غلط ولا ناقص، ومصدره الأصلي، من غير تريقة على حد.",
    "الأسئلة اللي محدش رد عليها": "طلّع الأسئلة اللي الناس بتسألها على السوشيال ومحدش من المسؤولين رد عليها، وجاوب عليها باللي اتأكدنا منه.",
})


def new_workshop(topic, terms_text=""):
    ws = yw.new_workshop(topic, terms_text)
    ws["id"] = "sm_" + uuid.uuid4().hex[:10]
    ws["kind"] = "social"
    return ws


# ───────── اللينكات ─────────
_TW = re.compile(r"https?://(?:www\.|mobile\.)?(?:twitter|x)\.com/([A-Za-z0-9_]{1,30})/status(?:es)?/(\d{5,25})[^\s]*", re.I)
_FB = re.compile(r"https?://(?:www\.|m\.|web\.|mbasic\.)?(?:facebook|fb)\.(?:com|watch)/[^\s]+", re.I)
_ANY = re.compile(r"https?://[^\s<>\"'«»]+")


def tweet_id(text):
    m = _TW.search(str(text or ""))
    return m.group(2) if m else ""


def tweet_url(handle, tid):
    return f"https://x.com/{handle or 'i'}/status/{tid}"


def platform_of(url, default="تاني"):
    u = str(url or "").lower()
    if _TW.search(u) or "x.com/" in u or "twitter.com/" in u:
        return "تويتر / X"
    if "facebook.com" in u or "fb.com" in u or "fb.watch" in u:
        return "فيسبوك"
    if "tiktok.com" in u:
        return "تيك توك"
    if "instagram.com" in u:
        return "إنستجرام"
    if "t.me/" in u:
        return "تليجرام"
    return default


def _key(post):
    """بصمة المنشور عشان مايتكررش: رقم التغريدة، أو اللينك، أو أول النص"""
    tid = tweet_id(post.get("url"))
    if tid:
        return "tw" + tid
    if post.get("url"):
        return "u" + hashlib.md5(post["url"].split("?")[0].rstrip("/").lower().encode()).hexdigest()[:12]
    return "t" + hashlib.md5(yw.norm_ar(post.get("text", ""))[:300].encode()).hexdigest()[:12]


def make_post(text="", url="", author="", platform="", date="", via=MINE, extra=None):
    p = {"text": str(text or "").strip(), "url": str(url or "").strip(), "author": str(author or "").strip(),
         "platform": platform or platform_of(url, "تاني"), "published": str(date or "").strip(), "via": via,
         "picked": True, "title": ""}
    p["title"] = _first_line(p["text"]) or p["url"]
    p.update(extra or {})
    p["id"] = _key(p)
    return p


def _first_line(text, n=120):
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    return t[:n] + ("…" if len(t) > n else "")


def tweet_oembed(url, diag=None):
    """نص التغريدة وصاحبها وتاريخها من صفحة التضمين العامة بتاعة تويتر — ببلاش ومن غير مفتاح"""
    diag = diag if diag is not None else []
    try:
        r = requests.get("https://publish.twitter.com/oembed", params={"url": url, "omit_script": "1", "dnt": "true"},
                         headers=UA, timeout=12)
        if r.status_code != 200:
            diag.append(f"تغريدة {tweet_id(url)}: صفحة التضمين رجعت {r.status_code}")
            return {}
        j = r.json()
        h = j.get("html") or ""
        m = re.search(r"<p[^>]*>(.*?)</p>", h, re.S)
        text = _html.unescape(re.sub(r"<br\s*/?>", "\n", m.group(1)) if m else "")
        text = re.sub(r"<[^>]+>", "", text).strip()
        dates = re.findall(r">([^<>]{6,40}\d{4})</a>\s*</blockquote>", h)
        return {"text": text, "author": j.get("author_name") or "", "author_url": j.get("author_url") or "",
                "published": dates[-1].strip() if dates else ""}
    except Exception as e:
        diag.append(f"تغريدة {tweet_id(url)}: صفحة التضمين تعذّرت ({type(e).__name__})")
        return {}


def from_paste(text, platform="", author="", fetch=True, diag=None):
    """اللي اتلزق ← منشورات.
    - لو كل سطر فيه لينك بس: كل لينك منشور (ولينكات تويتر نصها بيتجاب لوحده).
    - لو فيه سطر «---»: كل جزء بينهم منشور لوحده.
    - غير كده: الكلام كله منشور واحد (عشان منشور الفيس الطويل اللي فيه سطور فاضية مايتقطعش)."""
    diag = diag if diag is not None else []
    raw = str(text or "").strip()
    if not raw:
        return []
    lines = [x.strip() for x in raw.splitlines() if x.strip()]
    if lines and all(_ANY.fullmatch(x) for x in lines):
        parts = lines
    elif re.search(r"^\s*-{3,}\s*$", raw, re.M):
        parts = [p.strip() for p in re.split(r"^\s*-{3,}\s*$", raw, flags=re.M) if p.strip()]
    else:
        parts = [raw]
    out = []
    for part in parts:
        urls = _ANY.findall(part)
        url = urls[0].rstrip(").,،") if urls else ""
        body = part.replace(url, "").strip() if url else part
        p = make_post(body, url, author, platform or platform_of(url, platform or "تاني"))
        if fetch and not p["text"] and tweet_id(url):
            got = tweet_oembed(url, diag)
            if got.get("text"):
                p.update(text=got["text"], author=p["author"] or got["author"], published=got["published"],
                         author_url=got.get("author_url", ""))
                p["title"] = _first_line(p["text"])
            else:
                p["needs_text"] = True
        elif not p["text"]:
            p["needs_text"] = True
        out.append(p)
    return out


# ───────── Grok ─────────

def grok_link():
    return "https://x.com/i/grok"


def build_grok_prompt(ws, days=7, since=None, until=None, count=30, extra=""):
    topic = ws.get("topic") or "الموضوع"
    terms = yw.split_terms(ws.get("terms") or topic)
    if since and until:
        period = f"من {str(since)[:10]} لحد {str(until)[:10]}"
    else:
        period = f"آخر {days} يوم" if days > 1 else "آخر 24 ساعة"
    extra_part = f"\nملحوظة مني: {extra.strip()}\n" if str(extra or "").strip() else ""
    return f"""دوّر في X (تويتر) على المنشورات اللي اتكلمت عن موضوع: «{topic}».
الكلمات اللي ممكن تدوّر بيها (بكل أشكالها وبالعامية): {"، ".join(terms) or topic}
الفترة: {period}.
عايز حوالي {count} منشور بالعربي (مصري وعربي)، ومتنوعين قد ما تقدر:
- مسؤولين وجهات رسمية، وصحفيين وإعلاميين، وسياسيين، وخبراء اقتصاد، وناس عادية.
- المؤيد والمعارض والساخر والقلقان — ماتختارش رأي واحد.
- المنشورات اللي اتنشرت وانتشرت أكتر، وكمان أي كلام شكله إشاعة أو متكرر بنفس الصياغة في حسابات كتير.
{extra_part}
اكتب كل منشور بالشكل ده بالظبط (عشان هلزق ردك في برنامج بيقسّمه لوحده):
### منشور
الحساب: [اسم الحساب] (@[اليوزر])
التاريخ: [YYYY-MM-DD HH:MM]
اللينك: [لينك المنشور على x.com]
التفاعل: [لايكات / ريتويت / مشاهدات لو ظاهرة]
النص: [نص المنشور زي ما هو بالظبط، من غير تلخيص ولا تعديل]

قواعد مهمة:
- ماتألفش ولا منشور ولا حساب ولا لينك. لو مش متأكد من اللينك سيب الخانة فاضية.
- النص يتنقل زي ما هو، حتى لو فيه غلط إملائي أو شتيمة خفيفة (الشتايم التقيلة استبدلها بـ ***).
- لو لقيت منشورات أقل من المطلوب، هات اللي لقيته بس وقول كده في الآخر.
- ماتكتبش أي تحليل — المنشورات بس."""


_FIELD = re.compile(r"^\s*[-*•]?\s*\**\s*(الحساب|التاريخ|اللينك|الرابط|التفاعل|النص)\s*\**\s*[:：]\s*(.*)$")


def parse_grok(text):
    """رد Grok ← منشورات (بيقسم على «### منشور» أو أي عنوان رقم)"""
    raw = str(text or "")
    blocks = re.split(r"^\s*#{2,4}\s*منشور[^\n]*$|^\s*منشور\s*(?:رقم)?\s*\d+\s*[:：]?\s*$", raw, flags=re.M)
    out = []
    for b in blocks:
        if not b.strip():
            continue
        f, cur = {}, None
        for line in b.splitlines():
            m = _FIELD.match(line)
            if m:
                cur = {"الرابط": "اللينك"}.get(m.group(1), m.group(1))
                f[cur] = m.group(2).strip()
            elif cur == "النص":
                f["النص"] = (f.get("النص", "") + "\n" + line).strip()
        if not f.get("النص") and not f.get("اللينك"):
            continue
        url = (_ANY.findall(f.get("اللينك", "")) or [""])[0].rstrip(").,،]")
        acct = re.sub(r"\[|\]", "", f.get("الحساب", "")).strip()
        handle = (re.findall(r"@([A-Za-z0-9_]{1,30})", acct) or [""])[0]
        txt = f.get("النص", "").strip().strip("«»\"")
        if not txt:
            continue
        p = make_post(txt, url, acct, "تويتر / X", re.sub(r"\[|\]", "", f.get("التاريخ", "")).strip(), GROK,
                      {"engagement": f.get("التفاعل", ""), "handle": handle})
        out.append(p)
    return out


def merge(old, new):
    """ضيف الجديد على القديم من غير تكرار. لو نفس المنشور جه من Grok وإنت كمان لزقته، بيتحسب من بتوعك"""
    byid = {p["id"]: p for p in old or []}
    order = [p["id"] for p in old or []]
    added = 0
    for p in new or []:
        cur = byid.get(p["id"])
        if cur is None:
            byid[p["id"]] = p
            order.append(p["id"])
            added += 1
        else:
            for k, v in p.items():
                if v not in (None, "", [], {}) and cur.get(k) in (None, "", [], {}):
                    cur[k] = v
            if p.get("via") == MINE:
                cur["via"] = MINE
            if cur.get("text"):
                cur.pop("needs_text", None)
    return [byid[i] for i in order], added


# ───────── بحث جاهز ─────────

def x_search_link(ws, since=None, until=None):
    terms = yw.split_terms(ws.get("terms") or ws.get("topic"))
    q = " OR ".join(f'"{t}"' if " " in t else t for t in terms) or (ws.get("topic") or "")
    if since:
        q += f" since:{str(since)[:10]}"
    if until:
        q += f" until:{str(until)[:10]}"
    return "https://x.com/search?q=" + quote(q) + "&f=live"


def fb_search_link(ws):
    return "https://www.facebook.com/search/posts/?q=" + quote(ws.get("topic") or " ".join(yw.split_terms(ws.get("terms"))))


def google_fb_link(ws):
    return "https://www.google.com/search?q=" + quote_plus(f'site:facebook.com {ws.get("topic") or ""}') + "&tbs=qdr:w"


# ───────── 🧬 النصوص المتكررة (من غير ذكاء اصطناعي) ─────────

def _shingles(text, n=5):
    w = re.findall(r"[\w؀-ۿ]+", yw.norm_ar(re.sub(r"https?://\S+", " ", text or "")))
    return {" ".join(w[i:i + n]) for i in range(max(1, len(w) - n + 1))} if len(w) >= n else set()


def duplicates(posts, min_share=0.6, min_group=2):
    """منشورات من حسابات مختلفة بنفس الصياغة تقريباً — علامة ممكنة على حملة منظمة أو نسخ ولزق"""
    sh = [(p, _shingles(p.get("text"))) for p in posts if p.get("text")]
    groups, used = [], set()
    for i, (p, a) in enumerate(sh):
        if not a or p["id"] in used:
            continue
        g = [p]
        for q, b in sh[i + 1:]:
            if b and q["id"] not in used and len(a & b) / max(1, min(len(a), len(b))) >= min_share:
                g.append(q)
        authors = {yw.norm_ar(x.get("author") or x["id"]) for x in g}
        if len(g) >= min_group and len(authors) >= 2:
            used |= {x["id"] for x in g}
            groups.append(g)
    return groups


# ───────── برومبتات جيميناي ─────────

def _post_lines(posts, start=1):
    rows = []
    for n, p in enumerate(posts, start):
        head = f"{n}) [{p.get('platform') or 'منشور'}] {p.get('author') or 'صاحبه مش معروف'}"
        meta = " · ".join(x for x in (p.get("published"), p.get("engagement")) if x)
        rows.append(head + (f" · {meta}" if meta else "") + (f"\n   اللينك: {p['url']}" if p.get("url") else "")
                    + "\n   النص:\n   " + (str(p.get("text") or "(النص مش موجود — افتح اللينك لو تقدر)").strip().replace("\n", "\n   ")))
    return "\n\n".join(rows)


def build_batch_prompt(ws, batch, batch_no, total, start_no=1):
    topic = ws.get("topic") or "الموضوع"
    mine = "\nالمنشورات دي أنا اللي اخترتها بنفسي." if ws.get("track") == "mine" else ""
    return f"""انت محلل سوشيال ميديا شاطر وعينك ناقدة. الموضوع: «{topic}».{mine}
دي الدفعة {batch_no} من {total}، وفيها {len(batch)} منشور من فيس وتويتر. النص مكتوب تحت كل منشور — اعتمد عليه، ولو فيه لينك وتقدر تفتحه بص على الردود كمان.

المنشورات:
{_post_lines(batch, start_no)}

لكل منشور اكتب بالشكل ده بالظبط (عشان هلزق ردك في برنامج):
### منشور رقم [الرقم] — [صاحبه]
- صاحب الحساب مين: (جهة رسمية / مسؤول / صحفي أو إعلامي / سياسي / خبير / ناشط / صفحة أخبار / حساب عادي / حساب مجهول أو شكله وهمي) وليه قلت كده
- الكلام ده: [خبر] / [ادعاء] / [رأي] / [تريقة] / [إشاعة] / [سؤال] — وممكن أكتر من علامة
- الفكرة في سطرين:
- المزاج: (غضب / تريقة / دفاع / قلق / تأييد / حياد)
- أرقام أو وقائع اتذكرت ومحتاجة تتأكد: (كل واحدة في سطر لوحدها، بالظبط زي ما اتقالت)
- مصدر ذكره المنشور: (لو فيه — جريدة، بيان، فيديو…)
- علامات نسخ ولزق أو حملة: (نفس الصياغة اللي في منشور تاني هنا، هاشتاج موحد، حساب جديد… أو «مفيش»)

قواعد:
- ماتألفش حاجة مش في المنشور. اللي مش واضح قول «مش واضح».
- الرأي يفضل رأي، والتريقة تفضل تريقة — ماتحولهمش لحقايق.
- ماتحكمش على النية من غير دليل.
- اكتب بالعامية المصرية البسيطة."""


def build_map_prompt(ws, dup_groups=None):
    topic = ws.get("topic") or "الموضوع"
    parts = [f"--- تحليل الدفعة {k} ---\n{str(v).strip()}" for k, v in
             sorted((ws.get("summaries") or {}).items(), key=lambda kv: int(kv[0])) if str(v).strip()]
    dups = ""
    if dup_groups:
        rows = []
        for i, g in enumerate(dup_groups, 1):
            rows.append(f"{i}) {len(g)} منشور بنفس الصياغة تقريباً من: " + "، ".join(x.get("author") or "؟" for x in g)
                        + f"\n   النص: {_first_line(g[0].get('text'), 200)}")
        dups = "\n\n═══ نصوص متكررة لقاها البرنامج (نفس الكلام في حسابات مختلفة) ═══\n" + "\n".join(rows)
    mine = "\nالمنشورات دي أنا اللي اخترتها بنفسي (مش من بحث عام)." if ws.get("track") == "mine" else ""
    return f"""انت محلل رأي عام شاطر. معايا تحليل لمنشورات فيس وتويتر عن موضوع واحد: «{topic}».{mine}

{chr(10).join(parts) or '(لسه مفيش تحليل دفعات)'}{dups}

عايز «خريطة الكلام» بالترتيب ده:
1) الحكايات اللي ماشية: كل رواية منتشرة في سطرين، ومين بيقولها (بأرقام المنشورات)، وقد إيه منتشرة.
2) مين في صف مين: المؤيدين، المعارضين، الساخرين، القلقانين — ومين أعلى صوت في كل فريق.
3) المزاج العام: الغضب / التريقة / الدفاع / القلق — تقريباً كل واحد قد إيه، من المنشورات اللي معانا بس (ماتعممش على كل الناس).
4) النسخ واللزق والحملات: النصوص المتكررة، الهاشتاجات الموحدة، الحسابات اللي شكلها وهمي — وقول ده دليل قوي ولا مجرد شبهة.
5) الادعاءات اللي محتاجة تتأكد: مرتبة من الأكتر انتشاراً للأقل، كل واحد بأرقام المنشورات اللي قالته.
6) الفرق بين السوشيال والإعلام: الناس بتقول إيه، والرواية الرسمية أو الجرايد بتقول إيه (لو تعرف — ولو مش متأكد قول).
7) الأسئلة اللي الناس بتسألها ومحدش رد عليها.
8) الخلاصة في 5 سطور.

قواعد: ماتألفش أرقام ولا منشورات. اللي مش في التحليل قول مش موجود. عامية مصرية بسيطة."""


def build_verify_prompt(ws, extra_claims=""):
    topic = ws.get("topic") or "الموضوع"
    base = (ws.get("map_text") or "").strip() or "\n\n".join(str(v) for v in (ws.get("summaries") or {}).values())
    extra = f"\n═══ ادعاءات زيادة عايز أتأكد منها ═══\n{extra_claims.strip()}\n" if str(extra_claims or "").strip() else ""
    return f"""انت مدقق معلومات محترف وعندك بحث على النت. الموضوع: «{topic}».
دي خلاصة اللي الناس بتقوله على فيس وتويتر:
{base or '(مفيش)'}
{extra}
لكل ادعاء أو رقم أو «خبر» اتنشر:
- دوّر عليه في مصادر محترمة: المواقع الرسمية، البيانات الحكومية، الجرايد والوكالات المعروفة.
- الحكم: [صح زي ما اتقال] / [صح بس ناقص أو متضخم] / [غلط] / [ملوش أصل] / [قديم واتعاد نشره] / [مش لاقي حاجة].
- المصدر الأصلي بالرابط والتاريخ، والجملة اللي فيه بتأكد أو بتنفي.
- لو صورة أو فيديو اتنشر: هل هو من الحدث ده فعلاً ولا قديم أو من مكان تاني؟ (لو تقدر تعرف)
- التريقة والرأي: ماتحكمش عليهم بصح وغلط — قول «رأي» وبس.

وفي الآخر جدول: الادعاء — الحكم — المصدر — ملاحظة.
ماتألفش روابط. عامية مصرية بسيطة."""


def build_script_prompt(ws, style, minutes=7, audience="الجمهور المصري العادي"):
    topic = ws.get("topic") or "الموضوع"
    words = int(minutes) * 140
    return f"""انت كاتب سكريبتات يوتيوب شاطر بالعامية المصرية. اكتب سكريبت فيديو عن: «{topic}» — من زاوية اللي الناس بتقوله على السوشيال.
- المدة: حوالي {minutes} دقايق (تقريباً {words} كلمة).
- الجمهور: {audience}.
- الأسلوب: {style} — {STYLES.get(style, style)}

المادة اللي معاك (من منشورات فيس وتويتر، وبعد التأكد):
═══ خريطة الكلام ═══
{(ws.get('map_text') or '(مفيش)').strip()}

═══ نتيجة التأكد ═══
{(ws.get('verify_text') or '(لسه ماتأكدناش — أي ادعاء قوله إنه اتقال على السوشيال ولسه مش متأكد)').strip()}

═══ ما وراء الخبر (الطبقات الأربعة) ═══
{(ws.get('layers_text') or '(مفيش)').strip()}

قواعد السكريبت:
- كلام السوشيال مش حقايق: قول «ناس كتير على فيس بتقول…» أو «تغريدة انتشرت بتقول…»، وبعدها الحقيقة اللي اتأكدنا منها.
- ماتذكرش أسماء حسابات ناس عادية — قول «حساب» أو «صفحة». المسؤولين والجهات والإعلاميين المعروفين عادي تذكرهم.
- الإشاعات: لو هتذكرها قول إنها إشاعة ومصدرها الحقيقي قال إيه.
- ماتتريقش على حد، وماتألفش أرقام أو اقتباسات.
- الشكل: [خطّاف أول 10 ثواني] ثم [الأجزاء بعناوين] ثم [الخلاصة] ثم [سؤال للجمهور]، وجنب كل جزء اقتراح لقطة (سكرين شوت منشور من غير اسم صاحبه، رسم، رقم).
- في الآخر: قايمة المصادر اللي اتأكدنا منها بالروابط."""


def layers_material(ws):
    parts = []
    if (ws.get("map_text") or "").strip():
        parts.append("خريطة الكلام على فيس وتويتر:\n" + ws["map_text"].strip())
    else:
        parts += [f"تحليل الدفعة {k}:\n{str(v).strip()}" for k, v in
                  sorted((ws.get("summaries") or {}).items(), key=lambda kv: int(kv[0])) if str(v).strip()]
    if (ws.get("verify_text") or "").strip():
        parts.append("نتيجة التأكد:\n" + ws["verify_text"].strip())
    return "\n\n".join(parts)


def build_layers_prompt(ws, statement="", focus=""):
    return yw.build_layers_prompt(ws.get("topic") or "الموضوع", layers_material(ws), statement, focus) + \
        "\n- المادة دي من السوشيال ميديا: الكلام اللي فيها ادعاءات وآراء، مش حقايق، لحد ما يتأكد من مصدر."


# ───────── التنزيل والإرسال ─────────

def workshop_text(ws):
    if not isinstance(ws, yw.TrackView):
        head = [f"💬 ورشة فيس وتويتر: {ws.get('topic')}", f"الكلمات: {ws.get('terms')}",
                f"اتعملت: {yw.fmt_date(ws.get('created_at'))}", ""]
        parts = []
        for tr, title in (("mine", "📌 المنشورات اللي جبتها بنفسي"), ("search", "🤖 المنشورات اللي جت من Grok")):
            view, _ = yw.track_view(ws, tr)
            if view["videos"] or any(str(v).strip() for v in (view.get("summaries") or {}).values()):
                parts += [f"████████ {title} ████████", workshop_text(view), ""]
        return "\n".join(head + parts)
    out = ["═══ المنشورات ═══", _post_lines(yw.picked(ws)), ""]
    for k, v in sorted((ws.get("summaries") or {}).items(), key=lambda kv: int(kv[0])):
        if str(v).strip():
            out += [f"═══ تحليل الدفعة {k} ═══", str(v).strip(), ""]
    for title, key in (("خريطة الكلام", "map_text"), ("التأكد", "verify_text"), ("ما وراء الخبر", "layers_text"), ("السكريبت", "script_text")):
        if (ws.get(key) or "").strip():
            out += [f"═══ {title} ═══", ws[key].strip(), ""]
    return "\n".join(out)


def _split_analysis(ws):
    out = {}
    for _k, txt in sorted((ws.get("summaries") or {}).items(), key=lambda kv: int(kv[0])):
        parts = re.split(r"^\s*#{2,4}\s*منشور\s*(?:رقم)?\s*\[?(\d+)\]?", str(txt or ""), flags=re.M)
        for i in range(1, len(parts) - 1, 2):
            body = parts[i + 1].strip(" —-\n")
            if body:
                out[int(parts[i])] = body
    return out


def to_posts(ws, scope="pol"):
    """كل منشور مختار ← «منشور» في الملفات والخيوط (بيتعامل كادعاء محتاج تحقق)"""
    if not isinstance(ws, yw.TrackView):
        return [p for tr in yw.TRACKS for p in to_posts(yw.track_view(ws, tr)[0], scope)]
    per = _split_analysis(ws)
    out = []
    for n, p in enumerate(yw.picked(ws), 1):
        text = f"[ورشة فيس وتويتر: {ws.get('topic', '')}] {p.get('text', '')}".strip()
        if per.get(n):
            text += "\n— التحليل: " + per[n][:2000]
        day = (re.findall(r"\d{4}-\d{2}-\d{2}", str(p.get("published") or "")) or [yw.now_iso()[:10]])[0]
        out.append({"date": day, "platform": p.get("platform") or "تاني", "author": p.get("author") or "حساب",
                    "text": text[:4000], "url": p.get("url", ""), "country": "", "scope": scope,
                    "sm_ws": ws.get("id"), "sm_post": p.get("id")})
    return out
