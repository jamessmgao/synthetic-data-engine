"""
Diversity: what each candidate is drafted from.

- v1 (`sample_spec`): a taxonomy slot and difficulty profile (docs/PRD.md §6.2, §6.9;
  docs/TASK_GENERATION_RULES.md), the `spec` one-shot `render_initial_prompt` reads.
- v2 (`sample_spec_v2`, docs/AUTHORING.md §3.1-3.2): a problem family,
  mechanism, shape, environment, verification method and dial, optionally limited to
  an `area` (one or more families) and finer filters. A v2 spec also carries the v1
  {taxonomy, difficulty} view, so it works in either author mode.
"""

# PLAN: where this taxonomy is going
#
# Today a seed is a family plus a mechanism name. The name points at a kind of problem and the
# world author designs the specific one. The detailed mechanism notes were removed on
# 2026-11-26: tasks seeded with a note were accepted no more often than name-only ones, and
# the notes did the inventing that the model should do.
#
# A list of names is still a ceiling. The intended shape:
# 1. Seed, what it is about (sampled): system domain, task type, one or two difficulty
#    families. It gives diversity and stays fixed as solver models improve.
# 2. Seed, how hard (sampled, numeric): depth (interacting problems or rules), size (code to
#    search), distance (cause to symptom), length (steps in the change). It gives calibration,
#    is turned up as models improve, and replaces the 1-3 dial. Every world today is about 400
#    lines with one defect, which is why agents solve tasks by reading everything once.
# 3. Derived by rule from the seed: verification method, language and runtime. Verification is
#    a consequence of the task type and the difficulty, not an independent choice.
# 4. Flavour (sampled): the application scenario, to keep the model off its default scenario.
# 5. Recorded, never sampled: the mechanism the world author invented (a name and a one-line
#    summary), the failure category, scope, the kind of change required, a similarity score
#    against earlier tasks, and the pass rate per solver model. The mechanism library then
#    grows from results, and sampling can favour seeds that yield in-band, novel tasks.
#
# Tasks need not be bug fixes. SHAPES has fix, implement, optimize and migrate, but only fix
# and optimize are sampled today (shape_for). Making the shape part of the seed, and adding
# task types that need their own verification design (refactoring, test generation, fault
# diagnosis, integration), is the next step.
#
# Not buildable as a headless Docker task on one CPU, so not in FAMILIES: frontend rendering,
# mobile and desktop, robotics and embedded hardware, GPU and media pipelines, and hard
# real-time deadlines.
#
# Further out: stop planting a problem at all. Have a model build a system from a demanding
# spec, then find the mistakes it actually made (fuzzing, a reference comparison, a model
# checker) and make those the tasks.


import random
from collections import Counter
from dataclasses import dataclass
from itertools import product

TAXONOMY: dict[str, list[str]] = {
    "domain": [
        "distributed systems", "databases", "networking", "security",
        "ML infrastructure", "data pipelines", "Linux tooling",
    ],
    "task_type": ["debugging", "implementation", "migration", "optimization", "investigation"],
    "core_capability": ["concurrency", "consistency", "resource management", "performance"],
    "failure_mode": [
        "race condition", "crash", "timeout", "resource exhaustion", "data corruption",
    ],
    # Each has a pinned base image in config/base_images.json.
    "environment": [
        "Python service", "Go service", "C program", "Java application",
        "Linux container (shell and system tools)", "PostgreSQL database",
    ],
    "skill_interaction": [
        "single skill", "two dependent skills", "multiple interacting constraints",
    ],
}

# No two tasks in a batch share this combination (PRD §6.9).
UNIQUE_DIMENSIONS = ("domain", "task_type", "environment")

