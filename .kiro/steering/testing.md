# CHIMERA Testing Standards and Practices

**Purpose**: Define testing standards, practices, and guidelines for the CHIMERA project.  
**Scope**: All test code in the `tests/` directory.  
**Status**: Active  

---

## 1. Testing Philosophy

### 1.1 Core Principles
- **Automation**: All tests must run without human intervention
- **Determinism**: Tests produce the same result every time
- **Isolation**: Tests don't depend on external state or each other
- **Speed**: Unit tests run in milliseconds, full suite in seconds
- **Coverage**: Aim for >80% code coverage, 100% for critical paths

### 1.2 Test Pyramid
```
        /\
       /  \        E2E Tests (few, slow, high confidence)
      /____\
     /      \      Integration Tests (some, medium speed)
    /________\
   /          \    Unit Tests (many, fast, isolated)
  /__________  \
```

**Distribution Target**:
- 70% Unit tests (fast, isolated, mocked dependencies)
- 25% Integration tests (real components, mock simulation when possible)
- 5% End-to-end tests (real simulation, slow but high confidence)

---

## 2. Testing Framework

### 2.1 Tools
- **Framework**: Python `unittest` (standard library, no extra dependencies)
- **Assertions**: Use `unittest.TestCase` assertion methods
- **Mocking**: Use `unittest.mock` for mocking dependencies
- **Coverage**: Optional but recommended for CI/CD

### 2.2 Test Execution
```bash
# Run all tests
python -m unittest discover -s tests -v

# Run specific test module
python -m unittest tests.backend.experiments.test_scenarios -v

# Run specific test case
python -m unittest tests.backend.experiments.test_scenarios.ScenarioTest.test_waypoint_calculation -v

# With coverage (if installed)
coverage run -m unittest discover -s tests
coverage report
```

---

## 3. Test Organization

### 3.1 Directory Structure
```
tests/
├── __init__.py
├── test_simulation.py          # Codex's existing tests
└── backend/
    ├── __init__.py
    └── experiments/
        ├── __init__.py
        ├── test_scenarios.py
        ├── test_controllers.py
        ├── test_telemetry.py
        ├── test_runner.py
        ├── test_config.py
        └── test_integration.py
```

### 3.2 Naming Conventions
- **Test files**: `test_<module>.py`
- **Test classes**: `<Component>Test` (e.g., `ScenarioTest`)
- **Test methods**: `test_<what>_<condition>_<expected>` (e.g., `test_waypoint_invalid_coordinates_raises_error`)

---

## 4. Unit Testing

### 4.1 Unit Test Structure
```python
import unittest
from unittest.mock import Mock, patch

from chimera.backend.experiments.scenarios import Milestone001Scenario, Waypoint


class Milestone001ScenarioTest(unittest.TestCase):
    """Unit tests for Milestone001Scenario."""
    
    def setUp(self) -> None:
        """Set up test fixtures."""
        self.scenario = Milestone001Scenario()
    
    def test_scenario_name_is_correct(self) -> None:
        """Scenario name matches expected identifier."""
        self.assertEqual(self.scenario.name, "milestone_001")
    
    def test_start_position_is_ground_level(self) -> None:
        """Start position is at ground level (0.0125m to account for collision cylinder)."""
        start = self.scenario.start_position
        self.assertEqual(start.x, 0.0)
        self.assertEqual(start.y, 0.0)
        self.assertAlmostEqual(start.z, 0.0125, places=4)
    
    def test_has_eight_phases(self) -> None:
        """Scenario includes takeoff, hover, 4 waypoints, and landing."""
        self.assertEqual(len(self.scenario.phases), 8)
    
    def test_first_waypoint_coordinates(self) -> None:
        """First waypoint is at (0.75, 0, 1)."""
        waypoint_phase = self.scenario.phases[3]  # After takeoff and hover
        self.assertEqual(waypoint_phase.name, "waypoint_1")
        target = waypoint_phase.target
        self.assertAlmostEqual(target.x, 0.75, places=4)
        self.assertAlmostEqual(target.y, 0.0, places=4)
        self.assertAlmostEqual(target.z, 1.0, places=4)
    
    def tearDown(self) -> None:
        """Clean up test resources."""
        pass


if __name__ == "__main__":
    unittest.main()
```

