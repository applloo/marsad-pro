"""💬 شاشة ورشة فيس وتويتر (9.32) — نفس خطوات ورشة يوتيوب: موضوع ← تجميع ← تحليل بالدفعات ← خريطة ← تأكد ← ما وراء الخبر ← سكريبت.
كل الحاجات الصغيرة (الحفظ التلقائي، المسارين، تثبيت الدفعات) جاية من ورشة يوتيوب نفسها عشان تشتغل بنفس الطريقة."""
import html
from datetime import datetime, timedelta

import social_workshop as sw
import youtube_workshop as yw
from youtube_workshop_ui import (CUSTOM, _copy_hint, _days_ar, _k, _parse_day, _paste_box, _save, _wid)

KEY = "sm_workshops"
SRC_LABEL = {sw.MINE: "📌 إنت جبته", sw.GROK: "🤖 من Grok"}
PLAT_ICON = {"تويتر / X": "𝕏", "فيسبوك": "📘", "تيك توك": "🎵", "إنستجرام": "📸", "تليجرام": "✈️"}


def render(st, ctx):
    S = ctx["S"]
    store = S()
    wss = store.setdefault(KEY, [])
    pw = ctx["pw"]
    ctx = dict(ctx, ws_key=KEY)

    st.markdown("### 💬 ورشة فيس وتويتر: موضوع واحد من السوشيال ميديا")
    st.caption("موضوع اتثار ← تجمع المنشورات (Grok لتويتر ببلاش، ولينكات ونصوص تلزقها) ← جيميناي يحلل كل منشور "
               "(خبر / ادعاء / رأي / تريقة / إشاعة + مين صاحبه) ← خريطة الكلام والحملات ← التأكد ← السكريبت. "
               "كل البرومبتات نسخ ولزق، فمفيش أي تكلفة.")
    with st.expander("ℹ️ ليه التجميع هنا مش أوتوماتيك زي يوتيوب؟"):
        st.markdown("فيس بوك مش بيسمح لأي برنامج يدوّر في المنشورات، وتويتر بيحاسب بالفلوس على كل تغريدة. "
                    "فبدل كده: **Grok** (الذكاء الاصطناعي اللي جوه تطبيق X، وببلاش) هو اللي بيدوّر في تويتر، "
                    "وإنت بتلزق رده هنا والمرصد بيقسّمه منشورات لوحده. ولينكات تويتر نصها بيتجاب لوحده، "
                    "ومنشورات الفيس بتلزق نصها بإيدك.")
    if not ctx.get("persist_on"):
        st.info("ℹ️ التخزين الدائم مش شغال: الورشة هتفضل موجودة لحد ما تقفل الصفحة بس.")
    bad = st.session_state.get("yt_save_bad")
    if bad:
        st.error("❌ **آخر حفظ ماتمّش!** الشغل لسه موجود في الصفحة المفتوحة دي بس — **ماتقفلهاش ولا تعملها تحديث**. "
                 f"دوس «جرّب الحفظ تاني». السبب: {bad}")
        if st.button("🔁 جرّب الحفظ تاني", key="sm_retry_save", type="primary", use_container_width=True):
            for w in list(wss):
                _save(st, ctx, w, "✅ اتحفظ")
            st.rerun()

    # ───── اختيار الورشة ─────
    labels = ["➕ ورشة جديدة"] + [f"💬 {w.get('topic') or 'بدون اسم'} · {len(w.get('videos') or [])} منشور · "
                                  f"{yw.fmt_date(w.get('created_at'))[:10]}" for w in wss]
    ids = [None] + [w["id"] for w in wss]
    active = st.session_state.get("sm_active", "?")
    if active not in ids:
        try:
            qa = st.query_params.get("sm", "")
        except Exception:
            qa = ""
        if qa in ids:
            active = qa
        elif wss:
            active = max(wss, key=lambda w: str(w.get("updated_at") or w.get("created_at") or ""))["id"]
        st.session_state["sm_active"] = active
    idx = ids.index(active) if active in ids else 0
    choice = st.selectbox(f"📂 الورشة (عندك {len(wss)} ورشة محفوظة)" if wss else "📂 الورشة", labels, index=idx, key="sm_pick")
    new_active = ids[labels.index(choice)]
    if new_active != active:
        st.session_state["sm_active"] = new_active

    if new_active is None:
        with st.container(border=True):
            st.markdown("#### 1️⃣ الموضوع")
            topic = st.text_input("📝 الموضوع اللي اتثار", key="sm_new_topic", placeholder="مثال: رفع أسعار البنزين")
            terms = st.text_input("🔑 كلمات البحث (افصل بينها بفاصلة أو نقطة)", key="sm_new_terms",
                                  placeholder="البنزين، الوقود، المحروقات، الأسعار")
            if st.button("🚀 ابدأ الورشة", type="primary", use_container_width=True, key="sm_create"):
                if not topic.strip():
                    st.warning("اكتب الموضوع الأول.")
                else:
                    ws = sw.new_workshop(topic, terms or topic)
                    wss.insert(0, ws)
                    st.session_state["sm_active"] = ws["id"]
                    _save(st, ctx, ws, "✅ الورشة اتعملت")
                    st.rerun()
        return

    ws = next(w for w in wss if w["id"] == new_active)
    wid = ws["id"]
    try:
        if st.query_params.get("sm", "") != wid:
            st.query_params["sm"] = wid
    except Exception:
        pass

    with st.container(border=True):
        st.markdown(f"#### 1️⃣ الموضوع: {html.escape(ws.get('topic') or '')}")
        t1 = st.text_input("📝 الموضوع", value=ws.get("topic", ""), key=_k(wid, "topic"))
        t2 = st.text_input("🔑 كلمات البحث (افصل بفاصلة أو نقطة)", value=ws.get("terms", ""), key=_k(wid, "terms"))
        if (t1, t2) != (ws.get("topic", ""), ws.get("terms", "")):
            if st.button("💾 احفظ التعديل", key=_k(wid, "save_topic")):
                ws["topic"], ws["terms"] = t1.strip(), t2.strip()
                _save(st, ctx, ws)
                st.rerun()

    _step_collect(st, ctx, ws)
    _post_list(st, ctx, ws)
    if not yw.picked(ws):
        st.info("👆 جمّع منشورات واختار اللي عايزها، وبعدين هتظهر خطوات التحليل.")
        _tools(st, ctx, wss, ws)
        return

    n_mine, n_grok = yw.track_counts(ws)
    with st.container(border=True):
        st.markdown("#### 🧭 هتشتغل على أنهي مجموعة؟")
        opts = ([f"📌 المنشورات اللي جبتها بنفسي ({n_mine})"] if n_mine else []) + \
               ([f"🤖 المنشورات اللي جت من Grok ({n_grok})"] if n_grok else [])
        if len(opts) > 1:
            pick = st.radio("المجموعة", opts, key=_k(wid, "track"), label_visibility="collapsed")
            st.caption("كل مجموعة ليها برومبتات جيميناي وردوده لوحدها، ومفيش خلط بينهم.")
        else:
            pick = opts[0]
            st.caption("دلوقتي عندك " + pick + " بس.")
        track = "mine" if pick.startswith("📌") else "search"
        size = st.radio("كام منشور في كل دفعة؟", [5, 10, 15], index=1, horizontal=True, key=_k(wid, "bsize", track),
                        help="المنشورات قصيرة عن الفيديوهات، فـ10 مناسبة. (الدفعات اللي اتحفظ ردها مابتتغيرش)")
    view, batches = yw.track_view(ws, track, size)
    dups = sw.duplicates(view["videos"])
    _step_batches(st, ctx, view, batches, pw)
    _step_map(st, ctx, view, dups, pw)
    _step_verify(st, ctx, view, pw)
    _step_layers(st, ctx, view, pw)
    _step_script(st, ctx, view, pw)
    _tools(st, ctx, wss, ws)


