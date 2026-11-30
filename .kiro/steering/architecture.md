# CHIMERA Architecture and Code Organization Standards

**Purpose**: Define architectural principles and code organization standards for the CHIMERA project.  
**Scope**: All Python code in the `chimera/` package and `tests/` directory.  
**Status**: Active  

---

## 1. Module Organization

### 1.1 Package Structure

```
chimera/
├── __init__.py              # Package exports
├── __main__.py              # CLI entry point (backward compatibility)
├── simulation.py            # Physics backend (Codex-owned, do not modify)
└── backend/                 # Experiment infrastructure
    ├── __init__.py
    └── experiments/
        ├── __init__.py
        ├── runner.py        # Orchestration
        ├── scenarios.py     # Scenario definitions
        ├── controllers.py   # Controller factory
        ├── telemetry.py     # Data recording
        ├── config.py        # Configuration
        └── simulation_interface.py  # Abstraction layer
```

### 1.2 Ownership Boundaries

**Codex-Owned** (do not modify without coordination):
- `chimera/simulation.py`
- `chimera/__main__.py` (if conflicts arise, discuss integration)
- Any files related to gym-pybullet-drones physics

**Kiro-Owned** (experiment infrastructure):
- `chimera/backend/`
- Integration tests in `tests/backend/`
- Documentation for experiment framework

**Shared** (coordinate changes):
- Main `README.md`
- `requirements.txt` (add dependencies with justification)
- `THIRD_PARTY.md` (update for new dependencies)

---

## 2. Architectural Principles

### 2.1 Separation of Concerns
- **Simulation**: Physics and environment (PyBullet, gym-pybullet-drones)
- **Control**: Controllers compute motor commands from state and targets
- **Orchestration**: Experiment runner manages execution flow
- **Telemetry**: Recording and persistence are separate concerns
- **Configuration**: Centralized configuration management

### 2.2 Dependency Direction
```
CLI → ExperimentRunner → Scenario + Controller + Telemetry
                       ↓
              SimulationInterface (abstraction)
                       ↓
         PyBulletSimulation (Codex's code)
```

**Rule**: Higher layers depend on lower layers, never the reverse.  
**Rule**: Core logic never imports from CLI.  
**Rule**: Simulation interface is the only coupling point with physics code.

### 2.3 Interface-Based Design
- Define abstract interfaces for simulation, controllers, and scenarios
- Depend on interfaces, not concrete implementations
- Enable testing with mocks
- Support future alternative implementations

---

## 3. Code Style

### 3.1 Python Version
- **Target**: Python 3.12+
- **Features allowed**: Type hints, dataclasses, match statements, walrus operator
- **Features avoided**: Python 3.13+ only features

### 3.2 Type Hints
```python
# GOOD: Complete type hints
def compute_target(
    start: np.ndarray,
    goal: np.ndarray,
    fraction: float
) -> np.ndarray:
    return start + fraction * (goal - start)

# BAD: Missing types
def compute_target(start, goal, fraction):
    return start + fraction * (goal - start)
```

**Rules**:
- All public functions must have type hints
- Use `from __future__ import annotations` for forward references
- Prefer `list[T]` and `dict[K, V]` over `typing.List[T]` (Python 3.9+ style)
- Use `np.ndarray` for NumPy arrays (specific dtype hints optional)

### 3.3 Dataclasses
```python
# GOOD: Frozen dataclass with validation
from dataclasses import dataclass

@dataclass(frozen=True)
class Waypoint:
    """3D position target in meters."""
    x: float
    y: float
    z: float
    
    def __post_init__(self) -> None:
        if not all(math.isfinite(v) for v in (self.x, self.y, self.z)):
            raise ValueError("Waypoint coordinates must be finite")
    
    def to_array(self) -> np.ndarray:
        return np.array([self.x, self.y, self.z])

# BAD: Mutable with no validation
class Waypoint:
    def __init__(self, x, y, z):
        self.x = x
        self.y = y
        self.z = z
```

