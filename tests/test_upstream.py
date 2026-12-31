"""Check that gains on one case cannot cancel losses on another."""

import unittest

from hashlib import sha256
from unittest.mock import patch

from upstream import RUNTIME, execution_set, regressions, reviewed_entries


class ReviewedExecution(unittest.TestCase):
    def test_review_manifest(self):
        entries = reviewed_entries()
        self.assertEqual(len(entries), 487)
        self.assertEqual(sum(r["entry"] == "body" for r in entries.values()), 432)
        self.assertEqual(execution_set({}, False), RUNTIME)
        with patch("upstream.Path.read_bytes", return_value=b"tampered"):
            with self.assertRaisesRegex(SystemExit, "execution list changed"):
                reviewed_entries()

    def test_only_verified_run_pass_inputs(self):
        good = b"//@ run-pass\nfn main() {}"
        other = b"fn main() {}"
        for source, chosen in [(good, {}), (good, {"a": good + b" "}), (other, {"a": other})]:
            reviewed = {"a": {"sha256": sha256(source).hexdigest()}}
            with patch("upstream.reviewed_entries", return_value=reviewed):
                with self.assertRaisesRegex(SystemExit, "Unverified"):
                    execution_set(chosen, True)
        with patch("upstream.reviewed_entries", return_value={"a": {"sha256": sha256(good).hexdigest()}}):
            self.assertEqual(execution_set({"a": good, "new": good}, True), {"a"})


def case(name, outcome, runtime="not_selected"):
    accepted = outcome in ("both_accept", "false_reject")
    return dict(name=name, edition="2021", label="positive" if accepted else "negative",
                rustc="accept" if accepted else "reject", compile=outcome, runtime=runtime)


class Regressions(unittest.TestCase):
    def test_offsetting_changes(self):
        old = [case("a", "both_accept"), case("b", "false_reject"), case("c", "both_reject")]
        new = [case("b", "both_accept"), case("a", "false_reject"), case("c", "false_accept")]
        failures = regressions(old, new)
        self.assertEqual([s.split()[0] for s in failures], ["a", "c"])
        self.assertEqual(regressions(old, [new[0], old[2], old[0]]), [])

    def test_lost_execution(self):
        failures = regressions([case("a", "both_accept", "match")], [case("a", "both_accept")])
        self.assertEqual(failures, ["a lost its runtime match"])

    def test_changed_reference(self):
        a = case("a", "both_accept")
        for rows in ([], [a, a], [case("b", "both_accept")], [dict(a, edition="2024")],
                     [dict(a, compile="both_reject")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                regressions([a], rows)


if __name__ == "__main__":
    unittest.main()
