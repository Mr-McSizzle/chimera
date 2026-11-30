# Kiro and Codex contribution evidence

## Evidence available in this repository

Kiro's contemporaneous `IMPLEMENTATION_REPORT.md` dated 2026-11-10 identifies
the initial experiment infrastructure and reports 39 passing mock tests.
The specifications identify their owner as Kiro. These files and their content
provide the available contribution evidence.

| Contribution | Repository evidence |
| --- | --- |
| Initial requirements and architecture | `.kiro/specs/chimera/requirements.md`, `design.md` |
| Original task breakdown | `.kiro/specs/chimera/tasks.md` |
| Architecture, testing and scientific guidance | `.kiro/steering/architecture.md`, `testing.md`, `scientific-provenance.md` |
| Scenario and configuration scaffolding | `chimera/backend/experiments/scenarios.py`, `config.py` |
| Experiment orchestration and observation abstraction | `runner.py`, `simulation_interface.py` in that directory |
| Controller interfaces, telemetry and errors | `controllers.py`, `telemetry.py`, `exceptions.py` |
| Original testing contribution | `tests/backend/experiments/test_scenarios.py`, `test_controllers.py`, `test_integration.py` |
| Historical handoff report | `IMPLEMENTATION_REPORT.md` |

The original 39 mock tests remain within the expanded regression. Files have
subsequently received integration changes, so current file contents combine
contributions. The original task checklist remains historical and has later
milestone addenda.

## Subsequent engineering

Codex implemented the original physics backend, real-physics integrations,
isolated Flyvis wrapper, virtual camera pipeline, observation contracts,
readout investigations, geometry and camera experiments, real recurrent
interventions, browser exports and interactive laboratory. Codex also prepared
release hardening and submission materials.

Kiro's specifications and orchestration form substantive retained infrastructure
used by the real experiments. The public source package includes the entire
tracked root `.kiro` directory.

The project owner reported repeated Kiro CLI network failures during the later
sprint. This statement comes from the owner's project account. A CLI transcript
was not supplied or generated as release evidence.

## Limits of attribution

Git commits in this checkout use the owner's author identity. The repository
does not provide independent agent identities in commit authorship. We do not
label later Codex commits as Kiro-authored, invent sessions, or claim use of
Kiro hooks or Crew features that have no repository evidence.

The official rules leave the assessment of substantive Kiro use to the judges.
This evidence explains the actual retained work and supports an honest review.
