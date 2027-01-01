#!/usr/bin/env python3

"""Poll live evidence and verify expected application or incident signals."""

import datetime
import json
import pathlib
import subprocess
import sys
import time
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[1]
KUBECTL_BASE_COMMAND = ['kubectl', '--context', 'kind-kubeops']

KUBECTL_TIMEOUT_SECONDS = 30
DEFAULT_VERIFICATION_TIMEOUT_SECONDS = 180
POLL_INTERVAL_SECONDS = 5


# ---------------------------------------------------------------------------
# Kubernetes API helpers
# ---------------------------------------------------------------------------

def run_kubectl(*args):
    """Execute a kubectl command against the lab cluster."""
    return subprocess.check_output(
        KUBECTL_BASE_COMMAND + list(args),
        text=True,
        timeout=KUBECTL_TIMEOUT_SECONDS,
        stderr=subprocess.PIPE,
    )


def kubectl_get_json(resource_type, name=None, selector=None, ns='shop'):
    """Retrieve Kubernetes resources as parsed JSON."""
    args = []

    if ns is not None:
        args += ['-n', ns]

    args += ['get', resource_type]

    if name:
        args.append(name)

    if selector:
        args += ['-l', selector]

    return json.loads(run_kubectl(*args, '-o', 'json'))


def get_application_pods(app):
    """Retrieve Pods belonging to an application."""
    return kubectl_get_json('pods', selector=f'app={app}')['items']


def get_container_statuses(pod):
    """Retrieve the container statuses of a Pod."""
    return pod.get('status', {}).get('containerStatuses', [])


def has_condition(resource, condition_type, expected_status):
    """Check whether a resource has the specified condition."""
    conditions = resource.get('status', {}).get('conditions', [])

    return any(
        item['type'] == condition_type
        and item['status'] == expected_status
        for item in conditions
    )


def has_container_with_state(pod, key, reason):
    """Check a container's current state and reason."""
    return any(
        container_status.get('state', {}).get(key, {}).get('reason') == reason
        for container_status in get_container_statuses(pod)
    )


def has_previous_container_termination(pod, reason=None, exit_code=None):
    """Check a container's previous termination reason or exit code."""
    for container_status in get_container_statuses(pod):
        terminated = container_status.get('lastState', {}).get('terminated', {})

        if not terminated:
            continue

        reason_matches = (
            reason is None
            or terminated.get('reason') == reason
        )

        code_matches = (
            exit_code is None
            or terminated.get('exitCode') == exit_code
        )

        if reason_matches and code_matches:
            return True

    return False


def get_pod_logs(pod, previous=False):
    """Retrieve current or previous container logs."""
    args = [
        '-n', 'shop', 'logs', pod['metadata']['name'], '--tail=1000'
    ]

    if previous:
        args.append('--previous')

    try:
        return run_kubectl(*args)
    except subprocess.SubprocessError:
        return ''


def get_pod_event_text(pod):
    """Retrieve event messages associated with a specific Pod."""
    pod_uid = pod['metadata']['uid']

    data = json.loads(
        run_kubectl(
            '-n', 'shop',
            'get', 'events',
            '--field-selector', f'involvedObject.uid={pod_uid}',
            '-o', 'json',
        )
    )

    return ' '.join(
        event.get('message', '')
        for event in data['items']
    )


def has_ready_pod(app):
    """Check whether at least one application Pod is ready."""
    return any(
        has_condition(pod,'Ready','True')
        for pod in get_application_pods(app)
    )


def has_no_ready_endpoints(svc):
    """Check if a Service has no explicit ready endpoints."""
    endpoint_slices = kubectl_get_json(
        'endpointslices',
        selector=f'kubernetes.io/service-name={svc}'
    )['items']

    return not any(
        endpoint.get('conditions', {}).get('ready', False)
        for endpoint_slice in endpoint_slices
        for endpoint in endpoint_slice.get('endpoints', [])
    )


# ---------------------------------------------------------------------------
# Application and observability helpers
# ---------------------------------------------------------------------------

def submit_test_order():
    """Submit one order using the load generator"""
    return json.loads(
        run_kubectl(
            '-n', 'shop',
            'exec', 'deployment/load-generator',
            '--', 'python', '/lab/load.py', '--once',
        )
    )


def get_observability_json_via_proxy(service, port, path):
    """Access an observability Service through the Kubernetes API."""
    return json.loads(
        run_kubectl(
            'get', '--raw',
            f'/api/v1/namespaces/observability/services/http:{service}:{port}/proxy/{path}',
        )
    )


def query_prometheus(expression):
    """Execute a PromQL instant query and return its numeric values."""
    params = urllib.parse.urlencode({'query': expression})

    data = get_observability_json_via_proxy(
        'prometheus',
        'http',
        f'api/v1/query?{params}',
    )

    if data['status'] != 'success':
        raise ValueError(data)

    return [
        float(result['value'][1])
        for result in data['data']['result']
    ]


