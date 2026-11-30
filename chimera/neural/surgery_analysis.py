"""Paired descriptive comparisons of forced and non-forced neural states."""

from __future__ import annotations

import numpy as np


def distribution(values: np.ndarray) -> dict:
    """Describe paired state differences without treating nodes as independent trials."""
    values = np.asarray(values, dtype=np.float64)
    if not values.size:
        return {"count": 0, "rmse": None, "mean_delta": None, "mean_abs_delta": None,
                "quantiles_05_50_95": None, "changed_values": 0}
    return {
        "count": int(values.size), "rmse": float(np.sqrt(np.mean(values**2))),
        "mean_delta": float(values.mean()), "mean_abs_delta": float(np.abs(values).mean()),
        "quantiles_05_50_95": np.quantile(values, [.05, .5, .95]).tolist(),
        "changed_values": int(np.count_nonzero(values)),
    }


def compare_activity(
    intact: np.ndarray, altered: np.ndarray, node_type: np.ndarray,
    groups: dict[str, np.ndarray], active: np.ndarray,
) -> tuple[dict, dict]:
    """Separate imposed activity from possible propagation through modeled edges."""
    if intact.shape != altered.shape or intact.shape[1] != len(node_type):
        raise ValueError("Paired activity shapes must match the node table")
    result, traces = {}, {}
    for name, mask in groups.items():
        delta = np.subtract(altered[:, mask], intact[:, mask], dtype=np.float64)
        result[name] = {
            "all_frames": distribution(delta),
            "active_frames": distribution(delta[active]),
            "before_window": distribution(delta[:np.flatnonzero(active)[0]]),
            "after_window": distribution(delta[np.flatnonzero(active)[-1]+1:]),
        }
        if mask.any():
            traces[name] = {
                "intact_mean": intact[:, mask].mean(axis=1, dtype=np.float64),
                "intervened_mean": altered[:, mask].mean(axis=1, dtype=np.float64),
                "delta_rmse": np.sqrt(np.mean(delta**2, axis=1)),
            }
        else:
            traces[name] = {key: np.zeros(len(intact)) for key in
                            ("intact_mean", "intervened_mean", "delta_rmse")}
    population = {}
    for label in np.unique(node_type):
        selected = node_type == label
        population[str(label)] = {
            "node_count": int(selected.sum()),
            "forced_node_count": int((selected & groups["direct"]).sum()),
            "one_hop_node_count": int((selected & groups["one_hop"]).sum()),
            **distribution(np.subtract(altered[:, selected], intact[:, selected], dtype=np.float64)),
        }
    result["by_cell_type"] = population
    result["first_nonforced_change_frame"] = next(
        (int(i) for i in np.flatnonzero(
            np.any(intact[:, ~groups["direct"]] != altered[:, ~groups["direct"]], axis=1)
        )), None,
    )
    return result, traces
