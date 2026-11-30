# CHIMERA Experiment Infrastructure Requirements

**Project**: CHIMERA - Simulation-only research platform for bio-inspired aerial robotics  
**Hackathon**: Kiroween 2026 Frankenstein  
**Context**: Fruit-fly-inspired neural vision + virtual quadcopter  
**Focus**: Biological perception, obstacle avoidance, autonomous navigation, flight resilience  

---

## 1. Project Scope

### In Scope
- Modular experiment runner supporting multiple scenarios
- Controller selection and parameterization
- Deterministic random seeds for reproducibility
- Telemetry recording to JSON
- Experiment result aggregation and analysis
- Mock simulation data during development
- Unit tests for experiment infrastructure
- Integration with Codex's gym-pybullet-drones implementation
- Scientific provenance and reproducibility documentation

### Out of Scope
- Actual drone physics implementation (Codex's responsibility)
- Real-world drone hardware integration
- Weaponization or dual-use applications
- Full brain emulation claims (only visual neural subsystem)
- Live flight or non-simulated experiments
- Training of neural networks (future milestone)

---

## 2. Functional Requirements

### FR-1: Experiment Definition
- **FR-1.1**: Support defining experiment scenarios with parameters
- **FR-1.2**: Allow specification of start position, waypoints, and success criteria
- **FR-1.3**: Enable custom experiment duration and termination conditions
- **FR-1.4**: Support experiment metadata (name, description, tags)

### FR-2: Controller Selection
- **FR-2.1**: Support multiple controller types (PID, bio-inspired, manual)
- **FR-2.2**: Allow controller-specific parameters
- **FR-2.3**: Enable controller factory pattern for extensibility
- **FR-2.4**: Validate controller compatibility with scenarios

### FR-3: Reproducibility
- **FR-3.1**: Deterministic random seed control
- **FR-3.2**: Version tracking for dependencies
- **FR-3.3**: Capture full experiment configuration
- **FR-3.4**: Timestamp and unique ID for each experiment run

### FR-4: Telemetry and Results
- **FR-4.1**: Record simulation state at each control step
- **FR-4.2**: Output JSON-formatted results
- **FR-4.3**: Include metadata (rates, scenario, controller, seed)
- **FR-4.4**: Support post-experiment analysis and visualization hooks

### FR-5: Testing
- **FR-5.1**: Unit tests for experiment runner components
- **FR-5.2**: Mock simulation interface for isolated testing
- **FR-5.3**: Integration tests with actual simulation
- **FR-5.4**: Validation of reproducibility claims

---

## 3. Non-Functional Requirements

### NFR-1: Modularity
- Experiment infrastructure independent of physics implementation
- Clean interfaces between components
- Easy to add new scenarios and controllers

### NFR-2: Performance
- Minimal overhead on simulation execution
- Efficient telemetry recording
- Support for batch experiment execution

### NFR-3: Maintainability
- Clear documentation for all public APIs
- Type hints for Python 3.12+
- Consistent code style (black, isort)

### NFR-4: Scientific Rigor
- All results must be simulation-generated
- No fabricated or extrapolated data
- Clear documentation of limitations
- Proper attribution of third-party work

### NFR-5: Compliance
- MIT license compatibility
- Ethical AI principles (no weapons)
- Transparent about capabilities (no full-brain claims)

---

## 4. Integration Requirements

### INT-1: Simulation Backend
- Must integrate with Codex's `chimera.simulation` module
- Support both live and mock simulation modes
- Handle simulation exceptions gracefully

### INT-2: File System
- Read experiment configurations from `backend/experiments/scenarios/`
- Write results to `runs/` directory
- Support relative and absolute paths

### INT-3: Testing Framework
- Use Python unittest for consistency with existing tests
- Run via `python -m unittest discover`
- Integrate with CI/CD if available

---

## 5. User Stories

### US-1: Run Single Experiment
As a researcher, I want to run a single experiment with a specified scenario and controller, so I can validate basic functionality.

**Acceptance Criteria:**
- Command-line interface accepts scenario and controller parameters
- Experiment executes and saves results to JSON
- Console output shows progress and final status

### US-2: Compare Controllers
As a researcher, I want to run the same scenario with different controllers, so I can compare their performance.

**Acceptance Criteria:**
- Batch execution of multiple experiments
- Consistent random seed across runs
- Results saved with controller identifier

### US-3: Reproduce Results
As a researcher, I want to reproduce a previous experiment exactly, so I can verify published results.

**Acceptance Criteria:**
- Load experiment configuration from JSON
- Reproduce identical telemetry (within floating-point tolerance)
- Document any platform-specific variations

### US-4: Develop New Scenarios
As a developer, I want to add new experiment scenarios, so I can test novel flight patterns.

**Acceptance Criteria:**
- Clear documentation for scenario API
- Example scenario implementation
- Validation of scenario parameters

---

## 6. Success Criteria

### Milestone 1 (Current)
- [x] Experiment runner framework implemented
- [x] At least two scenarios defined
- [x] Mock simulation integration working
- [x] Unit tests passing
- [x] Documentation complete

### Future Milestones
- [ ] Bio-inspired controller implementation
- [ ] Vision processing integration
- [ ] Obstacle avoidance scenarios
- [ ] Batch experiment orchestration
- [ ] Analysis and visualization tools

---

## 7. Dependencies

### Required
- Python 3.12+
- gym-pybullet-drones (via Codex's implementation)
- numpy, dataclasses, json (standard library)

### Development
- unittest (testing)
- typing (type hints)

### Future
- matplotlib (visualization)
- pandas (analysis)
- neural network frameworks (TBD)

---

## 8. Constraints and Assumptions

### Constraints
- Simulation-only (no real drones)
- Must not modify Codex's physics implementation
- Python 3.12 compatibility required
- MIT license compliance

### Assumptions
- Codex's simulation API is stable
- PyBullet determinism holds within platform
- Researchers have basic Python knowledge
- Development machine has sufficient compute resources

---

## 9. Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Simulation API changes | Medium | High | Abstract simulation interface |
| Non-deterministic behavior | Low | High | Document platform dependencies |
| Performance bottlenecks | Low | Medium | Profile and optimize |
| Integration delays | Medium | Medium | Use mocks during development |
| Scope creep | High | Medium | Strict requirements adherence |

---

## 10. Open Questions

1. **Q**: What neural architecture will be used for bio-inspired vision?  
   **A**: Deferred to future milestone, use placeholder controllers now

2. **Q**: How many parallel experiments should be supported?  
   **A**: Start with serial execution, parallelize later if needed

3. **Q**: Should we support real-time visualization?  
   **A**: Optional feature, use PyBullet GUI flag for now

4. **Q**: What analysis metrics are most important?  
   **A**: Position error, velocity, flight time, success rate (extensible)

---

**Document Status**: Draft for review  
**Last Updated**: 2026-11-10  
**Owner**: Kiro Agent (Experiment Infrastructure)  
**Reviewers**: Codex (Physics), Research Team

## Milestone 005 additive requirements

The neural intervention analysis consumes recorded camera and experiment
artifacts through the existing experiment infrastructure.

- Apply a versioned intervention to documented cell populations inside recurrent Flyvis computation.
- Record intact, sham, intervened, restored-intact and repeated-intervention conditions with identical visual inputs and intact gray adaptation.
- Preserve source clocks, source and weight checksums, selected node identities and actual implementation evidence.
- Distinguish directly forced activity from changes in non-forced modeled graph neighbors.
- Link an analysis sidecar through a new copy of the original experiment report and preserve historical artifacts.
- Export compact time-aligned summaries and a non-actuating recorded body-state probe for future laboratory interfaces.
- Test genuine pretrained inference, restoration, reproducibility and failure handling.

The completed scope and measured limitations are in
[Milestone 005](../../../docs/milestone-005.md). Earlier failed detection
gates remain part of the experimental record.

## Milestone 006 additive requirements

The local laboratory presents the existing experiment records and computational
intervention findings through a static React interface.

- Replay actual body states, camera observations and neural summaries on one simulation-time cursor.
- Label precomputed intervention conditions REPLAY and expose their measured controls and provenance.
- Retain failed 004A, 004A-R and 004B perception findings alongside successful reference experiments.
- Export compact versioned assets linked by SHA-256 to the original recordings.
- Expose the recorded non-actuating body/neural observation contract.
- Validate raw-array agreement, production compilation, a clean installation and browser interactions.

The local completion evidence is in [Milestone 006](../../../docs/milestone-006.md).
