"""Four-dimensional measurement audit metrics over ERC-20 transfer ledger records."""

from collections import Counter, defaultdict
from typing import Dict, Iterable, List, Optional

from .classifier import TOKEN_DECIMALS, directional_cell, find_strict_equal_value_paths

CELLS = ("W->W", "W->C", "C->W", "C->C")


def _counting_metrics(classifiable_rows: List[Dict]) -> Dict:
    """Compute log-level (L), tx-balanced (B), tx-any (A), and unit-amplification gap U."""
    if not classifiable_rows:
        return {"logs": 0, "transactions": 0}

    n_logs = len(classifiable_rows)
    legacy_c_logs = sum(1 for r in classifiable_rows if "C" in directional_cell(r["from_class"], r["to_class"], "legacy"))
    revised_c_logs = sum(1 for r in classifiable_rows if "C" in directional_cell(r["from_class"], r["to_class"], "revised"))

    by_tx: Dict[str, List[Dict]] = defaultdict(list)
    for r in classifiable_rows:
        by_tx[r["tx_hash"]].append(r)

    n_tx = len(by_tx)
    leg_b = 0.0
    rev_b = 0.0
    leg_a = 0
    rev_a = 0
    for t_rows in by_tx.values():
        nt = len(t_rows)
        lc = sum(1 for r in t_rows if "C" in directional_cell(r["from_class"], r["to_class"], "legacy"))
        rc = sum(1 for r in t_rows if "C" in directional_cell(r["from_class"], r["to_class"], "revised"))
        leg_b += lc / nt
        rev_b += rc / nt
        if lc > 0:
            leg_a += 1
        if rc > 0:
            rev_a += 1

    l_old = 100.0 * legacy_c_logs / n_logs
    l_new = 100.0 * revised_c_logs / n_logs
    b_old = 100.0 * leg_b / n_tx
    b_new = 100.0 * rev_b / n_tx
    a_old = 100.0 * leg_a / n_tx
    a_new = 100.0 * rev_a / n_tx
    delta_l = l_old - l_new
    delta_b = b_old - b_new
    return {
        "logs": n_logs,
        "transactions": n_tx,
        "log_level_contract_pct": {"legacy": round(l_old, 2), "revised": round(l_new, 2), "gap_pp": round(delta_l, 2)},
        "tx_balanced_contract_pct": {"legacy": round(b_old, 2), "revised": round(b_new, 2), "gap_pp": round(delta_b, 2)},
        "tx_any_contract_pct": {"legacy": round(a_old, 2), "revised": round(a_new, 2), "gap_pp": round(a_old - a_new, 2)},
        "unit_amplification_U_pp": round(delta_l - delta_b, 2),
    }


def _volume_metrics(classifiable_rows: List[Dict]) -> Dict:
    """Compute reclassified volume share plus C->C vs. any-contract volume sensitivity."""
    tot = sum(int(r["raw_amount"]) for r in classifiable_rows)
    if tot <= 0:
        return {"total_raw_amount": 0}
    reclass_amt = 0
    cc_old = cc_new = any_old = any_new = 0
    for r in classifiable_rows:
        amt = int(r["raw_amount"])
        old_cell = directional_cell(r["from_class"], r["to_class"], "legacy")
        new_cell = directional_cell(r["from_class"], r["to_class"], "revised")
        if old_cell != new_cell:
            reclass_amt += amt
        if old_cell == "C->C":
            cc_old += amt
        if new_cell == "C->C":
            cc_new += amt
        if "C" in old_cell:
            any_old += amt
        if "C" in new_cell:
            any_new += amt
    return {
        "reclassified_volume_pct": round(100.0 * reclass_amt / tot, 2),
        "cc_volume_pct": {
            "legacy": round(100.0 * cc_old / tot, 2),
            "revised": round(100.0 * cc_new / tot, 2),
            "diff_pp": round(100.0 * (cc_new - cc_old) / tot, 2),
        },
        "any_contract_volume_pct": {
            "legacy": round(100.0 * any_old / tot, 2),
            "revised": round(100.0 * any_new / tot, 2),
            "diff_pp": round(100.0 * (any_new - any_old) / tot, 2),
        },
    }


