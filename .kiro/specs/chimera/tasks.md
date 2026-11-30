# CHIMERA Experiment Infrastructure Tasks

**Spec**: CHIMERA Experiment Framework v1.0  
**Status**: In Progress  
**Started**: 2026-11-10  

---

## Task Breakdown

### ✅ Task 1: Project Setup and Documentation
**Status**: COMPLETED  
**Assigned**: Kiro Agent  
**Estimated**: 1 hour  

**Subtasks**:
- [x] Create `.kiro/specs/chimera/` directory structure
- [x] Write `requirements.md` with functional and non-functional requirements
- [x] Write `design.md` with architecture and component specifications
- [x] Create this `tasks.md` for tracking

**Deliverables**:
- Requirements document
- Design document
- Task tracking document

---

### 🔄 Task 2: Create Steering Guidelines
**Status**: IN PROGRESS  
**Assigned**: Kiro Agent  
**Estimated**: 30 minutes  

**Subtasks**:
- [ ] Create `.kiro/steering/architecture.md` for code organization standards
- [ ] Create `.kiro/steering/testing.md` for testing practices
- [ ] Create `.kiro/steering/scientific-provenance.md` for research ethics

**Deliverables**:
- Architecture steering file
- Testing steering file
- Scientific provenance steering file

---

### 📋 Task 3: Implement Core Data Structures
**Status**: PENDING  
**Assigned**: Kiro Agent  
**Estimated**: 1 hour  
**Dependencies**: Task 2  

**Subtasks**:
- [ ] Create `backend/experiments/__init__.py`
- [ ] Implement `Waypoint` dataclass in `scenarios.py`
- [ ] Implement `Phase` dataclass in `scenarios.py`
- [ ] Implement `TelemetrySample` dataclass in `telemetry.py`
- [ ] Implement `ExperimentConfig` dataclass in `config.py`
- [ ] Implement `ExperimentResult` dataclass in `telemetry.py`

**Deliverables**:
- Type-safe data structures with docstrings
- Compatibility with existing telemetry format

**Acceptance Criteria**:
- All dataclasses have type hints
- Conversion methods (to_dict, to_array) work correctly
- JSON serialization/deserialization supported

---

### 📋 Task 4: Implement Simulation Interface
**Status**: PENDING  
**Assigned**: Kiro Agent  
**Estimated**: 1 hour  
**Dependencies**: Task 3  

**Subtasks**:
- [ ] Create `simulation_interface.py` with abstract `SimulationInterface`
- [ ] Implement `MockSimulation` for testing
- [ ] Implement `PyBulletSimulation` wrapping Codex's code
- [ ] Add unit tests for `MockSimulation`

**Deliverables**:
- Abstract simulation interface
- Mock implementation returning deterministic trajectories
- PyBullet wrapper (integration only, no tests yet)

**Acceptance Criteria**:
- `MockSimulation` produces predictable outputs
- Interface matches design specification
- No modifications to `chimera/simulation.py`

---

### 📋 Task 5: Implement Scenario System
**Status**: PENDING  
**Assigned**: Kiro Agent  
**Estimated**: 1.5 hours  
**Dependencies**: Task 3  

**Subtasks**:
- [ ] Implement abstract `Scenario` base class
- [ ] Implement `Milestone001Scenario` (backward compatible)
- [ ] Implement `HoverTestScenario` (simple test case)
- [ ] Implement `SquarePatternScenario` (extensibility demo)
- [ ] Add scenario registry/factory
- [ ] Write unit tests for each scenario

**Deliverables**:
- Three working scenarios
- Scenario factory for lookup by name
- Unit tests validating waypoint calculations

**Acceptance Criteria**:
- `Milestone001Scenario` matches existing flight plan exactly
- All scenarios have documented success criteria
- Scenarios can be instantiated by string name

---

### 📋 Task 6: Implement Controller System
**Status**: PENDING  
**Assigned**: Kiro Agent  
**Estimated**: 1 hour  
**Dependencies**: Task 3  

**Subtasks**:
- [ ] Implement abstract `ControllerInterface`
- [ ] Implement `PIDController` wrapping `DSLPIDControl`
- [ ] Implement `MockController` for testing
- [ ] Implement `ControllerFactory`
- [ ] Write unit tests for factory and mock controller

