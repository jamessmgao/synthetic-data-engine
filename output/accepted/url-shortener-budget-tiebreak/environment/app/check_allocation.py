"""Verify optimizer returns lexicographically smallest optimal allocation
and campaigns are returned in insertion order."""

import sys
from itertools import product

sys.path.insert(0, '/app')
import models
import optimizer

NEG_INF = float('-inf')


def brute_force_lex_smallest(campaigns, budget):
    n = len(campaigns)
    codes = [c["code"] for c in campaigns]
    max_units_list = [c["max_units"] for c in campaigns]
    scheds = [c["click_schedule"] for c in campaigns]

    def clicks_for(i, units):
        result = 0
        for u, cl in scheds[i]:
            if u <= units:
                result = cl
        return result

    best_total = NEG_INF
    for alloc in product(*[range(mu + 1) for mu in max_units_list]):
        if sum(alloc) != budget:
            continue
        total = sum(clicks_for(i, alloc[i]) for i in range(n))
        if total > best_total:
            best_total = total

    if best_total == NEG_INF:
        return None, None

    lex_smallest = None
    for alloc in product(*[range(mu + 1) for mu in max_units_list]):
        if sum(alloc) != budget:
            continue
        total = sum(clicks_for(i, alloc[i]) for i in range(n))
        if total != best_total:
            continue
        alloc_by_code = tuple(
            alloc[codes.index(c)] for c in sorted(codes)
        )
        if lex_smallest is None or alloc_by_code < lex_smallest:
            lex_smallest = alloc_by_code

    return lex_smallest, best_total


def check_insertion_order(campaigns, expected_codes):
    actual_codes = [c["code"] for c in campaigns]
    if actual_codes != expected_codes:
        print(f"VIOLATED: campaign order {actual_codes} != expected insertion order {expected_codes}")
        return False
    print(f"OK: campaign order {actual_codes} == insertion order {expected_codes}")
    return True


def check_allocation(campaigns, budget):
    result = optimizer.optimize(campaigns, budget)
    codes_sorted = sorted(c["code"] for c in campaigns)
    result_tuple = tuple(result[c] for c in codes_sorted)

    lex_smallest, best_total = brute_force_lex_smallest(campaigns, budget)

    if lex_smallest is None:
        print(f"SKIP: infeasible budget={budget}")
        return True

    if result_tuple != lex_smallest:
        print(f"VIOLATED: allocation {result_tuple} != lex_smallest {lex_smallest}")
        return False
    print(f"OK: allocation {result_tuple} == lex_smallest {lex_smallest}")
    return True


if __name__ == "__main__":
    models.init_db()
    models.clear_all()

    sched = [(0, 0), (1, 8), (2, 10), (3, 10)]
    models.create_campaign('Echo', 3, sched, code='e')
    models.create_campaign('Delta', 3, sched, code='d')
    models.create_campaign('Charlie', 3, sched, code='c')
    models.create_campaign('Bravo', 3, sched, code='b')
    models.create_campaign('Alpha', 3, sched, code='a')

    campaigns = models.get_all_campaigns()
    expected_insertion_order = ['e', 'd', 'c', 'b', 'a']

    ok1 = check_insertion_order(campaigns, expected_insertion_order)
    ok2 = check_allocation(campaigns, 8)

    sys.exit(0 if (ok1 and ok2) else 1)