# ───────── 2️⃣ التجميع ─────────

def _period(st, ws, wid):
    opts = list(yw.PERIODS) + [CUSTOM]
    period = st.radio("📅 الفترة", opts, index=opts.index(ws["period_choice"]) if ws.get("period_choice") in opts else 2,
                      key=_k(wid, "period"))
    since = until = None
    if period == CUSTOM:
        today = datetime.now(yw.CAIRO).date()
        d_from0 = _parse_day(ws.get("date_from")) or (today - timedelta(days=6))
        d_to0 = _parse_day(ws.get("date_to")) or today
        c1, c2 = st.columns(2)
        d1 = c1.date_input("من تاريخ", value=min(d_from0, today), max_value=today, format="DD/MM/YYYY", key=_k(wid, "dfrom"))
        d2 = c2.date_input("لحد تاريخ", value=min(d_to0, today), max_value=today, format="DD/MM/YYYY", key=_k(wid, "dto"))
        _s, _u, days = yw.date_range(d1, d2)
        lo, hi = min(d1, d2), max(d1, d2)
        since, until = str(lo), str(hi)
        st.info(f"📅 يعني **{_days_ar(days, hi == today)}**" + ("" if hi == today else f" (من {lo:%d/%m} لـ {hi:%d/%m})"))
    else:
        days = yw.PERIODS[period]
        today = datetime.now(yw.CAIRO).date()
        since, until = str(today - timedelta(days=max(0, days - 1))), str(today + timedelta(days=1))
    if (period, since if period == CUSTOM else None) != (ws.get("period_choice"), ws.get("date_from") if period == CUSTOM else None):
        ws["period_choice"] = period
        ws["date_from"], ws["date_to"] = (since, until) if period == CUSTOM else (None, None)
    return days, since, until


