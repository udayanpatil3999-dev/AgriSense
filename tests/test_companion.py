from pathlib import Path
import pytest

testing = pytest.importorskip("streamlit.testing.v1")

def test_research_companion(monkeypatch):
    monkeypatch.setenv("AGRISENSE_MODE","demo")
    app=testing.AppTest.from_file(str(Path(__file__).resolve().parents[1]/"streamlit/app.py")).run()
    assert not app.exception and len(app.expander)==33
    assert not app.get("camera_input")
    app.radio[0].set_value("field").run()
    app.button[0].click().run()
    assert app.metric and not app.exception
    score=app.metric[0].value
    for code in ("mr","hi","en"):
        app.selectbox(key="language").set_value(code).run()
        assert not app.exception and app.metric[0].value==score
    app.selectbox(key="scope").set_value("Cotton").run()
    assert len(app.expander)==16
    app.text_input(key="query").input("cotton_healthy").run()
    assert len(app.expander)==1
    app.radio[0].set_value("camera").run()
    assert app.get("camera_input") and not app.metric
    app.radio[0].set_value("upload").run()
    assert not app.get("camera_input") and not app.exception
