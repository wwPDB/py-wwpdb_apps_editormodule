#!/usr/bin/env python

import contextlib
import io
import os
import sys
import tempfile
import unittest
from typing import List
from unittest import mock

from wwpdb.apps.editormodule.io import PdbxMasterViewDictionaryExec
from wwpdb.apps.editormodule.io.PdbxMasterViewDictionary import PdbxMasterViewDictionary

TESTCONFIG = os.path.join(os.path.dirname(__file__), "resources", "pdbx_display_view_info_master.cif")


class PdbxViewTests(unittest.TestCase):
    def setUp(self) -> None:
        self.__testConfig = TESTCONFIG

        self.__dV = PdbxMasterViewDictionary(verbose=False)
        self.assertTrue(self.__dV.read(self.__testConfig))

    def testExpMethods(self) -> None:
        """Tests returned methods are correct"""
        meths = self.__dV.getMethods()
        meths.sort()

        self.assertEqual(["EC", "EM", "EM,NMR", "NMR", "X-RAY"], meths)

    def testViews(self) -> None:
        """Tests returned views are correct"""
        meths = self.__dV.getViews()
        meths.sort()

        self.assertEqual(["EC", "EM", "EM_NMR", "EMmap", "NMR", "X-RAY"], meths)

    def testMethodsTrans(self) -> None:
        """Tests translation of experimental methods to internal"""

        tCases = [
            ["X-RAY DIFFRACTION", "X-RAY"],
            ["SOLID-STATE NMR", "NMR"],
            ["SOLID-STATE NMR,SOLUTION NMR", "NMR"],
            ["SOLUTION NMR,SOLUTION SCATTERING", "NMR"],
            ["SOLUTION NMR,ELECTRON MICROSCOPY", "EM,NMR"],
        ]
        for case in tCases:
            methods = case[0].split(",")
            expect = case[1]
            self.assertEqual(self.__dV.methodsToView(methods), expect)

    def testGenerateViews(self) -> None:
        """Tests can generate views"""
        meths = self.__dV.getMethods()
        meths.sort()

        for m in meths:
            cat = self.__dV.generateMethodsView(m)
            self.assertIsNotNone(cat)

    def testDefaultView(self) -> None:
        """Tests tdefault view for internal name"""

        tCases = [
            ["X-RAY", "AV1"],
            ["NMR", "NMR1"],
            ["EM", "EM1"],
            ["EM,NMR", "EM1"],
            ["EC", "EM1"],
        ]
        for case in tCases:
            method = case[0]
            expect = case[1]
            self.assertEqual(self.__dV.getDefaultViewName(method), expect)

    def testUnknownMethods(self) -> None:
        """Tests handling of unknown methods"""
        self.assertIsNone(self.__dV.getDefaultViewName("NOSUCH"))
        self.assertIsNone(self.__dV.generateMethodsView("NOSUCH"))

    def testMethodsTransUnknown(self) -> None:
        """Tests unknown and dropped experimental methods"""
        lfh = io.StringIO()
        dV = PdbxMasterViewDictionary(verbose=False, log=lfh)
        self.assertTrue(dV.read(self.__testConfig))
        # Unknown method is reported and ignored
        self.assertEqual(dV.methodsToView(["NOSUCH METHOD", "X-RAY DIFFRACTION"]), "X-RAY")
        self.assertIn("unknown method NOSUCH METHOD", lfh.getvalue())
        # Solution scattering is dropped
        self.assertEqual(dV.methodsToView(["SOLUTION SCATTERING"]), "")
        self.assertEqual(dV.methodsToView([]), "")

    def _viewIds(self, methods: str, catName: str) -> List[str]:
        container = self.__dV.generateMethodsView(methods)
        self.assertIsNotNone(container)
        cat = container.getObj(catName)
        self.assertIsNotNone(cat)
        return [cat.getValue("view_id", i) for i in range(cat.getRowCount())]

    def testGeneratedViewContents(self) -> None:
        """Tests single view rows labelled with view name"""
        self.assertEqual(self.__dV.generateMethodsView("X-RAY").getName(), "display_view")
        for catName in ["pdbx_display_view_category_info", "pdbx_display_view_item_info"]:
            viewIds = self._viewIds("X-RAY", catName)
            self.assertGreater(len(viewIds), 0)
            self.assertEqual(set(viewIds), {"AV1"})

    def testMultiViewCombined(self) -> None:
        """Tests multi-view method combines rows from each view"""
        # EM maps to views EM (EM1) and EMmap (EM2)
        self.assertEqual(set(self._viewIds("EM", "pdbx_display_view_category_info")), {"EM1", "EM2"})

    def testVerboseGeneration(self) -> None:
        """Tests verbose logging of view generation"""
        lfh = io.StringIO()
        dV = PdbxMasterViewDictionary(verbose=True, log=lfh)
        self.assertTrue(dV.read(self.__testConfig))
        self.assertIsNotNone(dV.generateMethodsView("NMR"))
        self.assertIn("generateView for NMR", lfh.getvalue())

    def testReadMissingFile(self) -> None:
        """Tests reading a non-existent file"""
        dV = PdbxMasterViewDictionary(verbose=False, log=io.StringIO())
        self.assertFalse(dV.read(os.path.join(os.path.dirname(__file__), "resources", "nonexistent.cif")))

    def testReadNoMaster(self) -> None:
        """Tests reading a file without view_master data block"""
        with tempfile.TemporaryDirectory() as tmpdir:
            fPath = os.path.join(tmpdir, "nomaster.cif")
            with open(fPath, "w") as ofh:
                ofh.write("data_other\n_entry.id TEST\n")
            dV = PdbxMasterViewDictionary(verbose=False, log=io.StringIO())
            self.assertFalse(dV.read(fPath))


class PdbxMasterViewDictionaryExecTests(unittest.TestCase):
    def __run(self, args: List[str]) -> str:
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["prog", "--file", TESTCONFIG, *args]), contextlib.redirect_stdout(out):
            PdbxMasterViewDictionaryExec.main()
        return out.getvalue()

    def testListMethods(self) -> None:
        """Tests listing of methods"""
        self.assertIn("Methods:", self.__run(["--list-methods"]))

    def testExport(self) -> None:
        """Tests export of method views to files"""
        cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmpdir:
            os.chdir(tmpdir)
            try:
                out = self.__run(["--export", "--methods", "NMR,NOSUCH"])
                self.assertTrue(os.path.isfile(os.path.join(tmpdir, "NMR.cif")))
                self.assertIn("Method NOSUCH invalid", out)
                self.assertFalse(os.path.exists(os.path.join(tmpdir, "NOSUCH.cif")))
            finally:
                os.chdir(cwd)


if __name__ == "__main__":
    unittest.main()