def _add(st, ctx, ws, new, what):
    ws["videos"], added = sw.merge(ws.get("videos") or [], new)
    _save(st, ctx, ws, f"✅ اتضاف {added} منشور جديد {what}")
    st.session_state["sm_msg"] = (f"✅ اتضاف {added} منشور جديد {what}" + (f" (و{len(new) - added} كانوا موجودين قبل كده)"
                                  if len(new) > added else ""))


def _step_collect(st, ctx, ws):
    wid = ws["id"]
    with st.container(border=True):
        st.markdown("#### 2️⃣ جمّع المنشورات")
        clear = st.session_state.pop("sm_clear", None)
        if clear:  # نفضّي المربع اللي اتضاف منه (لازم قبل ما المربع يترسم)
            st.session_state[clear] = ""
        if st.session_state.get("sm_msg"):
            st.success(st.session_state.pop("sm_msg"))
        days, since, until = _period(st, ws, wid)

        st.markdown("##### 🤖 الطريقة الأقوى لتويتر: Grok (ببلاش)")
        st.caption("1) انسخ البرومبت ده  2) دوس «افتح Grok» والزقه هناك  3) انسخ رد Grok كله والزقه في المربع اللي تحت  4) دوس «➕ ضيف».")
        c1, c2 = st.columns(2)
        count = c1.radio("كام منشور تطلب؟", [20, 30, 50], index=1, horizontal=True, key=_k(wid, "gcount"))
        note = c2.text_input("ملحوظة لـ Grok (لو حابب)", key=_k(wid, "gnote"),
                             placeholder="مثلاً: ركّز على حسابات الصحفيين المصريين")
        st.code(sw.build_grok_prompt(ws, days, since, until, count, note), language=None)
        st.link_button("🤖 افتح Grok", sw.grok_link(), use_container_width=True)
        greply = st.text_area("📥 الزق رد Grok هنا", height=260, key=_k(wid, "grok_reply"))
        if st.button("➕ ضيف المنشورات من رد Grok", key=_k(wid, "grok_add"), type="primary", use_container_width=True,
                     disabled=not greply.strip()):
            new = sw.parse_grok(greply)
            if not new:
                st.warning("ماقدرتش ألاقي منشورات في الرد ده. اتأكد إنك نسخت رد Grok كله، وإن كل منشور فيه «النص:».")
            else:
                _add(st, ctx, ws, new, "من Grok")
                st.session_state["sm_clear"] = _k(wid, "grok_reply")
                st.rerun()

        st.markdown("##### 📌 لينكات أو منشورات إنت جايبها")
        st.caption("• **لينكات تويتر:** لينك في كل سطر — المرصد بيجيب نص التغريدة وصاحبها لوحده.\n"
                   "• **منشور فيس (أو أي منشور):** الزق **النص نفسه** (ولو معاك اللينك حطه معاه). "
                   "لو هتلزق كذا منشور مرة واحدة حط بين كل واحد والتاني سطر فيه `---` بس.")
        pasted = st.text_area("🔗 الزق هنا", height=260, key=_k(wid, "paste"))
        c1, c2 = st.columns(2)
        plat = c1.selectbox("المنصة (للنص اللي ملوش لينك)", ["يتعرف لوحده من اللينك"] + sw.PLATFORMS, key=_k(wid, "plat"))
        author = c2.text_input("صاحب المنشور / اسم الصفحة (لو حابب)", key=_k(wid, "author"))
        if st.button("➕ ضيف", key=_k(wid, "paste_add"), type="primary", use_container_width=True, disabled=not pasted.strip()):
            diag = []
            with st.spinner("بجيب نصوص التغريدات…"):
                new = sw.from_paste(pasted, "" if plat.startswith("يتعرف") else plat, author, True, diag)
            ws["diag"] = (diag + (ws.get("diag") or []))[:60]
            _add(st, ctx, ws, new, "إنت جبتهم")
            st.session_state["sm_clear"] = _k(wid, "paste")
            st.rerun()

        with st.expander("🔎 دوّر بنفسك في تويتر وفيس"):
            st.link_button("𝕏 دوّر في تويتر على كلماتك في الفترة دي", sw.x_search_link(ws, since, until), use_container_width=True)
            st.link_button("📘 دوّر في فيس بوك", sw.fb_search_link(ws), use_container_width=True)
            st.link_button("🔍 دوّر في منشورات الفيس العامة من جوجل (آخر أسبوع)", sw.google_fb_link(ws), use_container_width=True)
            st.caption("أي منشور يعجبك انسخ لينكه (تويتر) أو نصه (فيس) والزقه في المربع اللي فوق.")