**Rules**:
- Use `frozen=True` for immutable data
- Add validation in `__post_init__` if needed
- Provide conversion methods (`to_dict`, `to_array`) for interop

### 3.4 Docstrings
```python
# GOOD: Clear, concise docstring
def evaluate_success(self, telemetry: list[TelemetrySample]) -> dict[str, Any]:
    """
    Evaluate whether the experiment succeeded.
    
    Args:
        telemetry: List of telemetry samples from the experiment.
        
    Returns:
        Dictionary with 'success' (bool) and metrics (floats).
        
    Raises:
        ValueError: If telemetry is empty.
    """
    pass

# BAD: Missing or unclear
def evaluate_success(self, telemetry):
    # check if it worked
    pass
```

**Rules**:
- All public classes and functions must have docstrings
- Use Google-style or NumPy-style (be consistent)
- Include Args, Returns, Raises sections as applicable
- Private functions (`_name`) can have brief one-liners

### 3.5 Naming Conventions
- **Classes**: `PascalCase` (e.g., `ExperimentRunner`)
- **Functions/methods**: `snake_case` (e.g., `run_experiment`)
- **Constants**: `UPPER_SNAKE_CASE` (e.g., `PHYSICS_HZ`)
- **Private**: Leading underscore (e.g., `_internal_helper`)
- **Type variables**: `T`, `K`, `V` (short) or `TController` (descriptive)

---

## 4. Error Handling

### 4.1 Exception Hierarchy
```python
# Define domain-specific exceptions
class ChimeraError(Exception):
    """Base exception for CHIMERA."""

class ConfigurationError(ChimeraError):
    """Invalid configuration."""

class SimulationError(ChimeraError):
    """Simulation failed or diverged."""

class ControllerError(ChimeraError):
    """Controller computation failed."""
```

### 4.2 Error Handling Patterns
```python
# GOOD: Validate early, specific exception
def create_scenario(name: str) -> Scenario:
    if name not in SCENARIO_REGISTRY:
        raise ConfigurationError(
            f"Unknown scenario '{name}'. "
            f"Available: {list(SCENARIO_REGISTRY.keys())}"
        )
    return SCENARIO_REGISTRY[name]()

# BAD: Silent failure or generic exception
def create_scenario(name: str) -> Scenario:
    return SCENARIO_REGISTRY.get(name, None)  # Returns None silently
```

**Rules**:
- Validate inputs at function entry
- Raise specific exceptions with helpful messages
- Never use bare `except:` clauses
- Log errors before re-raising if cleanup is needed
- Use `try/finally` for resource cleanup (or context managers)

---

## 5. Dependencies

### 5.1 Dependency Policy
- **Minimize**: Only add dependencies that provide significant value
- **Pin versions**: Use exact versions in `requirements.txt` for reproducibility
- **License check**: Ensure compatibility with MIT license
- **Security**: Check for known vulnerabilities before adding

### 5.2 Import Organization
```python
# GOOD: Organized imports
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from gym_pybullet_drones.control.DSLPIDControl import DSLPIDControl

from chimera.backend.experiments.config import ExperimentConfig
from chimera.backend.experiments.telemetry import TelemetrySample

# BAD: Disorganized
from chimera.backend.experiments.config import ExperimentConfig
import json
from typing import Any
import numpy as np
from pathlib import Path
```

**Rules**:
- Group imports: standard library, third-party, local
- Alphabetize within groups
- Use absolute imports for local packages
- Avoid wildcard imports (`from module import *`)

---

## 6. Testing Architecture

### 6.1 Test Organization
```
tests/
├── test_simulation.py       # Codex's tests (existing)
└── backend/
    └── experiments/
        ├── __init__.py
        ├── test_scenarios.py
        ├── test_controllers.py
        ├── test_telemetry.py
        ├── test_runner.py
        └── test_integration.py
```

### 6.2 Test Types
- **Unit tests**: Test individual components with mocks (fast, isolated)
- **Integration tests**: Test component interactions (may use real simulation)
- **Acceptance tests**: End-to-end scenarios (slower, high confidence)