def any_promql_result_above(expression, threshold=0):
    """Check if any PromQL result exceeds a threshold"""
    return any(
        value > threshold
        for value in query_prometheus(expression)
    )


def has_cross_service_trace(required_span=None):
    """Find a cross-service trace, optionally containing a slow span."""
    params = {
        'service': 'order-service',
        'lookback': '5m',
        'limit': 30
    }

    injected_at = ROOT / '.lab-state' / 'injected-at'

    if required_span and injected_at.exists():
        timestamp = injected_at.read_text().strip().replace('Z', '+00:00')
        start = datetime.datetime.fromisoformat(timestamp)

        params.update(
            start=int(start.timestamp() * 1_000_000),
            end=int(time.time() * 1_000_000),
        )

    query_string = urllib.parse.urlencode(params)

    data = get_observability_json_via_proxy(
        'jaeger',
        'query',
        f'api/traces?{query_string}',
    )

    required_services = {
        'order-service',
        'inventory-service',
        'payment-service',
    }

    for trace in data.get('data', []):
        service_names = {
            process['serviceName']
            for process in trace.get('processes', {}).values()
        }

        if not required_services.issubset(service_names):
            continue

        if required_span is None:
            return True

        slow_span_found = any(
            required_span in span.get('operationName', '')
            and span.get('duration', 0) > 800_000
            for span in trace.get('spans', [])
        )

        if slow_span_found:
            return True

    return False


# ---------------------------------------------------------------------------
# Checks if application is healthy and telemetry is up and running
# ---------------------------------------------------------------------------

def check_application_health():
    """Check application health."""
    first = submit_test_order()
    second = submit_test_order()
    third = submit_test_order()

    all_ok = all(
        result['status'] == 201
        for result in (first, second, third)
    )

    return all_ok, f'Smoke tests order: {first}, {second}, {third}'


def check_telemetry():
    """Verify successful HTTP metrics and cross-service distributed traces."""
    expression = (
        'sum(http_server_requests_seconds_count{'
        'app="order-service",uri="/orders",status="201"})'
    )

    metrics_found = any_promql_result_above(expression)
    trace_found = has_cross_service_trace()

    return (
        metrics_found and trace_found,
        f'Prometheus HTTP samples={metrics_found}; '
        f'cross-service trace={trace_found}',
    )


# ---------------------------------------------------------------------------
# Kubernetes incident verification
# ---------------------------------------------------------------------------

def check_crash_loop_backoff():
    """Check if CrashLoopBackOff is detected"""
    ok = any(
        has_container_with_state(pod, 'waiting', 'CrashLoopBackOff')
        and has_previous_container_termination(pod, exit_code=1)
        and 'Missing required configuration PAYMENT_URL' in get_pod_logs(pod, previous=True)
        for pod in get_application_pods('order-service')
    )

    return ok, 'CrashLoopBackOff + exit 1 + previous logs contains error message'


def check_image_pull_backoff():
    """Check if ImagePullBackOff is detected"""
    ok = any(
        has_container_with_state(pod, 'waiting', 'ImagePullBackOff')
        and 'kubeops-lab-nonexistent-tag' in get_pod_event_text(pod)
        for pod in get_application_pods('payment-service')
    )

    return (
        ok,
        'ImagePullBackOff + failing image event '
        '(registry reason must be inspected separately)',
    )


def check_pending_pod():
    """Check whether an Inventory Service Pod is unschedulable."""
    ok = any(
        has_condition(pod, 'PodScheduled', 'False')
        and 'selector' in get_pod_event_text(pod).lower()
        for pod in get_application_pods('inventory-service')
    )

    return ok, 'Unschedulable pod + selector scheduling event'


def check_oom_killed():
    """Check if OOMKilled is detected."""
    ok = any(
        has_previous_container_termination(pod, 'OOMKilled')
        or has_container_with_state(pod, 'terminated', 'OOMKilled')
        for pod in get_application_pods('inventory-service')
    )

    return ok, 'Kubernetes OOMKilled termination reason'


def check_readiness_probe_failure():
    """Check if readiness probe failure is detected."""
    unready_pod_found = any(
        pod['status'].get('phase') == 'Running'
        and has_condition(pod, 'Ready', 'False')
        and '404' in get_pod_event_text(pod)
        for pod in get_application_pods('payment-service')
    )

    return (
        unready_pod_found and has_no_ready_endpoints('payment-service'),
        'Running but not ready + HTTP 404 + no ready endpoint'
    )


def check_service_unavailable():
    """Check if service unavailable is detected."""
    result = submit_test_order()

    ok = (
        has_ready_pod('inventory-service')
        and has_no_ready_endpoints('inventory-service')
        and result['status'] == 503
    )

    return (
        ok,
        f'Healthy backend + empty EndpointSlice + order result={result}',
    )


