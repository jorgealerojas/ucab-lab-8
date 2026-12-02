from __future__ import annotations

import json
import sys
from types import SimpleNamespace

import pytest

from scripts import canary_probe
from scripts.canary_probe import (
    alarm_state,
    canary_route,
    expected_result,
    load_state,
    pipeline_status,
    require_canary_in_progress,
    rollout_state,
    stack_output,
    wait_for_alarm,
    wait_for_canary,
)


class FakeLambda:
    def __init__(self, aliases):
        self.aliases = iter(aliases)
        self.calls = []

    def get_alias(self, **kwargs):
        self.calls.append(kwargs)
        return next(self.aliases)


class FakeCloudWatch:
    def __init__(self, states):
        self.states = iter(states)

    def describe_alarms(self, **_kwargs):
        return {"MetricAlarms": [{"StateValue": next(self.states)}]}


class FakePipeline:
    def __init__(self, statuses):
        self.statuses = iter(statuses)

    def get_pipeline_execution(self, **_kwargs):
        return {"pipelineExecution": {"status": next(self.statuses)}}


class FakeCloudFormation:
    def describe_stacks(self, **_kwargs):
        return {
            "Stacks": [
                {"Outputs": [{"OutputKey": "AliasErrorAlarmName", "OutputValue": "alarm"}]}
            ]
        }


class FakeSts:
    def get_caller_identity(self):
        return {"Account": "123"}


class FakeSession:
    def __init__(self, *, lambda_client, cloudwatch_client, pipeline_client):
        self.clients = {
            "sts": FakeSts(),
            "lambda": lambda_client,
            "cloudwatch": cloudwatch_client,
            "codepipeline": pipeline_client,
            "cloudformation": FakeCloudFormation(),
        }

    def client(self, service):
        return self.clients[service]


def alias(stable="1", candidate=None, weight=0.1):
    routing = {} if candidate is None else {"AdditionalVersionWeights": {candidate: weight}}
    return {"FunctionVersion": stable, "RoutingConfig": routing}


def test_canary_route_requires_one_positive_additional_weight():
    assert canary_route(alias()) is None
    assert canary_route(alias(candidate="2", weight=0)) is None
    assert canary_route(alias(candidate="2")) == ("1", "2", 0.1)


def test_wait_for_canary_polls_until_weight_is_active():
    client = FakeLambda([alias(), alias(candidate="2")])
    sleeps = []
    route = wait_for_canary(client, "function", attempts=3, interval=2, sleeper=sleeps.append)
    assert route == ("1", "2", 0.1)
    assert sleeps == [2]
    assert client.calls == [
        {"FunctionName": "function", "Name": "live"},
        {"FunctionName": "function", "Name": "live"},
    ]


def test_wait_for_canary_times_out_without_weight():
    client = FakeLambda([alias(), alias()])
    with pytest.raises(TimeoutError, match="no activo trafico canary"):
        wait_for_canary(client, "function", attempts=2, interval=0, sleeper=lambda _: None)


def test_rollout_state_distinguishes_canary_rollback_and_promotion():
    assert rollout_state(alias(candidate="2"), "1", "2") == "canary"
    assert rollout_state(alias(stable="1"), "1", "2") == "rolled-back"
    assert rollout_state(alias(stable="2"), "1", "2") == "promoted"
    assert rollout_state(alias(stable="3"), "1", "2") == "unexpected"
    assert rollout_state(alias(candidate="3"), "1", "2") == "unexpected"


def test_require_canary_rejects_terminal_pipeline_and_promotion():
    require_canary_in_progress(alias(candidate="2"), "1", "2", "InProgress")
    with pytest.raises(RuntimeError, match="termino en Succeeded"):
        require_canary_in_progress(alias(candidate="2"), "1", "2", "Succeeded")
    with pytest.raises(RuntimeError, match="promovida al 100%"):
        require_canary_in_progress(alias(stable="2"), "1", "2", "InProgress")
    with pytest.raises(RuntimeError, match="volvio a la version estable"):
        require_canary_in_progress(alias(stable="1"), "1", "2", "InProgress")
    with pytest.raises(RuntimeError, match="estado inesperado"):
        require_canary_in_progress(alias(stable="3"), "1", "2", "InProgress")


def test_wait_for_alarm_polls_while_canary_remains_active():
    sleeps = []
    wait_for_alarm(
        FakeCloudWatch(["OK", "ALARM"]),
        FakeLambda([alias(candidate="2")]),
        FakePipeline(["InProgress"]),
        alarm_name="alarm",
        function_name="function",
        pipeline_name="pipeline",
        execution_id="execution",
        stable="1",
        candidate="2",
        attempts=2,
        interval=5,
        sleeper=sleeps.append,
    )
    assert sleeps == [5]