### 6.3 Test Naming
```python
# GOOD: Descriptive test names
def test_milestone001_scenario_has_correct_waypoints():
    scenario = Milestone001Scenario()
    assert len(scenario.phases) == 8
    waypoint_phase = scenario.phases[3]
    assert waypoint_phase.target.x == 0.75

# BAD: Vague names
def test_scenario():
    assert True
```

---

## 7. Performance Considerations

### 7.1 Optimization Guidelines
- **Profile before optimizing**: Use `cProfile` to identify bottlenecks
- **Avoid premature optimization**: Clarity first, speed second
- **NumPy operations**: Vectorize when possible, avoid Python loops
- **Memory**: Reuse arrays instead of creating new ones in tight loops

### 7.2 Known Bottlenecks
- **Simulation step**: ~4ms (dominant cost, can't optimize)
- **Telemetry recording**: ~1μs (negligible, don't optimize)
- **JSON serialization**: ~100ms for 1400 samples (acceptable)

**Guideline**: Only optimize if you can measure >10% improvement in total execution time.

---

## 8. Documentation Standards

### 8.1 Required Documentation
- **README.md**: Installation, quickstart, usage examples
- **API docs**: Docstrings for all public interfaces
- **Architecture docs**: This file and design documents
- **Change log**: Document breaking changes

### 8.2 Code Comments
```python
# GOOD: Comments explain WHY, not WHAT
# Command below the floor to ensure contact, then leave time to settle
landing_phase = Phase("land", Waypoint(0, 0, -0.08), 6, 7)

# BAD: Comments repeat code
# Create a phase called land
landing_phase = Phase("land", Waypoint(0, 0, -0.08), 6, 7)
```

**Rules**:
- Explain non-obvious design decisions
- Document assumptions and constraints
- Don't comment obvious code
- Keep comments up-to-date with code

---

## 9. Version Control

### 9.1 Commit Messages
```
# GOOD: Clear, imperative mood
Add HoverTestScenario for simple experiments

Implements a basic hover-only scenario that takes off to 1m,
hovers for 5 seconds, and lands. Useful for testing controller
stability without complex waypoint navigation.

# BAD: Vague
updated stuff
```

**Format**:
```
<type>: <short summary> (50 chars or less)

<optional detailed description>

<optional footer: references, breaking changes>
```

**Types**: feat, fix, docs, test, refactor, style, chore

### 9.2 What to Commit
- **DO commit**: Source code, tests, documentation, configuration
- **DO NOT commit**: Generated files, `__pycache__`, `.venv`, IDE configs, runs/*.json
- **Ensure**: `.gitignore` is up to date

---

## 10. Integration with Codex

### 10.1 Communication
- **Before modifying shared files**: Discuss with Codex
- **After significant changes**: Notify Codex for integration testing
- **Document interfaces**: Keep design docs current for coordination

### 10.2 Backward Compatibility
- Preserve existing `run_mission()` function signature
- Ensure `chimera/__main__.py` continues to work as before
- Don't break Codex's tests in `tests/test_simulation.py`

### 10.3 Integration Testing
- Run Codex's existing tests after changes
- Add integration tests for new functionality
- Document any required changes to Codex's code

---

## 11. Checklist for New Components

Before adding a new module or major component:

- [ ] Define clear interface (abstract base class if applicable)
- [ ] Write docstrings for all public functions/classes
- [ ] Add type hints to all function signatures
- [ ] Implement unit tests (>80% coverage target)
- [ ] Update architecture documentation if structure changes
- [ ] Check license compatibility for any new dependencies
- [ ] Verify no modifications to Codex-owned files
- [ ] Run full test suite to ensure no regressions

---

**Enforcement**: These guidelines are enforced through:
1. Code review (when working with others)
2. Automated testing (CI/CD)
3. This steering file (for AI agents)

**Updates**: This file may be updated as the project evolves. Significant architectural changes require updating this document first.

---

**Document Version**: 1.0  
**Last Updated**: 2026-11-10  
**Owner**: Kiro Agent (Experiment Infrastructure)
