#!/usr/bin/env python3
"""Command-line interface for HybridAudit (four-dimensional measurement auditing under EIP-7702)."""

import argparse
import json
from pathlib import Path

from hybridaudit import audit_ledger_rows, classify_bytecode, classify_side


def cmd_classify(args):
    state, target = classify_bytecode(args.bytecode)
    out = {
        "bytecode": args.bytecode,
        "four_state_class": state,
        "delegation_target": target,
        "code_presence_rule_legacy": classify_side(state, "legacy"),
        "delegation_aware_rule_revised": classify_side(state, "revised"),
    }
    print(json.dumps(out, indent=2))


def cmd_audit_ledger(args):
    data = json.loads(Path(args.ledger).read_bytes())
    rows = data["rows"] if isinstance(data, dict) and "rows" in data else data
    report = audit_ledger_rows(rows, token=args.token)
    if isinstance(data, dict) and "block" in data:
        report["block"] = data["block"]
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser(
        prog="hybridaudit",
        description="HybridAudit: Four-dimensional measurement audit toolkit for ERC-20 stablecoin activity under EIP-7702 hybrid accounts.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_cls = sub.add_parser("classify", help="Classify raw Ethereum bytecode under the four-state EIP-7702 schema.")
    p_cls.add_argument("bytecode", help="Hex-encoded bytecode (e.g., 0x, 0xef0100<20-byte-target>, or contract bytecode).")
    p_cls.set_defaults(func=cmd_classify)

    p_aud = sub.add_parser("audit-ledger", help="Run the four-dimensional measurement audit on an ERC-20 transfer ledger JSON.")
    p_aud.add_argument("ledger", help="Path to a transfer ledger JSON (e.g., examples/sample_block_ledger.json).")
    p_aud.add_argument("--token", default=None, help="Optional token filter (e.g., USDT, USDC, DAI).")
    p_aud.set_defaults(func=cmd_audit_ledger)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
