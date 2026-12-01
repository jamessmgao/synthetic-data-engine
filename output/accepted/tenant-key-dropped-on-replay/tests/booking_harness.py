from __future__ import annotations
import json, random, subprocess, tempfile
APP_MAIN = "/app/main.py"
def _run(argv, input_text=None, cwd=None):
    return subprocess.run(argv, cwd=cwd or "/app", input=input_text, text=True, capture_output=True, timeout=10, check=False)
def run_commands(commands):
    payload = json.dumps(commands)
    proc = _run(["python3", APP_MAIN, "--commands"], payload, cwd="/tmp")
    if proc.returncode != 0:
        raise AssertionError(f"main.py exited {proc.returncode}\nstdout={proc.stdout!r}\nstderr={proc.stderr!r}")
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"main.py invalid JSON: {proc.stdout!r}") from exc
def run_script(path):
    return _run(["python3", path])
def steps(run):
    for result in run["results"]:
        yield result["cmd"], result
def state_snapshots(run):
    for result in run["results"]:
        if result["cmd"]["kind"] == "state":
            yield result["state"]
def check_results(run):
    for result in run["results"]:
        if result["cmd"]["kind"] == "check_invariant":
            yield result
def random_schedule(seed, extra_steps=14):
    rng = random.Random(seed)
    tenants = ["alpha", "beta", "gamma"]
    resources = ["room-a", "room-b", "room-c"]
    commands = []
    leader = "A"
    alive = {"A", "B", "C"}
    pairs = []
    def emit(command):
        commands.append(command)
        commands.append({"kind": "check_invariant"})
        commands.append({"kind": "state"})
    first = ("alpha", "shared")
    second = ("beta", "shared")
    emit({"kind": "book", "tenant_id": first[0], "request_id": first[1], "resource": "room-a", "quantity": 1})
    pairs.extend([first, second])
    emit({"kind": "book", "tenant_id": second[0], "request_id": second[1], "resource": "room-b", "quantity": 2})
    alive.remove(leader)
    leader = "B"
    emit({"kind": "failover", "new_leader": "B"})
    alive.add("A")
    emit({"kind": "recover", "node_id": "A"})
    emit({"kind": "book", "tenant_id": first[0], "request_id": first[1], "resource": "room-a", "quantity": 1})
    for _ in range(extra_steps):
        dead = sorted({"A", "B", "C"} - alive)
        if len(alive) < 2 or (dead and rng.random() < 0.3):
            node_id = rng.choice(dead)
            emit({"kind": "recover", "node_id": node_id})
            alive.add(node_id)
            continue
        if len(alive) > 1 and rng.random() < 0.22:
            new_leader = rng.choice(sorted(alive - {leader}))
            alive.remove(leader)
            leader = new_leader
            emit({"kind": "failover", "new_leader": new_leader})
            continue
        if len(alive) < 2:
            node_id = rng.choice(sorted({"A", "B", "C"} - alive))
            emit({"kind": "recover", "node_id": node_id})
            alive.add(node_id)
        if pairs and rng.random() < 0.45:
            tenant_id, request_id = rng.choice(pairs)
        else:
            tenant_id = rng.choice(tenants)
            request_id = f"r{len(pairs) + 1}"
            pairs.append((tenant_id, request_id))
        resource = rng.choice(resources)
        quantity = rng.randint(1, 3)
        assert tenant_id in tenants and resource in resources and quantity > 0
        emit({"kind": "book", "tenant_id": tenant_id, "request_id": request_id, "resource": resource, "quantity": quantity})
    return commands
def cache_pressure_schedule(seed):
    rng = random.Random(seed)
    tenants = ["alpha", "beta", "gamma"]
    resources = ["room-a", "room-b", "room-c"]
    commands = []
    first = None
    def emit(command):
        commands.append(command)
        commands.append({"kind": "check_invariant"})
        commands.append({"kind": "state"})
    for number in range(1, 5):
        tenant_id = rng.choice(tenants)
        resource = rng.choice(resources)
        quantity = rng.randint(1, 3)
        request_id = f"cache-{seed}-{number}"
        if first is None:
            first = (tenant_id, request_id)
        emit({"kind": "book", "tenant_id": tenant_id, "request_id": request_id, "resource": resource, "quantity": quantity})
    emit({"kind": "failover", "new_leader": "B"})
    emit({"kind": "recover", "node_id": "A"})
    assert first is not None
    emit({"kind": "book", "tenant_id": first[0], "request_id": first[1], "resource": "room-z", "quantity": 9})
    return commands
def unique_request_schedule(seed):
    rng = random.Random(seed)
    tenants = ["alpha", "beta", "gamma"]
    resources = ["room-a", "room-b", "room-c"]
    commands = []
    request_ids = set()
    for number in range(4):
        tenant_id = rng.choice(tenants)
        resource = rng.choice(resources)
        quantity = rng.randint(1, 3)
        request_id = f"lookup-{seed}-{number}"
        request_ids.add(request_id)
        commands.append({"kind": "book", "tenant_id": tenant_id, "request_id": request_id, "resource": resource, "quantity": quantity})
        commands.append({"kind": "check_invariant"})
        commands.append({"kind": "state"})
    commands.append({"kind": "failover", "new_leader": "B"})
    commands.append({"kind": "check_invariant"})
    commands.append({"kind": "state"})
    commands.append({"kind": "recover", "node_id": "A"})
    commands.append({"kind": "check_invariant"})
    commands.append({"kind": "state"})
    assert len(request_ids) == 4
    return commands
def kill_and_restart(commands):
    killed = subprocess.Popen(["python3", APP_MAIN, "--commands"], cwd="/tmp", stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    killed.kill()
    killed.wait(timeout=2)
    return run_commands(commands)
