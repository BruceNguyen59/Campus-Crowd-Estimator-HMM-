"""Streamlit integration tests covering inputs, controls, and evaluation."""
from pathlib import Path
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "starter" / "app.py")


def assert_clean(app):
    assert not app.exception, [exc.message for exc in app.exception]


def test_default_dashboard_and_evaluation():
    app = AppTest.from_file(APP, default_timeout=20).run()
    assert_clean(app)
    assert any("synthetic" in warning.value.lower() for warning in app.warning)
    assert len(app.metric) == 4
    app.slider[0].set_value(20).run()
    assert_clean(app)
    assert app.metric[3].value == "21 / 200"
    app.checkbox[0].check().run()
    assert_clean(app)
    assert any("Evaluation on received prefix" in m.value for m in app.markdown)
    app.checkbox[1].check().run()
    assert_clean(app)
    assert len(app.dataframe) >= 1
    # Every chart series stops at the received prefix, even in evaluation mode.
    app.button[0].click().run()
    assert app.session_state["playing"] is True
    app.button[1].click().run()
    assert app.session_state["playing"] is False
    assert_clean(app)
    app.button[2].click().run()
    assert app.session_state["cursor"] == 0
    assert_clean(app)


def test_required_and_additional_scenario_selection():
    app = AppTest.from_file(APP, default_timeout=20).run()
    app.selectbox[0].select("Required scenario").run()
    for name in ["P06-STABLE-LOW", "P06-RAPID-TRANSITION", "P06-HIGH-NOISE", "P06-MISLEADING-OBSERVATIONS"]:
        app.selectbox[1].select(name).run()
        assert_clean(app)
        assert app.session_state["cursor"] == 0
        assert app.metric[3].value.startswith("1 /")
    app.selectbox[0].select("Additional stress case").run()
    assert_clean(app)
    app.selectbox[1].select("CUSTOM-SUSTAINED-SENSOR-BIAS").run()
    app.slider[0].set_value(30).run()
    assert_clean(app)


def test_noise_change_resets_cursor_and_upload_empty_is_graceful():
    app = AppTest.from_file(APP, default_timeout=20).run()
    app.slider[0].set_value(99).run()
    app.selectbox[1].select(.30).run()
    assert app.session_state["cursor"] == 0
    assert_clean(app)
    app.selectbox[0].select("Upload CSV").run()
    assert_clean(app)
    assert any("Choose a CSV" in info.value for info in app.info)
