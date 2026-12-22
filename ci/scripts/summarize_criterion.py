#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: See the NOTICE file distributed with this work for additional information regarding copyright ownership
# SPDX-FileContributor: Licensed to the Apache Software Foundation (ASF) under one or more contributor license agreements

"""Summarize the `base*` vs `head*` criterion baselines of the fork A/B run.

Reads `$CRITERION_HOME` (default `target/criterion`) and prints a markdown table:
the median of every `base*` sample against the median of every `head*` sample,
plus the per-round ratios so run-to-run drift is visible rather than averaged
away.

Two sources of uncertainty are reported separately, because they answer
different questions. `CI` is criterion's own 95% confidence interval for the
median of a single measurement: it says how precisely that measurement was
taken. `spread` is the range of the per-round ratios: it says how much the
ratio moved between ABBA rounds, which criterion cannot see because each
measurement is analysed in isolation.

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
            median = json.load(handle)["median"]
            samples[name][baseline].append(median)
    if not samples:
        raise SystemExit(f"no base*/head* criterion samples under {root}")
    return samples


def side(baselines, prefix):
    return [
        sample["point_estimate"]
        for name, values in baselines.items()
        if name.startswith(prefix)
        for sample in values
    ]


def ci_percent(baselines, prefix):
    """Worst-case 95% confidence half-width of one measurement, as a percentage."""
    widths = []
    for name, samples in baselines.items():
        if not name.startswith(prefix):
            continue
        for sample in samples:
            interval = sample.get("confidence_interval") or {}
            low, high = interval.get("lower_bound"), interval.get("upper_bound")
            point = sample["point_estimate"]
            if low is None or high is None or not point:
                continue
            widths.append((high - low) / 2 / point * 100)
    return max(widths) if widths else None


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
    print(
        "| benchmark | base | head | head/base | per-round ratios | "
        "spread | CI (base/head) |"
    )
    print("|---|---|---|---|---|---|---|")
    for name, baselines in sorted(samples.items()):
        base, head = side(baselines, "base"), side(baselines, "head")
        if not base or not head:
            continue
        base_median, head_median = statistics.median(base), statistics.median(head)
        round_ratios = per_round_ratios(baselines)
        ratios = " ".join(f"{ratio:.2f}" for ratio in round_ratios)
        spread = (
            (max(round_ratios) - min(round_ratios)) / statistics.median(round_ratios)
            * 100
            if round_ratios
            else None
        )
        base_ci = ci_percent(baselines, "base")
        head_ci = ci_percent(baselines, "head")
        ci = (
            f"{base_ci:.1f}%/{head_ci:.1f}%"
            if base_ci is not None and head_ci is not None
            else "-"
        )
        print(
            f"| {name} | {base_median / 1000:.2f} us "
            f"| {head_median / 1000:.2f} us "
            f"| {head_median / base_median:.3f} | {ratios} "
            f"| {f'{spread:.1f}%' if spread is not None else '-'} | {ci} |"
        )


if __name__ == "__main__":
    main()