### 4.2 Unit Test Guidelines

**DO**:
- Test one thing per test method
- Use descriptive test names that explain the expectation
- Mock external dependencies (simulation, file I/O, time)
- Test edge cases and error conditions
- Use `setUp` and `tearDown` for common fixtures
- Use `assertAlmostEqual` for floating-point comparisons

**DON'T**:
- Test multiple unrelated things in one test
- Depend on execution order of tests
- Use sleep() or real time delays
- Access the network or file system (mock it)
- Test private methods directly (test through public API)

---

## 5. Integration Testing

### 5.1 Integration Test Structure
```python
import unittest
from pathlib import Path
import tempfile

from chimera.backend.experiments.runner import ExperimentRunner, ExperimentConfig
from chimera.backend.experiments.simulation_interface import MockSimulation


class ExperimentIntegrationTest(unittest.TestCase):
    """Integration tests for experiment execution."""
    
    def setUp(self) -> None:
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.output_path = Path(self.temp_dir) / "test_output.json"
    
    def test_run_experiment_with_mock_simulation(self) -> None:
        """Complete experiment run with mock simulation produces valid output."""
        config = ExperimentConfig(
            scenario_name="hover_test",
            controller_name="mock",
            random_seed=42,
            output_path=self.output_path,
            metadata={"test": True}
        )
        sim = MockSimulation()
        runner = ExperimentRunner(config, sim)
        
        result = runner.run()
        
        # Verify result structure
        self.assertTrue(result.success)
        self.assertGreater(len(result.telemetry), 0)
        self.assertTrue(self.output_path.exists())
        
        # Verify JSON format
        import json
        with open(self.output_path) as f:
            data = json.load(f)
        self.assertIn("experiment_id", data)
        self.assertIn("telemetry", data)
    
    def tearDown(self) -> None:
        """Clean up test resources."""
        import shutil
        if Path(self.temp_dir).exists():
            shutil.rmtree(self.temp_dir)
```

### 5.2 Integration Test Guidelines

**DO**:
- Test interactions between real components
- Use mock simulation for speed (except when testing simulation integration)
- Use temporary directories for file I/O
- Clean up resources in `tearDown`
- Test the full data flow (input → processing → output)

**DON'T**:
- Run slow PyBullet simulation unless necessary
- Write to project directories (use temp files)
- Assume specific timing or execution speed
- Skip cleanup (use `try/finally` or context managers)

---

## 6. End-to-End Testing

### 6.1 E2E Test Structure
```python
import unittest
import subprocess
import json
from pathlib import Path


class E2ETest(unittest.TestCase):
    """End-to-end tests using real simulation."""
    
    def test_hover_test_scenario_completes_successfully(self) -> None:
        """Hover test scenario runs to completion with real physics."""
        output = Path("runs/test-e2e-hover.json")
        if output.exists():
            output.unlink()
        
        # Run via CLI
        result = subprocess.run(
            [
                "python", "-m", "chimera.backend.experiments.cli",
                "--scenario", "hover_test",
                "--controller", "pid",
                "--seed", "42",
                "--output", str(output)
            ],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        # Verify execution
        self.assertEqual(result.returncode, 0, f"Command failed: {result.stderr}")
        self.assertTrue(output.exists(), "Output file not created")
        
        # Verify output format
        with open(output) as f:
            data = json.load(f)
        self.assertTrue(data["success"], "Experiment failed")
        self.assertGreater(len(data["telemetry"]), 100, "Too few telemetry samples")
        
        # Cleanup
        if output.exists():
            output.unlink()
```