**Deliverables**:
- Controller interface and factory
- PID and mock implementations
- Unit tests

**Acceptance Criteria**:
- `PIDController` produces same outputs as existing code
- `MockController` returns safe constant RPM
- Factory can list and create controllers by name

---

### 📋 Task 7: Implement Telemetry System
**Status**: PENDING  
**Assigned**: Kiro Agent  
**Estimated**: 1 hour  
**Dependencies**: Task 3  

**Subtasks**:
- [ ] Implement `TelemetryRecorder` class
- [ ] Add validation for non-finite values
- [ ] Implement JSON serialization
- [ ] Add statistics computation (max error, etc.)
- [ ] Write unit tests for recording and export

**Deliverables**:
- Telemetry recorder with validation
- JSON export matching existing format
- Unit tests

**Acceptance Criteria**:
- Output JSON is compatible with existing tools
- Non-finite values are detected and reported
- Statistics are computed correctly

---

### 📋 Task 8: Implement Experiment Runner
**Status**: PENDING  
**Assigned**: Kiro Agent  
**Estimated**: 2 hours  
**Dependencies**: Tasks 4, 5, 6, 7  

**Subtasks**:
- [ ] Implement `ExperimentRunner` class
- [ ] Add initialization with config and sim interface
- [ ] Implement phase execution loop
- [ ] Add success evaluation
- [ ] Implement result persistence
- [ ] Add error handling and cleanup
- [ ] Write unit tests with mock simulation

**Deliverables**:
- Complete experiment runner
- Unit tests with mock simulation
- Error handling for common failure modes

**Acceptance Criteria**:
- Can run complete experiment with mock simulation
- Telemetry is recorded at every control step
- Results are saved to specified path
- Exceptions are caught and logged

---

### 📋 Task 9: Implement CLI Interface
**Status**: PENDING  
**Assigned**: Kiro Agent  
**Estimated**: 1 hour  
**Dependencies**: Task 8  

**Subtasks**:
- [ ] Create `backend/experiments/cli.py`
- [ ] Add argument parser for scenario, controller, seed, output
- [ ] Support loading configuration from JSON file
- [ ] Add `--list-scenarios` and `--list-controllers` commands
- [ ] Add progress output and final summary
- [ ] Update main `__main__.py` or create new entry point

**Deliverables**:
- CLI interface for running experiments
- Help text and usage examples
- Integration with experiment runner

**Acceptance Criteria**:
- Can run experiment from command line
- Help text is clear and complete
- Configuration file loading works
- Error messages are helpful

---

### 📋 Task 10: Integration Testing
**Status**: PENDING  
**Assigned**: Kiro Agent  
**Estimated**: 1.5 hours  
**Dependencies**: Task 9  

**Subtasks**:
- [ ] Write integration test with mock simulation
- [ ] Write integration test with real PyBullet (simple hover)
- [ ] Write reproducibility test (two runs with same seed)
- [ ] Write backward compatibility test (milestone 001 matches existing)
- [ ] Document test execution in README

**Deliverables**:
- Integration test suite
- Reproducibility validation
- Backward compatibility proof

**Acceptance Criteria**:
- All integration tests pass
- Reproducibility is demonstrated
- Milestone 001 produces equivalent results to existing code

---

### 📋 Task 11: Documentation and Examples
**Status**: PENDING  
**Assigned**: Kiro Agent  
**Estimated**: 1 hour  
**Dependencies**: Task 10  

**Subtasks**:
- [ ] Update main README.md with experiment runner usage
- [ ] Create `docs/experiment-guide.md` with examples
- [ ] Document how to add new scenarios
- [ ] Document how to add new controllers
- [ ] Add example configuration files to `configs/` directory

**Deliverables**:
- Updated README
- Experiment guide
- Extension guide
- Example configurations

**Acceptance Criteria**:
- Documentation is clear and complete
- Examples run successfully
- Extension process is documented

---

### 📋 Task 12: Dependency Audit and Licensing
**Status**: PENDING  
**Assigned**: Kiro Agent  
**Estimated**: 30 minutes  
**Dependencies**: Task 11  

**Subtasks**:
- [ ] Audit all dependencies (direct and transitive)
- [ ] Verify license compatibility
- [ ] Update THIRD_PARTY.md with new dependencies (if any)
- [ ] Document version pins and rationale
- [ ] Verify scientific provenance claims

