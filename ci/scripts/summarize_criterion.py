#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: See the NOTICE file distributed with this work for additional information regarding copyright ownership
# SPDX-FileContributor: Licensed to the Apache Software Foundation (ASF) under one or more contributor license agreements

"""Summarize the `base*` vs `head*` criterion baselines of the fork A/B run.

Reads `$CRITERION_HOME` (default `target/criterion`) and prints a markdown table:
the median of every `base*` sample against the median of every `head*` sample,
plus the per-round ratios so run-to-run drift is visible rather than averaged
away.

Baseline directory depth varies: `bench_function` writes
`group/bench/baseline`, while `BenchmarkId::new(label, param)` adds a level for
the parameter. The baseline is therefore identified as the last path component
and everything above it is the benchmark name.
"""

import collections
import json
import os
import statistics


def load(root):
    samples = collections.defaultdict(lambda: collections.defaultdict(list))
    for directory, _, files in os.walk(root):
        if "estimates.json" not in files:
            continue
        baseline = os.path.basename(directory)
        if not baseline.startswith(("base", "head")):
            continue
        name = os.path.relpath(directory, root).replace(os.sep, "/")
        name = name.rsplit("/" + baseline, 1)[0]
        with open(os.path.join(directory, "estimates.json")) as handle:
            samples[name][baseline].append(
                json.load(handle)["median"]["point_estimate"]
            )
    if not samples:
        raise SystemExit(f"no base*/head* criterion samples under {root}")
    return samples


def side(baselines, prefix):
    return [
        value
        for name, values in baselines.items()
        if name.startswith(prefix)
        for value in values
    ]


def per_round_ratios(baselines):
    numbers = sorted({name[4] for name in baselines if name.startswith("base")})
    ratios = []
    for number in numbers:
        base = side(baselines, f"base{number}")
        head = side(baselines, f"head{number}")
        if base and head:
            ratios.append(statistics.median(head) / statistics.median(base))
    return ratios


def main():
    samples = load(os.environ.get("CRITERION_HOME", "target/criterion"))
    print("| benchmark | base | head | head/base | per-round ratios |")
    print("|---|---|---|---|---|")
    for name, baselines in sorted(samples.items()):
        base, head = side(baselines, "base"), side(baselines, "head")
        if not base or not head:
            continue
        base_median, head_median = statistics.median(base), statistics.median(head)
        ratios = " ".join(f"{ratio:.2f}" for ratio in per_round_ratios(baselines))
        print(
            f"| {name} | {base_median / 1000:.2f} us "
            f"| {head_median / 1000:.2f} us "
            f"| {head_median / base_median:.3f} | {ratios} |"
        )


if __name__ == "__main__":
    main()
