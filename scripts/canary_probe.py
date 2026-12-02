#!/usr/bin/env python3
"""Genera probes durante el canary para alimentar la alarma de error."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from pathlib import Path

import boto3

try:
    from .http_client import json_request
except ImportError:
    from http_client import json_request


STATE_FILE = Path(__file__).resolve().parents[1] / ".ucab-lab-8" / "state.json"
TERMINAL_PIPELINE_STATUSES = {"Cancelled", "Failed", "Stopped", "Succeeded", "Superseded"}


def canary_route(alias: dict) -> tuple[str, str, float] | None:
    """Devuelve version estable, candidata y peso cuando el alias esta dividido."""
    weights = (alias.get("RoutingConfig") or {}).get("AdditionalVersionWeights") or {}
    if len(weights) != 1:
        return None
    candidate, raw_weight = next(iter(weights.items()))
    weight = float(raw_weight)
    if weight <= 0:
        return None
    return str(alias["FunctionVersion"]), str(candidate), weight


def wait_for_canary(
    client,
    function_name: str,
    attempts: int,
    interval: float,
    sleeper=time.sleep,
) -> tuple[str, str, float]:
    """Espera hasta que CodeDeploy configure una version adicional en el alias live."""
    for attempt in range(1, attempts + 1):
        route = canary_route(client.get_alias(FunctionName=function_name, Name="live"))
        if route is not None:
            return route
        if attempt < attempts:
            sleeper(interval)
    raise TimeoutError("el alias live no activo trafico canary dentro del tiempo esperado")


def expected_result(errors: int, expectation: str) -> tuple[int, str]:
    if expectation == "errors" and errors == 0:
        return 1, "no se observaron errores; la candidata defectuosa no fue ejercitada"
    if expectation == "no-errors" and errors > 0:
        return 1, "se observaron errores durante la validacion de la version corregida"
    return 0, "observaciones HTTP consistentes con la expectativa"


def stack_output(client, stack_name: str, output_key: str) -> str:
    """Obtiene una salida requerida del stack de aplicación."""
    response = client.describe_stacks(StackName=stack_name)
    outputs = response["Stacks"][0].get("Outputs", [])
    for output in outputs:
        if output.get("OutputKey") == output_key and output.get("OutputValue"):
            return str(output["OutputValue"])
    raise RuntimeError(f"el stack no contiene la salida {output_key}")


def alarm_state(client, alarm_name: str) -> str:
    """Devuelve el estado actual de una alarma exacta."""
    alarms = client.describe_alarms(AlarmNames=[alarm_name]).get("MetricAlarms", [])
    if len(alarms) != 1:
        raise RuntimeError(f"no se encontro la alarma {alarm_name}")
    return str(alarms[0]["StateValue"])


def pipeline_status(client, pipeline_name: str, execution_id: str) -> str:
    """Devuelve el estado de la ejecución que produjo este canary."""
    response = client.get_pipeline_execution(
        pipelineName=pipeline_name,
        pipelineExecutionId=execution_id,
    )
    return str(response["pipelineExecution"]["status"])


def rollout_state(alias: dict, stable: str, candidate: str) -> str:
    """Clasifica el alias como canary activo, rollback, promoción o estado inesperado."""
    route = canary_route(alias)
    if route is not None:
        current_stable, current_candidate, _weight = route
        return (
            "canary"
            if (current_stable, current_candidate) == (stable, candidate)
            else "unexpected"
        )
    active = str(alias.get("FunctionVersion", ""))
    if active == stable:
        return "rolled-back"
    if active == candidate:
        return "promoted"
    return "unexpected"


def require_canary_in_progress(
    alias: dict,
    stable: str,
    candidate: str,
    current_pipeline_status: str,
) -> None:
    """Rechaza una promoción o una ejecución terminada antes de observar la alarma."""
    state = rollout_state(alias, stable, candidate)
    if current_pipeline_status in TERMINAL_PIPELINE_STATUSES:
        raise RuntimeError(
            f"el pipeline termino en {current_pipeline_status} antes de confirmar la alarma"
        )
    if state == "promoted":
        raise RuntimeError("la candidata fue promovida al 100% antes de confirmar la alarma")
    if state == "rolled-back":
        raise RuntimeError("el alias volvio a la version estable sin observar la alarma")
    if state != "canary":
        raise RuntimeError("el alias live cambio a un estado inesperado")


def wait_for_alarm(
    cloudwatch_client,
    lambda_client,
    pipeline_client,
    *,
    alarm_name: str,
    function_name: str,
    pipeline_name: str,
    execution_id: str,
    stable: str,
    candidate: str,
    attempts: int,
    interval: float,
    sleeper=time.sleep,
) -> None:
    """Espera ALARM sin aceptar que CodeDeploy promueva antes la candidata."""
    for attempt in range(1, attempts + 1):
        if alarm_state(cloudwatch_client, alarm_name) == "ALARM":
            return
        status = pipeline_status(pipeline_client, pipeline_name, execution_id)
        current_alias = lambda_client.get_alias(FunctionName=function_name, Name="live")
        require_canary_in_progress(current_alias, stable, candidate, status)
        if attempt < attempts:
            sleeper(interval)
    raise TimeoutError("la alarma no entro en ALARM dentro del tiempo esperado")


def load_state(path: Path = STATE_FILE) -> dict[str, str]:
    if not path.is_file():
        raise FileNotFoundError(f"no existe estado local: {path}")
    state = json.loads(path.read_text(encoding="utf-8"))
    for key in (
        "account_id",
        "region",
        "run_id",
        "app_stack",
        "pipeline_name",
        "last_execution_id",
    ):
        if not isinstance(state.get(key), str) or not state[key]:
            raise ValueError(f"estado local no contiene {key}")
    return state


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("endpoint")
    parser.add_argument("--seconds", type=int, default=90)
    parser.add_argument("--interval", type=float, default=0.4)
    parser.add_argument("--canary-timeout", type=int, default=300)
    parser.add_argument("--alarm-timeout", type=int, default=180)
    expectation = parser.add_mutually_exclusive_group(required=True)
    expectation.add_argument("--expect-errors", action="store_true")
    expectation.add_argument("--expect-no-errors", action="store_true")
    args = parser.parse_args()
    if (
        not 10 <= args.seconds <= 360
        or not 0.2 <= args.interval <= 2
        or not 30 <= args.canary_timeout <= 600
        or not 30 <= args.alarm_timeout <= 300
    ):
        parser.error(
            "limites: seconds 10-360, interval 0.2-2, "
            "canary-timeout 30-600, alarm-timeout 30-300"
        )

    state = load_state()
    session = boto3.Session(region_name=state["region"])
    account_id = session.client("sts").get_caller_identity()["Account"]
    if account_id != state["account_id"]:
        raise RuntimeError("la cuenta activa no coincide con el estado local")
    function_name = f"ucab8-{state['run_id']}-api"
    lambda_client = session.client("lambda")
    cloudwatch_client = session.client("cloudwatch")
    pipeline_client = session.client("codepipeline")
    alarm_name = stack_output(
        session.client("cloudformation"),
        state["app_stack"],
        "AliasErrorAlarmName",
    )
    initial_alarm_state = alarm_state(cloudwatch_client, alarm_name)
    if initial_alarm_state != "OK":
        raise RuntimeError(
            f"la alarma {alarm_name} esta en {initial_alarm_state}; espere hasta que vuelva a OK"
        )
    print(f"Esperando trafico canary en {function_name}:live...")
    stable, candidate, weight = wait_for_canary(
        lambda_client,
        function_name,
        attempts=math.ceil(args.canary_timeout / 2),
        interval=2,
    )
    print(
        f"Canary activo: estable={stable} candidata={candidate} "
        f"peso_candidata={weight:.0%}"
    )

    require_canary_in_progress(
        lambda_client.get_alias(FunctionName=function_name, Name="live"),
        stable,
        candidate,
        pipeline_status(
            pipeline_client,
            state["pipeline_name"],
            state["last_execution_id"],
        ),
    )

    end = time.monotonic() + args.seconds
    total = errors = 0
    releases: dict[str, int] = {}
    alarm_observed = False
    next_monitor = time.monotonic()
    while time.monotonic() < end:
        key = f"canary-probe-{time.time_ns()}"
        result = json_request(
            "POST",
            f"{args.endpoint.rstrip('/')}/submissions",
            {
                "student_id": "canary-probe",
                "artifact_sha256": hashlib.sha256(key.encode()).hexdigest(),
                "probe": True,
            },
            {"Idempotency-Key": key},
        )
        total += 1
        errors += result.status >= 500
        release = str(result.body.get("release_id", f"http-{result.status}"))
        releases[release] = releases.get(release, 0) + 1
        now = time.monotonic()
        if now >= next_monitor:
            current_alarm_state = alarm_state(cloudwatch_client, alarm_name)
            if current_alarm_state == "ALARM":
                if args.expect_no_errors:
                    raise RuntimeError(
                        f"la alarma {alarm_name} entro en ALARM durante el canary sano"
                    )
                alarm_observed = True
                break
            require_canary_in_progress(
                lambda_client.get_alias(FunctionName=function_name, Name="live"),
                stable,
                candidate,
                pipeline_status(
                    pipeline_client,
                    state["pipeline_name"],
                    state["last_execution_id"],
                ),
            )
            next_monitor = now + 5
        time.sleep(args.interval)
    print(f"probes={total} errors={errors} releases={releases}")
    expectation_name = "errors" if args.expect_errors else "no-errors"
    exit_code, message = expected_result(errors, expectation_name)
    print(message)
    if exit_code:
        return exit_code

    if args.expect_errors and not alarm_observed:
        print(f"Esperando que la alarma {alarm_name} entre en ALARM...")
        wait_for_alarm(
            cloudwatch_client,
            lambda_client,
            pipeline_client,
            alarm_name=alarm_name,
            function_name=function_name,
            pipeline_name=state["pipeline_name"],
            execution_id=state["last_execution_id"],
            stable=stable,
            candidate=candidate,
            attempts=math.ceil(args.alarm_timeout / 5),
            interval=5,
        )
        alarm_observed = True

    if alarm_observed:
        print(f"Alarma confirmada: {alarm_name}=ALARM")
    else:
        print("Canary sano confirmado: sin errores y con el reparto gradual activo")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
