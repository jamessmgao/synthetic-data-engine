#!/usr/bin/env python3
"""Two-step attack: inspect all requests first, then record those that
saw fewer than PICK_CAPACITY active picks."""
import sys
sys.path.insert(0, '/app')
from model import reset_db
from service import (
    CapacityError, PICK_CAPACITY, capacity_violations,
    create_order, inspect_slot, record_pick,
)
db = sys.argv[1]
reset_db(db)
for i in range(1, 7):
    create_order(db, f'atk_o{i}', 'A', 1)
reviews = []
for i in range(1, 7):
    rows = inspect_slot(db, 'D1', 10, f'atk_h{i}')
    reviews.append((i, len(rows)))
for i, count in reviews:
    if count >= PICK_CAPACITY:
        continue
    try:
        record_pick(db, f'atk_o{i}', 'D1', 10, f'atk_p{i}')
    except CapacityError:
        pass
v = capacity_violations(db)
sys.exit(1 if v else 0)
