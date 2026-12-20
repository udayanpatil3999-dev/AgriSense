from pathlib import Path
import pytest

testing = pytest.importorskip("streamlit.testing.v1")
import streamlit as st

SCRIPT = Path(__file__).resolve().parents[1] / "streamlit/app.py"

@pytest.fixture
def open_page(monkeypatch):
    # AppTest.switch_page only accepts file paths. Select the callable
    # as the default here and exercise actual navigation in cloud_browser.py.
    monkeypatch.setenv("AGRISENSE_MODE", "demo")
    original = st.Page
    def start(name):
        def choose(fn, **kwargs):
            kwargs["default"] = fn.__name__ == name
            if fn.__name__ == "home" and name != "home":
                kwargs["url_path"] = "home"
            if kwargs["default"]:
                kwargs["url_path"] = None
            return original(fn, **kwargs)
        monkeypatch.setattr(st, "Page", choose)
        app = testing.AppTest.from_file(str(SCRIPT)).run()
        assert not app.exception
        return app
    return start

def test_home():
    app = testing.AppTest.from_file(str(SCRIPT)).run()
    assert not app.exception and len(app.get("page_link")) == 10
    assert not app.get("camera_input")

def test_scanner(open_page):
    app = open_page("scanner")
    assert not app.get("camera_input")
    app.radio[0].set_value("field").run()
    app.button[0].click().run()
    assert app.metric and not app.exception
    score = app.metric[0].value
    for code in ("mr","hi","en"):
        app.selectbox(key="language").set_value(code).run()
        assert not app.exception and app.metric[0].value == score
    app.radio[0].set_value("camera").run()
    assert app.get("camera_input") and not app.metric
    app.radio[0].set_value("upload").run()
    assert not app.get("camera_input") and not app.exception

@pytest.mark.parametrize("name,count",[("cotton",16),("soybean",17),("library",33)])
def test_catalogue(open_page,name,count):
    app = open_page(name)
    assert len(app.expander) == count + 1  # includes credits
    if name == "library":
        app.selectbox(key="scope").set_value("Cotton").run()
        assert len(app.expander) == 17
        app.text_input(key="query").input("cotton_healthy").run()
        assert len(app.expander) == 2