# The v1 default (PRD §6.2), to be tuned once pilots show where glm-5.3-flash lands.
# A task FORM and a difficulty DIAL within it (generator/prompting.py FORMS), not
# generic counts: task-builder's pilots found easy/medium/hard labels and file or
# constraint counts didn't move the pass rate, while the coupled behavior-preserving
# change (a local fix that silently breaks a dependent module) gave the only genuine
# model failure in the pilots. Dial 1-3 turns its difficulty.
DEFAULT_DIFFICULTY = {"form": "behavior_preserving", "dial": 2}


def sample_spec(existing: list[dict], rng: random.Random | None = None) -> dict:
    """A spec for one new task, spread across the taxonomy given every task so far.

    Quota sampling over all tasks ever created (a batch adds its own picks as it goes): the new
    task takes an unused (domain, task_type, environment) combination with the
    least-used values, and the least-used value on every other dimension. Once
    every combination has been used, repeats are allowed, still least-used first.
    `existing` is the taxonomies of the tasks already created.
    """
    rng = rng or random.Random()
    used = {dim: Counter() for dim in TAXONOMY}
    taken: set[tuple[str, ...]] = set()
    for tax in existing:
        for dim, value in tax.items():
            if dim in used:
                used[dim][value] += 1
        taken.add(tuple(tax.get(d) for d in UNIQUE_DIMENSIONS))
    combos = list(product(*(TAXONOMY[d] for d in UNIQUE_DIMENSIONS)))
    combos = [c for c in combos if c not in taken] or combos
    combo = min(combos, key=lambda c: (sum(used[d][v] for d, v in zip(UNIQUE_DIMENSIONS, c)), rng.random()))
    taxonomy = dict(zip(UNIQUE_DIMENSIONS, combo))
    for dim, values in TAXONOMY.items():
        if dim not in taxonomy:
            taxonomy[dim] = min(values, key=lambda v: (used[dim][v], rng.random()))
    return {"taxonomy": taxonomy, "difficulty": DEFAULT_DIFFICULTY}


# --- taxonomy v2: problem families (docs/AUTHORING.md §3.1-3.2) ------------
#
# A task is a family (the kind of system), a mechanism (what makes it hard), a
# shape (fix / implement / optimize / migrate), an environment and a verification
# method, plus a dial 1-3. Families come from docs/DIFFICULTY.md.


@dataclass(frozen=True)
class Family:
    label: str
    mechanisms: tuple[str, ...]
    environments: tuple[str, ...]
    verification: tuple[str, ...]


