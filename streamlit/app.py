"""AgriSense companion. Camera input is mounted only on explicit selection."""
from datetime import datetime, timezone
from pathlib import Path
import base64
import hashlib
import json

import streamlit as st
from utils.predict import predict, diseases, model_inventory, mode

ROOT = Path(__file__).resolve().parents[1]
catalogue = diseases()
TITLE = "AgriSense: Automated Plant Disease Detection (Crop-Specific Framework for Cotton and Soybean)"
SITE = "https://agrisense-ctpo.onrender.com"
st.set_page_config(page_title=TITLE, page_icon="🌱", layout="wide")
languages = {"en":"English", "mr":"मराठी", "hi":"हिन्दी"}

@st.cache_data(show_spinner=False)
def photo(name):
    raw = (ROOT / "frontend/assets" / (name + ".jpg")).read_bytes()
    return "data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii")

def banner(title, subtitle, image, eyebrow):
    st.html(f"""<section class="landscape" style="background-image:linear-gradient(90deg,#103f27 0%,#103f27ef 30%,#103f2788 55%,#103f2706 90%),url('{photo(image)}')">
    <div class="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{subtitle}</p></section>""")

def heading(title):
    st.html(f'<h2 class="section-title">{title}</h2>')

def note():
    if mode()=="demo":
        st.warning(t["demo"]+" "+t["warning"])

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
        st.write(t["compare"],"·",", ".join(item["names"][lang] for item in catalogue if item["id"] in d["compare"]))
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