**Deliverables**:
- Updated THIRD_PARTY.md
- License compatibility matrix
- Version documentation

**Acceptance Criteria**:
- All licenses are compatible with MIT
- No new GPL dependencies
- Attribution is complete and accurate

---

### 📋 Task 13: Final Validation and Handoff
**Status**: PENDING  
**Assigned**: Kiro Agent  
**Estimated**: 30 minutes  
**Dependencies**: Task 12  

**Subtasks**:
- [ ] Run full test suite
- [ ] Execute example experiments
- [ ] Verify no modifications to Codex's files
- [ ] Generate final report
- [ ] Create integration checklist for Codex

**Deliverables**:
- Test execution report
- Integration checklist
- Final summary document

**Acceptance Criteria**:
- All tests pass
- No regressions in existing functionality
- Integration requirements clearly documented

---

## Milestone 003C | Neural observation pipeline

**Status**: COMPLETE (verified 2026-11-11)

- [x] Process a saved PyBullet camera sequence through the official pretrained Flyvis checkpoint in its separate environment.
- [x] Export versioned activity with the original camera ticks, timestamps, conversion metadata, upstream node labels, and model provenance.
- [x] Attach the neural archive to a saved experiment by relative path and SHA-256, with loading verified in the physics environment.
- [x] Verify full-hover replay, distinct responses to the three rendered fixtures, and failure handling for corrupt input, incompatible timing, and missing weights.
- [x] Preserve the pre-003C default flight telemetry and pass 56 physics-environment tests plus 6 Flyvis-environment tests.

Reproduction commands and the scope of the validation are in the
[Milestone 003C guide](../../../docs/milestone-003c.md).

## Milestone 004A | Neural readout discovery and validation

**Status**: EVALUATION COMPLETE (verified 2026-11-11)

- [x] Render 24 calibration and 48 held-out trials with matched visual controls and an independent group split.
- [x] Evaluate four pretrained Flyvis activity features against image change and image expansion baselines.
- [x] Export versioned, timestamp-aligned readouts linked to their 003C observations, including a saved hover.
- [x] Verify exact neural and readout replay and pass 60 physics-environment tests plus 7 Flyvis-environment tests.
- [ ] Establish a neural detector that meets the held-out gate. The selected T5 readout detected 0 of 8 looming trials. The image expansion baseline detected 8 of 8 with 0 of 40 false positives in this scene family.

Methods, limitations, and reproduction commands are in the
[Milestone 004A guide](../../../docs/milestone-004a.md).

## Milestone 004A-R | Neural readout failure investigation

**Status**: EVALUATION COMPLETE. The held-out detection gates failed.

- [x] Preserve the 004A result for pooled T5 change of 0/8 detections and 0/40 false positives.
- [x] Record 004A-R held-out results for the Flyvis outward-moment detector (3/8 detections, 7/48 false positives) and image expansion (8/8 detections, 10/48 false positives).
- [x] Preserve the protocol discrepancy documented in the [004A-R guide](../../../docs/milestone-004a-r.md). The protocol groups polarity with seeded draws, while the implementation uses fixed group indices to balance polarity.

## Milestone 004B | Simulation obstacle safety baseline

**Status**: VALIDATION COMPLETE. The simulator reference passed. Camera perception failed the held-out gate.

- [x] Run seeded obstacle and negative-control scenarios through the existing runner and PID stabilization.
- [x] Validate the privileged geometry oracle on eight held-out flights and record a real simulated collision in the unshielded control.
- [x] Freeze depth-camera calibration before scoring held-out trials. Record 3/3 detections and a 20% false-alarm rate against the 10% limit.
- [x] Attach synchronized offline Flyvis observations to selected trials and verify exact replay.
- [x] Preserve 71 prior tests and pass four additional obstacle safety tests.
- [ ] Validate camera perception against the held-out false-alarm limit.

See the [Milestone 004B guide](../../../docs/milestone-004b.md) for the commands, metrics, and limitations.

## Milestone 005 | Recurrent neural surgery

**Status**: COMPLETE. Computational intervention gate passed on 2026-11-29.

