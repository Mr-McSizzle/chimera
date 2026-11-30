# CHIMERA Experiment Infrastructure Design

**Project**: CHIMERA Experiment Framework  
**Version**: 1.0  
**Date**: 2026-11-10  

---

## 1. Architecture Overview

### 1.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     User Interface Layer                     │
│  - CLI Commands                                              │
│  - Configuration Loading                                     │
└────────────────┬────────────────────────────────────────────┘
                 │
┌────────────────▼────────────────────────────────────────────┐
│                   Experiment Runner                          │
│  - Orchestration                                             │
│  - Telemetry Collection                                      │
│  - Result Persistence                                        │
└────┬──────────────────────────────────────┬─────────────────┘
     │                                       │
┌────▼─────────────────┐         ┌─────────▼──────────────────┐
│   Scenario Engine    │         │   Controller Factory       │
│  - Waypoint Manager  │         │  - PID Controller          │
│  - Success Criteria  │         │  - Bio-Inspired (future)   │
│  - Phase Tracking    │         │  - Manual Control          │
└──────────┬───────────┘         └─────────┬──────────────────┘
           │                               │
           └───────────┬───────────────────┘
                       │
           ┌───────────▼─────────────────┐
           │   Simulation Interface      │
           │  - Abstract Sim Protocol    │
           │  - Mock Implementation      │
           │  - Codex Integration        │
           └───────────┬─────────────────┘
                       │
           ┌───────────▼─────────────────┐
           │   gym-pybullet-drones       │
           │  (Codex's Implementation)   │
           └─────────────────────────────┘
```

### 1.2 Module Structure

```
chimera/
├── __init__.py
├── __main__.py                 # CLI entry (existing)
├── simulation.py               # Codex's physics (do not modify)
└── backend/
    ├── __init__.py
    └── experiments/
        ├── __init__.py
        ├── runner.py           # Main experiment orchestration
        ├── scenarios.py        # Scenario definitions
        ├── controllers.py      # Controller factory and interfaces
        ├── telemetry.py        # Data recording and persistence
        └── config.py           # Configuration management

tests/
├── test_simulation.py          # Codex's tests (existing)
└── backend/
    └── experiments/
        ├── test_runner.py
        ├── test_scenarios.py
        ├── test_controllers.py
        └── test_integration.py
```

---

## 2. Core Components

### 2.1 Experiment Runner (`runner.py`)

**Purpose**: Orchestrates experiment execution from start to finish.

**Key Classes**:
```python
@dataclass
class ExperimentConfig:
    """Configuration for a single experiment run."""
    scenario_name: str
    controller_name: str
    random_seed: int
    output_path: Path
    metadata: dict[str, Any]

class ExperimentRunner:
    """Executes experiments and collects telemetry."""
    
    def __init__(self, config: ExperimentConfig, sim_interface: SimulationInterface)
    def run(self) -> ExperimentResult
    def _initialize_environment(self) -> None
    def _execute_phases(self) -> list[TelemetrySample]
    def _evaluate_success(self) -> dict[str, Any]
    def _save_results(self, result: ExperimentResult) -> None
```

**Responsibilities**:
- Load scenario and controller from configuration
- Initialize simulation environment with deterministic seed
- Execute experiment phases in order
- Collect telemetry at each control step
- Evaluate success criteria
- Save results to JSON
- Handle exceptions and cleanup

---

### 2.2 Scenario Engine (`scenarios.py`)

**Purpose**: Define experiment scenarios with waypoints, phases, and success criteria.

**Key Classes**:
```python
@dataclass
class Waypoint:
    """3D position target."""
    x: float
    y: float
    z: float
    
    def to_array(self) -> np.ndarray

@dataclass
class Phase:
    """A phase of an experiment scenario."""
    name: str
    target: Waypoint
    transition_time_s: float
    total_duration_s: float

class Scenario(ABC):
    """Abstract base for experiment scenarios."""
    
    @property
    @abstractmethod
    def name(self) -> str
    
    @property
    @abstractmethod
    def start_position(self) -> Waypoint
    
    @property
    @abstractmethod
    def phases(self) -> list[Phase]
    
    @abstractmethod
    def evaluate_success(self, telemetry: list[TelemetrySample]) -> dict[str, Any]

class Milestone001Scenario(Scenario):
    """Original milestone scenario: hover and 4 waypoints."""
    
class HoverTestScenario(Scenario):
    """Simple hover-only test for development."""

class ObstacleAvoidanceScenario(Scenario):
    """Future: Navigate around obstacles."""
```

**Built-in Scenarios**:
1. **Milestone001**: Existing flight path (backward compatibility)
2. **HoverTest**: Takeoff, hover 5s, land (simple validation)
3. **SquarePattern**: Fly a square at constant altitude (extensibility demo)

---

### 2.3 Controller Factory (`controllers.py`)

**Purpose**: Provide controller instances for different control strategies.

**Key Classes**:
```python
class ControllerInterface(ABC):
    """Abstract interface for all controllers."""
    
    @abstractmethod
    def compute_control(
        self,
        state: np.ndarray,
        target: np.ndarray,
        dt: float
    ) -> np.ndarray:
        """Return motor RPM commands."""

class PIDController(ControllerInterface):
    """Wrapper for DSLPIDControl from gym-pybullet-drones."""
    
class MockController(ControllerInterface):
    """Testing controller that returns safe constants."""

class ControllerFactory:
    """Factory for creating controller instances."""
    
    @staticmethod
    def create(name: str, **params) -> ControllerInterface
    
    @staticmethod
    def list_available() -> list[str]
```

---

### 2.4 Telemetry System (`telemetry.py`)

**Purpose**: Record and persist experiment data.

**Key Classes**:
```python
@dataclass
class TelemetrySample:
    """Single timestep observation (compatible with existing format)."""
    time_s: float
    phase: str
    target_xyz_m: list[float]
    position_xyz_m: list[float]
    attitude_rpy_rad: list[float]
    velocity_xyz_m_s: list[float]
    ground_contact: bool

@dataclass
class ExperimentResult:
    """Complete experiment output."""
    experiment_id: str
    timestamp: str
    config: ExperimentConfig
    telemetry: list[TelemetrySample]
    success: bool
    metrics: dict[str, Any]
    errors: list[str]

class TelemetryRecorder:
    """Collects and validates telemetry during execution."""
    
    def record(self, sample: TelemetrySample) -> None
    def get_samples(self) -> list[TelemetrySample]
    def to_dict(self) -> dict
    def save_json(self, path: Path) -> None
```

---

### 2.5 Simulation Interface (`simulation_interface.py`)

**Purpose**: Abstract simulation backend for testing and integration.

**Key Classes**:
```python
class SimulationInterface(ABC):
    """Abstract interface to simulation backend."""
    
    @abstractmethod
    def reset(self, start_pos: np.ndarray, seed: int) -> np.ndarray
    
    @abstractmethod
    def step(self, action: np.ndarray) -> tuple[np.ndarray, bool, bool]
    
    @abstractmethod
    def get_contact_state(self) -> bool
    
    @abstractmethod
    def close(self) -> None

class PyBulletSimulation(SimulationInterface):
    """Integration with Codex's gym-pybullet-drones implementation."""
    
class MockSimulation(SimulationInterface):
    """Deterministic mock for testing without physics."""
```

---

## 3. Data Flow

### 3.1 Experiment Execution Flow

```
1. User invokes CLI
   ↓
2. Load ExperimentConfig (scenario, controller, seed, output)
   ↓
3. ExperimentRunner.__init__(config, sim_interface)
   ↓
4. runner.run()
   ├─ 4a. Initialize environment (reset with seed)
   ├─ 4b. Load Scenario (get phases)
   ├─ 4c. Load Controller (from factory)
   ├─ 4d. For each phase:
   │      ├─ For each timestep:
   │      │   ├─ Compute target position (interpolated)
   │      │   ├─ Controller.compute_control(state, target)
   │      │   ├─ sim.step(action)
   │      │   ├─ Record telemetry sample
   │      │   └─ Check termination conditions
   │      └─ Validate phase success criteria
   ├─ 4e. Evaluate overall success
   └─ 4f. Save ExperimentResult to JSON
   ↓
5. Return status to user
```

### 3.2 Telemetry Format (JSON)

```json
{
  "experiment_id": "exp-20261110-143022-a3f9c8",
  "timestamp": "2026-11-10T14:30:22.123456Z",
  "config": {
    "scenario_name": "milestone_001",
    "controller_name": "pid",
    "random_seed": 42,
    "metadata": {
      "physics_hz": 240,
      "control_hz": 48,
      "description": "Reproducibility test"
    }
  },
  "telemetry": [
    {
      "time_s": 0.0,
      "phase": "start",
      "target_xyz_m": [0.0, 0.0, 0.0125],
      "position_xyz_m": [0.0, 0.0, 0.0125],
      "attitude_rpy_rad": [0.0, 0.0, 0.0],
      "velocity_xyz_m_s": [0.0, 0.0, 0.0],
      "ground_contact": false
    },
    ...
  ],
  "success": true,
  "metrics": {
    "total_duration_s": 29.0,
    "max_position_error_m": 0.08,
    "max_velocity_m_s": 0.47,
    "phases_completed": 8
  },
  "errors": []
}
```

---

## 4. Interface Contracts

### 4.1 Scenario Interface

```python
# Scenarios must implement:
- name: str                              # Unique scenario identifier
- start_position: Waypoint               # Initial drone position
- phases: list[Phase]                    # Ordered flight phases
- evaluate_success(telemetry) -> dict    # Success metrics
```

### 4.2 Controller Interface

```python
# Controllers must implement:
def compute_control(
    state: np.ndarray,      # Full observation from simulation
    target: np.ndarray,     # Target XYZ position (3,)
    dt: float               # Control timestep in seconds
) -> np.ndarray:            # Motor RPM commands (4,)
```

### 4.3 Simulation Interface

```python
# Simulations must implement:
def reset(start_pos: np.ndarray, seed: int) -> np.ndarray
    # Initialize and return initial observation

def step(action: np.ndarray) -> tuple[obs, terminated, truncated]
    # Execute one control step

def get_contact_state() -> bool
    # Return ground contact status

def close() -> None
    # Clean up resources
```

---

## 5. Configuration Management

### 5.1 Configuration Sources (Priority Order)

1. Command-line arguments (highest priority)
2. Experiment JSON config file
3. Default values in code

### 5.2 Example Configuration File

```json
{
  "scenario": "milestone_001",
  "controller": "pid",
  "controller_params": {},
  "seed": 42,
  "output": "runs/experiment-001.json",
  "metadata": {
    "description": "Baseline PID performance",
    "researcher": "Jane Doe",
    "tags": ["baseline", "pid", "milestone-001"]
  }
}
```

---

## 6. Error Handling Strategy

### 6.1 Error Categories

| Category | Handling | User Impact |
|----------|----------|-------------|
| Configuration errors | Validate early, clear message | Immediate failure before simulation |
| Simulation divergence | Catch non-finite values | Save partial telemetry, mark failed |
| Controller exceptions | Log and re-raise | Experiment fails, debug info saved |
| File I/O errors | Retry once, then fail | Alert user, suggest fixes |

### 6.2 Graceful Degradation

- If simulation crashes mid-flight, save partial telemetry
- If success evaluation fails, report raw metrics
- If output path is invalid, print to stdout as fallback

---

## 7. Testing Strategy

### 7.1 Unit Tests

| Test Suite | Coverage | Mock/Real |
|------------|----------|-----------|
| `test_scenarios.py` | Scenario definitions, waypoint calculations | Mock |
| `test_controllers.py` | Controller factory, mock controller | Mock |
| `test_telemetry.py` | Recording, validation, JSON serialization | Mock |
| `test_runner.py` | Experiment orchestration logic | Mock sim |

### 7.2 Integration Tests

| Test | Purpose | Duration |
|------|---------|----------|
| `test_integration.py::test_mock_experiment` | Full run with mock simulation | < 1s |
| `test_integration.py::test_real_hover` | Simple hover with PyBullet | ~5s |
| `test_integration.py::test_reproducibility` | Two runs produce identical results | ~10s |

---

## 8. Extensibility Points

### 8.1 Adding New Scenarios

1. Subclass `Scenario`
2. Implement `name`, `start_position`, `phases`, `evaluate_success`
3. Register in scenario registry (optional)
4. Document in user guide

### 8.2 Adding New Controllers

1. Subclass `ControllerInterface`
2. Implement `compute_control`
3. Add to `ControllerFactory.create`
4. Add unit tests

### 8.3 Custom Analysis

1. Load `ExperimentResult` from JSON
2. Access `telemetry` list
3. Compute custom metrics
4. Export to preferred format

---

## 9. Performance Considerations

### 9.1 Bottlenecks

- Telemetry recording: ~1μs per sample (negligible)
- JSON serialization: ~100ms for 1400 samples (acceptable)
- Simulation step: ~4ms per step (dominant cost)

### 9.2 Optimization Opportunities

- Batch experiments in parallel (future)
- Use binary format for large telemetry (future)
- Cache compiled scenarios (future)

---

## 10. Security and Ethics

### 10.1 Security
- No network communication in core experiment runner
- Validate all file paths to prevent traversal
- Sanitize user input in CLI

### 10.2 Ethics
- Simulation-only prevents weaponization
- No autonomous decision-making in real world
- Clear labeling of AI-generated content
- Transparent about limitations (no full brain)

---

## 11. Future Enhancements

### Phase 2 (Post-Hackathon)
- Bio-inspired vision processing
- Obstacle detection and avoidance
- Learning-based controllers
- Multi-drone scenarios

### Phase 3 (Advanced)
- Real-time visualization dashboard
- Distributed experiment orchestration
- Automated hyperparameter search
- Result database and querying

---

## 12. Dependencies and Licenses

### Direct Dependencies
- **gym-pybullet-drones**: MIT License (via Codex's implementation)
- **numpy**: BSD License
- **Python 3.12**: PSF License

### Development Dependencies
- **unittest**: Python Standard Library
- **typing**: Python Standard Library

### Compatibility
- All dependencies are permissive (MIT/BSD/PSF)
- No GPL or copyleft licenses
- Commercial use allowed

---

## 13. Design Decisions

### D1: Why separate simulation interface?
**Decision**: Abstract simulation behind interface  
**Rationale**: Enables testing without slow PyBullet, prevents coupling  
**Alternatives Considered**: Direct use of gym-pybullet-drones (rejected: hard to test)

### D2: Why dataclasses for telemetry?
**Decision**: Use Python dataclasses  
**Rationale**: Type safety, compatibility with existing format, easy serialization  
**Alternatives Considered**: Plain dicts (rejected: no validation), Pydantic (rejected: extra dependency)

### D3: Why JSON for output?
**Decision**: JSON format for experiment results  
**Rationale**: Human-readable, universal tooling, existing format compatibility  
**Alternatives Considered**: HDF5 (rejected: overkill), CSV (rejected: nested data)

### D4: Why factory pattern for controllers?
**Decision**: Factory with string-based lookup  
**Rationale**: Easy CLI integration, extensible, decoupled  
**Alternatives Considered**: Registry pattern (rejected: more complex), direct instantiation (rejected: tight coupling)

---

**Document Status**: Ready for Implementation  
**Last Updated**: 2026-11-10  
**Owner**: Kiro Agent  
**Approvals**: Ready to proceed with implementation

## Milestone 005 additive design

Recorded camera archive and experiment report feed an offline analysis in
`chimera.backend.experiments.surgery_experiment`. The existing verified
`FlyvisInference` loader supplies the pretrained network to the version-pinned
`FlyvisSurgery` adapter. Internal state hooks implement a population clamp
between integration updates. Identical sham plumbing and fresh intact
adaptation support paired comparisons and restoration tests.

Full observations reuse `NeuralObservation`. `SurgicalExperiment` provides
a portable versioned manifest and a checksum-linked entry in a new copy of
the original experiment report. The physics environment can inspect the
manifest and observations using NumPy. The `RecordedBody` and `NeuralSignals`
contracts join measured state and neural summaries using the latest past
state sample, with explicit sample ages and gap rejection.

Compact exports provide recorded camera tiles, aggregate neural traces,
model provenance and comparison plots. The detailed mechanism, measured
results and schema contracts are in
[Milestone 005](../../../docs/milestone-005.md).

## Milestone 006 additive design

`lab_export.py` reads recorded experiment reports, camera archives and the
005 surgical manifests to create `chimera.lab-export/1.0` assets. Native
neural population means remain at 60 Hz. Camera tiles and lossless spatial
samples use documented display rates with original timestamps. Source and
packaged-content hashes travel in the export manifest.

The React/TypeScript laboratory uses a single replay cursor. React Three Fiber
receives recorded body poses. Camera and neural components select the latest
past sample and expose its timestamp. The interface presents immutable recorded
conditions and loads the real 005 body-state probe. The production build is
static and can be served independently of model execution.

Kiro's experiment runner and the 005 intervention engine retain their existing
interfaces. [Milestone 006](../../../docs/milestone-006.md) documents the measured
integration, preservation checkpoint and validation.
