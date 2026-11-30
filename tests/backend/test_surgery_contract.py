"""Portable contracts and failure handling, without importing neural runtimes."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from chimera.backend.experiments.surgical_artifacts import read_reference, reference, write_json
from chimera.neural.embodiment import NeuralSignals, RecordedBody, probe_recording
from chimera.neural.interventions import Intervention
from chimera.neural.surgery_analysis import compare_activity


class SurgeryContractTest(unittest.TestCase):
    def test_configuration_round_trip_and_half_open_timing(self):
        config = Intervention(("T4a", "T5a"), .02, .04, value=.25)
        self.assertEqual(Intervention.from_dict(config.to_dict()), config)
        np.testing.assert_array_equal(config.active_frames(np.array([.01,.02,.03,.04])),
                                      [False, True, True, False])
        self.assertNotEqual(config.to_dict(), Intervention(("Mi1",), .02, .04).to_dict())

    def test_invalid_interventions_fail(self):
        for arguments in (
            {"cell_types": ()}, {"cell_types": ("T4a","T4a")},
            {"start_s": -1}, {"end_s": .01}, {"value": float("nan")},
            {"mode": "mask"}, {"schema": "unknown"},
        ):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                Intervention(**{**{"cell_types": ("T4a",), "start_s": .02, "end_s": .04}, **arguments})

    def test_invalid_and_empty_input_windows_fail(self):
        config = Intervention(("T4a",), .02, .04)
        for times in (np.array([.05,.06]),np.array([.02,.02]),np.array([float("nan")]),np.array([])):
            with self.assertRaises(ValueError):
                config.active_frames(times)

    def test_probe_uses_past_samples_and_preserves_age(self):
        body = RecordedBody("body",np.array([0., .02, .04]),("height",),("m",),np.array([[0.],[1.],[2.]]))
        intact = NeuralSignals("camera","model",np.array([.01,.03]),("signal",),np.array([[2.],[3.]]))
        changed = NeuralSignals("camera","model",intact.time_s,intact.names,np.array([[1.],[1.]]))
        probe = probe_recording(body,intact,changed,max_age_s=.02)
        self.assertEqual(probe["body_values"],[[0.],[1.]])
        np.testing.assert_allclose(probe["body_sample_age_s"],[.01,.01])
        self.assertEqual(probe["signal_difference"],[[-1.],[-2.]])
        self.assertEqual(probe["role"],"recorded non-actuating comparison")

    def test_probe_rejects_gaps_and_mismatched_sources(self):
        body = RecordedBody("another-body",np.array([0.,1.]),("temperature",),("K",),np.array([[1.],[2.]]))
        a=NeuralSignals("a","m",np.array([.5]),("s",),np.array([[1.]]))
        b=NeuralSignals("b","m",a.time_s,a.names,a.values)
        with self.assertRaises(ValueError):
            probe_recording(body,a,b,max_age_s=1.)
        with self.assertRaises(ValueError):
            probe_recording(body,a,a,max_age_s=.1)

    def test_corrupt_references_and_existing_reports_are_protected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            path=root/"report.json"
            write_json(path,{"original":True})
            ref=reference(path,root,"test")
            self.assertEqual(read_reference(root,ref),path)
            with self.assertRaises(FileExistsError):
                write_json(path,{"overwritten":True})
            self.assertEqual(json.loads(path.read_text()),{"original":True})
            path.write_text("corrupt")
            with self.assertRaisesRegex(ValueError,"SHA-256"):
                read_reference(root,ref)

    def test_comparison_keeps_forced_and_nonforced_nodes_separate(self):
        a=np.ones((4,3),dtype=np.float32)
        b=a.copy()
        b[1:3,0]=0
        b[2:,1]=.5
        groups={"direct":np.array([True,False,False]),
                "one_hop":np.array([False,True,False]),"other":np.array([False,False,True])}
        report,traces=compare_activity(a,b,np.array(["T4a","Mi1","L1"]),groups,np.array([False,True,True,False]))
        self.assertEqual(report["first_nonforced_change_frame"],2)
        self.assertEqual(report["other"]["all_frames"]["changed_values"],0)
        self.assertEqual(traces["one_hop"]["delta_rmse"][1],0)
