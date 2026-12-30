"""Check that gains on one case cannot cancel losses on another."""

import unittest

from upstream import regressions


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
