# Third-party software

CHIMERA uses [learnsyslab/gym-pybullet-drones](https://github.com/learnsyslab/gym-pybullet-drones)
at [revision 348b5c18a4bb770a48928b9d044decf77ca33302](https://github.com/learnsyslab/gym-pybullet-drones/tree/348b5c18a4bb770a48928b9d044decf77ca33302)
under the MIT license. The install fetches the upstream package. CHIMERA
imports the following upstream code and assets without modifications.

- `CtrlAviary` and `BaseAviary` provide the PyBullet environment and apply
  rotor forces and torques.
- `DSLPIDControl` and `BaseControl` provide the stabilization controller.
- `cf2x.urdf` and `cf2.dae` define the Crazyflie 2.x model and its visual mesh.

The upstream [PID example](https://github.com/learnsyslab/gym-pybullet-drones/blob/348b5c18a4bb770a48928b9d044decf77ca33302/gym_pybullet_drones/examples/pid.py)
served as the reference for pairing the environment and controller. The
mission and telemetry code are CHIMERA's implementation.

[PyBullet](https://github.com/bulletphysics/bullet3) is distributed under the
zlib license and supplies the rigid-body solver and bundled ground plane.
Other Python dependencies are listed in [requirements.txt](requirements.txt).
Their distributions supply their respective license notices.

## gym-pybullet-drones license

MIT License

Copyright (c) 2020 Jacopo Panerati

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Flyvis

CHIMERA imports [TuragaLab/flyvis 1.2.0](https://github.com/TuragaLab/flyvis/tree/v1.2.0)
under the [MIT software license](https://github.com/TuragaLab/flyvis/blob/v1.2.0/license).
The model and connectome are described by Lappalainen et al.,
[Connectome-constrained networks predict neural activity across the fly visual system](https://doi.org/10.1038/s41586-024-07939-3),
Nature 634, 1132–1140 (2024).

The checkpoint `flow/0000/000/chkpts/chkpt_00000` comes from Turaga Lab's
[official pretrained archive](https://drive.google.com/file/d/13cJr2nMn89j-jBAd5RduYRJpBcXwoNrC/view).
CHIMERA downloads and verifies the original files locally. The archive
and checkpoints are excluded from Git. The report records the archive,
checkpoint, config, and bundled connectome digests.

The separate Flyvis environment uses CPU PyTorch and torchvision under
their distributed BSD license terms. Other dependencies and their exact
versions are recorded in [requirements-flyvis.txt](requirements-flyvis.txt).
Their distributions provide their respective license notices.

## Virtual camera

Milestone 003B renders with PyBullet's bundled TinyRenderer through
`getCameraImage`. Its planar hex sampling follows the coordinate convention
in [Flyvis 1.2.0](https://github.com/TuragaLab/flyvis/blob/v1.2.0/flyvis/utils/hex_utils.py).
The fixture geometry and observation archive are CHIMERA's implementation.

## Milestone 005 interventions and contributions

The intervention adapter calls Flyvis 1.2.0's `Network.register_state_hook`,
`steady_state`, `simulate`, and `clear_state_hooks` interfaces. Graph inspection
uses the pinned connectome and derived parameter interface. The existing
Flyvis MIT attribution, paper citation and official weight provenance above
apply. CHIMERA's adapter and analysis code are original implementations.
Plots and image exports use matplotlib and Pillow from the existing isolated
environment under their distributed license terms. No upstream weights or
research archives are added to source control.

Kiro authored the original experiment scaffolding, specifications, steering
documents and mock tests described in `IMPLEMENTATION_REPORT.md`. Codex
implemented the physics integrations, neural pipelines and Milestone 005
intervention, comparison and export additions. The Kiro documents and
implementation history remain available in the repository.

## Milestone 006 laboratory

The browser laboratory uses React and React DOM, Three.js, React Three Fiber,
Drei, Recharts, Zod and Vite under their distributed MIT terms. Lucide icons
use the distributed ISC terms. Instrument Sans and IBM Plex Mono font packages
include their SIL Open Font License notices. Test tooling includes Vitest,
Testing Library and Playwright under their distributed license terms.

Exact versions are pinned in `frontend/package-lock.json`. Runtime dependency
license metadata and 102 distributed notice files for 107 installed runtime
packages are collected in `frontend/public/licenses/packages.json` and
`frontend/public/licenses/third-party-notices.txt`. Preserve those notices
when redistributing the production build.

The laboratory export contains genuine CHIMERA recorded observations and
computed summaries with original source hashes. The CF2X rendering is an original
schematic mesh driven by recorded poses. Neural fields use upstream retinotopic
coordinates and node identifiers. Codex implemented the exporter and laboratory.
Kiro's original experiment infrastructure and tracked specifications remain the
foundation for the recorded research and are retained in the repository.


## Milestone 007 release audit

The static site retains the distributed browser dependency and font notices
under `frontend/public/licenses/`. Flyvis 1.2.0's official software MIT
notice is included there as `flyvis-MIT.txt`, together with the original
CHIMERA observation license. The official Flyvis source notice is at
https://github.com/TuragaLab/flyvis/blob/v1.2.0/license.

The official pretrained archive inspected for this release contains model
files but no separate license/readme/terms document. The software metadata
and source state MIT; this release makes no additional claim about a
standalone weight-redistribution grant. Obtain pretrained files through the
official downloader and retain upstream attribution. Model weights, full
activity matrices and the download archive are excluded from both release
packages. Any future redistribution of weight files should first establish
applicable upstream terms explicitly.

The included browser imagery is rendered by CHIMERA's PyBullet scenes.
Its trajectories and activity summaries are CHIMERA-generated observations
of identified upstream physics and neural software. There are no stock
photographs, third-party video clips or borrowed drone model meshes in the
laboratory. The project MIT notice applies to original CHIMERA source and
original observations and does not replace upstream notices.

Codex implemented Milestone 007 production hardening, privacy-preserving
public metadata, release packaging and submission documentation. Kiro's
original specifications, steering and experiment implementation are retained.
See `docs/kiro-contributions.md` for the evidence and attribution boundaries.