def _post_card(p):
    meta = [f"{PLAT_ICON.get(p.get('platform'), '💬')} {html.escape(p.get('platform') or '')}",
            f"👤 {html.escape(p.get('author') or 'مش معروف')}",
            f"🕒 {html.escape(str(p.get('published') or ''))}" if p.get("published") else "",
            f"📊 {html.escape(p.get('engagement') or '')}" if p.get("engagement") else "",
            SRC_LABEL.get(p.get("via"), html.escape(p.get("via") or ""))]
    text = html.escape(str(p.get("text") or "")).replace("\n", "<br>")
    link = (f"<div class='meta'><a href='{html.escape(p['url'], quote=True)}' target='_blank'>🔗 افتح المنشور</a></div>"
            if p.get("url") else "")
    return (f"<div class='meta'>{' · '.join(m for m in meta if m)}</div>"
            f"<div style='font-size:1.15rem;line-height:1.9;margin:.4rem 0'>{text or '<i>⚠️ النص مش موجود — الزقه تحت</i>'}</div>{link}")


def _post_list(st, ctx, ws):
    wid = ws["id"]
    posts = ws.get("videos") or []
    if not posts:
        return
    with st.container(border=True):
        st.markdown(f"**عندك {len(posts)} منشور · مختار منهم {len(yw.picked(ws))}** (شيل العلامة من أي منشور مش عايزه)")
        c1, c2, c3 = st.columns(3)
        if c1.button("✅ اختار الكل", key=_k(wid, "all"), use_container_width=True):
            for p in posts:
                p["picked"] = True
            _save(st, ctx, ws)
            st.rerun()
        if c2.button("⬜ شيل الكل", key=_k(wid, "none"), use_container_width=True):
            for p in posts:
                p["picked"] = False
            _save(st, ctx, ws)
            st.rerun()
        if c3.button("🧹 امسح غير المختارة", key=_k(wid, "drop"), use_container_width=True):
            ws["videos"] = [p for p in posts if p.get("picked", True)]
            _save(st, ctx, ws, "اتمسحت")
            st.rerun()
        dups = sw.duplicates(yw.picked(ws))
        if dups:
            with st.expander(f"🧬 نصوص متكررة في حسابات مختلفة ({len(dups)}) — ممكن تكون حملة أو نسخ ولزق"):
                for i, g in enumerate(dups, 1):
                    st.markdown(f"**{i}) {len(g)} منشور:** " + "، ".join(html.escape(x.get("author") or "؟") for x in g))
                    st.caption(sw._first_line(g[0].get("text"), 220))
        changed = False
        mine = [p for p in posts if yw.is_mine(p)]
        grok = [p for p in posts if not yw.is_mine(p)]
        for head, ps in ((f"📌 المنشورات اللي جبتها بنفسك ({len(mine)})", mine), (f"🤖 المنشورات اللي جت من Grok ({len(grok)})", grok)):
            if not ps:
                continue
            st.markdown(f"#### {head}")
            for p in ps:
                with st.container(border=True):
                    st.markdown(_post_card(p), unsafe_allow_html=True)
                    if p.get("needs_text") or not p.get("text"):
                        t = st.text_area("✍️ الزق نص المنشور هنا", key=_k(wid, "fix", p["id"]), height=140)
                        if t.strip() and st.button("💾 احفظ النص", key=_k(wid, "fixs", p["id"])):
                            p["text"], p["title"] = t.strip(), sw._first_line(t)
                            p.pop("needs_text", None)
                            _save(st, ctx, ws)
                            st.rerun()
                    val = st.checkbox("مختار", value=p.get("picked", True), key=_k(wid, "pick", p["id"]))
                    if val != p.get("picked", True):
                        p["picked"] = val
                        changed = True
        if changed:
            _save(st, ctx, ws, "✅ الاختيار اتحفظ")


