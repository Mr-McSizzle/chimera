"""Flyvis 1.2.0 recurrent-state interventions through its state-hook API."""

from __future__ import annotations

import hashlib
import inspect
from time import perf_counter

import numpy as np
import torch

from chimera.neural.inference import CHECKPOINT_SHA256, FLYVIS_VERSION, FlyvisInference
from chimera.neural.interventions import IMPLEMENTATION, Intervention, InterventionResult


def state_digest(network: torch.nn.Module) -> str:
    """Hash all serialized parameters and buffers without changing the network."""
    digest = hashlib.sha256()
    for name, tensor in sorted(network.state_dict().items()):
        array = tensor.detach().cpu().contiguous().numpy()
        digest.update(name.encode())
        digest.update(str(array.dtype).encode())
        digest.update(str(array.shape).encode())
        digest.update(array.tobytes())
    return digest.hexdigest()


class StateClamp:
    """The hook runs inside _state_api before outgoing source states are gathered."""

    def __init__(self, selection: np.ndarray, active: np.ndarray, config: Intervention) -> None:
        self.indices = torch.as_tensor(selection, dtype=torch.long)
        self.active = active
        self.config = config
        self.calls = 0
        self.pre = np.zeros(len(active), dtype=np.float64)
        self.post = np.zeros(len(active), dtype=np.float64)
        self.max_clamp_error = 0.0

    def __call__(self, state):
        if self.calls >= len(self.active):
            raise RuntimeError("Unexpected extra Flyvis state hook invocation")
        frame = self.calls
        self.calls += 1
        activity = state.nodes.activity
        self.pre[frame] = float(activity[:, self.indices].mean())
        if self.active[frame]:
            activity = activity.clone()
            if self.config.mode == "clamp":
                activity[:, self.indices] = self.config.value
                error = torch.max(torch.abs(activity[:, self.indices] - self.config.value))
                self.max_clamp_error = max(self.max_clamp_error, float(error))
            state.nodes.activity = activity
        self.post[frame] = float(activity[:, self.indices].mean())
        return state


class FlyvisSurgery:
    """Version-pinned adapter around the existing verified pretrained loader.

    Each call reconstructs intact gray adaptation, clears its hook in finally,
    and checks every serialized model tensor. One instance is used serially.
    """

    def __init__(self, model: FlyvisInference) -> None:
        if (
            model.provenance["flyvis_version"] != FLYVIS_VERSION
            or model.provenance["checkpoint_sha256"] != CHECKPOINT_SHA256
        ):
            raise ValueError("Incompatible Flyvis checkpoint or version")
        self.model = model
        # All access to the wrapper's internal network is confined to this adapter.
        self.network = model._network
        if self.network._state_hooks:
            raise ValueError("Surgery requires a model without existing state hooks")
        self.provenance = {
            "implementation": IMPLEMENTATION,
            "hook_api": "flyvis.Network.register_state_hook",
            "hook_site": "_state_api, after Euler update and before source/target gathering",
            "upstream_network_source_sha256": hashlib.sha256(
                inspect.getsource(type(self.network)).encode()
            ).hexdigest(),
            "upstream_dynamics_source_sha256": hashlib.sha256(
                inspect.getsource(type(self.network.dynamics)).encode()
            ).hexdigest(),
        }

    def selection(self, config: Intervention) -> np.ndarray:
        """Resolve documented type labels to upstream node identifiers."""
        missing = set(config.cell_types) - set(self.model.node_type)
        if missing:
            raise ValueError(f"Missing model cell types: {sorted(missing)}")
        return np.flatnonzero(np.isin(self.model.node_type, config.cell_types))

    def topology(self, config: Intervention) -> dict[str, np.ndarray]:
        """Identify non-forced nodes with nonzero modeled outgoing weights."""
        direct = np.zeros(self.model.n_nodes, dtype=bool)
        direct[self.selection(config)] = True
        edges = self.network.connectome.edges
        sources, targets = edges.source_index[:], edges.target_index[:]
        with torch.no_grad():
            weights = self.network._param_api().edges.weight.detach().cpu().numpy()
        connected = direct[sources] & (weights != 0)
        one_hop = np.zeros_like(direct)
        one_hop[targets[connected]] = True
        one_hop &= ~direct
        return {"direct": direct, "one_hop": one_hop, "other": ~(direct | one_hop)}

    def predict(
        self, luminance: np.ndarray, times: np.ndarray, dt_s: float, config: Intervention,
    ) -> InterventionResult:
        """Run an intact reference or a real/sham hook at recorded input boundaries."""
        movie = np.asarray(luminance, dtype=np.float32)
        if (
            movie.ndim != 2 or movie.shape != (len(times), len(self.model.input_uv))
            or not np.isfinite(movie).all() or movie.min() < 0 or movie.max() > 1
            or not np.isfinite(dt_s) or not 0 < dt_s <= .02
        ):
            raise ValueError("Invalid Flyvis input shape, normalization or timestep")
        active = config.active_frames(times)
        if not np.allclose(np.diff(times), dt_s, rtol=0, atol=1e-12):
            raise ValueError("Input timing must be contiguous at the model timestep")
        selection = self.selection(config)
        if self.network._state_hooks:
            raise ValueError("Concurrent or foreign state hooks are unsupported")
        before = state_digest(self.network)
        original = {name: tensor.detach().clone() for name, tensor in self.network.state_dict().items()}
        hook = None
        start = perf_counter()
        try:
            if config.mode == "intact":
                activity = self.model.predict(movie, dt_s=dt_s)
            else:
                with torch.device("cpu"), torch.no_grad():
                    initial = self.network.steady_state(1.0, dt_s, batch_size=1, value=.5)
                    hook = StateClamp(selection, active, config)
                    self.network.register_state_hook(hook)
                    tensor = torch.from_numpy(np.ascontiguousarray(movie))[None, :, None, :]
                    activity = self.network.simulate(tensor, dt=dt_s, initial_state=initial)[0].numpy()
                if hook.calls != len(times):
                    raise RuntimeError("Flyvis state-hook frame count mismatch")
            if activity.shape != (len(times), self.model.n_nodes) or not np.isfinite(activity).all():
                raise RuntimeError("Intervention returned invalid activity")
        finally:
            self.network.clear_state_hooks()
            after = state_digest(self.network)
            if before != after:
                self.network.load_state_dict(original, strict=True)
                raise RuntimeError("Unexpected model parameter mutation was restored")
        return InterventionResult(
            activity, active,
            hook.pre if hook else np.zeros(len(times)),
            hook.post if hook else np.zeros(len(times)),
            {
                **self.provenance, "configuration": config.to_dict(),
                "selected_node_count": len(selection),
                "hook_calls": hook.calls if hook else 0,
                "clamped_frames": int(active.sum()) if config.mode == "clamp" else 0,
                "maximum_internal_clamp_error": hook.max_clamp_error if hook else None,
                "weights_before_sha256": before, "weights_after_sha256": after,
                "hooks_cleared": not self.network._state_hooks,
                "gray_adaptation_s": 1., "adaptation_intervened": False,
                "window_semantics": "after each selected update, [start_s, end_s), camera timestamps",
                "outgoing_effect_semantics": "first possible propagated effect is the next update",
                "inference_wall_s_including_adaptation_and_audit": perf_counter() - start,
            },
        )