def audit_ledger_rows(rows: Iterable[Dict], token: Optional[str] = None) -> Dict:
    """Run the four-dimensional measurement audit over a collection of transfer ledger rows."""
    eligible = []
    for r in rows:
        if token and r.get("token") != token:
            continue
        if int(r.get("raw_amount", 0)) <= 0:
            continue
        eligible.append(r)

    classifiable = [
        r for r in eligible
        if r.get("from_class") not in (None, "unknown") and r.get("to_class") not in (None, "unknown")
    ]
    unknown_count = len(eligible) - len(classifiable)

    # Dimension 2: 4-state endpoint counts & directional churn
    endpoint_states = Counter()
    reclassified_logs = 0
    cell_old = Counter()
    cell_new = Counter()
    entries = Counter()
    exits = Counter()
    union_sets = {c: 0 for c in CELLS}

    for r in classifiable:
        endpoint_states[r["from_class"]] += 1
        endpoint_states[r["to_class"]] += 1
        oc = directional_cell(r["from_class"], r["to_class"], "legacy")
        nc = directional_cell(r["from_class"], r["to_class"], "revised")
        cell_old[oc] += 1
        cell_new[nc] += 1
        if oc != nc:
            reclassified_logs += 1
            exits[oc] += 1
            entries[nc] += 1
        for c in {oc, nc}:
            union_sets[c] += 1

    churn = {}
    for c in CELLS:
        u = union_sets[c]
        flips = entries[c] + exits[c]
        churn[c] = {
            "legacy": cell_old[c],
            "revised": cell_new[c],
            "net_shift": cell_new[c] - cell_old[c],
            "entries": entries[c],
            "exits": exits[c],
            "total_flips": flips,
            "churn_rate_pct": round(100.0 * flips / u, 2) if u > 0 else 0.0,
        }

    # Dimension 3: All-amount vs >=1 token counting granularity & strict two-hop paths
    ge1_rows = []
    for r in classifiable:
        dec = TOKEN_DECIMALS.get(r.get("token", ""), 6)
        if int(r["raw_amount"]) >= 10 ** dec:
            ge1_rows.append(r)

    strict_paths = find_strict_equal_value_paths(eligible)
    path_log_keys = {(hop["tx_hash"], int(hop["log_index"])) for pair in strict_paths for hop in pair}

    # Dimension 4: Volume sensitivity (token-specific if single token, else per-token breakdown)
    tokens_present = sorted({r.get("token", "UNKNOWN") for r in classifiable})
    volume_by_token = {
        tok: _volume_metrics([r for r in classifiable if r.get("token") == tok])
        for tok in tokens_present
    }

    return {
        "scope": {"token_filter": token or "ALL", "tokens_present": tokens_present},
        "dimension_1_inventory": {
            "eligible_logs": len(eligible),
            "classifiable_logs": len(classifiable),
            "unknown_endpoint_logs": unknown_count,
        },
        "dimension_2_attribution": {
            "endpoint_state_counts": dict(endpoint_states),
            "reclassified_logs": reclassified_logs,
            "reclassified_log_share_pct": round(100.0 * reclassified_logs / len(classifiable), 2) if classifiable else 0.0,
            "directional_churn": churn,
        },
        "dimension_3_counting_granularity": {
            "all_amount": _counting_metrics(classifiable),
            "ge_1_token": _counting_metrics(ge1_rows),
            "strict_equal_value_paths": len(strict_paths),
            "logs_in_strict_paths": len(path_log_keys),
        },
        "dimension_4_denominator_and_value_tail": volume_by_token,
    }