FAMILIES: dict[str, Family] = {
    "distributed_concurrency": Family(
        "Distributed systems and concurrency",
        ("adversarial_schedule", "partial_failure_recovery", "lost_acknowledged_write",
         "linearizability_violation", "snapshot_dedup_skew", "fencing_check_granularity", "lease_skew_direction",
         "session_index_without_term", "reconfig_quorum_early_switch", "tenant_key_dropped_on_replay",
         "dedup_watermark_from_truncated_suffix"),
        ("Python service", "Go service"),
        ("deterministic_scheduler", "fault_injection", "model_check_small")),
    "algorithmic_constraints": Family(
        "Algorithms under interacting constraints",
        # greedy_counterexample and optimality_required retired: greedy vs optimal names its
        # remedy (4 leaks on 2026-11-18); these run an exact algorithm with a defect inside it.
        ("global_constraint_interaction", "incremental_dp_stale_predecessor", "bound_inadmissible_with_group_cost",
         "shared_capacity_across_stages", "interval_tree_rotation_maxend_order",
         "tie_break_lost_on_incremental_update", "unsound_dominance_pruning",
         "residual_not_cancelled_on_capacity_decrease", "local_tiebreak_not_global_lexicographic",
         "state_key_omits_rare_component", "wraparound_boundary_in_sweep", "rollback_order_with_path_compression"),
        ("Python service", "Go service", "C program"),
        ("reference_solver", "exhaustive_small", "property_based")),
    "performance_resources": Family(
        "Performance and resource limits",
        # scalability_wall and memory_bound retired (generic: tonight's 5/5s and leaks).
        ("exact_semantics_under_speedup", "late_reference_retention", "coarse_invalidation_recompute",
         "lsm_compaction_pathology", "cross_boundary_quadratic", "offset_pagination_rescan",
         "stampede_on_shared_miss", "hot_key_shard_skew", "defensive_copy_churn", "unbounded_queue_collapse",
         "group_commit_durability", "adversarial_hash_degradation", "lock_convoy_across_io",
         "backtracking_in_tokenizer", "stable_tiebreak_parallel_merge", "reassociation_drift"),
        ("Python service", "Go service", "C program", "Java application"),
        ("benchmark_with_margin", "differential")),
    "database_consistency": Family(
        "Database consistency",
        ("isolation_anomaly", "write_skew", "crash_between_commit_and_effect", "idempotent_retry",
         "phantom_range_check", "mvcc_gc_vs_long_reader", "derived_state_rollback_drift", "session_read_your_writes"),
        ("Python service (SQLite)", "PostgreSQL database"),
        ("fault_injection", "invariant_check", "concurrent_integration")),
    "compilers_parsers": Family(
        "Compilers, interpreters and parsers",
        ("semantics_changing_transform", "aliasing_side_effects", "stateful_incremental_parse",
         "fragmented_frames", "error_recovery_state_leak", "constant_fold_semantics_mismatch", "macro_hygiene_capture"),
        ("Python service", "Go service"),
        ("differential_execution", "grammar_fuzzing", "reference_interpreter")),
    "cross_component_stateful": Family(
        "Stateful cross-component systems",
        ("multi_step_causal_failure", "retry_cache_commit_interaction",
         "compensation_after_irreversible_effect", "misleading_symptom", "cache_fill_race_divergence",
         "protocol_wrong_state_accept", "saga_timeout_double_compensation", "wall_clock_ordering_skew"),
        ("Python service", "Go service"),
        ("state_machine_test", "fault_injection", "integration")),
    "security_isolation": Family(
        "Security, authorization and isolation",
        ("trust_boundary_violation", "authorization_invariant", "privilege_propagation", "cross_tenant_isolation",
         "confused_deputy", "identity_context_consistency", "policy_composition", "capability_lifecycle",
         "information_flow_control", "security_under_concurrent_state_changes"),
        ("Python service", "Go service", "Java application"),
        ("security_regression", "authorization_matrix", "property_based", "adversarial_integration")),
    "system_evolution_compatibility": Family(
        "System evolution and compatibility",
        ("backward_compatibility", "forward_compatibility", "mixed_version_operation", "schema_evolution",
         "persistent_format_migration", "api_contract_preservation", "rolling_upgrade_correctness",
         "migration_atomicity", "behavior_preserving_refactoring", "dependency_upgrade_semantics",
         "incremental_migration", "cross_version_state_consistency"),
        ("Python service", "Go service", "Java application", "PostgreSQL database"),
        ("compatibility_matrix", "mixed_version_integration", "differential", "migration_roundtrip",
         "invariant_check")),
    "protocols_interoperability": Family(
        "Protocols and interoperability",
        ("protocol_state_machine", "message_framing", "partial_message_handling", "ordering_and_retransmission",
         "protocol_version_negotiation", "serialization_compatibility", "cross_implementation_conformance",
         "session_lifecycle", "flow_control", "protocol_error_recovery", "interoperability_under_partial_failure"),
        ("Python service", "Go service", "C program", "Java application"),
        ("protocol_conformance", "state_machine_test", "differential", "fault_injection",
         "adversarial_integration")),
    "low_level_resource_ownership": Family(
        "Low-level systems and resource ownership",
        ("memory_ownership", "object_lifetime", "resource_acquisition_release", "aliasing_and_mutability",
         "process_lifecycle", "cancellation_and_cleanup", "memory_safety", "resource_exhaustion_recovery",
         "concurrent_resource_access", "system_call_semantics", "buffer_and_boundary_correctness",
         "reentrancy_and_lifetime"),
        ("C program", "Go service", "Java application"),
        ("sanitizer", "stress_test", "fault_injection", "resource_leak_check", "property_based",
         "invariant_check")),
}

