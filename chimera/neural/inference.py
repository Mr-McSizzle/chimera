"""Version 1 of the standalone Flyvis luminance-to-activity API."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

import numpy as np
import torch

API_VERSION = "1.0"
DEFAULT_DATA_DIR = Path("runs/neural/flyvis-data")
MODEL_ID = "flow/0000/000"
FLYVIS_VERSION = "1.2.0"
FLYVIS_RELEASE_COMMIT = "92b3845cc426dd309a1a0e1b3890156c42e14021"
ARCHIVE = "results_pretrained_models.zip"
ARCHIVE_SHA256 = "71c78d4070556a536b13b23ee3139cd2788aa2a9d07d430a223b4edead281db1"
CHECKPOINT = "chkpts/chkpt_00000"
CHECKPOINT_SHA256 = "d0e42857e738d0315897c2d50fde9eb3fb1a3fb1f071d55dfc13d53d72bccc3f"
CONFIG_SHA256 = "2aa8a9505324c82bbb4011ee2f7c375b5f8b1bddde1a5281e038baecf91fc5dd"
CONNECTOME_SHA256 = "bfbb0766251ff09e22723d0ebbf7b14793e70b3ae8ad0eea64eac9d28223351a"
UPSTREAM = "https://github.com/TuragaLab/flyvis/tree/v1.2.0"
WEIGHTS_URL = "https://drive.google.com/file/d/13cJr2nMn89j-jBAd5RduYRJpBcXwoNrC/view"


def _verified_bytes(path: Path, expected_sha256: str) -> bytes:
    try:
        payload = path.read_bytes()
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Missing {path}. Run the official Flyvis pretrained download.") from exc
    if hashlib.sha256(payload).hexdigest() != expected_sha256:
        raise ValueError(f"SHA-256 mismatch for {path}")
    return payload


class FlyvisInference:
    """Evaluate one pinned pretrained Flyvis network on CPU.

    Input columns follow `input_uv` in the upstream photoreceptor order.
    Output columns follow the upstream node index. Use one instance serially
    because Flyvis reuses its stimulus buffer between calls.
    """

    def __init__(self, data_dir: Path = DEFAULT_DATA_DIR) -> None:
        """Verify the official archive, config and checkpoint before loading the network."""
        data_dir = data_dir.resolve()
        model_dir = data_dir / "results" / MODEL_ID
        _verified_bytes(data_dir / ARCHIVE, ARCHIVE_SHA256)
        _verified_bytes(model_dir / "_meta.yaml", CONFIG_SHA256)
        checkpoint = _verified_bytes(model_dir / CHECKPOINT, CHECKPOINT_SHA256)

        import flyvis

        if flyvis.__version__ != FLYVIS_VERSION:
            raise RuntimeError(f"Flyvis {FLYVIS_VERSION} is required for inference API {API_VERSION}")

        connectome_file = Path(flyvis.connectome_file).resolve()
        _verified_bytes(connectome_file, CONNECTOME_SHA256)
        with torch.device("cpu"), torch.random.fork_rng(devices=[]):
            config = flyvis.NetworkDir(model_dir).config.network.to_dict()
            # Flyvis otherwise checks the current directory before its bundled data.
            config["connectome"]["file"] = str(connectome_file)
            self._network = flyvis.Network(**config)
            weights = torch.load(io.BytesIO(checkpoint), map_location="cpu", weights_only=True)
            self._network.load_state_dict(weights["network"], strict=True)
            self._network.eval()
            self._network.requires_grad_(False)

        connectome = self._network.connectome
        nodes = connectome.nodes
        self.node_index = nodes.index[:]
        self.node_type = nodes.type[:].astype(str)
        self.node_uv = np.column_stack((nodes.u[:], nodes.v[:]))
        self.node_role = nodes.role[:].astype(str)
        input_index = self._network.stimulus.input_index
        input_coordinates = self.node_uv[input_index]
        if not np.all(input_coordinates == input_coordinates[0]):
            raise RuntimeError("The pretrained photoreceptor layers disagree on input order")
        self.input_uv = input_coordinates[0].copy()
        self.input_cell_types = connectome.input_cell_types[:].astype(str).tolist()
        self.output_cell_types = connectome.output_cell_types[:].astype(str).tolist()
        self.n_nodes = self._network.n_nodes
        self.provenance = {
            "upstream": UPSTREAM,
            "flyvis_version": flyvis.__version__,
            "flyvis_release_commit": FLYVIS_RELEASE_COMMIT,
            "model_id": MODEL_ID,
            "pretraining_task": "flow",
            "archive_url": WEIGHTS_URL,
            "archive": ARCHIVE,
            "archive_sha256": ARCHIVE_SHA256,
            "checkpoint": CHECKPOINT,
            "checkpoint_sha256": CHECKPOINT_SHA256,
            "config_sha256": CONFIG_SHA256,
            "connectome_file": connectome_file.name,
            "connectome_sha256": CONNECTOME_SHA256,
            "dynamics": type(self._network.dynamics).__name__,
            "input_cell_types": self.input_cell_types,
            "connectome_output_cell_types": self.output_cell_types,
            "node_type_count": len(connectome.unique_cell_types),
            "node_count": self.n_nodes,
            "edge_count": self._network.n_edges,
        }

    def predict(self, luminance: np.ndarray, *, dt_s: float) -> np.ndarray:
        """Return float32 activity with shape (frames, nodes) after 1 s of gray input.

        Supply normalized luminance with shape (frames, input columns), in the
        order given by `input_uv`, and a timestep in (0, 0.02] seconds. Each
        call starts from its own gray adaptation state. Row i is the model
        activity after advancing through input frame i for one timestep.
        """
        movie = np.asarray(luminance, dtype=np.float32)
        if movie.ndim != 2 or movie.shape[0] == 0 or movie.shape[1] != len(self.input_uv):
            raise ValueError(f"Expected nonempty luminance with shape (frames, {len(self.input_uv)})")
        if not np.isfinite(movie).all() or movie.min() < 0 or movie.max() > 1:
            raise ValueError("Luminance must be finite and in [0, 1]")
        if not 0 < dt_s <= 0.02:
            raise ValueError("dt_s must be in (0, 0.02]")

        movie = np.ascontiguousarray(movie)
        with torch.device("cpu"), torch.no_grad():
            tensor = torch.from_numpy(movie)[None, :, None, :]
            activity = self._network.simulate(tensor, dt=dt_s)[0].numpy()
        if activity.shape != (len(movie), self.n_nodes) or not np.isfinite(activity).all():
            raise RuntimeError("Flyvis returned invalid neural activity")
        return activity