def scanner():
    heading(t["scan"])
    note()
    left, right = st.columns(2)
    with left:
        crops = ["Auto","Cotton","Soybean"]
        crop = st.selectbox(t["crops"], crops, index=crops.index(st.session_state.get("selected_crop","Auto")), format_func=t.get, key="crop")
        st.session_state.selected_crop = crop
        methods = ["upload","camera","field"]
        previous = st.session_state.get("previous_method","upload")
        method = st.radio(t["scan"], methods, index=methods.index(previous), format_func=t.get,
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
def library():
    heading(t["library"])
    st.caption(t["review"])
    a,b,c = st.columns(3)
    q = a.text_input(t["search"],key="query").casefold()
    scope = b.selectbox(t["crops"],["all","Cotton","Soybean"],format_func=t.get,key="scope")
    kind = c.selectbox(t["library"],["all",*sorted({d["type"] for d in catalogue})],format_func=t.get,key="kind")
    matches = [d for d in catalogue if scope in ("all",d["crop"]) and kind in ("all",d["type"])
               and q in str([d["names"],d["signs"],d["id"]]).casefold()]
    st.caption(f"{len(matches)} / {len(catalogue)}" if matches else t["none"])
    for d in matches:
        with st.expander(t[d["crop"]]+" · "+d["names"][lang]+" · "+t[d["type"]]):
            guide(d)
def research():
    heading(t["research"])
    st.caption("MobileNetV4 · EfficientNetV2 · ResNet50")
    st.info(t["cam"])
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

CROPS = {
    "Cotton": ("Gossypium spp.", "mature", "Cottonfieldindia", "cot", "Suraksha", "https://agritech.tnau.ac.in/agriculture/CT%20Suraksha.html"),
    "Soybean": ("Glycine max", "pods", "Soyabean_field", "soy", "JS 335 · NRC 138", "https://www.icar.gov.in/sites/default/files/2025-10/ICAR-En-Kharif-Agro-Advisories-for-Farmers-2025.pdf#page=236"),
}

def crop_cards():
    heading(t["focus"])
    for col, (crop, (latin, image, _, _, _, _)) in zip(st.columns(2), CROPS.items()):
        count = sum(d["crop"]==crop for d in catalogue)
        with col:
            with st.container(key="card"+crop):
                st.html(f"""<section class="crop-card" style="background-image:linear-gradient(0deg,#092c1ef5,transparent 85%),url('{photo(image)}')">
                <div class="count">{count} {t["entries"]}</div><h3>{t[crop]}</h3><i>{latin}</i></section>""")
                st.page_link(pages[crop],label=t["open"]+" · "+t[crop]+"  →",width="stretch")

def home():
    with st.container(key="hero"):
        banner(t["hero"], t["intro"], "mature", t["region"]+"　/　"+t["Cotton"]+"　+　"+t["Soybean"])
        st.page_link(pages["scan"], label=t["scan"]+"　↗")
    st.caption(t["demo"] if mode()=="demo" else t["review"])
    crop_cards()
    heading(t["how"])
    for idx,(col,key) in enumerate(zip(st.columns(3),("one","two","three")),1):
        with col:
            st.html(f'<article class="step"><b>0{idx}</b><p>{t[key]}</p></article>')
    with st.container(key="journey"):
        banner(t["library"],t["three"],"Soyabean_field","33　/　"+t["entries"])
        st.page_link(pages["library"], label=t["library"]+"　↗")

def profile(crop):
    latin,_,image,key,varieties,url = CROPS[crop]
    banner(t[crop],t[key],image,latin)
    a,b=st.columns(2)
    with a:
        st.caption(t["production"])
        st.markdown(f'[{t[key+"stat"]}](https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=2058534)')
    with b:
        st.caption(t["varieties"])
        st.markdown(f'[{varieties}]({url})')
    if st.button(t["scan"]+" · "+t[crop],type="primary"):
        st.session_state.selected_crop=crop
        st.switch_page(pages["scan"])
    heading(t["library"])
    st.caption(t["review"])
    for d in catalogue:
        if d["crop"]==crop:
            with st.expander(d["names"][lang]+" · "+t[d["type"]]):
                guide(d)

def help_page():
    banner(t["about"],TITLE,"boll",t["region"])
    st.subheader(t["faq"])
    st.write(t["answer"])
    st.write(t["one"],t["three"])
    st.caption(t["cam"])
    st.link_button("AgriSense ↗",SITE)
    st.link_button("API ↗", SITE+"/docs")

def cotton():
    profile("Cotton")

def soybean():
    profile("Soybean")

st.html(Path(__file__).with_name("design.css"))
with st.container(key="mast",horizontal=True,vertical_alignment="center",gap="small"):
    st.html('<div class="brand"><span class="sprout">❧</span>AgriSense</div>',width="content")
    nav=st.container(horizontal=True,width="content",vertical_alignment="center",gap="small",key="navigation")
    lang=st.selectbox("Language",list(languages),format_func=languages.get,key="language",label_visibility="collapsed",width=120)
t=json.loads((ROOT/"frontend/locales"/(lang+".json")).read_text(encoding="utf8"))
routes={"home":home,"crops":crop_cards,"scan":scanner,"library":library,"research":research,"help":help_page,"Cotton":cotton,"Soybean":soybean}
pages={k:st.Page(fn,title=t[k]+" · AgriSense",url_path=k.lower() if k!="home" else None,default=k=="home") for k,fn in routes.items()}
page=st.navigation(list(pages.values()),position="hidden")
with nav:
    for k in ("home","crops","scan","library","research","help"):
        st.page_link(pages[k],label=t[k])
page.run()
st.html(f'<div class="endmark"><strong>AgriSense</strong><span>{t["Cotton"]}　 /　 {t["Soybean"]}　 ·　 {t["region"]}</span></div>')
with st.expander(t["sources"]):
    st.markdown("""
[Alabama Extension · Mature Cotton Boll](https://commons.wikimedia.org/wiki/File:Mature_Cotton_Boll.jpg) and [Katie Nichols · Cotton Boll](https://commons.wikimedia.org/wiki/File:COTTON_BOLL_close_up_(49168758266).jpg) · CC0

[United Soybean Board · Closeup of Soybean Pods](https://commons.wikimedia.org/wiki/File:Closeup_of_Soybean_Pods_(10060024824).jpg) · [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)

[Thiagupillai · Cotton field](https://commons.wikimedia.org/wiki/File:Cottonfieldindia.jpg) and [Albert Deccan · Soyabean field](https://commons.wikimedia.org/wiki/File:Soyabean_field.jpg) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Images cropped for display.
""")
