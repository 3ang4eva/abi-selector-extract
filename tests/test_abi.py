"""Unit tests for the ABI extractor."""

import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from abiextract.abi import AbiError, event_topics, function_selectors, load_abi, signature
from abiextract.cli import main
from abiextract.keccak import keccak256

ERC20 = [
    {
        "type": "function",
        "name": "transfer",
        "inputs": [{"name": "to", "type": "address"}, {"name": "amount", "type": "uint256"}],
        "outputs": [{"name": "", "type": "bool"}],
    },
    {
        "type": "function",
        "name": "balanceOf",
        "inputs": [{"name": "owner", "type": "address"}],
        "outputs": [{"name": "", "type": "uint256"}],
    },
    {
        "type": "event",
        "name": "Transfer",
        "inputs": [
            {"name": "from", "type": "address", "indexed": True},
            {"name": "to", "type": "address", "indexed": True},
            {"name": "value", "type": "uint256", "indexed": False},
        ],
    },
    {"type": "constructor", "inputs": []},
]


class KeccakTest(unittest.TestCase):
    def test_empty_digest(self):
        self.assertEqual(
            keccak256(b"").hex(),
            "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470",
        )

    def test_transfer_prefix(self):
        self.assertEqual(keccak256(b"transfer(address,uint256)").hex()[:8], "a9059cbb")


class SignatureTest(unittest.TestCase):
    def test_plain_signature(self):
        self.assertEqual(signature(ERC20[0]), "transfer(address,uint256)")

    def test_tuple_array(self):
        entry = {
            "type": "function",
            "name": "batch",
            "inputs": [{"type": "tuple[]", "components": [{"type": "address"}, {"type": "uint256"}]}],
        }
        self.assertEqual(signature(entry), "batch((address,uint256)[])")

    def test_nested_tuple(self):
        entry = {
            "type": "event",
            "name": "Filled",
            "inputs": [
                {
                    "type": "tuple",
                    "components": [
                        {"type": "address"},
                        {"type": "tuple", "components": [{"type": "uint256"}, {"type": "bytes32"}]},
                    ],
                }
            ],
        }
        self.assertEqual(signature(entry), "Filled((address,(uint256,bytes32)))")


class LoadTest(unittest.TestCase):
    def test_reads_wrapped_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "token.abi.json"
            path.write_text(json.dumps({"abi": ERC20}), encoding="utf-8")
            self.assertEqual(len(load_abi(path)), len(ERC20))

    def test_rejects_broken_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text("{", encoding="utf-8")
            with self.assertRaises(AbiError):
                load_abi(path)


class ExtractionTest(unittest.TestCase):
    def test_selectors_are_sorted(self):
        found = function_selectors(ERC20)
        self.assertEqual([sig for sig, _ in found], ["balanceOf(address)", "transfer(address,uint256)"])
        self.assertEqual(dict(found)["transfer(address,uint256)"], "0xa9059cbb")

    def test_event_topic(self):
        found = dict(event_topics(ERC20))
        self.assertEqual(
            found["Transfer(address,address,uint256)"],
            "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef",
        )


class CliTest(unittest.TestCase):
    def test_json_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            abi_path = Path(tmp) / "token.abi.json"
            abi_path.write_text(json.dumps(ERC20), encoding="utf-8")
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = main([str(abi_path), "--selectors", "--json"])
            self.assertEqual(code, 0)
            self.assertEqual(len(json.loads(buffer.getvalue())["selectors"]), 2)

    def test_missing_file_exit_code(self):
        with redirect_stderr(io.StringIO()):
            code = main(["/nonexistent/token.abi.json", "--selectors"])
        self.assertEqual(code, 1)

    def test_cache_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            abi_path = Path(tmp) / "token.abi.json"
            abi_path.write_text(json.dumps(ERC20), encoding="utf-8")
            db_path = Path(tmp) / "selectors.db"
            for _ in range(2):
                with redirect_stdout(io.StringIO()):
                    code = main([str(abi_path), "--selectors", "--events", "--cache", str(db_path)])
                self.assertEqual(code, 0)
            with sqlite3.connect(db_path) as connection:
                rows = connection.execute("SELECT kind, signature, value FROM entries ORDER BY kind, signature").fetchall()
            self.assertEqual(len(rows), 3)
            self.assertIn(("selector", "transfer(address,uint256)", "0xa9059cbb"), rows)
