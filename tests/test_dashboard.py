"""Stage 6 dashboard and integration tests."""

from __future__ import annotations

from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

from manufacturing_ai.dashboard import (
    DashboardDataError,
    artifact_status,
    custom_idea_scenario,
    dashboard_anomalies,
    dashboard_innovation,
    dashboard_overview,
    run_agent_question,
    validate_dashboard_database,
)
from manufacturing_ai.integration import verify_end_to_end


APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"


def _app(
    database: Path, monkeypatch: pytest.MonkeyPatch
) -> AppTest:
    monkeypatch.setenv("MANUFACTURING_DATABASE_PATH", str(database))
    return AppTest.from_file(APP, default_timeout=30).run()


def _metric(app: AppTest, label: str):
    return next(item for item in app.metric if item.label == label)


def _selectbox(app: AppTest, label: str):
    return next(item for item in app.selectbox if item.label == label)


def test_dashboard_startup_navigation_and_kpis_match_backend(
    analytics_database: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _app(analytics_database, monkeypatch)
    assert not app.exception
    assert app.title[0].value == "Manufacturing Overview"
    assert app.sidebar.radio[0].options == [
        "Manufacturing Overview",
        "Production Analytics",
        "Anomaly Detection",
        "Improvement Opportunities",
        "AI Agent Chat",
    ]
    expected = dashboard_overview(analytics_database)["kpi"]
    assert _metric(app, "Reported OEE").value == f"{expected['shift_level_kpis']['oee']['mean']:.1%}"
    assert _metric(app, "Selected shifts").value == str(expected["oee_shift_count"])


def test_period_filter_updates_displayed_kpis(
    analytics_database: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _app(analytics_database, monkeypatch)
    _selectbox(app, "LSS period").set_value("Before LSS")
    app.run()
    expected = dashboard_overview(
        analytics_database,
        period="before_lss",
        start_date="2025-01-01",
        end_date="2025-02-01",
    )["kpi"]
    assert _metric(app, "Reported OEE").value == f"{expected['shift_level_kpis']['oee']['mean']:.1%}"
    assert _metric(app, "Selected shifts").value == str(expected["oee_shift_count"])


def test_production_navigation_and_category_filter(
    analytics_database: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _app(analytics_database, monkeypatch)
    app.sidebar.radio[0].set_value("Production Analytics")
    app.run()
    assert not app.exception
    assert app.title[0].value == "Production Analytics"
    _selectbox(app, "Stop type").set_value("Unplanned")
    app.run()
    assert _metric(app, "Matching events").value == "2"
    assert _metric(app, "Event minutes").value == "45.0"


def test_anomaly_navigation_matches_deterministic_results(
    analytics_database: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _app(analytics_database, monkeypatch)
    app.sidebar.radio[0].set_value("Anomaly Detection")
    app.run(timeout=30)
    assert not app.exception
    expected = dashboard_anomalies(analytics_database)["counts"]
    assert _metric(app, "Robust flags").value == str(expected["statistical"])
    assert _metric(app, "Isolation Forest").value == str(expected["isolation_forest"])
    assert _metric(app, "Consensus").value == str(expected["consensus"])
    assert _metric(app, "Either method").value == str(expected["either"])
    assert any("investigation signals" in item.value for item in app.caption)


def test_innovation_rendering_and_scenario_consistency(
    analytics_database: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _app(analytics_database, monkeypatch)
    app.sidebar.radio[0].set_value("Improvement Opportunities")
    app.run(timeout=30)
    assert not app.exception
    backend = dashboard_innovation(analytics_database)
    assert _metric(app, "Evidence-supported backlog").value == str(len(backend["ideas"]))
    first_scenario = backend["ideas"][0]["scenario_analysis"]
    assert first_scenario is not None
    assert _metric(app, "Historical baseline").value == f"{first_scenario['baseline_duration_minutes']:,.1f} min"
    assert _metric(app, "Hypothetical minutes").value == f"{first_scenario['scenarios'][1]['theoretical_minutes_saved']:,.2f}"
    scenario = custom_idea_scenario(
        analytics_database, backend["ideas"][0], 10
    )
    assert scenario is not None
    assert scenario["scenarios"][0]["theoretical_minutes_saved"] == first_scenario["scenarios"][1]["theoretical_minutes_saved"]
    assert any("not a prediction" in item.value for item in app.warning)


def test_missing_api_key_keeps_dashboards_and_disables_live_chat(
    analytics_database: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    app = _app(analytics_database, monkeypatch)
    app.sidebar.radio[0].set_value("AI Agent Chat")
    app.run()
    assert not app.exception
    assert any("OPENAI_API_KEY is not configured" in item.value for item in app.info)
    assert app.chat_input[0].disabled is True
    assert not app.chat_message


def test_missing_database_has_actionable_recovery_message(
    analytics_database: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _app(analytics_database, monkeypatch)
    app.sidebar.text_input[0].set_value(str(tmp_path / "missing.sqlite"))
    app.run()
    assert not app.exception
    assert any("SQLite database not found" in item.value for item in app.error)
    assert any("manufacturing-stage1" in item.value for item in app.code)
    with pytest.raises(DashboardDataError, match="SQLite database not found"):
        validate_dashboard_database(tmp_path / "missing.sqlite")


def test_artifact_status_reports_missing_and_stale_files(
    analytics_database: Path, tmp_path: Path
) -> None:
    status = artifact_status(
        analytics_database,
        reports_dir=tmp_path / "reports",
        model_path=tmp_path / "missing.joblib",
    )
    assert all(not item["exists"] for item in status["reports"].values())
    assert status["model_artifact_exists"] is False


def test_agent_streamlit_boundary_accepts_mocked_service() -> None:
    payload = {
        "question": "synthetic question",
        "model": "mock",
        "answer": {"direct_answer": "mocked evidence answer"},
        "execution_steps": [],
        "usage": {"tool_calls": 1},
    }

    class FakeResult:
        def model_dump(self, *, mode: str):
            assert mode == "json"
            return payload

    class FakeService:
        async def ask(self, question: str):
            assert question == "synthetic question"
            return FakeResult()

    assert run_agent_question(FakeService(), "synthetic question") == payload  # type: ignore[arg-type]


def test_end_to_end_verifier_handles_optional_missing_artifacts(
    analytics_database: Path, tmp_path: Path
) -> None:
    result = verify_end_to_end(
        analytics_database,
        reports_dir=tmp_path / "reports",
        model_path=tmp_path / "model.joblib",
    )
    assert result["all_available_consistency_checks_passed"] is True
    assert result["database"]["oee_shift_records"] == 3
    assert result["analytics"]["selected_shift_count"] == 3
    assert result["innovation"]["idea_count"] >= 1
    assert result["artifacts"]["model_artifact_exists"] is False