# ───────── 3️⃣ – 7️⃣ جيميناي ─────────

def _has(ws, field):
    v = ws.get(field)
    return any(str(x).strip() for x in v.values()) if isinstance(v, dict) else bool(str(v or "").strip())


def _step_batches(st, ctx, ws, batches, pw):
    wid = _wid(ws)
    mine = ws.get("track") == "mine"
    with st.container(border=True):
        st.markdown("#### 3️⃣ جيميناي يحلل " + ("📌 منشوراتك" if mine else "🤖 منشورات Grok"))
        done = sum(1 for n, _ in batches if str((ws.get("summaries") or {}).get(str(n), "")).strip())
        st.progress(done / max(1, len(batches)), text=f"خلصت {done} من {len(batches)} دفعة")
        start = 1
        first_open = next((n for n, _ in batches if not str((ws.get("summaries") or {}).get(str(n), "")).strip()), None)
        for n, b in batches:
            has = bool(str((ws.get("summaries") or {}).get(str(n), "")).strip())
            with st.expander(f"{'✅' if has else '⏳'} الدفعة {n} (منشور {start} لـ {start + len(b) - 1})", expanded=n == first_open):
                st.code(pw(sw.build_batch_prompt(ws, b, n, len(batches), start)), language=None)
                _copy_hint(st)
                _paste_box(st, ctx, ws, "summaries", f"📥 رد جيميناي على الدفعة {n}", _k(wid, "sum", n, *[p["id"] for p in b]),
                           sub=str(n), freeze=[p["id"] for p in b])
            start += len(b)


def _step_map(st, ctx, ws, dups, pw):
    wid = _wid(ws)
    if not _has(ws, "summaries"):
        return
    with st.container(border=True):
        st.markdown("#### 4️⃣ خريطة الكلام: الحكايات والمزاج والحملات")
        with st.expander("📋 برومبت الخريطة", expanded=not _has(ws, "map_text")):
            st.code(pw(sw.build_map_prompt(ws, dups)), language=None)
            _copy_hint(st)
        _paste_box(st, ctx, ws, "map_text", "📥 رد جيميناي (الخريطة)", _k(wid, "map"))


def _step_verify(st, ctx, ws, pw):
    wid = _wid(ws)
    if not (_has(ws, "map_text") or _has(ws, "summaries")):
        return
    with st.container(border=True):
        st.markdown("#### 5️⃣ اتأكد: إشاعة ولا حقيقة؟")
        extra = st.text_area("ادعاءات زيادة عايز تتأكد منها (لو حابب)", key=_k(wid, "vextra"), height=100)
        with st.expander("📋 برومبت التأكد", expanded=not _has(ws, "verify_text")):
            st.code(pw(sw.build_verify_prompt(ws, extra)), language=None)
            _copy_hint(st)
        _paste_box(st, ctx, ws, "verify_text", "📥 رد جيميناي (التأكد)", _k(wid, "verify"))


