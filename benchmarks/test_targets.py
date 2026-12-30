"""Exercise every target, including a slow individual workload hidden by the mean."""

import unittest

from seed_control import baseline_store, store_fingerprint, V1_CONTENT
from targets import evaluate, ratios


class TargetTests(unittest.TestCase):
    def test_reprepared_control(self):
        base = {"seed_sha256": "a" * 64}
        run = {"previous_seed_sha256": "b" * 64}
        self.assertFalse(baseline_store(run, base))
        run.update(reprepared_from=base["seed_sha256"], previous_store_content=V1_CONTENT)
        self.assertTrue(baseline_store(run, base))
        run["previous_store_content"] = "c" * 64
        self.assertFalse(baseline_store(run, base))
        files = {"k2/owner.info": b"1 check\n", "k2/HEAD": b"query"}
        for suffix in (b"one", b"two"):
            root = b"/seed.blood-tmp-" + suffix
            files["k2-cache/checkout-root.main"] = root
            files["k2-cache/checkout-store.main"] = root + b"/db"
            if suffix == b"one":
                digest = store_fingerprint(files)
            else:
                self.assertEqual(digest, store_fingerprint(files))
        files["k2/HEAD"] = b"changed"
        self.assertNotEqual(digest, store_fingerprint(files))

    def test_bounds(self):
        good = {str(i): [0.89, 2.45, 1.1, 0.92, 1, 1.1, 1] for i in range(5)}
        self.assertFalse(evaluate(good)[1])
        for index, limit in enumerate([0.90, 2.50, 1.1, 1, 1, 1.1, 1]):
            with self.subTest(column=index):
                changed = {key: row.copy() for key, row in good.items()}
                for row in changed.values():
                    row[index] = limit + 0.00001
                self.assertTrue(evaluate(changed)[1])

    def test_outlier(self):
        for index, value in ((1, 3.01), (3, 1.101)):
            cases = {key: [0.8] * 7 for key in "abcde"}
            cases["e"][index] = value
            _, errors = evaluate(cases)
            self.assertEqual(len(errors), 1)
            self.assertIn("for e ", errors[0])

    def test_reference_and_units(self):
        def samples(wall, cpu, rss):
            return [dict(wall_ms=wall, cpu_ms=cpu, rss_bytes=rss)] * 3

        case = dict(build=dict(rust=samples(1, 1, 1), tetanus=samples(2, 1, 1)),
                    run=dict(rust=samples(2, 4, 8), tetanus=samples(1, 3, 8)),
                    binaries={"rust": {"bytes": 100}, "tetanus": {"bytes": 25}})
        control = dict(required=samples(8, 9, 9), previous=samples(10, 10, 10))
        self.assertEqual(ratios(case, control), [0.8, 2, 0.9, 0.5, 0.75, 1, 0.25])


if __name__ == "__main__":
    unittest.main()
