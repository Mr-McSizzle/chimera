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