# --- application domains: WHAT system a world is (the user's package, 2026-11-18 23:30) --------
# A world was a ledger by default (about a third of the pool); now every new world and every
# variant gets a domain, sampled least-used first, and taxonomy.domain is that domain (not the
# family label), so uniqueness, the scenario dedup and the domain cap see the real system.
APP_DOMAINS: dict[str, str] = {
    "collab_editor": "collaborative text editor (CRDT/OT document sync)",
    "ride_dispatch": "ride / courier dispatch service",
    "package_resolver": "package dependency resolver and lockfile manager",
    "search_autocomplete": "search index with autocomplete",
    "rate_limiter": "API rate limiter / quota gateway",
    "file_sync": "file sync client (local and remote replicas)",
    "feature_flags": "feature-flag rollout service",
    "warehouse_inventory": "warehouse inventory and order picking system",
    "chat_presence": "chat presence and message fan-out service",
    "cdn_invalidation": "CDN cache with invalidation",
    "rbac_auth": "auth / permissions service (RBAC, group inheritance)",
    "build_cache": "build system with an incremental compile cache",
    "job_queue": "job queue and cron scheduler",
    "iot_telemetry": "IoT telemetry ingestion and aggregation",
    "video_pipeline": "video transcoding pipeline",
    "ad_bidding": "ad auction / real-time bidding service",
    "calendar": "calendar and meeting scheduler",
    "matchmaking": "game matchmaking service",
    "dns_cache": "DNS resolver with a cache",
    "log_shipping": "log shipping agent with batching and acknowledgements",
    "recommendation_feed": "recommendation / social feed builder",
    "email_delivery": "email delivery service with retries and bounces",
    "booking": "booking / reservation system",
    "map_tiles": "map tile renderer and tile cache",
    "metrics_tsdb": "metrics time-series database (downsampling, retention)",
    "payment_ledger": "payment ledger",
    "shopping_cart": "shopping cart and checkout service",
    "url_shortener": "URL shortener with click analytics",
    "config_service": "distributed configuration service with watches",
    "leaderboard": "game leaderboard with seasons",
    "parking_garage": "parking garage occupancy and billing system",
    "library_loans": "library loans and holds system",
    "hospital_beds": "hospital bed and ward assignment system",
    "airline_seats": "airline seat map and check-in service",
    "stock_orderbook": "stock exchange order book / matching engine",
    "school_timetable": "school timetable and room allocation",
    "notification_digest": "notification batching and digest service",
    "web_crawler": "web crawler frontier and politeness scheduler",
    "kv_store": "replicated key-value store",
    "elevator_control": "elevator group controller",
}
# Language-processing systems for the compilers family (a ride-dispatch "compiler" would be odd).
COMPILER_DOMAINS: dict[str, str] = {
    "spreadsheet_formulas": "spreadsheet formula engine with incremental recalculation",
    "query_language": "query language for a small document store",
    "template_engine": "HTML template engine",
    "config_language": "configuration language with includes and overrides",
    "regex_engine": "regular-expression engine",
    "build_dsl": "build-file DSL interpreter",
    "shader_minifier": "source-to-source minifier / optimizer",
    "markdown_renderer": "Markdown-to-HTML renderer",
    "bytecode_vm": "bytecode VM for a small scripting language",
    "sql_planner": "SQL parser and query planner",
}
ALL_DOMAINS: dict[str, str] = {**APP_DOMAINS, **COMPILER_DOMAINS}



