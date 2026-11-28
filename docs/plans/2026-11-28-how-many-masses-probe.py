"""Seed spread of the posterior over K for the "How Many Masses?" design.

The measurements in docs/plans/2026-11-28-how-many-masses-design.md came from
this probe. It reuses the packaged model-comparison demo's constants; the
one-mass case changes only the truth. The data are fixed by the demo's seed,
and only the inference seed varies.

Usage:
    uv run python docs/plans/2026-11-28-how-many-masses-probe.py \
        <one|two> <n_observations> <n_particles> <first_seed> <n_seeds>
"""

import sys
import time

import numpy as np

from clocks import (
    InferenceConfig,
    MassConfig,
    NoiseConfig,
    PriorConfig,
    SimulationConfig,
    infer,
    simulate,
)
from clocks._demos import demo_model_comparison as demo

ONE_MASS = MassConfig(positions=np.array([[1.5]]), masses=np.array([0.05]))


def main() -> None:
    case = sys.argv[1]
    n_observations, n_particles, first_seed, n_seeds = map(int, sys.argv[2:6])
    packaged = demo.scenario()
    truth = {
        "one": ONE_MASS,
        "two": MassConfig(
            packaged.true_params[:2].reshape(2, 1), packaged.true_params[2:]
        ),
    }[case]
    simulation = simulate(
        SimulationConfig(
            clock_array=packaged.clock_array,
            ground_truth=truth,
            noise=NoiseConfig(packaged.noise_std),
            n_observations=n_observations,
            seed=packaged.seed,
        )
    )
    rows = []
    start = time.time()
    for seed in range(first_seed, first_seed + n_seeds):
        result = infer(
            simulation.observations,
            InferenceConfig(
                clock_array=packaged.clock_array,
                noise=NoiseConfig(packaged.noise_std),
                prior=PriorConfig(*packaged.prior_ranges),
                n_particles=n_particles,
                n_masses=demo.MODEL_KS,
                seed=seed,
            ),
        )
        rows.append([result.posterior_by_model[k] for k in demo.MODEL_KS])
    rows_array = np.array(rows)
    print(
        f"{case}: {n_observations} observations, {n_particles} particles, "
        f"seeds {first_seed}-{first_seed + n_seeds - 1} [{time.time() - start:.0f} s]"
    )
    for j, k in enumerate(demo.MODEL_KS):
        column = rows_array[:, j]
        print(
            f"  K={k}: median {np.median(column):.3f}, "
            f"range {column.min():.3f}-{column.max():.3f}, "
            f"values {np.round(column, 3).tolist()}"
        )


if __name__ == "__main__":
    main()