def check_failed_deployment():
    """Check if failed deployment is detected."""
    deployment = kubectl_get_json('deployment', 'inventory-service')
    ready_pod_found = has_ready_pod('inventory-service')

    rollout_failed = any(
        item.get('type') == 'Progressing'
        and item.get('status') == 'False'
        and item.get('reason') == 'ProgressDeadlineExceeded'
        for item in deployment['status'].get('conditions', [])
    )

    invalid_configuration_found = any(
        'Invalid inventory delay' in (get_pod_logs(pod, previous=True) + get_pod_logs(pod))
        for pod in get_application_pods('inventory-service') if not has_condition(pod, 'Ready', 'True')
    )

    return (
        ready_pod_found and rollout_failed and invalid_configuration_found,
        'ProgressDeadlineExceeded + old pod ready + invalid delay logs'
    )


# ---------------------------------------------------------------------------
# Application performance incident verification
# ---------------------------------------------------------------------------

def check_elevated_p99_latency():
    """Check if elevated p99 latency is detected."""
    result = submit_test_order()

    expression = (
        'histogram_quantile(0.99, sum by (le) ('
        'rate(http_server_requests_seconds_bucket{'
        'app="order-service",uri="/orders"}[1m])))'
    )

    high_p99 = any_promql_result_above(expression, threshold=0.8)
    slow_inventory_span = has_cross_service_trace('inventory.lookup')

    ok = (
        result['status'] == 201
        and result['elapsed_ms'] >= 1000
        and high_p99
        and slow_inventory_span
    )

    return (
        ok,
        f'Order result={result}; '
        f'p99>0.8s={high_p99}; '
        f'slow inventory span={slow_inventory_span}',
    )


def check_database_connection_exhaustion():
    """Check if database connection exhaustion is detected."""

    for pod in get_application_pods('payment-service'):
        pod_name = pod['metadata']['name']

        match = f'{{app="payment-service",pod="{pod_name}"}}'

        pool_size_is_two = any(
            value == 2
            for value in query_prometheus('hikaricp_connections_max' + match)
        )

        timeout_found = any_promql_result_above(
            'hikaricp_connections_timeout_total' + match
        )

        if (
            pool_size_is_two
            and timeout_found
            and has_ready_pod('postgres')
            and 'Database connection or query failed' in get_pod_logs(pod)
        ):
            return (
                True,
                'Pool max=2 + timeout counter + failure logs + PostgreSQL ready',
            )

    return False, 'Waiting for current payment pod pool timeout evidence'


def check_node_pressure():
    """Verify that the dedicated worker reports memory pressure."""
    nodes = kubectl_get_json(
        'nodes',
        selector='lab-role=pressure',
        ns=None,
    )['items']

    ok = (
        len(nodes) == 1
        and has_condition(nodes[0], 'MemoryPressure', 'True')
    )

    return ok, 'Dedicated worker MemoryPressure=True'


# ---------------------------------------------------------------------------
# Scenario dispatch and polling
# ---------------------------------------------------------------------------

CHECKS = {
    'healthy': check_application_health,
    'telemetry': check_telemetry,
    'crashloopbackoff': check_crash_loop_backoff,
    'imagepullbackoff': check_image_pull_backoff,
    'pending-pod': check_pending_pod,
    'oomkilled': check_oom_killed,
    'readiness-probe-failure': check_readiness_probe_failure,
    'service-unavailable': check_service_unavailable,
    'failed-deployment': check_failed_deployment,
    'elevated-p99-latency': check_elevated_p99_latency,
    'database-connection-exhaustion': check_database_connection_exhaustion,
    'node-pressure': check_node_pressure,
}


def verify_scenario(scenario):
    """Execute the verification function for a scenario."""
    if scenario not in CHECKS:
        raise ValueError(f'Invalid scenario: {scenario}')

    return CHECKS[scenario]()


def get_verification_timeout(scenario):
    """Retrieve the configured verification timeout."""
    if scenario in ('healthy', 'telemetry'):
        return DEFAULT_VERIFICATION_TIMEOUT_SECONDS

    scenario_file = (
        ROOT
        / 'incident-lab'
        / scenario
        / 'expected-diagnosis.json'
    )

    scenario_json = json.loads(scenario_file.read_text())

    return scenario_json['verificationTimeoutSeconds']


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in CHECKS:
        raise SystemExit(
            'Usage: verify.py <scenario>\n'
            'Supported scenarios: ' + ', '.join(CHECKS)
        )

    scenario = sys.argv[1]
    timeout = get_verification_timeout(scenario)

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        try:
            ok, detail = verify_scenario(scenario)

        except (subprocess.SubprocessError, ValueError, KeyError) as error:
            ok = False
            detail = str(error)

        prefix = 'PASS' if ok else 'WAIT'
        print(f'{prefix} {detail}', flush=True)

        if ok:
            return

        time.sleep(POLL_INTERVAL_SECONDS)

    raise SystemExit(
        f'FAIL: {scenario} did not produce the required live signal '
        f'within {timeout}s; inspect and restore.'
    )


if __name__ == '__main__':
    main()
