# HybridAudit (`hybrid-account-audit`)

**Open-source four-dimensional measurement audit toolkit for ERC-20 stablecoin activity under EIP-7702 hybrid accounts.**

Accompanying open-source toolkit for the manuscript:

> *Measuring Stablecoin Activity Under Hybrid Accounts: Classification, Counting Granularity, and Out-of-Time Stability on Ethereum*  
> Zhang Sheng\*, Benrui Chen, Shengrong Zhu, Yiran Huang, Shengchen Duan, Shen Wang, and Bin Fu\*

---

## Overview

After Ethereum's Pectra upgrade (**EIP-7702**), externally owned accounts (EOAs) can attach a 23-byte delegation designator (`0xef0100 || 20-byte target`) directly into their bytecode field. Legacy "has bytecode = contract" rules and delegation-aware rules therefore classify the exact same address on opposite sides.

**HybridAudit** provides a lightweight, zero-dependency Python library and CLI to audit how sensitive ERC-20 transfer metrics are across four dimensions:

1. **Observation timepoint & inventory** — verifies event-level classifiability and tracks unknown endpoints.
2. **Delegation attribution** — decodes account bytecode into four states (`no_code`, `delegated` with 20-byte target extraction, `ordinary_code`, `unknown`), contrasts code-presence (legacy) vs. delegation-aware (revised) rules, and maps directional cells (`W->W`, `W->C`, `C->W`, `C->C`).
3. **Counting granularity** — computes log-level ($L^r$), within-transaction equal-weight ($B^r$), at-least-once per transaction ($A^r$), the unit-amplification gap ($U = \Delta L - \Delta B$), directional cohort entry/exit churn, and strict equal-value two-hop forwarding paths (ordered by `log_index`).
4. **Denominator & value tail** — compares all-amount vs. $\ge 1$ token tiers, reclassified volume shares, and directional aggregation sensitivity (`C->C` vs. any-contract volume share).

---

## Quickstart

Requires **Python 3.10+** (standard library only; no external dependencies or API keys required).

```bash
git clone https://github.com/dcszhang/hybrid-account-audit.git
cd hybrid-account-audit
```

### 1. Decode and classify raw EIP-7702 bytecode

```bash
python hybridaudit.py classify 0xef0100e6b920446995271d91a5d1c0c40b25a9f70443ed
```

### 2. Run the four-dimensional audit on a transfer ledger

An illustrative Ethereum mainnet block ledger is included in `examples/sample_block_ledger.json`:

```bash
python hybridaudit.py audit-ledger examples/sample_block_ledger.json
python hybridaudit.py audit-ledger examples/sample_block_ledger.json --token USDT
```

### 3. Python API usage

```python
import json
from pathlib import Path
from hybridaudit import classify_bytecode, audit_ledger_rows

state, target = classify_bytecode("0xef0100e6b920446995271d91a5d1c0c40b25a9f70443ed")
ledger = json.loads(Path("examples/sample_block_ledger.json").read_bytes())
report = audit_ledger_rows(ledger["rows"], token="USDT")
```

---

## Input Ledger Schema

`audit-ledger` accepts a JSON list of transfer records (or a JSON object with a `"rows"` list), where each record contains:

| Field | Description |
|---|---|
| `tx_hash` | Transaction hash |
| `log_index` | Integer log index within the block |
| `token` | Token symbol (`USDT`, `USDC`, `DAI`, `PYUSD`, `WETH`) |
| `from_address`, `to_address` | Transfer log sender and recipient addresses |
| `from_class`, `to_class` | Four-state class (`no_code`, `delegated`, `ordinary_code`, `unknown`) |
| `raw_amount` | Raw integer token amount (as integer or decimal string) |

---

## Repository Structure

```text
hybrid-account-audit/
├── hybridaudit.py                  # Command-line interface (`classify`, `audit-ledger`)
├── hybridaudit/
│   ├── __init__.py
│   ├── classifier.py               # Four-state EIP-7702 classifier & strict equal-value path detector
│   └── metrics.py                  # Four-dimensional measurement audit metrics
├── examples/
│   └── sample_block_ledger.json    # Sample mainnet block ledger for immediate CLI/API testing
├── CITATION.cff
├── LICENSE
└── README.md
```

---

## Replication Archive Notice

This public repository releases the standalone **HybridAudit** open-source measurement and audit toolkit together with a sample block ledger. The full 598-block empirical dataset, pre-registered validation outputs, and offline replication archive for the accompanying manuscript will be made available upon publication (and provided to journal reviewers during peer review).

---

## License & Citation

Released under the [MIT License](LICENSE). See [CITATION.cff](CITATION.cff) for citation metadata.