def _step_layers(st, ctx, ws, pw):
    wid = _wid(ws)
    if not (_has(ws, "map_text") or _has(ws, "summaries")):
        return
    with st.container(border=True):
        st.markdown("#### 🧅 ما وراء الخبر (الطبقات الأربعة)")
        statement = st.text_area("بيان أو خبر معين عايز تفصّصه (لو حابب)", key=_k(wid, "lstmt"), height=100)
        focus = st.text_input("سؤالك بالتحديد (لو حابب)", key=_k(wid, "lfocus"))
        with st.expander("📋 برومبت الطبقات الأربعة", expanded=not _has(ws, "layers_text")):
            st.code(pw(sw.build_layers_prompt(ws, statement, focus)), language=None)
            _copy_hint(st)
        _paste_box(st, ctx, ws, "layers_text", "📥 رد جيميناي (ما وراء الخبر)", _k(wid, "layers"))


def _step_script(st, ctx, ws, pw):
    wid = _wid(ws)
    if not _has(ws, "map_text"):
        return
    with st.container(border=True):
        st.markdown("#### 7️⃣ السكريبت")
        styles = list(sw.STYLES)
        style = st.radio("الأسلوب", styles, index=styles.index(ws["style"]) if ws.get("style") in styles else 0, key=_k(wid, "style"))
        mins_opts = [3, 5, 7, 10, 15]
        mins = st.radio("المدة (دقايق)", mins_opts, index=mins_opts.index(ws["minutes"]) if ws.get("minutes") in mins_opts else 2,
                        horizontal=True, key=_k(wid, "mins"))
        if (style, mins) != (ws.get("style"), ws.get("minutes")):
            ws["style"], ws["minutes"] = style, mins
        with st.expander("📋 برومبت السكريبت", expanded=not _has(ws, "script_text")):
            st.code(pw(sw.build_script_prompt(ws, style, mins)), language=None)
            _copy_hint(st)
        _paste_box(st, ctx, ws, "script_text", "📥 السكريبت (رد جيميناي)", _k(wid, "script"), height=320)


def _tools(st, ctx, wss, ws):
    wid = ws["id"]
    with st.container(border=True):
        st.markdown("#### 🧰 الورشة كلها")
        st.download_button("⬇️ نزّل الورشة كلها في ملف نصي", ctx["pw"](sw.workshop_text(ws)),
                           file_name=f"social_workshop_{wid}.txt", mime="text/plain", use_container_width=True, key=_k(wid, "dl"))
        if ctx.get("to_dossiers"):
            st.markdown("**📤 ابعت الورشة للملفات والخيوط**")
            st.caption("كل منشور مختار هيدخل «الملفات والخيوط» ومعاه تحليله، ويتعامل كادعاء محتاج تحقق. ولو بعتّ تاني بيتبدل مش بيتكرر.")
            scope = st.radio("تروح فين؟", ["🌍 الملفات السياسية (المنطقة)", "🇪🇬 الشأن المصري"], horizontal=True, key=_k(wid, "scope"))
            mk = st.checkbox("📁 واعمل كمان «ملف متابعة» بنفس اسم الموضوع وكلماته", value=True, key=_k(wid, "mkfile"))
            if st.button("📤 ابعت للملفات والخيوط", key=_k(wid, "send"), use_container_width=True, type="primary"):
                msg = ctx["to_dossiers"](ws, "eg" if scope.startswith("🇪🇬") else "pol", mk)
                ws["sent_to"] = {"scope": scope, "at": yw.now_iso()}
                _save(st, ctx, ws, msg)
                st.success(msg)
            if ws.get("sent_to"):
                st.caption(f"آخر مرة اتبعتت: {ws['sent_to']['scope']} · {yw.fmt_date(ws['sent_to']['at'])}")
        if ws.get("events"):
            with st.expander("🧾 سجل ردود جيميناي المحفوظة (ابعته لـ Claude لو حاجة اختفت)"):
                st.code("\n".join(f"{yw.fmt_date(e.get('at'))} · {e.get('what')} · {e.get('chars')} حرف" for e in ws["events"]),
                        language=None)
        if ws.get("diag"):
            with st.expander("🔍 تشخيص التجميع"):
                st.code("\n".join(ws["diag"]), language=None)
        with st.expander("🗑️ امسح الورشة دي"):
            sure = st.checkbox("أيوه متأكد، امسحها", key=_k(wid, "del_sure"))
            if st.button("🗑️ امسح نهائي", key=_k(wid, "del"), disabled=not sure):
                wss[:] = [w for w in wss if w["id"] != wid]
                st.session_state["sm_active"] = wss[0]["id"] if wss else None
                if ctx.get("persist_on"):
                    ctx["persist"]()
                st.rerun()