def test_wait_for_alarm_rejects_pipeline_success_before_alarm():
    with pytest.raises(RuntimeError, match="termino en Succeeded"):
        wait_for_alarm(
            FakeCloudWatch(["OK"]),
            FakeLambda([alias(stable="2")]),
            FakePipeline(["Succeeded"]),
            alarm_name="alarm",
            function_name="function",
            pipeline_name="pipeline",
            execution_id="execution",
            stable="1",
            candidate="2",
            attempts=1,
            interval=0,
        )


def test_aws_response_helpers_require_exact_resources():
    assert stack_output(FakeCloudFormation(), "stack", "AliasErrorAlarmName") == "alarm"
    with pytest.raises(RuntimeError, match="no contiene la salida"):
        stack_output(FakeCloudFormation(), "stack", "Missing")
    assert alarm_state(FakeCloudWatch(["OK"]), "alarm") == "OK"
    assert pipeline_status(FakePipeline(["InProgress"]), "pipeline", "execution") == "InProgress"


def state():
    return {
        "account_id": "123",
        "region": "us-east-2",
        "run_id": "a" * 16,
        "app_stack": "app",
        "pipeline_name": "pipeline",
        "last_execution_id": "execution",
    }


def configure_main(monkeypatch, *, aliases, alarms, statuses, http_status):
    session = FakeSession(
        lambda_client=FakeLambda(aliases),
        cloudwatch_client=FakeCloudWatch(alarms),
        pipeline_client=FakePipeline(statuses),
    )
    clock = iter([0.0, 0.0, 1.0, 2.0, 11.0])
    monkeypatch.setattr(canary_probe, "load_state", state)
    monkeypatch.setattr(canary_probe.boto3, "Session", lambda **_kwargs: session)
    monkeypatch.setattr(canary_probe.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(canary_probe.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(
        canary_probe,
        "json_request",
        lambda *_args, **_kwargs: SimpleNamespace(status=http_status, body={}),
    )


def test_main_confirms_alarm_for_faulty_canary(monkeypatch, capsys):
    configure_main(
        monkeypatch,
        aliases=[alias(candidate="2"), alias(candidate="2")],
        alarms=["OK", "ALARM"],
        statuses=["InProgress"],
        http_status=500,
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["canary_probe.py", "https://example.test", "--seconds", "10", "--expect-errors"],
    )
    assert canary_probe.main() == 0
    assert "Alarma confirmada: alarm=ALARM" in capsys.readouterr().out


def test_main_confirms_healthy_canary(monkeypatch, capsys):
    configure_main(
        monkeypatch,
        aliases=[alias(candidate="2"), alias(candidate="2"), alias(candidate="2")],
        alarms=["OK", "OK"],
        statuses=["InProgress", "InProgress"],
        http_status=202,
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "canary_probe.py",
            "https://example.test",
            "--seconds",
            "10",
            "--expect-no-errors",
        ],
    )
    assert canary_probe.main() == 0
    assert "Canary sano confirmado" in capsys.readouterr().out


def test_main_rejects_candidate_promoted_before_alarm(monkeypatch):
    configure_main(
        monkeypatch,
        aliases=[alias(candidate="2"), alias(candidate="2"), alias(stable="2")],
        alarms=["OK", "OK"],
        statuses=["InProgress", "InProgress"],
        http_status=500,
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["canary_probe.py", "https://example.test", "--seconds", "10", "--expect-errors"],
    )
    with pytest.raises(RuntimeError, match="promovida al 100%"):
        canary_probe.main()


def test_load_state_validates_required_values(tmp_path):
    path = tmp_path / "state.json"
    path.write_text(
        json.dumps(
            {
                "account_id": "123",
                "region": "us-east-2",
                "run_id": "a" * 16,
                "app_stack": "app",
                "pipeline_name": "pipeline",
                "last_execution_id": "execution",
            }
        ),
        encoding="utf-8",
    )
    assert load_state(path)["run_id"] == "a" * 16

    path.write_text(json.dumps({"region": "us-east-2"}), encoding="utf-8")
    with pytest.raises(ValueError, match="account_id"):
        load_state(path)


def test_load_state_rejects_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError, match="no existe estado local"):
        load_state(tmp_path / "missing.json")


@pytest.mark.parametrize(
    ("errors", "expectation", "exit_code"),
    [(0, "errors", 1), (1, "errors", 0), (0, "no-errors", 0), (1, "no-errors", 1)],
)
def test_expected_result(errors, expectation, exit_code):
    assert expected_result(errors, expectation)[0] == exit_code
