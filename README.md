# abi-selector-extract

Pull the 4-byte function selectors and 32-byte event topics out of a contract
ABI JSON file. No network calls, no web3 library, no node.

## Quick start

```
git clone https://github.com/3ang4eva/abi-selector-extract
cd abi-selector-extract
python -m abiextract token.abi.json --selectors
```

```
$ python -m abiextract token.abi.json --selectors
0x095ea7b3  approve(address,uint256)
0x70a08231  balanceOf(address)
0xa9059cbb  transfer(address,uint256)
```

Pass `--events` for topic0 hashes, or neither flag to print both tables.
Add `--json` for machine-readable output.

## How it works

The ABI is read with `pathlib` and parsed with `json`. Each entry is turned
back into its canonical signature: tuples expand to `(address,uint256)` and
arrays keep their suffix, so `tuple[]` becomes `(...)[]`. The signature is
hashed with a pure-Python Keccak-256 implementation; the first four bytes are
the selector and the full 32 bytes are the event topic.

Keccak-256 is not the same as `hashlib.sha3_256`, which is why the permutation
lives in `abiextract/keccak.py` instead of being taken from the stdlib.

## Options

| Flag | Effect |
| --- | --- |
| `--selectors` | print function selectors only |
| `--events` | print event topics only |
| `--json` | emit a JSON object keyed by `selectors` and `events` |
| `--cache PATH` | mirror the results into a sqlite database |

Exit codes: `0` success, `1` unreadable ABI or failed cache write, `2`
argument error from argparse.

## Output format

Text mode prints one row per entry, hash first and signature second, sorted by
signature. JSON mode keeps the same order:

```
{
  "selectors": [["approve(address,uint256)", "0x095ea7b3"]]
}
```

## Cache schema

`--cache selectors.db` creates one table and rewrites it in place:

```
entries(kind TEXT, signature TEXT, value TEXT, PRIMARY KEY (kind, signature))
```

`kind` is `selector` or `event`, so repeated runs over the same ABI stay
idempotent and a stale row is replaced rather than duplicated.

## Project layout

```
abiextract/keccak.py   Keccak-256 permutation
abiextract/abi.py      loading, canonical signatures, selector derivation
abiextract/cli.py      argparse front end and sqlite cache
tests/test_abi.py      unittest suite
```

## Development

```
python -m unittest discover -s tests -v
python -m py_compile abiextract/*.py
```

## Limitations

Constructors, fallbacks, and errors carry no selector and are skipped.
Duplicate signatures appear once per ABI occurrence. Licensed under MIT;
see LICENSE for the full text.
