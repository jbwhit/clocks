"""Verifier's 384-case rerun script (historical audit record).

Re-runs the filter on every population case and every range-study run, keeping
calibration diagnostics the shipped files drop. Recorded against baseline
``0c9cc79``; the companion ``rerun_population.json`` output is kept byte for
byte with SHA-256
``a90d4723f2a66b9be849105a16d90f265dc363c9529ffcc1d8a67803c99d71fc``.

Its independence is partial. The verifier ran the filter and assembled the
diagnostics before this implementation existed, normalising the weights before
``_weighted_quantile``. It shares the library's filter and
``_weighted_quantile``, so it cannot validate that algorithm; Task 7's analytic
fixture does that.

Kept verbatim from the verifier's script except that the two absolute path
constants ``OUT`` and ``REPO`` become ``Path(sys.argv[2])`` and
``Path(sys.argv[3])``.

Usage:
    uv run docs/audits/2026-12-23-uncertainty-rerun/rerun.py population <out-dir> <repo>
"""
import json, math, multiprocessing, sys, time
from pathlib import Path
import numpy as np

OUT = Path(sys.argv[2])
REPO = Path(sys.argv[3])


def diagnostics(truth_position, truth_mass, observation_seed, inference_seed):
    from clocks._scenarios import (
        ECHO_N_OBSERVATIONS, ECHO_NOISE_STD, ECHO_R_HEAD, _simulate_echolocation_observations,
        _weighted_quantile, build_echolocation_filter,
    )
    truth_position = np.asarray(truth_position, dtype=np.float64)
    sim, _, obs = _simulate_echolocation_observations(
        truth_position=truth_position, truth_mass=truth_mass,
        observation_seed=observation_seed, n_observations=ECHO_N_OBSERVATIONS,
        noise_std=ECHO_NOISE_STD,
    )
    pf = build_echolocation_filter(inference_seed)
    for o in obs:
        pf.update(o)
    est = pf.estimate()
    mean, std = est["mean"], est["std"]
    P, w = pf.state.particles, pf.state.weights
    w = w / w.sum()
    truth = np.append(truth_position, truth_mass)
    err = mean - truth
    lo = np.array([_weighted_quantile(P[:, i], w, 0.025) for i in range(4)])
    hi = np.array([_weighted_quantile(P[:, i], w, 0.975) for i in range(4)])
    r = np.linalg.norm(P[:, :3], axis=1)
    r_true = float(np.linalg.norm(truth_position))
    rq = [_weighted_quantile(r, w, q) for q in (0.025, 0.05, 0.5, 0.95, 0.975)]
    mq = [_weighted_quantile(P[:, 3], w, q) for q in (0.025, 0.05, 0.5, 0.95, 0.975)]
    d = P - mean
    cov = (d * w[:, None]).T @ d
    try:
        maha = float(err @ np.linalg.solve(cov, err))
    except np.linalg.LinAlgError:
        maha = math.nan
    # rotated basis: radial direction of the posterior mean, plus two transverse
    u = mean[:3] / np.linalg.norm(mean[:3])
    a = np.cross(u, [1.0, 0.0, 0.0])
    if np.linalg.norm(a) < 1e-6:
        a = np.cross(u, [0.0, 1.0, 0.0])
    a /= np.linalg.norm(a)
    b = np.cross(u, a)
    R = np.vstack([u, a, b])
    proj = d[:, :3] @ R.T
    rot_std = np.sqrt((w[:, None] * proj**2).sum(0))
    rot_err = R @ err[:3]
    r_mean = float((w * r).sum())
    r_sd = float(np.sqrt((w * (r - r_mean) ** 2).sum()))
    m_c = P[:, 3] - mean[3]
    corr_rm = float((w * (r - r_mean) * m_c).sum() / (r_sd * std[3]))
    return {
        "mean": mean.tolist(), "std": std.tolist(),
        "pos_std": float(np.linalg.norm(std[:3])), "mass_std": float(std[3]),
        "position_error": float(np.linalg.norm(err[:3])), "mass_error": float(abs(err[3])),
        "z": (np.abs(err) / std).tolist(),
        "covered_3sigma": bool(np.all(np.abs(err) <= 3 * std)),
        "marg95_lo": lo.tolist(), "marg95_hi": hi.tolist(),
        "marg95": ((truth >= lo) & (truth <= hi)).tolist(),
        "r_true": r_true, "r_q": rq, "m_q": mq,
        "r_cov95": bool(rq[0] <= r_true <= rq[4]),
        "r_post_mean": r_mean, "r_post_sd": r_sd,
        "maha4": maha, "rot_err": rot_err.tolist(), "rot_std": rot_std.tolist(),
        "rot_z": (np.abs(rot_err) / rot_std).tolist(),
        "corr_rM": corr_rm, "ess": float(est["ess"]), "distinct": int(est["distinct"]),
        "r_head": ECHO_R_HEAD,
    }


def work(job):
    out = diagnostics(job["position"], job["mass"], job["observation_seed"], job["inference_seed"])
    out.update({k: job[k] for k in job if k not in ("position",)})
    out["truth_position"] = list(job["position"])
    return out


def main():
    which = sys.argv[1]
    if which == "population":
        m = json.loads((REPO / "assets/echolocation_population_manifest.json").read_text())
        jobs = [
            {"case_id": c["case_id"], "stratum_index": c["stratum_index"], "range_r": c["range_r"],
             "position": c["position"], "mass": c["mass"],
             "observation_seed": c["observation_seed"], "inference_seed": c["inference_seed"]}
            for c in m["cases"]
        ]
    else:
        from clocks._scenarios import ECHO_M_TRUE, echo_mass_position
        s = json.loads((REPO / "assets/echolocation_range_study.json").read_text())
        jobs = [
            {"case_id": f"range-{x['range_r']}-{x['seed']}", "seed": x["seed"], "range_r": x["range_r"],
             "position": echo_mass_position(x["range_r"]).tolist(), "mass": ECHO_M_TRUE,
             "observation_seed": x["seed"], "inference_seed": x["seed"]}
            for x in s["results"]
        ]
    t = time.time()
    with multiprocessing.get_context("spawn").Pool(8) as pool:
        res = pool.map(work, jobs, chunksize=4)
    (OUT / f"rerun_{which}.json").write_text(json.dumps(res))
    print(which, len(res), "cases in", round(time.time() - t, 1), "s")


if __name__ == "__main__":
    main()
