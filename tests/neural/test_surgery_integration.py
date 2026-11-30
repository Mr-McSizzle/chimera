"""Genuine pretrained recurrent intervention and restoration tests."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch

from chimera.backend.experiments.surgery_experiment import run_trial
from chimera.backend.experiments.surgical_artifacts import SurgicalExperiment
from chimera.neural.inference import DEFAULT_DATA_DIR, FlyvisInference
from chimera.neural.interventions import Intervention
from chimera.neural.surgery import FlyvisSurgery, StateClamp, state_digest
from chimera.vision.observation import CameraSequence


class RecurrentSurgeryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        cls.model=FlyvisInference(Path(os.environ.get("FLYVIS_ROOT_DIR",DEFAULT_DATA_DIR)))
        cls.adapter=FlyvisSurgery(cls.model)
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.camera_path = Path(directory.name) / "moving.npz"
        subprocess.run(
            [os.environ.get("CHIMERA_PHYSICS_PYTHON", ".venv/bin/python"),
             "-m", "chimera.vision.fixtures", "--output-dir", directory.name],
            check=True, capture_output=True, text=True,
        )
        cls.sequence=CameraSequence.load(cls.camera_path)
        cls.movie=cls.sequence.to_flyvis_luminance(cls.model.input_uv)
        cls.config=Intervention(("T4a","T4b","T4c","T4d"),.15,.5)
        cls.original=state_digest(cls.model._network)
        cls.results={}
        for name,mode in (("intact","intact"),("sham","sham"),("clamp","clamp"),("restored","intact"),("repeat","clamp")):
            cls.results[name]=cls.adapter.predict(
                cls.movie,cls.sequence.simulation_time_s,cls.sequence.dt_s,replace(cls.config,mode=mode)
            )

    def test_internal_clamp_and_delayed_downstream_change(self):
        baseline=self.results["intact"]
        changed=self.results["clamp"]
        groups=self.adapter.topology(self.config)
        first=np.flatnonzero(changed.active)[0]
        np.testing.assert_array_equal(changed.activity[:first],baseline.activity[:first])
        self.assertTrue(np.all(changed.activity[changed.active][:,groups["direct"]]==0))
        np.testing.assert_array_equal(changed.activity[:first+1,groups["one_hop"]],
                                      baseline.activity[:first+1,groups["one_hop"]])
        self.assertGreater(np.count_nonzero(changed.activity[first+1:,groups["one_hop"]] -
                                          baseline.activity[first+1:,groups["one_hop"]]),0)
        self.assertEqual(changed.audit["maximum_internal_clamp_error"],0)
        self.assertEqual(changed.audit["hook_calls"],len(self.movie))
        self.assertGreater(np.max(np.abs(changed.pre_clamp_mean[changed.active])),0)

    def test_sham_matches_existing_intact_api_exactly(self):
        np.testing.assert_array_equal(self.results["intact"].activity,self.results["sham"].activity)
        self.assertEqual(self.results["sham"].audit["hook_calls"],len(self.movie))
        self.assertEqual(self.results["sham"].audit["clamped_frames"],0)

    def test_restoration_and_repeated_intervention_are_exact(self):
        np.testing.assert_array_equal(self.results["intact"].activity,self.results["restored"].activity)
        np.testing.assert_array_equal(self.results["clamp"].activity,self.results["repeat"].activity)
        self.assertEqual(state_digest(self.model._network),self.original)
        self.assertEqual(self.model._network._state_hooks,())

    def test_t5_selection_and_nonzero_magnitude_are_recorded(self):
        config=Intervention(("T5a",),.15,.3,value=.25)
        result=self.adapter.predict(self.movie,self.sequence.simulation_time_s,self.sequence.dt_s,config)
        selection=self.adapter.selection(config)
        self.assertEqual(len(selection),721)
        self.assertTrue(np.all(result.activity[result.active][:,selection]==.25))
        self.assertEqual(result.audit["configuration"],config.to_dict())

    def test_unknown_cells_checkpoint_and_timing_fail_safely(self):
        with self.assertRaisesRegex(ValueError,"Missing"):
            self.adapter.predict(self.movie,self.sequence.simulation_time_s,self.sequence.dt_s,
                                 replace(self.config,cell_types=("imaginary",)))
        with self.assertRaisesRegex(ValueError,"timing"):
            self.adapter.predict(self.movie,self.sequence.simulation_time_s,.01,self.config)
        provenance=self.model.provenance
        with patch.object(self.model,"provenance",{**provenance,"checkpoint_sha256":"0"*64}):
            with self.assertRaisesRegex(ValueError,"checkpoint"):
                FlyvisSurgery(self.model)
        self.assertEqual(state_digest(self.model._network),self.original)
        self.assertEqual(self.model._network._state_hooks,())

    def test_hook_is_removed_after_integration_failure(self):
        def fail(_hook,_state):
            raise RuntimeError("deliberate integration failure")
        with patch.object(StateClamp,"__call__",fail), self.assertRaisesRegex(RuntimeError,"deliberate"):
            self.adapter.predict(self.movie,self.sequence.simulation_time_s,self.sequence.dt_s,self.config)
        self.assertEqual(self.model._network._state_hooks,())
        self.assertEqual(state_digest(self.model._network),self.original)
        replay=self.adapter.predict(self.movie,self.sequence.simulation_time_s,self.sequence.dt_s,
                                    replace(self.config,mode="intact"))
        np.testing.assert_array_equal(replay.activity,self.results["intact"].activity)

    def test_real_export_has_verified_artifacts_and_protects_existing_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)/"trial"
            record=run_trial(self.model,self.camera_path,output,self.config)
            study=SurgicalExperiment.load(output/"report.json")
            reference=study.condition("intact")
            altered=study.condition("intervened")
            np.testing.assert_array_equal(reference.physics_tick,altered.physics_tick)
            self.assertEqual(record["validation"]["status"],"PASS")
            self.assertTrue((output/"comparison.png").is_file())
            with self.assertRaises(FileExistsError):
                run_trial(self.model,self.camera_path,output,self.config)
            with (output/"intervened.npz").open("ab") as stream:
                stream.write(b"tampered")
            with self.assertRaisesRegex(ValueError,"SHA-256"):
                study.condition("intervened")
