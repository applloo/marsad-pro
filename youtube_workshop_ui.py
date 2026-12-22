# -*- coding: utf-8 -*-
"""شاشة 🎬 ورشة يوتيوب (المكتبة ← ورشة يوتيوب). المنطق كله في youtube_workshop.py.
ctx من app.py: S, persist, persist_on, pw, api_key, search_sources(source_name, claim, days)"""
import hashlib
from datetime import date, datetime, timedelta
import html
import uuid

import youtube_workshop as yw



CUSTOM = "📅 من تاريخ معين"


def _parse_day(s):
    try:
        return date.fromisoformat(str(s)[:10]) if s else None
    except Exception:
        return None


def _days_ar(n, till_today=True):
    if n <= 1:
        return "النهاردة بس" if till_today else "يوم واحد"
    if n == 2:
        return "آخر يومين" if till_today else "يومين"
    word = "أيام" if n <= 10 else "يوم"
    return f"آخر {n} {word}" if till_today else f"{n} {word}"


def _k(*parts):
    return "yt_" + hashlib.md5("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:12]


def _wid(ws):
    """مفتاح الخانات: كل مسار ليه خاناته لوحده عشان ماتتلخبطش"""
    return ws["id"] + (getattr(ws, "sfx", "") or "")


def _rk(ws, field):
    return ws.rk(field) if hasattr(ws, "rk") else field


def _save(st, ctx, ws, msg="✅ اتحفظ"):
    """9.23: نتيجة الحفظ بتتسجل وبتفضل ظاهرة (قبل كده التحذير كان بيختفي فوراً مع تحديث الصفحة)"""
    ws = getattr(ws, "real", ws)  # 9.29: لو جالنا شباك مسار، بنحفظ الورشة الحقيقية
    ws["updated_at"] = yw.now_iso()
    if not ctx.get("persist_on"):
        st.toast(msg)
        return
    if ctx.get("save_ws"):
        ok, note = ctx["save_ws"](ws)
    else:
        ok, note = ctx["persist"](), ""
    if ws.get("events"):
        ws["events"][0]["ok"] = bool(ok)
    log = st.session_state.setdefault("yt_save_log", [])
    log.insert(0, f"{yw.fmt_date(yw.now_iso())} · {'✅' if ok else '❌'} · {ws.get('topic', '')[:30]} · {note or msg}")
    del log[40:]
    if ok:
        st.session_state["yt_save_bad"] = None
        st.toast(msg + (" (بطريقة الأمان)" if note else ""))
    else:
        st.session_state["yt_save_bad"] = note or "الحفظ الدائم ماتمّش"
        st.toast("❌ الحفظ الدائم ماتمّش — شوف الرسالة الحمرا فوق")


def _create_log(st, prefix, line):
    log = st.session_state.setdefault(prefix + "_create_log", [])
    log.insert(0, f"{yw.fmt_date(yw.now_iso())} · {line}")
    del log[20:]


def _pick_workshop(st, wss, prefix, icon, unit):
    """9.33: اختيار الورشة بالدوس بس، من غير خانة بتتكتب فيها.
    قبل كده كانت قايمة شكلها خانة كتابة، فاسم الورشة الجديدة كان بيتكتب فيها وتطلع No results.
    بيرجع رقم الورشة المفتوحة، أو None لو هنعمل ورشة جديدة"""
    ids = [w["id"] for w in wss]
    act = prefix + "_active"
    active = st.session_state.get(act, "?")
    if active is not None and active not in ids:
        try:
            qa = st.query_params.get(prefix, "")
        except Exception:
            qa = ""
        if qa in ids:
            active = qa
        elif wss:
            active = max(wss, key=lambda w: str(w.get("updated_at") or w.get("created_at") or ""))["id"]
        else:
            active = None
        st.session_state[act] = active
    if not wss:
        return None
    if active is not None:
        if st.button("➕ اعمل ورشة جديدة", key=prefix + "_new_btn", type="primary", use_container_width=True):
            st.session_state[act] = None
            st.rerun()
    with st.expander(f"📂 الورش المحفوظة ({len(wss)}) — دوس على اللي عايز تفتحها", expanded=active is None):
        def label(i):
            w = wss[ids.index(i)]
            return (f"{icon} {w.get('topic') or 'بدون اسم'} · {len(w.get('videos') or [])} {unit} · "
                    f"{yw.fmt_date(w.get('created_at'))[:10]}")
        # المفتاح بيتغير مع الورشة المفتوحة، عشان الاختيار القديم مايفضلش لازق ويرجّعك لورا
        got = st.radio("الورش", ids, index=ids.index(active) if active in ids else None, format_func=label,
                       key=f"{prefix}_pick_{st.session_state.get(prefix + '_pick_n', 0)}_{active or 'new'}_{len(ids)}", label_visibility="collapsed")
    if got is not None and got != active:
        st.session_state[act] = got
        st.session_state[prefix + "_pick_n"] = st.session_state.get(prefix + "_pick_n", 0) + 1
        st.rerun()
    return active


def _new_form(st, ctx, wss, prefix, make, ph_topic, ph_terms, hint):
    """9.33: نموذج واحد بيتبعت كله مرة واحدة، عشان الدوسة على الزرار ماتضيعش لما الكيبورد يقفل والصفحة تتحرك"""
    with st.form(prefix + "_new_form", clear_on_submit=False):
        st.markdown("#### 1️⃣ ورشة جديدة")
        topic = st.text_input("📝 اكتب الموضوع هنا", key=prefix + "_new_topic", placeholder=ph_topic)
        terms = st.text_input("🔑 كلمات البحث (افصل بينها بفاصلة أو نقطة) — ممكن تسيبها فاضية", key=prefix + "_new_terms",
                              placeholder=ph_terms)
        st.caption(hint)
        go = st.form_submit_button("🚀 ابدأ الورشة", type="primary", use_container_width=True)
    if go:
        topic, terms = topic.strip(), terms.strip()
        if not (topic or terms):
            _create_log(st, prefix, "الزرار اتداس بس الموضوع فاضي")
            st.warning("اكتب الموضوع الأول في خانة «📝 اكتب الموضوع هنا».")
        else:
            ws = make(topic or terms, terms or topic)
            wss.insert(0, ws)
            st.session_state[prefix + "_active"] = ws["id"]
            _save(st, ctx, ws, "✅ الورشة اتعملت")
            bad = st.session_state.get("yt_save_bad")
            _create_log(st, prefix, f"اتعملت «{ws.get('topic', '')[:40]}» · " + (
                "التخزين الدائم مقفول" if not ctx.get("persist_on") else f"❌ الحفظ: {bad}" if bad else "✅ اتحفظت"))
            st.session_state[prefix + "_flash"] = f"✅ ورشة «{ws.get('topic', '')}» اتعملت. كمّل من الخطوة 2️⃣ تحت."
            st.rerun()
    if st.session_state.get(prefix + "_create_log"):
        with st.expander("🔍 سجل إنشاء الورش (صوّره لـ Claude لو ورشة ماتعملتش)"):
            st.code("\n".join(st.session_state[prefix + "_create_log"]), language=None)


def _all_channels(store):
    out = [dict(c, custom=False) for c in yw.DEFAULT_CHANNELS]
    out += [dict(c, custom=True) for c in store.get("yt_channels") or []]
    return out


def _video_card(v):
    meta = [f"📺 {html.escape(v.get('channel') or 'قناة غير معروفة')}" + (f" ({html.escape(v['country'])})" if v.get("country") else ""),
            f"🕒 {html.escape(yw.fmt_date(v.get('published')))}" if v.get("published") else "",
            f"⏱️ {v['minutes']} دقيقة" if v.get("minutes") else "",
            f"👁️ {v['views']:,}" if v.get("views") else "",
            f"📥 {html.escape(v.get('via') or '')}"]
    return (f"<img class='thumb' src='{yw.thumb_url(v['id'])}' loading='lazy' referrerpolicy='no-referrer' "
            "onerror=\"this.style.display='none'\" alt=''>"
            f"<div class='title'><a href='{html.escape(v['url'], quote=True)}' target='_blank'>{html.escape(v.get('title') or v['url'])}</a></div>"
            f"<div class='meta'>{' · '.join(m for m in meta if m)}</div><div style='clear:both'></div>")


def render(st, ctx):
    S = ctx["S"]
    store = S()
    store.setdefault("yt_workshops", [])
    store.setdefault("yt_channels", [])
    wss = store["yt_workshops"]
    pw = ctx["pw"]

    st.markdown("### 🎬 ورشة يوتيوب: موضوع واحد من كل القنوات")
    st.caption("موضوع اتثار ← نجمع فيديوهات القنوات المصرية والعربية عنه ← جيميناي يلخص كل فيديو (واقعة / تصريح / رأي المذيع + المصادر) "
               "← خريطة المواضيع ← نتأكد من المصادر ← تختار أسلوب السكريبت. كل البرومبتات بتتنسخ وتتلزق في جيميناي، فمفيش أي تكلفة.")
    if not ctx.get("persist_on"):
        st.info("ℹ️ التخزين الدائم مش شغال: الورشة هتفضل موجودة لحد ما تقفل الصفحة بس.")

    bad = st.session_state.get("yt_save_bad")
    if bad:
        st.error("❌ **آخر حفظ ماتمّش!** الشغل لسه موجود في الصفحة المفتوحة دي بس — **ماتقفلهاش ولا تعملها تحديث**. "
                 f"دوس «جرّب الحفظ تاني». السبب: {bad}")
        if st.button("🔁 جرّب الحفظ تاني (كل الورش)", key="yt_retry_save", type="primary", use_container_width=True):
            for w in list(wss):
                _save(st, ctx, w, "✅ اتحفظ")
            st.rerun()
    _rescue_box(st, ctx, wss)
    _key_box(st, ctx)
    _hot_box(st, ctx, store, wss)

    # ───── اختيار الورشة ─────
    active = _pick_workshop(st, wss, "yt", "🎬", "فيديو")
    if active is None:
        _new_form(st, ctx, wss, "yt", yw.new_workshop, "مثال: الحوثيين وسفن البحر الأحمر", "الحوثيين، البحر الأحمر، سفينة",
                  "الكلمات دي هي اللي بندوّر بيها في عناوين الفيديوهات. لو سبتها فاضية هندوّر بالموضوع نفسه.")
        return
    if st.session_state.get("yt_flash"):
        st.success(st.session_state.pop("yt_flash"))

    ws = next(w for w in wss if w["id"] == active)
    wid = ws["id"]
    try:
        if st.query_params.get("yt", "") != wid:
            st.query_params["yt"] = wid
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

    _step_collect(st, ctx, store, ws)
    vids = yw.picked(ws)
    if not vids:
        st.info("👆 هات فيديوهات واختار اللي عايزه، وبعدين هتظهر خطوات التلخيص.")
        _tools(st, ctx, wss, ws)
        return
    # 9.29: مسارين منفصلين — فيديوهاتك اللي اخترتها لوحدها، وفيديوهات البحث لوحدها، وكل واحد ليه برومبتاته وردوده
    n_mine, n_search = yw.track_counts(ws)
    with st.container(border=True):
        st.markdown("#### 🧭 هتشتغل على أنهي مجموعة؟")
        opts = ([f"📌 فيديوهاتي اللي اخترتها ({n_mine})"] if n_mine else []) + ([f"🔎 فيديوهات القنوات والبحث ({n_search})"] if n_search else [])
        if len(opts) > 1:
            pick = st.radio("المجموعة", opts, key=_k(wid, "track"), label_visibility="collapsed")
            st.caption("كل مجموعة ليها برومبتات جيميناي وردوده لوحدها، ومفيش خلط بينهم. تقدر تخلّص واحدة وبعدين ترجع للتانية.")
        else:
            pick = opts[0]
            st.caption("دلوقتي عندك " + pick + " بس.")
        track = "mine" if pick.startswith("📌") else "search"
        size = st.radio("كام فيديو في كل دفعة؟", [3, 5, 8], index=1, horizontal=True, key=_k(wid, "bsize", track),
                        help="جيميناي بيدقق أكتر لما الدفعة صغيرة. 5 مناسبة. (الدفعات اللي اتحفظ ردها مابتتغيرش)")
    if yw.freeze_legacy(ws, st.session_state.get(_k(wid, "bsize"), 5)):
        _save(st, ctx, ws, "✅ ثبّتنا الدفعات القديمة على فيديوهاتها")
    view, batches = yw.track_view(ws, track, size)
    _step_summaries(st, ctx, view, batches, pw)
    _step_map(st, ctx, view, pw)
    _step_verify(st, ctx, view, pw)
    _step_layers(st, ctx, view, pw)
    _step_script(st, ctx, view, pw)
    _tools(st, ctx, wss, ws)


def _wscore(w):
    n = sum(1 for f in ("summaries", "summaries_mine") for x in (w.get(f) or {}).values() if str(x).strip())
    return (n, bool((w.get("map_text") or "").strip()), bool((w.get("verify_text") or "").strip()),
            bool((w.get("layers_text") or "").strip()), bool((w.get("script_text") or "").strip()), str(w.get("updated_at") or ""))


def _rescue_box(st, ctx, wss):
    """🛟 GitHub محتفظ بكل حفظة قديمة للتخزين. بندوّر فيها على كل ورشة ونجيب أكتر نسخة كان فيها شغل"""
    if not ctx.get("list_versions"):
        return
    with st.expander("🛟 ورشة أو مفتاح اختفى؟ رجّعه من النسخ المحفوظة القديمة"):
        st.caption("كل مرة المرصد بيحفظ، بيتعمل نسخة. هنا بدوّر في آخر 30 نسخة على كل ورشة، وأجيبلك أكتر نسخة كان فيها ردود جيميناي.")
        if st.button("🔎 دوّر في النسخ القديمة", key="yt_rescue_go", use_container_width=True):
            from concurrent.futures import ThreadPoolExecutor
            found, errs, keys_found = {}, [], {}
            with st.spinner("بدوّر في النسخ القديمة… (ممكن ياخد دقيقة)"):
                try:
                    versions = ctx["list_versions"]()
                except Exception as e:
                    versions = []
                    errs.append(f"مقدرتش أجيب قايمة النسخ ({type(e).__name__})")

                def one(v):
                    try:
                        return v, ctx["load_version"](v["version"])
                    except Exception as e:
                        errs.append(f"نسخة {v.get('at', '')[:16]}: {type(e).__name__}")
                        return v, {}

                with ThreadPoolExecutor(max_workers=6) as ex:
                    for v, data in ex.map(one, versions):
                        for kr in (data.get("ai_settings") or {}).get("yt_keys") or []:
                            if kr.get("id") and kr.get("enc"):
                                keys_found.setdefault(kr["id"], kr)
                        for w in data.get("yt_workshops") or []:
                            if not w.get("id"):
                                continue
                            cur = found.get(w["id"])
                            if cur is None or _wscore(w) > _wscore(cur[0]):
                                found[w["id"]] = (w, v.get("at", ""))
            st.session_state["yt_rescue"] = {"items": sorted(found.values(), key=lambda t: _wscore(t[0])[-1], reverse=True),
                                             "n": len(versions), "errs": errs, "keys": list(keys_found.values())}
        res = st.session_state.get("yt_rescue")
        if not res:
            return
        st.caption(f"اتدوّر في {res['n']} نسخة.")
        have = {k.get("id") for k in ctx.get("keys") or []}
        lost_keys = [k for k in res.get("keys") or [] if k.get("id") not in have]
        if lost_keys and ctx.get("restore_keys"):
            st.markdown(f"**🔑 لقيت {len(lost_keys)} مفتاح يوتيوب كانوا محفوظين واتمسحوا:** "
                        + "، ".join(html.escape(k.get("name") or "مفتاح") for k in lost_keys))
            if st.button(f"🛟 رجّع المفاتيح دي ({len(lost_keys)})", key="yt_rescue_keys", type="primary", use_container_width=True):
                ctx["restore_keys"](lost_keys)
                st.session_state["yt_key_msg"] = (True, f"🛟 رجعت {len(lost_keys)} مفتاح، وكلهم متشفّرين زي ما كانوا.")
                st.session_state.pop("yt_rescue", None)
                st.rerun()
        if not res["items"]:
            st.warning("ملقيتش أي ورشة في النسخ القديمة — يعني الشغل ده مااتحفظش على GitHub خالص. "
                       "ردود جيميناي لسه موجودة في محادثة جيميناي نفسها: افتحها وانسخ كل رد والزقه تاني في دفعته.")
        for i, (w, at) in enumerate(res["items"]):
            sc = _wscore(w)
            here = next((x for x in wss if x.get("id") == w["id"]), None)
            with st.container(border=True):
                st.markdown(f"**🎬 {html.escape(w.get('topic') or 'بدون اسم')}** — {len(w.get('videos') or [])} فيديو · "
                            f"{sc[0]} دفعة ملخّصة · خريطة {'✅' if sc[1] else '—'} · تحقق {'✅' if sc[2] else '—'} · "
                            f"طبقات {'✅' if sc[3] else '—'} · سكريبت {'✅' if sc[4] else '—'}  \nآخر حفظ للنسخة دي: {yw.fmt_date(at)}")
                if here is not None and _wscore(here)[:5] >= sc[:5]:
                    st.caption("✅ موجودة عندك دلوقتي بنفس الشغل أو أكتر — مش محتاجة ترجيع. افتحها من «📂 الورش المحفوظة».")
                    continue
                if st.button("🛟 رجّع الورشة دي", key=f"yt_rescue_{i}", type="primary", use_container_width=True):
                    wss[:] = [w] + [x for x in wss if x.get("id") != w["id"]]
                    st.session_state["yt_active"] = w["id"]
                    _save(st, ctx, w, "🛟 الورشة رجعت واتحفظت")
                    st.session_state.pop("yt_rescue", None)
                    st.rerun()
        if res.get("errs"):
            with st.expander("🔍 تشخيص"):
                st.code("\n".join(res["errs"][:30]), language=None)


def _key_status(k):
    if k["source"] == "broken":
        return "⚠️ مش عارف أفكّه — امسحه وحطه تاني"
    if k.get("out_today"):
        return "⏳ حصة النهاردة خلصت (بترجع حوالي 10 الصبح)"
    m = k.get("last_msg") or ""
    if m.startswith("❌"):
        return m[:90]
    return "✅ جاهز" + (" (اتجرب)" if m.startswith("✅") else "")


def _key_box(st, ctx):
    """🔑 مفاتيح يوتيوب: كذا مفتاح (كل حساب بمفتاحه)، متشفّرين، والتطبيق بيقلب على اللي بعده لما حصة واحد تخلص"""
    keys = ctx.get("keys") or []
    ready = [k for k in keys if k.get("key") and not k.get("out_today")]
    title = (f"🔑 مفاتيح يوتيوب: {len(keys)} مفتاح · {len(ready)} جاهز" if keys
             else "🔑 مفاتيح يوتيوب: لسه ماتحطش ولا مفتاح (للبحث العام في كل يوتيوب)")
    with st.expander(title, expanded=any(k["source"] == "broken" for k in keys)):
        st.caption("حط مفتاح لكل حساب جوجل عندك. المرصد بيستعمل اللي فوق الأول، ولما حصته المجانية بتاعة النهاردة تخلص "
                   "بيقلب على اللي بعده لوحده. كل المفاتيح متحفوظة متشفّرة، ومابتبانش تاني كاملة.")
        for n, k in enumerate(keys):
            with st.container(border=True):
                st.markdown(f"**{n + 1}) {html.escape(k['name'])}** · `{k.get('masked') or '—'}`  \n{html.escape(_key_status(k))}")
                if k["source"] == "secrets":
                    st.caption("ده متحط في Secrets بتاعة Streamlit، فبيتغير أو يتمسح من هناك بس.")
                c = st.columns(4)
                if c[0].button("🧪 جرّب", key=f"ytk_t_{k['id']}", use_container_width=True, disabled=not k.get("key")):
                    with st.spinner("بجرّب…"):
                        ok, msg = ctx["test_key"](k["key"])
                    ctx["note_key"](k["id"], ok, msg)
                    st.session_state["yt_key_msg"] = (ok, f"«{k['name']}»: {msg}")
                    st.rerun()
                if k["source"] == "secrets":
                    continue
                if c[1].button("⬆️ لفوق", key=f"ytk_u_{k['id']}", use_container_width=True, disabled=n == 0 or keys[n - 1]["source"] == "secrets"):
                    ctx["move_key"](k["id"], -1)
                    st.rerun()
                if c[2].button("⬇️ لتحت", key=f"ytk_d_{k['id']}", use_container_width=True, disabled=n == len(keys) - 1):
                    ctx["move_key"](k["id"], 1)
                    st.rerun()
                if c[3].checkbox("🗑️ امسح", key=f"ytk_x_{k['id']}"):
                    st.warning(f"هتمسح مفتاح «{k['name']}» نهائي؟")
                    if st.button("🗑️ أيوه امسحه", key=f"ytk_xx_{k['id']}"):
                        ctx["delete_key"](k["id"])
                        st.rerun()
                new_name = st.text_input("الاسم", value=k["name"], key=f"ytk_n_{k['id']}", label_visibility="collapsed")
                if new_name.strip() and new_name.strip() != k["name"]:
                    if st.button("💾 احفظ الاسم", key=f"ytk_ns_{k['id']}"):
                        ctx["rename_key"](k["id"], new_name)
                        st.rerun()
        if st.session_state.get("yt_key_msg"):
            ok, msg = st.session_state.pop("yt_key_msg")
            (st.success if ok else (st.warning if "⚠️" in msg else st.error))(msg)

        if not ctx.get("can_save_key"):
            st.info("ℹ️ حفظ المفاتيح محتاج التخزين الدائم وكلمة سر السيرفر (ADMIN_KEY أو GITHUB_TOKEN في Secrets).")
            return
        st.markdown("**➕ ضيف مفتاح جديد**")
        nm = st.text_input("اسم الحساب (عشان تفتكره)", key="yt_key_name", placeholder="مثلاً: حساب الشغل، حساب ياسين…")
        new_key = st.text_input("الزق المفتاح هنا", type="password", key="yt_key_input", placeholder="AIzaSy…")
        if st.button("🧪 جرّب المفتاح واحفظه متشفّر", key="yt_key_save", type="primary", use_container_width=True):
            kk = (new_key or "").strip().strip('"').strip("'")
            if not kk:
                st.warning("الزق المفتاح الأول.")
            else:
                with st.spinner("بجرّب المفتاح مع يوتيوب…"):
                    ok, msg = ctx["test_key"](kk)
                if ok or msg.startswith("⚠️"):
                    saved = ctx["add_key"](nm.strip(), kk)
                    for w in ("yt_key_input", "yt_key_name"):
                        st.session_state.pop(w, None)
                    st.session_state["yt_key_msg"] = (True, f"{msg} {saved}")
                    st.rerun()
                else:
                    st.error(msg + " — ماحفظتوش.")
        with st.expander("📘 أعمل المفتاح إزاي؟ (مرة واحدة لكل حساب، ببلاش)"):
            st.markdown(
                "1. افتح **console.cloud.google.com** بحساب جوجل اللي عايز تعمل منه المفتاح.\n"
                "2. فوق اختار مشروع (أو اعمل واحد جديد).\n"
                "3. في البحث اللي فوق اكتب **YouTube Data API v3** وادخلها ودوس **Enable**.\n"
                "4. من القايمة: **APIs & Services** ← **Credentials** ← **Create credentials** ← **API key**.\n"
                "5. انسخ المفتاح (بيبدأ بـ AIza) والزقه هنا فوق، واكتب اسم الحساب، ودوس «جرّب واحفظ».\n\n"
                "كل مفتاح ببلاش وبيسمح بحوالي 100 بحث في اليوم. يعني 3 حسابات = حوالي 300 بحث. "
                "ومالوش علاقة باشتراك يوتيوب بريميوم.")


def _hot_box(st, ctx, store, wss):
    """🔥 مواضيع بتسخن: نفس الموضوع في قنوات كتير مرة واحدة"""
    with st.expander("🔥 مواضيع بتسخن دلوقتي في القنوات", expanded=False):
        st.caption("المرصد بيبص على آخر فيديوهات كل القنوات اللي في القايمة، ولو نفس الموضوع ظهر في كذا قناة مرة واحدة يبقى بيسخن. "
                   "ومن هنا تعمل ورشة عنه بدوسة. (والإشعار بيوصلك كمان على الموبايل لو فعّلته في إعدادات الإشعارات)")
        hours = st.radio("في آخر", [6, 12, 24, 48], index=2, horizontal=True, key="yt_hot_h", format_func=lambda h: f"{h} ساعة")
        mn = st.radio("الموضوع يبقى سخن لو ظهر في", [2, 3, 4, 5], index=1, horizontal=True, key="yt_hot_n",
                      format_func=lambda n: f"{n} قنوات أو أكتر")
        if st.button("🔥 دوّر على المواضيع اللي بتسخن", key="yt_hot_go", use_container_width=True, type="primary"):
            with st.spinner("ببص على آخر فيديوهات كل القنوات…"):
                vids, status, diag = yw.all_channel_videos(_all_channels(store), hours, ctx.get("api_key"),
                                                          store.setdefault("yt_channel_ids", {}))
            st.session_state["yt_hot"] = {"topics": yw.hot_topics(vids, mn), "n": len(vids), "status": status, "diag": diag,
                                          "hours": hours}
            if ctx.get("persist_on"):
                ctx["persist"]()  # بيحفظ أرقام القنوات اللي اتعرفت (الإشعارات على GitHub بتستعملها)
        hot = st.session_state.get("yt_hot")
        if not hot:
            return
        st.caption(f"اتفرّجت على {hot['n']} فيديو من {sum(1 for x in hot['status'].values() if x.startswith('✅'))} قناة في آخر {hot['hours']} ساعة.")
        if not hot["topics"]:
            st.info("مفيش موضوع ظهر في القنوات بالعدد ده. جرّب عدد قنوات أقل أو فترة أطول.")
        for i, t in enumerate(hot["topics"]):
            with st.container(border=True):
                st.markdown(f"**🔥 {html.escape(yw.topic_name(t))}** — في **{t['n_channels']} قنوات**: {html.escape('، '.join(t['channels']))}")
                for v in t["videos"][:4]:
                    st.markdown(f"- [{html.escape(v.get('title') or v['url'])}]({v['url']}) · {html.escape(v.get('channel') or '')}")
                if st.button("🎬 اعمل ورشة عن الموضوع ده", key=f"yt_hot_ws_{i}", use_container_width=True):
                    ws = yw.new_workshop(yw.topic_name(t), "، ".join(t["words"]))
                    ws["videos"] = [dict(v, picked=True) for v in t["videos"]]
                    wss.insert(0, ws)
                    st.session_state["yt_active"] = ws["id"]
                    _save(st, ctx, ws, "✅ الورشة اتعملت وفيها فيديوهات الموضوع")
                    st.rerun()
        if hot.get("diag"):
            with st.expander("🔍 تشخيص"):
                st.code("\n".join(hot["diag"][:40]) + "\n\n" + "\n".join(f"{k}: {v}" for k, v in hot["status"].items()), language=None)


def _step_collect(st, ctx, store, ws):
    wid = ws["id"]
    api_key = ctx.get("api_key")
    with st.container(border=True):
        st.markdown("#### 2️⃣ هات الفيديوهات")
        how = st.radio("منين؟", ["📺 قنوات بعينها", "🌐 بحث عام في كل يوتيوب", "📺 + 🌐 الاتنين"], horizontal=True, key=_k(wid, "how"))
        opts = list(yw.PERIODS) + [CUSTOM]
        period = st.radio("📅 الفترة", opts, index=opts.index(ws["period_choice"]) if ws.get("period_choice") in opts else 2,
                          horizontal=True, key=_k(wid, "period"))
        since = until = None
        if period == CUSTOM:
            today = datetime.now(yw.CAIRO).date()
            d_from0 = _parse_day(ws.get("date_from")) or (today - timedelta(days=6))
            d_to0 = _parse_day(ws.get("date_to")) or today
            c1, c2 = st.columns(2)
            d1 = c1.date_input("من تاريخ (بداية الموضوع)", value=min(d_from0, today), max_value=today, format="DD/MM/YYYY",
                               key=_k(wid, "dfrom"))
            d2 = c2.date_input("لحد تاريخ", value=min(d_to0, today), max_value=today, format="DD/MM/YYYY", key=_k(wid, "dto"))
            since, until, days = yw.date_range(d1, d2)
            lo, hi = min(d1, d2), max(d1, d2)
            st.info(f"📅 يعني **{_days_ar(days, hi == today)}**" + ("" if hi == today else f" (من {lo:%d/%m} لـ {hi:%d/%m})"))
            dates = (str(lo), str(hi))
        else:
            days = yw.PERIODS[period]
            dates = (None, None)
        mode = "all" if st.radio("العنوان لازم يكون فيه", ["أي كلمة من كلماتك", "كل كلماتك"], horizontal=True,
                                 key=_k(wid, "mode")).startswith("كل") else "any"
        terms = yw.split_terms(ws.get("terms") or ws.get("topic"))
        if terms:
            with st.expander(f"🔤 بندوّر بكلماتك بكل أشكالها ({len(terms)} كلمة)"):
                st.caption("الهمزات (أ إ آ ا) والتاء المربوطة (ة ه) والياء (ى ي) كلها بتتحسب حرف واحد، "
                           "وبندوّر كمان على الكلمة من غير «ال» ومن غير (و ب ل ف ك) في أولها، وعلى مرادفاتها المشهورة:")
                for t in terms:
                    forms = sorted({f for fs in yw.term_forms(t) for f in fs})
                    st.markdown(f"- **{html.escape(t)}** ← " + "، ".join(html.escape(f) for f in forms))

        chans = _all_channels(store)
        chosen = []
        if not how.startswith("🌐"):
            names = [c["name"] for c in chans]
            pick = st.multiselect("📺 القنوات", names, default=names, key=_k(wid, "chans"))
            chosen = [c for c in chans if c["name"] in pick]
            with st.expander("➕ ضيف قناة (أو صلّح قناة مش لاقيها)"):
                c_name = st.text_input("اسم القناة بالعربي", key=_k(wid, "c_name"))
                c_link = st.text_input("لينك القناة أو اسم حسابها (@…)", key=_k(wid, "c_link"),
                                       placeholder="https://www.youtube.com/@youm7")
                c_country = st.text_input("بلدها", key=_k(wid, "c_country"), placeholder="مصر")
                if st.button("➕ ضيفها", key=_k(wid, "c_add")):
                    if not c_name.strip() or not c_link.strip():
                        st.warning("اكتب اسم القناة ولينكها.")
                    else:
                        store["yt_channels"].append({"id": "ych_" + uuid.uuid4().hex[:8], "name": c_name.strip(),
                                                     "handle": c_link.strip(), "country": c_country.strip(), "group": "مضافة"})
                        _save(st, ctx, ws, "✅ القناة اتضافت")
                        st.rerun()
                custom = store.get("yt_channels") or []
                if custom:
                    rm = st.selectbox("شيل قناة من اللي ضفتها", ["—"] + [c["name"] for c in custom], key=_k(wid, "c_rm"))
                    if rm != "—" and st.checkbox(f"متأكد إني أشيل «{rm}»؟", key=_k(wid, "c_rm_ok")):
                        if st.button("🗑️ شيلها", key=_k(wid, "c_rm_btn")):
                            store["yt_channels"] = [c for c in custom if c["name"] != rm]
                            _save(st, ctx, ws, "اتشالت")
                            st.rerun()
        if not how.startswith("📺 قنوات"):
            if api_key:
                st.caption(f"🌐 البحث العام شغال: {len(ctx.get('api_keys') or [])} مفتاح جاهز (كل مفتاح حوالي 100 بحث في اليوم).")
            else:
                st.info("🌐 البحث العام في كل يوتيوب محتاج «مفتاح يوتيوب» مجاني (أو كل المفاتيح خلصت حصة النهاردة). حطه من «🔑 مفاتيح يوتيوب» فوق. "
                        "لحد ما يتحط: افتح البحث الجاهز ده في يوتيوب، وانسخ لينكات الفيديوهات اللي عاجباك والزقها تحت.")
                st.link_button("🔎 افتح البحث في يوتيوب", yw.youtube_search_link(ws.get("topic") or " ".join(terms), days),
                               use_container_width=True)
        pasted = st.text_area("🔗 لينكات فيديوهات تلزقها بإيدك (لينك في كل سطر، أو أي نص فيه لينكات)", height=260, key=_k(wid, "paste"))

        if st.button("🔎 هات الفيديوهات", type="primary", use_container_width=True, key=_k(wid, "go")):
            diag, new = [], []
            status = {}
            with st.spinner("بجمع الفيديوهات…"):
                if chosen:
                    v1, status, d1 = yw.from_channels(chosen, terms, days, mode, api_key, store.setdefault("yt_channel_ids", {}),
                                                      since, until)
                    new += v1
                    diag += d1
                keys = list(ctx.get("api_keys") or [])

                def _out(kid):  # المفتاح اللي خلص مايتجربش تاني في نفس الدوسة
                    keys[:] = [x for x in keys if x[0] != kid]
                    if ctx.get("on_quota"):
                        ctx["on_quota"](kid)

                if not how.startswith("📺 قنوات") and keys:
                    q = ws.get("topic") or " ".join(terms)
                    v2, used = yw.with_keys(list(keys), lambda k: yw.api_search(q, k, days, diag=diag, since=since, until=until), _out, diag)
                    new += v2 or []  # بحث يوتيوب نفسه بيرتّب حسب الأقرب للموضوع
                    if used:
                        diag.insert(0, f"🔑 البحث العام اشتغل بمفتاح «{used}»")
                if keys and new:
                    yw.with_keys(list(keys), lambda k: yw.api_details(new, k, diag), _out, diag)
                mine_new = []
                if pasted.strip():
                    mine_new = yw.from_links(pasted, api_key, diag)
            old = {v["id"]: v for v in ws.get("videos") or []}
            for v in new + mine_new:
                v["picked"] = old.get(v["id"], {}).get("picked", True)
            has_replies = any(str(x).strip() for x in (ws.get("summaries") or {}).values())
            # 9.28: اللي إنت لزقته بيفضل مجموعة لوحده فوق — مش بيتخلط مع نتايج البحث
            ws["videos"] = yw.arrange(mine_new + new, list(old.values()), [v["id"] for v in mine_new], keep_old_order=has_replies)
            new = new + mine_new
            ws["channel_status"] = status
            ws["period_choice"], (ws["date_from"], ws["date_to"]) = period, dates
            ws["diag"] = (diag + ws.get("diag", []))[:60]
            _save(st, ctx, ws, f"✅ لقيت {len(new)} فيديو")
            st.rerun()

        if ws.get("channel_status"):
            with st.expander("📋 حالة كل قناة في آخر جمع"):
                for name, stt in ws["channel_status"].items():
                    st.markdown(f"- **{html.escape(name)}**: {stt}")

        videos = ws.get("videos") or []
        if videos:
            n_pick = len(yw.picked(ws))
            st.markdown(f"**عندك {len(videos)} فيديو · مختار منهم {n_pick}** (شيل العلامة من أي فيديو مش عايزه)")
            c1, c2, c3 = st.columns(3)
            if c1.button("✅ اختار الكل", key=_k(wid, "all"), use_container_width=True):
                for v in videos:
                    v["picked"] = True
                _save(st, ctx, ws)
                st.rerun()
            if c2.button("⬜ شيل الكل", key=_k(wid, "none"), use_container_width=True):
                for v in videos:
                    v["picked"] = False
                _save(st, ctx, ws)
                st.rerun()
            if c3.button("🧹 امسح غير المختارة", key=_k(wid, "drop"), use_container_width=True):
                ws["videos"] = [v for v in videos if v.get("picked", True)]
                _save(st, ctx, ws, "اتمسحت")
                st.rerun()
            changed = False
            mine = [v for v in videos if yw.is_mine(v)]
            others = [v for v in videos if not yw.is_mine(v)]
            if not any(str(x).strip() for x in (ws.get("summaries") or {}).values()) and videos != mine + others:
                # لسه مفيش ردود جيميناي: نخلّي ترتيب الدفعات نفسه زي اللي ظاهر (بتوعك الأول مع بعض)
                ws["videos"] = videos = mine + others
            groups = ([(f"📌 الفيديوهات اللي إنت اخترتها بنفسك ({len(mine)})", mine)] if mine else []) + \
                     ([(f"🔎 باقي الفيديوهات من القنوات والبحث ({len(others)})" if mine else None, others)] if others else [])
            for head, vs in groups:
                if head:
                    st.markdown(f"#### {head}")
                for v in vs:
                    with st.container(border=True):
                        st.markdown(_video_card(v), unsafe_allow_html=True)
                        val = st.checkbox("مختار", value=v.get("picked", True), key=_k(wid, "pick", v["id"]))
                        if val != v.get("picked", True):
                            v["picked"] = val
                            changed = True
            if changed:
                _save(st, ctx, ws, "✅ الاختيار اتحفظ")


def _note_event(ws, what, size, ok=None):
    """9.27: سجل صغير جوه الورشة نفسها (بيتحفظ معاها) عشان لو حاجة اختفت نعرف إيه اللي حصل بالظبط"""
    ev = ws.setdefault("events", [])
    ev.insert(0, {"at": yw.now_iso(), "what": what, "chars": size, **({} if ok is None else {"ok": ok})})
    del ev[40:]


def _paste_autosave(st, ctx, wid, field, sub, key, freeze=None):
    """9.27: أول ما الرد يتلزق ويسيب المربع، بيتحفظ لوحده فوراً — من غير ما تحتاج تدوس زرار.
    قبل كده الرد كان بيفضل في الصفحة بس لحد ما تدوس «احفظ»، ولو الصفحة اتقفلت أو اتحدثت (بيحصل كتير على
    الموبايل لما تروح لجيميناي وترجع) كل الردود اللي ماتحفظتش كانت بتضيع."""
    txt = st.session_state.get(key, "")
    ws = next((w for w in ctx["S"]().get(ctx.get("ws_key", "yt_workshops")) or [] if w.get("id") == wid), None)
    if ws is None:
        return
    cur = (ws.get(field) or {}).get(sub, "") if sub is not None else ws.get(field, "")
    if txt == cur:
        return
    if sub is not None:
        ws.setdefault(field, {})[sub] = txt
    else:
        ws[field] = txt
    _freeze(ws, field, sub, txt, freeze)
    ws.setdefault("saved_marks", {})[f"{field}.{sub}" if sub is not None else field] = yw.now_iso()
    _note_event(ws, f"{field}{'.' + sub if sub is not None else ''}", len(txt or ""))
    _save(st, ctx, ws, "✅ رد جيميناي اتحفظ لوحده")


def _freeze(ws, field, sub, txt, freeze):
    """9.29: أول ما رد دفعة يتحفظ، بنسجل الدفعة دي كان فيها أنهي فيديوهات بالظبط — عشان لو فيديوهات جديدة اتضافت
    أو الترتيب اتغير، الرد يفضل على فيديوهاته ومايتلخبطش"""
    if freeze is None or sub is None or not field.startswith("summaries"):
        return
    ids = ws.setdefault(field.replace("summaries", "batch_ids", 1), {})
    if str(txt or "").strip():
        ids.setdefault(sub, list(freeze))
    else:
        ids.pop(sub, None)


def _paste_box(st, ctx, ws, field, label, key, height=220, sub=None, freeze=None):
    cur = (ws.get(field) or {}).get(sub, "") if sub is not None else ws.get(field, "")
    real_field = _rk(ws, field)
    txt = st.text_area(label, value=cur, height=height, key=key, on_change=_paste_autosave,
                       args=(st, ctx, ws["id"], real_field, sub, key, freeze),
                       help="أول ما تلزق الرد وتدوس برّه المربع بيتحفظ لوحده.")
    real = getattr(ws, "real", ws)
    mark = (real.get("saved_marks") or {}).get(f"{real_field}.{sub}" if sub is not None else real_field)
    if str(cur).strip() and txt == cur:
        st.caption(f"✅ محفوظ{(' · ' + yw.fmt_date(mark)) if mark else ''}")
    if txt != cur and st.button("💾 احفظ رد جيميناي", key=key + "_s", type="primary"):
        real = getattr(ws, "real", ws)
        if sub is not None:
            real.setdefault(real_field, {})[sub] = txt
        else:
            real[real_field] = txt
        _freeze(real, real_field, sub, txt, freeze)
        real.setdefault("saved_marks", {})[f"{real_field}.{sub}" if sub is not None else real_field] = yw.now_iso()
        _note_event(real, f"{real_field}{'.' + sub if sub is not None else ''} (زرار)", len(txt or ""))
        _save(st, ctx, ws)
        st.rerun()


def _copy_hint(st):
    st.caption("📋 انسخ البرومبت من علامة النسخ اللي فوق على الشمال في المربع، والزقه في جيميناي، وبعدين الزق الرد تحت.")


def _step_summaries(st, ctx, ws, batches, pw):
    wid = _wid(ws)
    mine = ws.get("track") == "mine"
    with st.container(border=True):
        st.markdown("#### 3️⃣ جيميناي يلخص " + ("📌 فيديوهاتك اللي اخترتها" if mine else "🔎 فيديوهات القنوات والبحث"))
        done = sum(1 for n, _ in batches if str((ws.get("summaries") or {}).get(str(n), "")).strip())
        st.progress(done / max(1, len(batches)), text=f"خلصت {done} من {len(batches)} دفعة")
        start = 1
        first_open = next((n for n, _ in batches if not str((ws.get("summaries") or {}).get(str(n), "")).strip()), None)
        for n, b in batches:
            has = bool(str((ws.get("summaries") or {}).get(str(n), "")).strip())
            with st.expander(f"{'✅' if has else '⏳'} الدفعة {n} (فيديو {start} لـ {start + len(b) - 1})", expanded=n == first_open):
                st.code(pw(yw.build_summary_prompt(ws, b, n, len(batches), start)), language=None)
                _copy_hint(st)
                _paste_box(st, ctx, ws, "summaries", f"📥 رد جيميناي على الدفعة {n}", _k(wid, "sum", n, *[v["id"] for v in b]),
                           sub=str(n), freeze=[v["id"] for v in b])
            start += len(b)


def _step_map(st, ctx, ws, pw):
    wid = _wid(ws)
    if not any(str(v).strip() for v in (ws.get("summaries") or {}).values()):
        return
    with st.container(border=True):
        st.markdown("#### 4️⃣ خريطة الموضوع (الزوايا ومين متفق مع مين)")
        with st.expander("📋 برومبت الخريطة", expanded=not (ws.get("map_text") or "").strip()):
            st.code(pw(yw.build_map_prompt(ws)), language=None)
            _copy_hint(st)
        _paste_box(st, ctx, ws, "map_text", "📥 رد جيميناي (الخريطة)", _k(wid, "map"), height=260)


def _step_verify(st, ctx, ws, pw):
    wid = _wid(ws)
    if not (ws.get("map_text") or "").strip() and not any(str(v).strip() for v in (ws.get("summaries") or {}).values()):
        return
    with st.container(border=True):
        st.markdown("#### 5️⃣ التأكد من المصادر اللي اتذكرت")
        st.caption("طريقتين: (أ) المرصد يدوّر بنفسه في الجرايد اللي عنده، (ب) برومبت تحقق لجيميناي يدوّر على أصل كل كلام.")
        st.markdown("**(أ) دوّر في مصادر المرصد**")
        claim = st.text_input("الكلام اللي اتقال (باختصار)", key=_k(wid, "cl"), placeholder="الحوثيين استهدفوا سفينة يونانية")
        src = st.text_input("المصدر اللي اتذكر (اسم الجريدة أو الوكالة) — سيبه فاضي لو مش معروف", key=_k(wid, "cs"),
                            placeholder="رويترز")
        days = st.radio("في آخر", [3, 7, 14, 30], index=1, horizontal=True, key=_k(wid, "cd"), format_func=lambda d: f"{d} يوم")
        if st.button("🔎 دوّر في مصادر المرصد", key=_k(wid, "cgo"), use_container_width=True):
            if not claim.strip():
                st.warning("اكتب الكلام اللي عايز تتأكد منه.")
            else:
                with st.spinner("بدوّر…"):
                    items, notes, where = ctx["search_sources"](src, claim, days)
                res = f"لقيت {len(items)} خبر في: {'، '.join(where[:6])}" if items else f"ملقيتش حاجة في: {'، '.join(where[:6])}"
                ws.setdefault("checks", []).insert(0, {"claim": claim.strip(), "source": src.strip(), "result": res,
                                                       "items": [{"title": a.get("title_ar") or a.get("title"), "url": a.get("url"),
                                                                  "domain": a.get("domain"), "date": a.get("seendate")} for a in items[:8]]})
                ws["checks"] = ws["checks"][:30]
                _save(st, ctx, ws, res)
                st.rerun()
        for c in (ws.get("checks") or [])[:10]:
            with st.expander(f"{'🟢' if c.get('items') else '⚪'} {c.get('claim')} — {c.get('source') or 'مصدر غير محدد'}"):
                st.caption(c.get("result", ""))
                for a in c.get("items") or []:
                    st.markdown(f"- [{html.escape(str(a.get('title') or a.get('url')))}]({a.get('url')}) · {html.escape(str(a.get('domain') or ''))}")
        st.markdown("**(ب) برومبت التحقق لجيميناي**")
        extra = st.text_area("ادعاءات زيادة عايز تتأكد منها (اختياري)", height=80, key=_k(wid, "vx"))
        with st.expander("📋 برومبت التحقق", expanded=not (ws.get("verify_text") or "").strip()):
            st.code(pw(yw.build_verify_prompt(ws, extra)), language=None)
            _copy_hint(st)
        _paste_box(st, ctx, ws, "verify_text", "📥 رد جيميناي (نتيجة التحقق)", _k(wid, "ver"), height=240)


def _step_layers(st, ctx, ws, pw):
    """🧅 ما وراء الخبر: اللي مكتوب ← التوقيت ← اللي ما اتقالش ← مين المستفيد"""
    wid = _wid(ws)
    if not (ws.get("map_text") or "").strip() and not any(str(v).strip() for v in (ws.get("summaries") or {}).values()):
        return
    with st.container(border=True):
        st.markdown("#### 🧅 ما وراء الخبر (الطبقات الأربعة)")
        st.caption("مفيش خبر بيطلع سالك: اللي مكتوب ← التوقيت (طلع إمتى وليه دلوقتي) ← اللي ما اتقالش ← مين المستفيد "
                   "← إيه اللي ممكن يحصل بعده، + زاوية كل قناة. وكل استنتاج بدليله عشان التحليل يبقى قوي.")
        stmt = st.text_area("📜 البيان أو الخبر الرسمي اللي عايز تفصّصه (اختياري — الزقه هنا)", height=110, key=_k(wid, "ly_st"),
                            placeholder="مثلاً: بيان وزارة البترول عن تحريك الأسعار…")
        focus = st.text_input("❓ سؤالك بالتحديد (اختياري)", key=_k(wid, "ly_q"),
                              placeholder="مثلاً: ليه البيان طلع في أسبوع مراجعة صندوق النقد؟")
        with st.expander("📋 برومبت الطبقات الأربعة", expanded=not (ws.get("layers_text") or "").strip()):
            st.code(pw(yw.build_ws_layers_prompt(ws, stmt, focus)), language=None)
            _copy_hint(st)
        _paste_box(st, ctx, ws, "layers_text", "📥 رد جيميناي (ما وراء الخبر)", _k(wid, "ly"), height=260)


def _step_script(st, ctx, ws, pw):
    wid = _wid(ws)
    if not (ws.get("map_text") or "").strip():
        return
    with st.container(border=True):
        st.markdown("#### 6️⃣ أسلوب السكريبت")
        styles = list(yw.SCRIPT_STYLES)
        style = st.radio("الأسلوب", styles, index=styles.index(ws["style"]) if ws.get("style") in styles else 0, key=_k(wid, "style"))
        st.caption(yw.SCRIPT_STYLES[style])
        mins = st.radio("المدة", [3, 5, 7, 9, 12, 15], index=2, horizontal=True, key=_k(wid, "mins"), format_func=lambda m: f"{m} دقايق")
        aud = st.text_input("الجمهور", value="الجمهور المصري العادي", key=_k(wid, "aud"))
        if (style, mins) != (ws.get("style"), ws.get("minutes")):
            ws["style"], ws["minutes"] = style, mins
        with st.expander("📋 برومبت السكريبت", expanded=not (ws.get("script_text") or "").strip()):
            st.code(pw(yw.build_script_prompt(ws, style, mins, aud)), language=None)
            _copy_hint(st)
        _paste_box(st, ctx, ws, "script_text", "📥 السكريبت النهائي (الزقه هنا عشان يتحفظ)", _k(wid, "scr"), height=280)


def _tools(st, ctx, wss, ws):
    wid = ws["id"]
    with st.container(border=True):
        st.markdown("#### 🧰 الورشة كلها")
        st.download_button("⬇️ نزّل الورشة كلها في ملف نصي", ctx["pw"](yw.workshop_text(ws)),
                           file_name=f"youtube_workshop_{wid}.txt", mime="text/plain", use_container_width=True, key=_k(wid, "dl"))
        st.markdown("**📤 ابعت الورشة للملفات والخيوط**")
        st.caption("كل فيديو مختار هيدخل «الملفات والخيوط» كمنشور من يوتيوب ومعاه ملخصه، فيتربط مع الأخبار والجرايد في نفس الموضوع. "
                   "وبيتعامل كادعاء محتاج تحقق، مش كخبر مؤكد. ولو بعتّ تاني، النسخة القديمة بتتبدل مش بتتكرر.")
        scope = st.radio("تروح فين؟", ["🌍 الملفات السياسية (المنطقة)", "🇪🇬 الشأن المصري"], horizontal=True, key=_k(wid, "scope"))
        mk = st.checkbox("📁 واعمل كمان «ملف متابعة» بنفس اسم الموضوع وكلماته (عشان الأخبار الجديدة تتجمع فيه لوحدها)", value=True,
                         key=_k(wid, "mkfile"))
        if st.button("📤 ابعت للملفات والخيوط", key=_k(wid, "send"), use_container_width=True, type="primary"):
            msg = ctx["to_dossiers"](ws, "eg" if scope.startswith("🇪🇬") else "pol", mk)
            ws["sent_to"] = {"scope": scope, "at": yw.now_iso()}
            _save(st, ctx, ws, msg)
            st.success(msg)
        if ws.get("sent_to"):
            st.caption(f"آخر مرة اتبعتت: {ws['sent_to']['scope']} · {yw.fmt_date(ws['sent_to']['at'])}")
        if st.session_state.get("yt_save_log"):
            with st.expander("🧾 سجل الحفظ (ابعته لـ Claude لو حاجة اختفت)"):
                st.code("\n".join(st.session_state["yt_save_log"]), language=None)
        if ws.get("events"):
            with st.expander("🧾 سجل ردود جيميناي المحفوظة (محفوظ مع الورشة — ابعته لـ Claude لو حاجة اختفت)"):
                st.code("\n".join(f"{yw.fmt_date(e.get('at'))} · {e.get('what')} · {e.get('chars')} حرف"
                                  + ("" if e.get("ok") is None else (" · ✅" if e.get("ok") else " · ❌"))
                                  for e in ws["events"]), language=None)
        if ws.get("diag"):
            with st.expander("🔍 تشخيص الجمع (ابعته لـ Claude لو حاجة مش شغالة)"):
                st.code("\n".join(ws["diag"]), language=None)
        if st.checkbox("🗑️ عايز أمسح الورشة دي خالص", key=_k(wid, "del_ok")):
            st.warning("المسح نهائي ومفيش رجوع.")
            if st.button("🗑️ امسحها نهائي", key=_k(wid, "del")):
                wss[:] = [w for w in wss if w["id"] != wid]
                st.session_state["yt_active"] = wss[0]["id"] if wss else None
                _save(st, ctx, ws, "اتمسحت")
                st.rerun()
