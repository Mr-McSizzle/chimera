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