- [x] Inspect installed Flyvis 1.2.0 state hooks, dynamics, connectome and parameter interfaces.
- [x] Apply a timed internal T4a-d activity clamp after integration updates and before outgoing state gathering.
- [x] Run intact, sham, intervened, restored-intact and repeated-intervention conditions on three real PyBullet fixtures and a 990-frame drone recording.
- [x] Verify exact sham, restoration and repeated-intervention activity, unchanged parameters and cleared hooks.
- [x] Distinguish forced nodes from non-forced nodes connected by nonzero outgoing edges and record measured paired effects.
- [x] Preserve original reports and link new surgical sidecars through report copies.
- [x] Export compact time-aligned neural summaries, recorded camera tiles, plots and a non-actuating body-state probe.
- [x] Preserve 75 earlier tests and pass 14 new tests, for 89 total across the isolated environments.
- [x] Preserve the failed 004A, 004A-R and 004B perception findings and their research artifacts.

Methods, exact commands, results and limitations are in the
[Milestone 005 guide](../../../docs/milestone-005.md).

## Milestone 006 | Interactive embodiment laboratory

**Status**: COMPLETE. Local laboratory gate verified with real recorded data.

- [x] Preserve uncommitted source and all Git references in an external verified checkpoint.
- [x] Confirm the six Kiro specification/steering files remain tracked.
- [x] Export seven authentic recordings and failed research findings with source and asset hashes.
- [x] Replay measured body poses and collision geometry in React Three Fiber.
- [x] Synchronize sensory images, native neural traces and measured retinotopic fields using simulation timestamps.
- [x] Expose five genuine 005 conditions, fixed validated T4 clamp configurations and T4/T5 observation selection as REPLAY.
- [x] Display forced/non-forced effects, sham/restoration results, original provenance and the non-actuating body-state probe.
- [x] Validate clean installation and the production build locally.
- [x] Preserve 89 previous tests and pass eight export tests, 11 frontend tests and seven Chromium tests.
- [x] Record actual screenshots and local browser measurements.
- [ ] Public deployment and hackathon submission remain Milestone 007 work.

Reproduction commands, measured results and remaining limitations are in the
[Milestone 006 guide](../../../docs/milestone-006.md).

## Original experiment infrastructure task summary

**Total Estimated Time**: ~13 hours  
**Tasks Completed**: 1 / 13  
**Tasks In Progress**: 1 / 13  
**Tasks Pending**: 11 / 13  

**Current Phase**: Specification and Setup  
**Next Milestone**: Core Infrastructure Implementation  

---

## Risk Tracking

| Risk | Status | Mitigation |
|------|--------|------------|
| Integration with Codex's code breaks | Monitoring | Use simulation interface abstraction |
| PyBullet non-determinism | Not occurred | Document platform dependencies |
| Scope creep from additional features | Monitoring | Strict adherence to requirements |
| Test execution time too long | Not occurred | Use fast mock simulation for most tests |

---

## Notes

- Keep backward compatibility with existing `chimera.simulation.run_mission()`
- Do not modify any files in `chimera/simulation.py` or `chimera/__main__.py` unless necessary for integration
- Prioritize mock simulation testing for speed
- Use real PyBullet only for final integration validation
- All experiment outputs must be JSON compatible with existing format

---

**Last Updated**: 2026-11-10  
**Next Review**: After Task 10 completion  
**Blockers**: None


## Milestone 007 — Local release preparation

This additive status preserves the original Kiro task history above.

- [x] Preserve the source working tree, public dataset and Git history in an external checkpoint.
- [x] Audit public repository state, official submission rules, licenses and publication prerequisites.
- [x] Improve production chunking while preserving scientific interactions.
- [x] Add portable metadata normalization, source-layout configuration and prebuild asset verification.
- [x] Configure static hosting, security headers and cache rules.
- [x] Provide reviewed source/site archive tooling without automatic publication.
- [x] Prepare scientific overview, reproduction instructions, contribution evidence and submission materials.
- [ ] Owner reviews final verification results and source candidates.
- [ ] Owner commits and publishes the actual implementation in the public repository.
- [ ] Owner deploys and verifies the actual public application URL.
- [ ] Owner records and publishes the public demo, then submits Devpost.

Local verification and remaining external actions are recorded in
[Milestone 007](../../../docs/milestone-007.md). Local preparation does not
establish completion of the public release and submission gate.
