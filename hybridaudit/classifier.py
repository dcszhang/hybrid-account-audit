"""EIP-7702 four-state bytecode classification and strict equal-value two-hop path detection."""

from collections import defaultdict
from typing import Dict, Iterable, List, Optional, Tuple

EIP7702_PREFIX = "ef0100"
TOKEN_DECIMALS = {"USDT": 6, "USDC": 6, "DAI": 18, "PYUSD": 6, "WETH": 18}


def classify_bytecode(bytecode_hex: Optional[str]) -> Tuple[str, Optional[str]]:
    """Classify raw Ethereum account bytecode into the four-state post-Pectra schema.

    Returns ``(state, delegation_target)`` where ``state`` is one of:
    - ``"no_code"``: empty bytecode (plain EOA)
    - ``"delegated"``: exact 23-byte EIP-7702 designator ``0xef0100 || 20-byte target``
    - ``"ordinary_code"``: any other non-empty bytecode (standard contract)
    - ``"unknown"``: missing or unparseable bytecode
    """
    if bytecode_hex is None:
        return "unknown", None
    raw = bytecode_hex.strip().lower()
    if raw.startswith("0x"):
        raw = raw[2:]
    if raw == "":
        return "no_code", None
    if len(raw) % 2 != 0:
        return "unknown", None
    try:
        bytes.fromhex(raw)
    except ValueError:
        return "unknown", None
    if len(raw) == 46 and raw.startswith(EIP7702_PREFIX):
        return "delegated", "0x" + raw[6:]
    return "ordinary_code", None


def classify_side(account_class: Optional[str], rule: str) -> Optional[str]:
    """Map a four-state account class to wallet ('W') or contract ('C') under a rule.

    - ``rule="legacy"`` (code-presence): only ``no_code`` -> ``W``; ``delegated`` and ``ordinary_code`` -> ``C``.
    - ``rule="revised"`` (delegation-aware): ``no_code`` and ``delegated`` -> ``W``; ``ordinary_code`` -> ``C``.
    """
    if account_class in (None, "unknown"):
        return None
    if rule == "legacy":
        return "W" if account_class == "no_code" else "C"
    if rule == "revised":
        return "C" if account_class == "ordinary_code" else "W"
    raise ValueError(f"Unsupported rule: {rule!r}")


def directional_cell(from_class: Optional[str], to_class: Optional[str], rule: str) -> Optional[str]:
    """Return directional cell ('W->W', 'W->C', 'C->W', 'C->C') or None if either endpoint is unknown."""
    f = classify_side(from_class, rule)
    t = classify_side(to_class, rule)
    if f is None or t is None:
        return None
    return f"{f}->{t}"


def find_strict_equal_value_paths(rows: Iterable[Dict]) -> List[Tuple[Dict, Dict]]:
    """Identify strict equal-value two-hop forwarding paths A -> B -> C within the same transaction.

    Matches two logs of the same token in the same transaction ordered by ``log_index``
    (hop1.log_index < hop2.log_index) such that:
    - A, B, C are pairwise distinct addresses;
    - raw transfer amounts are identical and positive;
    - intermediate address B receives once and sends once across all eligible logs of that token in the tx;
    - all endpoints of both hops are classifiable and B's state is consistent across both hops.
    """
    by_tx_token: Dict[Tuple[str, str], List[Dict]] = defaultdict(list)
    for r in rows:
        amt = int(r.get("raw_amount", 0))
        if amt <= 0:
            continue
        by_tx_token[(r["tx_hash"], r["token"])].append(r)

    paths: List[Tuple[Dict, Dict]] = []
    for _, t_rows in by_tx_token.items():
        ordered = sorted(t_rows, key=lambda x: int(x["log_index"]))
        in_map: Dict[str, List[Dict]] = defaultdict(list)
        out_map: Dict[str, List[Dict]] = defaultdict(list)
        for r in ordered:
            in_map[r["to_address"].lower()].append(r)
            out_map[r["from_address"].lower()].append(r)
        for addr, ins in in_map.items():
            outs = out_map.get(addr, [])
            if len(ins) != 1 or len(outs) != 1:
                continue
            hop1, hop2 = ins[0], outs[0]
            if int(hop1["log_index"]) >= int(hop2["log_index"]):
                continue
            if int(hop1["raw_amount"]) != int(hop2["raw_amount"]):
                continue
            a = hop1["from_address"].lower()
            b = addr
            c = hop2["to_address"].lower()
            if len({a, b, c}) < 3:
                continue
            # Strict endpoint classifiability and consistent intermediate class
            classes = (hop1.get("from_class"), hop1.get("to_class"), hop2.get("from_class"), hop2.get("to_class"))
            if any(cl in (None, "unknown") for cl in classes):
                continue
            if hop1.get("to_class") != hop2.get("from_class"):
                continue
            paths.append((hop1, hop2))
    return paths