def describe(spec: dict) -> dict:
    """The spec's human text for the world author: domain_label (the generator renders it as
    world.md's "Build a … system" line)."""
    out = {}
    if spec.get("domain"):
        out["domain_label"] = ALL_DOMAINS.get(spec["domain"], spec["domain"].replace("_", " "))
    return out


def domains_for(family: str) -> tuple[str, ...]:
    """The domains a family's worlds are sampled from (no ledger for performance: the user's ask)."""
    if family == "compilers_parsers":
        return tuple(COMPILER_DOMAINS)
    if family == "performance_resources":
        return tuple(d for d in APP_DOMAINS if d != "payment_ledger")
    return tuple(APP_DOMAINS)


SHAPES = ("fix", "implement", "optimize", "migrate")
DIALS = (1, 2, 3)
DEFAULT_DIAL = 2

# Sampling weight per family: a family with weight 2 is picked about twice as often as
# one with weight 1. Equal for now; tune after the P1/P6 measurements.
FAMILY_WEIGHTS: dict[str, float] = {
    "distributed_concurrency": 1.0,
    "algorithmic_constraints": 1.0,
    "performance_resources": 1.5,  # the user's priority (2026-11-18 23:35): up modestly
    "database_consistency": 1.0,
    "compilers_parsers": 1.0,
    "cross_component_stateful": 1.0,
    "security_isolation": 1.0,
    "system_evolution_compatibility": 1.0,
    "protocols_interoperability": 1.0,
    "low_level_resource_ownership": 1.0,
}

# The pinned base image (config/base_images.json) each environment is built on.
ENVIRONMENT_IMAGES: dict[str, str] = {
    "Python service": "python:3.12-slim-bookworm",
    "Python service (SQLite)": "python:3.12-slim-bookworm",  # sqlite3 ships with CPython
    "Go service": "golang:1.23-bookworm",
    "C program": "gcc:14-bookworm",
    "Java application": "eclipse-temurin:21-jdk-jammy",
    "PostgreSQL database": "postgres:16-bookworm",
}
# Diversity is spread over this combination (plan §3.1).
UNIQUE_V2 = ("family", "mechanism", "environment")

# One-shot mode's prompt (generator/prompting.py) reads {taxonomy, difficulty}; the
# v2 sampler fills those too, so a v2 spec works in either author mode.
_TASK_TYPE = {"fix": "Debugging", "implement": "Implementation", "optimize": "Optimization",
              "migrate": "Migration"}


def shape_for(mechanism: str) -> str:
    """The default shape a mechanism implies (plan §3.2)."""
    if mechanism == "optimality_required":
        return "implement"
    # Every performance mechanism is an optimize task (L4); so were the retired ones.
    if mechanism in ("scalability_wall", "memory_bound") or mechanism in FAMILIES["performance_resources"].mechanisms:
        return "optimize"
    if "schema" in mechanism:
        return "migrate"
    return "fix"


def families_listing() -> dict[str, dict]:
    """Every family with its allowed values, for GET /v1/families and 422 messages."""
    return {name: {"label": f.label, "weight": FAMILY_WEIGHTS.get(name, 1.0), "mechanisms": list(f.mechanisms),
                   "environments": list(f.environments), "verification": list(f.verification),
                   "shapes": sorted({shape_for(m) for m in f.mechanisms})}
            for name, f in FAMILIES.items()}


def resolve_area(area: str | list[str] | None) -> list[str]:
    """The families an `area` names (all of them if none). Raises ValueError naming
    the valid families for an unknown one."""
    if area is None:
        return list(FAMILIES)
    names = [area] if isinstance(area, str) else list(area)
    if not names:
        raise ValueError(f"area is empty; valid areas: {sorted(FAMILIES)}")
    unknown = [n for n in names if n not in FAMILIES]
    if unknown:
        raise ValueError(f"unknown area {unknown}; valid areas: {sorted(FAMILIES)}")
    return list(dict.fromkeys(names))


