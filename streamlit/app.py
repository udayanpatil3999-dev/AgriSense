from pathlib import Path
import json
import streamlit as st
from utils.predict import predict, diseases, model_inventory, mode
root=Path(__file__).resolve().parents[1]
st.set_page_config(page_title="AgriSense",page_icon="🌱")
st.title("AgriSense")
language=st.sidebar.selectbox("Language",["en","mr","hi"])
t=json.loads((root/"frontend/locales"/(language+".json")).read_text(encoding="utf8"))
st.warning(t["review"])
if mode()=="demo": st.warning(t["demo"]+" "+t["warning"])
scan,library,research=st.tabs([t[k] for k in ("scan","library","research")])
with scan:
    crop=st.selectbox("Crop",["Auto","Cotton","Soybean"],format_func=t.get,key="crop")
    photo=st.file_uploader(t["upload"],type=["jpg","jpeg","png","webp"],key="leaf")
    camera=st.camera_input(t["camera"],key="camera")
    image=photo or camera
    if image:
        st.image(image)
        key=(image.file_id,crop,mode())
        if st.button(t["go"]):
            st.session_state.pop("result",None)
            try: st.session_state.result=(key,predict(image.getvalue(),crop))
            except ValueError: st.error(t["invalid"])
            except Exception: st.error(t["offline"])
        if st.session_state.get("result",[None])[0]==key:
            r=st.session_state.result[1]
            st.json({k:v for k,v in r.items() if k not in ("gradcam","heatmap")})
            if r.get("heatmap"): st.markdown("![Heatmap]("+r["heatmap"]+")")
            if r.get("gradcam"): st.markdown("![Grad-CAM]("+r["gradcam"]+")")
with library:
    q=st.text_input(t["search"])
    for d in diseases():
        if q.lower() in str(d).lower():
            with st.expander(t[d["crop"]]+" · "+d["names"][language]):
                st.write(d["signs"][language],d["organic"] if language=="en" else t["care"],d["prevention"] if language=="en" else t["prevent"],d["source"])
with research:
    try: st.json(model_inventory())
    except Exception: st.error(t["offline"])
    rows=json.loads((root/"benchmarks.json").read_text(encoding="utf8"))
    if rows: st.dataframe(rows)
    else: st.info(t["pending"])