### 6.2 E2E Test Guidelines

**DO**:
- Test the actual user workflow (CLI, file I/O, simulation)
- Use longer timeouts to account for simulation speed
- Verify both process exit code and output files
- Test backward compatibility with existing functionality

**DON'T**:
- Run too many E2E tests (they're slow)
- Test internal implementation details
- Rely on specific timing or machine performance

---

## 7. Mocking Best Practices

### 7.1 Mock Simulation
```python
import numpy as np
from chimera.backend.experiments.simulation_interface import SimulationInterface


class MockSimulation(SimulationInterface):
    """Deterministic mock simulation for testing."""
    
    def __init__(self) -> None:
        self.step_count = 0
        self.closed = False
    
    def reset(self, start_pos: np.ndarray, seed: int) -> np.ndarray:
        """Return initial observation."""
        self.step_count = 0
        # Return observation: XYZ, quat, RPY, velocity, angular vel, RPM
        obs = np.zeros(20)
        obs[0:3] = start_pos  # Position
        obs[6] = 1.0  # Quaternion W component
        return obs
    
    def step(self, action: np.ndarray) -> tuple[np.ndarray, bool, bool]:
        """Return next observation, terminated, truncated."""
        self.step_count += 1
        obs = np.zeros(20)
        obs[0:3] = [0.0, 0.0, 0.5 + self.step_count * 0.01]  # Rising
        obs[6] = 1.0
        return obs, False, False
    
    def get_contact_state(self) -> bool:
        """Return ground contact status."""
        return self.step_count == 0  # Only at start
    
    def close(self) -> None:
        """Clean up resources."""
        self.closed = True
```

### 7.2 Mocking Guidelines

**DO**:
- Create lightweight mocks that implement the full interface
- Return deterministic, predictable values
- Simulate edge cases (errors, boundary conditions)
- Track calls for verification (`self.step_count`, etc.)

**DON'T**:
- Make mocks too complex (defeats the purpose)
- Return random or realistic data (use simple patterns)
- Use `unittest.mock.Mock` when a simple class is clearer

---

## 8. Test Data

### 8.1 Test Data Location
```
tests/
└── fixtures/
    ├── configs/
    │   ├── valid_experiment.json
    │   └── invalid_experiment.json
    └── telemetry/
        └── sample_output.json
```

### 8.2 Test Data Guidelines

**DO**:
- Store test data in `tests/fixtures/`
- Use small, minimal test files
- Document what each fixture represents
- Version test data with code

**DON'T**:
- Store large binary files in repo
- Use production data directly (create simplified versions)
- Hardcode test data in test methods (use fixtures)

---

## 9. Assertions

### 9.1 Assertion Methods
```python
# Equality
self.assertEqual(a, b)
self.assertNotEqual(a, b)

# Approximate equality (for floats)
self.assertAlmostEqual(a, b, places=7)  # Default 7 decimal places
self.assertAlmostEqual(a, b, delta=0.001)  # Within absolute tolerance

# Boolean
self.assertTrue(x)
self.assertFalse(x)

# Membership
self.assertIn(item, container)
self.assertNotIn(item, container)

# Exceptions
with self.assertRaises(ValueError):
    function_that_raises()

with self.assertRaisesRegex(ValueError, "expected message"):
    function_that_raises()

# Numeric comparisons
self.assertGreater(a, b)
self.assertLess(a, b)
self.assertGreaterEqual(a, b)
self.assertLessEqual(a, b)

# Collections
self.assertListEqual([1, 2], [1, 2])
self.assertDictEqual({"a": 1}, {"a": 1})
```

### 9.2 Assertion Guidelines

**DO**:
- Use specific assertion methods (not just `assertTrue`)
- Provide helpful failure messages: `self.assertEqual(a, b, "Values must match")`
- Use `assertAlmostEqual` for floating-point comparisons
- Test exceptions with `assertRaises`

**DON'T**:
- Use `assert` statements (use `self.assert*()`)
- Compare floats with `assertEqual`
- Write assertions that can't fail (e.g., `self.assertTrue(True)`)

---

## 10. Reproducibility Testing

### 10.1 Determinism Checks
```python
def test_experiment_is_reproducible(self) -> None:
    """Two runs with same seed produce identical telemetry."""
    config = ExperimentConfig(
        scenario_name="hover_test",
        controller_name="pid",
        random_seed=42,
        output_path=Path("runs/repro1.json"),
        metadata={}
    )
    
    # Run 1
    sim1 = MockSimulation()
    runner1 = ExperimentRunner(config, sim1)
    result1 = runner1.run()
    
    # Run 2
    sim2 = MockSimulation()
    runner2 = ExperimentRunner(config, sim2)
    result2 = runner2.run()
    
    # Compare telemetry
    self.assertEqual(len(result1.telemetry), len(result2.telemetry))
    for sample1, sample2 in zip(result1.telemetry, result2.telemetry):
        self.assertAlmostEqual(sample1.time_s, sample2.time_s, places=6)
        for v1, v2 in zip(sample1.position_xyz_m, sample2.position_xyz_m):
            self.assertAlmostEqual(v1, v2, places=6)
```

### 10.2 Reproducibility Guidelines

**DO**:
- Test that same inputs produce same outputs
- Document any sources of non-determinism (platform-specific)
- Use fixed random seeds in tests
- Test with mock simulation (perfect reproducibility)
- Test with real simulation (document floating-point tolerance)

**DON'T**:
- Expect bitwise-identical results across platforms for PyBullet
- Use system time or randomness without seeding
- Ignore floating-point precision issues

---

## 11. Performance Testing

### 11.1 Performance Test Structure
```python
import time


def test_experiment_execution_time(self) -> None:
    """Experiment completes within reasonable time."""
    config = ExperimentConfig(...)
    sim = MockSimulation()
    runner = ExperimentRunner(config, sim)
    
    start = time.perf_counter()
    result = runner.run()
    duration = time.perf_counter() - start
    
    self.assertLess(duration, 1.0, "Experiment took too long")
    self.assertTrue(result.success)
```

### 11.2 Performance Guidelines

**DO**:
- Test that fast operations remain fast (< 1s for mock sim)
- Profile before optimizing
- Document expected performance in comments
- Test with realistic data sizes

**DON'T**:
- Set tight time limits (flaky on slow machines)
- Optimize without measuring first
- Test performance of external dependencies (PyBullet)

---

## 12. Test Coverage

### 12.1 Coverage Targets
- **Overall**: >80% line coverage
- **Critical paths**: 100% (experiment runner, safety checks)
- **Utility code**: >70%
- **UI/CLI**: >50% (harder to test, less critical)

### 12.2 Coverage Guidelines

**DO**:
- Focus on testing behavior, not just coverage percentage
- Cover error paths and edge cases
- Test boundary conditions (empty lists, zero values, large inputs)
- Use coverage reports to find untested code

**DON'T**:
- Write meaningless tests just to hit coverage targets
- Test generated code or third-party libraries
- Obsess over 100% coverage (diminishing returns)

---

## 13. Continuous Integration

### 13.1 CI Pipeline (Future)
```yaml
# Example .github/workflows/test.yml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: '3.12'
      - run: python -m pip install --no-deps --no-build-isolation -r requirements.txt
      - run: python -m unittest discover -s tests -v
```

### 13.2 CI Guidelines

**DO**:
- Run tests on every commit
- Test on target Python version (3.12)
- Fail fast on test failures
- Cache dependencies for speed

**DON'T**:
- Run long E2E tests on every commit (use nightly builds)
- Test on unsupported Python versions
- Ignore flaky tests (fix them)

---

## 14. Test Maintenance

### 14.1 When to Update Tests
- When functionality changes (update expectations)
- When bugs are found (add regression test)
- When refactoring (keep tests passing)
- When requirements change (update acceptance criteria)

### 14.2 Test Maintenance Guidelines

**DO**:
- Keep tests in sync with code
- Refactor tests when they become hard to maintain
- Delete tests for removed features
- Document why tests exist (especially for regression tests)

**DON'T**:
- Leave failing tests commented out
- Disable tests without understanding why they fail
- Keep obsolete tests around "just in case"

---

## 15. Checklist for New Tests

Before merging new test code:

- [ ] Test name clearly describes what is being tested
- [ ] Test is independent and doesn't rely on execution order
- [ ] Test uses appropriate assertion methods
- [ ] Test cleans up resources (temp files, connections)
- [ ] Test uses mocks for external dependencies (unless integration test)
- [ ] Test has docstring explaining what it validates
- [ ] Test runs quickly (< 1s for unit, < 10s for integration)
- [ ] Test passes consistently (not flaky)
- [ ] Error messages are clear if test fails

---

## 16. Example: Complete Test Module

```python
"""Unit tests for experiment scenarios."""

from __future__ import annotations

import math
import unittest

from chimera.backend.experiments.scenarios import (
    Milestone001Scenario,
    HoverTestScenario,
    Waypoint,
    Phase,
)


class WaypointTest(unittest.TestCase):
    """Test Waypoint dataclass."""
    
    def test_waypoint_creation(self) -> None:
        """Waypoint can be created with valid coordinates."""
        wp = Waypoint(1.0, 2.0, 3.0)
        self.assertEqual(wp.x, 1.0)
        self.assertEqual(wp.y, 2.0)
        self.assertEqual(wp.z, 3.0)
    
    def test_waypoint_to_array(self) -> None:
        """Waypoint converts to numpy array correctly."""
        wp = Waypoint(1.0, 2.0, 3.0)
        arr = wp.to_array()
        self.assertEqual(arr.shape, (3,))
        self.assertAlmostEqual(arr[0], 1.0)
        self.assertAlmostEqual(arr[1], 2.0)
        self.assertAlmostEqual(arr[2], 3.0)
    
    def test_waypoint_rejects_non_finite(self) -> None:
        """Waypoint raises error for non-finite coordinates."""
        with self.assertRaises(ValueError):
            Waypoint(math.inf, 0.0, 0.0)
        with self.assertRaises(ValueError):
            Waypoint(0.0, math.nan, 0.0)


class Milestone001ScenarioTest(unittest.TestCase):
    """Test Milestone001Scenario."""
    
    def setUp(self) -> None:
        self.scenario = Milestone001Scenario()
    
    def test_scenario_name(self) -> None:
        """Scenario has correct name."""
        self.assertEqual(self.scenario.name, "milestone_001")
    
    def test_phase_count(self) -> None:
        """Scenario has 8 phases."""
        self.assertEqual(len(self.scenario.phases), 8)
    
    def test_waypoint_coordinates(self) -> None:
        """Waypoints match expected pattern."""
        expected = [(0.75, 0.0, 1.0), (0.75, 0.75, 1.0), (0.0, 0.75, 1.0), (0.0, 0.0, 1.0)]
        waypoint_phases = self.scenario.phases[3:7]
        for phase, (x, y, z) in zip(waypoint_phases, expected):
            self.assertAlmostEqual(phase.target.x, x)
            self.assertAlmostEqual(phase.target.y, y)
            self.assertAlmostEqual(phase.target.z, z)


if __name__ == "__main__":
    unittest.main()
```

---

**Enforcement**: Run tests before committing:
```bash
python -m unittest discover -s tests -v
```

**Document Version**: 1.0  
**Last Updated**: 2026-11-10  
**Owner**: Kiro Agent (Experiment Infrastructure)