def legacy_view(spec: dict) -> dict:
    """The {taxonomy, difficulty} one-shot mode needs, derived from a v2 spec. taxonomy.domain is
    the spec's application domain (the family label for a spec from before domains)."""
    family = FAMILIES[spec["family"]]
    words = spec["mechanism"].replace("_", " ")
    return {
        "taxonomy": {"domain": spec.get("domain") or family.label, "task_type": _TASK_TYPE[spec["shape"]],
                     "core_capability": words, "failure_mode": words,
                     "environment": spec["environment"], "skill_interaction": "multiple interacting constraints"},
        "difficulty": {**DEFAULT_DIFFICULTY, "dial": spec["dial"]},
    }


def sample_spec_v2(existing: list[dict], area: str | list[str] | None = None, mechanism: str | None = None,
                   environment: str | None = None, dial: int | None = None,
                   rng: random.Random | None = None, domain: str | None = None) -> dict:
    """A spec v2 for one new task, within `area` and the optional filters.

    `existing` is the v2 specs of the tasks so far (a batch appends its own picks as it
    goes). The family with the least weighted use (uses / FAMILY_WEIGHTS) comes first;
    within it, an unused (mechanism, environment) combination with the least-used
    values, then the family's least-used verification method; ties broken by `rng`.
    A family repeats a combination only once all of its own have been used. The dial
    is DEFAULT_DIAL unless given. Raises ValueError for a filter no family in the area
    allows.
    """
    rng = rng or random.Random()
    families = resolve_area(area)
    combos = [(f, m, e) for f in families for m in FAMILIES[f].mechanisms for e in FAMILIES[f].environments
              if (mechanism is None or m == mechanism) and (environment is None or e == environment)]
    if not combos:
        raise ValueError(
            f"no family in area {families} allows "
            + ", ".join(f"{k}={v!r}" for k, v in (("mechanism", mechanism), ("environment", environment)) if v)
            + f"; allowed: {[families_listing()[f] for f in families]}")
    if dial is not None and dial not in DIALS:
        raise ValueError(f"dial must be one of {list(DIALS)}")

    used = {dim: Counter() for dim in (*UNIQUE_V2, "verification", "domain")}
    taken = set()
    for spec in existing:
        if "family" not in spec:
            continue  # a v1 or raw-prompt task
        for dim in used:
            if dim in spec:
                used[dim][spec[dim]] += 1
        taken.add(tuple(spec.get(d) for d in UNIQUE_V2))
    # The family first, by weighted use, so families stay balanced (or follow their
    # weights) however many combinations each has; then, within it, an unused
    # (mechanism, environment) with the least-used values.
    eligible = sorted({c[0] for c in combos})
    family = min(eligible, key=lambda f: (used["family"][f] / FAMILY_WEIGHTS.get(f, 1.0), rng.random()))
    in_family = [c for c in combos if c[0] == family]
    fresh = [c for c in in_family if c not in taken] or in_family
    # The environment spreads within the family over the specs with a domain (this taxonomy's: the
    # live window and this batch's own picks), not over every task ever: counted over all history,
    # Python's long lead made every draw Go (L2's 5 distributed) or Java (L4's 5 perf).
    env_used = Counter(s.get("environment") for s in existing if s.get("family") == family and "domain" in s)
    _, mech, env = min(fresh, key=lambda c: (used["mechanism"][c[1]], env_used[c[2]], rng.random()))
    # The domain: given (a variant keeps its world's), else the family's least-used one.
    if domain is None:
        domain = min(domains_for(family), key=lambda d: (used["domain"][d], rng.random()))
    spec = {
        "family": family, "mechanism": mech, "shape": shape_for(mech), "environment": env,
        "verification": min(FAMILIES[family].verification, key=lambda v: (used["verification"][v], rng.random())),
        "dial": dial if dial is not None else DEFAULT_DIAL, "domain": domain,
    }
    return {**spec, **describe(spec), **legacy_view(spec)}
