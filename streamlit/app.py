"""AgriSense companion. Camera input is mounted only on explicit selection."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json

import streamlit as st
from utils.predict import predict, diseases, model_inventory, mode

ROOT = Path(__file__).resolve().parents[1]
TITLE = "AgriSense: Automated Plant Disease Detection (Crop-Specific Framework for Cotton and Soybean)"
SITE = "https://agrisense-ctpo.onrender.com"
st.set_page_config(page_title=TITLE, page_icon="🌱", layout="wide")
languages = {"en":"English", "mr":"मराठी", "hi":"हिन्दी"}
lang = st.sidebar.selectbox("Language", list(languages), format_func=languages.get, key="language")
t = json.loads((ROOT / "frontend/locales" / (lang + ".json")).read_text(encoding="utf8"))
st.sidebar.link_button("AgriSense ↗", SITE)
st.sidebar.caption(t["review"])
st.sidebar.caption(t["cam"])
st.title("AgriSense")
st.caption(TITLE)
if mode() == "demo":
    st.warning(t["demo"] + " " + t["warning"])

def guide(d):
    st.caption(t["guide"])
    st.write(d["signs"][lang])
    for line in d["care"][lang]:
        st.write("• " + line)
    if d.get("possible_agent"):
        st.write(t["agent"],"·",d["possible_agent"])
    if d.get("field_checks"):
        st.write(d["field_checks"][lang])
    if d.get("compare"):
        st.write(t["compare"],"·",", ".join(item["names"][lang] for item in diseases() if item["id"] in d["compare"]))
    st.caption(t["review"])
    st.write(d["source"])

def clear():
    st.session_state.pop("result", None)
    st.session_state.pop("photo_bytes", None)
    st.session_state.generation += 1

def capture(widget_key):
    image = st.session_state.get(widget_key)
    st.session_state.pop("result", None)
    st.session_state.photo_bytes = image.getvalue() if image else None

st.session_state.setdefault("generation", 0)
scan, library, research = st.tabs([t[k] for k in ("scan","library","research")])
with scan:
    left, right = st.columns(2)
    with left:
        crop = st.selectbox(t["crops"], ["Auto","Cotton","Soybean"], format_func=t.get, key="crop")
        method = st.radio(t["scan"], ["upload","camera","field"], format_func=t.get,
                          horizontal=True, key="method")
        if st.session_state.get("previous_method") != method:
            clear()
            st.session_state.previous_method = method
        data = None
        if method == "field":
            soy = crop == "Soybean"
            name = "Soyabean_field" if soy else "Cottonfieldindia"
            author = "Albert Deccan" if soy else "Thiagupillai"
            data = (ROOT / "frontend/assets" / (name + ".jpg")).read_bytes()
            st.caption(f"[{author}](https://commons.wikimedia.org/wiki/File:{name}.jpg) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)")
        else:
            widget_key = method + str(st.session_state.generation)
            options = dict(key=widget_key, on_change=capture, args=(widget_key,), label_visibility="collapsed")
            st.caption(t[method])
            if method == "camera":
                st.camera_input("Camera", **options)
            else:
                st.file_uploader("Upload", type=["jpg","jpeg","png","webp"], **options)
            data = st.session_state.get("photo_bytes")
        if data:
            try:
                from utils.predict import decode
                preview = decode(data)
                preview.thumbnail((720,480))
                st.image(preview)
            except (ValueError,OSError):
                st.error(t["invalid"])
                data = None
        if method != "field":
            st.button(t["clear"], on_click=clear)
    with right:
        if not data:
            st.info(t["upload"])
        else:
            key = (hashlib.sha256(data).hexdigest(),crop,mode())
            if st.button(t["go"], type="primary"):
                st.session_state.pop("result",None)
                try:
                    with st.spinner(t["busy"]):
                        result = predict(data,crop,check_quality=True)
                    result["date"] = datetime.now(timezone.utc).isoformat()
                    st.session_state.result = (key,result)
                except ValueError:
                    st.error(t["invalid"])
                except Exception:
                    st.error(t["offline"])
            if st.session_state.get("result",[None])[0] == key:
                r = st.session_state.result[1]
                d = r.get("advisory")
                if not d:
                    st.error(t["reject"])
                    st.write(r["notes"])
                else:
                    label = t[d["crop"]] + " · " + d["names"][lang]
                    notice = t["warning"] if r["mode"]=="demo" else t["review"]
                    st.metric(label, f"{r['confidence']:.1%}")
                    st.caption(notice)
                    st.write(f"{r['model']} · {r['model_version']} · {r['inference_time_ms']} ms")
                    guide(d)
                    for field in ("heatmap","gradcam"):
                        if r.get(field):
                            st.markdown("![Grad-CAM]("+r[field]+")")
                    st.caption(t["cam"])
                    report = {k:v for k,v in r.items() if k not in ("heatmap","gradcam","advisory")}
                    report.update(title=TITLE,language=lang,condition=label,notice=notice,review=t["review"],
                                  symptoms=d["signs"][lang],care=d["care"][lang],source=d["source"])
                    st.download_button("JSON ↓", json.dumps(report,ensure_ascii=False,indent=2).encode(),
                                       "AgriSense.json","application/json")
with library:
    a,b,c = st.columns(3)
    q = a.text_input(t["search"],key="query").casefold()
    scope = b.selectbox(t["crops"],["all","Cotton","Soybean"],format_func=t.get,key="scope")
    kind = c.selectbox(t["library"],["all",*sorted({d["type"] for d in diseases()})],format_func=t.get,key="kind")
    matches = [d for d in diseases() if scope in ("all",d["crop"]) and kind in ("all",d["type"])
               and q in str([d["names"],d["signs"],d["id"]]).casefold()]
    st.caption(f"{len(matches)} / {len(diseases())}" if matches else t["none"])
    for d in matches:
        with st.expander(t[d["crop"]]+" · "+d["names"][lang]+" · "+t[d["type"]]):
            guide(d)
with research:
    try:
        inventory = model_inventory()
        if inventory:
            st.dataframe(inventory)
    except Exception:
        st.error(t["offline"])
    rows = json.loads((ROOT/"benchmarks.json").read_text(encoding="utf8"))
    if not rows:
        st.info(t["pending"])
    else:
        for field in ("crop","architecture","dataset","experiment"):
            selected = st.multiselect(field,sorted({str(r[field]) for r in rows}))
            if selected:
                rows = [r for r in rows if str(r[field]) in selected]
        if rows:
            st.dataframe(rows)
            scores = {str(i+1)+" · "+r["architecture"]:r["report"]["accuracy"] for i,r in enumerate(rows)
                      if r.get("report",{}).get("accuracy") is not None}
            if scores:
                st.bar_chart({t["accuracy"]:list(scores.values()),"Model":list(scores)},x="Model",y=t["accuracy"])
            st.download_button("JSON ↓",json.dumps(rows,ensure_ascii=False).encode(),"benchmarks.json","application/json")
        else:
            st.info(t["none"])
