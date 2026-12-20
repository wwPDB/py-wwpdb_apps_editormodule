##
# File: PdbxDataIoTests.py
#
# Unit tests for PdbxDataIo helper behaviour that does not require a
# full OneDep site configuration or mmCIF dictionary.
##
"""Test cases for PdbxDataIo"""

import os
import shutil
import tempfile
import unittest
from typing import Any, Callable, Dict, List, Optional
from unittest import mock

from wwpdb.apps.editormodule.io.PdbxDataIo import PdbxDataIo
from wwpdb.apps.editormodule.webapp.WebRequest import EditorInputRequest


def _priv(obj: object, name: str) -> Callable[..., Any]:
    """Returns name-mangled private method of PdbxDataIo"""
    return getattr(obj, "_PdbxDataIo__" + name)


def _attr(obj: object, name: str) -> Any:
    """Returns name-mangled private attribute of PdbxDataIo"""
    return getattr(obj, "_PdbxDataIo__" + name)


class PdbxDataIoTestBase(unittest.TestCase):
    def setUp(self) -> None:
        self._topPath = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self._topPath, True)
        patcher = mock.patch("wwpdb.apps.editormodule.io.PdbxDataIo.ConfigInfoAppCommon")
        mockCommon = patcher.start()
        self.addCleanup(patcher.stop)
        mockCommon.return_value.get_mmcif_next_dictionary_file_path.return_value = os.path.join(self._topPath, "nonexistent.dic")

    def _newDataIo(self, extra: Optional[Dict[str, List[str]]] = None) -> PdbxDataIo:
        paramDict: Dict[str, List[str]] = {"TopSessionPath": [self._topPath], "sessionid": ["testsession"]}
        if extra:
            paramDict.update(extra)
        return PdbxDataIo(EditorInputRequest(paramDict))


class PdbxDataIoSetupTests(PdbxDataIoTestBase):
    def testDefaultView(self) -> None:
        """Default view only set when provided in request"""
        self.assertIsNone(self._newDataIo().getDefView())
        self.assertEqual(self._newDataIo({"defview": ["NMR1"]}).getDefView(), "NMR1")

    def testContextDefaultMethod(self) -> None:
        """Context selects default method view"""
        for context, expected in [("em", "EM"), ("emtesting", "EM"), ("nmr", "NMR"), ("nmrtesting", "NMR"), ("", None)]:
            dIo = self._newDataIo({"context": [context]})
            self.assertEqual(_attr(dIo, "defMethodView"), expected, context)

    def testContextViewFile(self) -> None:
        """Context and configFilePath select view configuration file"""
        dIo = self._newDataIo({"context": ["entityfix"]})
        self.assertTrue(_attr(dIo, "pathViewFile").endswith("pdbx_display_view_info.cif"))

        dIo = self._newDataIo({"context": ["entityfix"], "configFilePath": ["/some/path/view.cif"]})
        self.assertEqual(_attr(dIo, "pathViewFile"), "/some/path/view.cif")

        dIo = self._newDataIo()
        self.assertIsNone(_attr(dIo, "pathViewFile"))

    def testExpMethodList(self) -> None:
        """Experimental methods parsed from request"""
        dIo = self._newDataIo({"expmethod": ['"X-RAY DIFFRACTION,SOLUTION NMR"']})
        self.assertEqual(_attr(dIo, "expMethodList"), ["X-RAY DIFFRACTION", "SOLUTION NMR"])
        self.assertEqual(_attr(self._newDataIo(), "expMethodList"), [])

    def testSessionAreas(self) -> None:
        """Session and snapshot directories created; no data store yet"""
        dIo = self._newDataIo()
        snapPath = _attr(dIo, "sessionSnapShotsPath")
        self.assertTrue(os.path.isdir(snapPath))
        self.assertIsNone(dIo.getDataStorePath())
        self.assertIsNone(dIo.getPdbxDataFilePath())

    def testIsWorkflow(self) -> None:
        """Workflow detection from filesource"""
        for fs in ["archive", "wf-archive", "wf_archive", "wf-instance", "WF_INSTANCE"]:
            self.assertTrue(_priv(self._newDataIo({"filesource": [fs]}), "isWorkflow")(), fs)
        for fs in ["", "rcsb_dev", "upload"]:
            self.assertFalse(_priv(self._newDataIo({"filesource": [fs]}), "isWorkflow")(), fs)

    def testWorkflowDataFileMissing(self) -> None:
        """In workflow mode with no local model file, no path is returned"""
        dIo = self._newDataIo({"filesource": ["archive"], "identifier": ["D_000000"]})
        self.assertIsNone(dIo.getPdbxDataFilePath())

    def testWorkflowDataFilePresent(self) -> None:
        """In workflow mode, local model file in session is located"""
        dIo = self._newDataIo({"filesource": ["archive"], "identifier": ["D_000000"]})
        sessionPath = _attr(dIo, "sessionPath")
        fPath = os.path.join(sessionPath, "D_000000-model.cif")
        with open(fPath, "w") as ofh:
            ofh.write("data_test\n")
        self.assertEqual(dIo.getPdbxDataFilePath(), fPath)


class PdbxDataIoSnapShotTests(PdbxDataIoTestBase):
    def testSnapShots(self) -> None:
        """Snapshot creation and purge of data store"""
        dIo = self._newDataIo()
        dbPath = _attr(dIo, "dbFilePath")
        snapPath = _attr(dIo, "sessionSnapShotsPath")

        # No data store - nothing created
        dIo.makeDataStoreSnapShot(1)
        self.assertEqual(os.listdir(snapPath), [])

        with open(dbPath, "w") as ofh:
            ofh.write("placeholder")
        self.assertEqual(dIo.getDataStorePath(), dbPath)

        for idx in (0, 1, 2):
            dIo.makeDataStoreSnapShot(idx)
        self.assertEqual(sorted(os.listdir(snapPath)), ["dataFileSnapShot_%d.db" % i for i in (0, 1, 2)])

        # Zero index snapshot is not overwritten
        with open(dbPath, "w") as ofh:
            ofh.write("changed")
        dIo.makeDataStoreSnapShot(0)
        with open(os.path.join(snapPath, "dataFileSnapShot_0.db")) as ifh:
            self.assertEqual(ifh.read(), "placeholder")

        dIo.purgeDataStoreSnapShots(2)
        self.assertEqual(sorted(os.listdir(snapPath)), ["dataFileSnapShot_0.db", "dataFileSnapShot_1.db"])
        dIo.purgeDataStoreSnapShots()
        self.assertEqual(os.listdir(snapPath), [])


class PdbxDataIoHelperTests(PdbxDataIoTestBase):
    def setUp(self) -> None:
        super().setUp()
        self.__dIo = self._newDataIo()

    def _call(self, name: str, *args: Any) -> Any:
        return _priv(self.__dIo, name)(*args)

    def testIntBoundary(self) -> None:
        """Integer boundary checks"""
        self.assertEqual(self._call("testIntBoundary", "5", "1", "10", "x"), (True, "pass"))
        ok, msg = self._call("testIntBoundary", "0", "1", "10", "x")
        self.assertFalse(ok)
        self.assertIn("falls below x lower limit of: 1", msg)
        ok, msg = self._call("testIntBoundary", "11", ".", "10", "x")
        self.assertFalse(ok)
        self.assertIn("exceeds x upper limit of: 10", msg)
        self.assertEqual(self._call("testIntBoundary", "-100", ".", "10", "x"), (True, "pass"))
        self.assertEqual(self._call("testIntBoundary", "1000", "1", ".", "x"), (True, "pass"))
        # Equal boundaries
        self.assertEqual(self._call("testIntBoundary", "2", "2", "2", "x"), (True, "pass"))
        self.assertEqual(self._call("testIntBoundary", "3", "2", "2", "x"), (False, ""))
        # Float strings truncated
        self.assertEqual(self._call("testIntBoundary", "2.7", "2", "2", "x"), (True, "pass"))

    def testFloatBoundary(self) -> None:
        """Float boundary checks"""
        self.assertEqual(self._call("testFloatBoundary", "1.5", "1.0", "2.0", "x"), (True, "pass"))
        ok, msg = self._call("testFloatBoundary", "0.5", "1.0", "2.0", "x")
        self.assertFalse(ok)
        self.assertIn("falls below x lower limit of: 1.0", msg)
        ok, msg = self._call("testFloatBoundary", "2.5", ".", "2.0", "x")
        self.assertFalse(ok)
        self.assertIn("exceeds x upper limit of: 2.0", msg)
        self.assertEqual(self._call("testFloatBoundary", "1.0", "1.0", "1.0", "x"), (True, "pass"))
        self.assertEqual(self._call("testFloatBoundary", "1.1", "1.0", "1.0", "x"), (False, ""))

    def testIsNotCifNull(self) -> None:
        """CIF null detection"""
        self.assertFalse(self._call("isNotCifNull", "."))
        self.assertFalse(self._call("isNotCifNull", "?"))
        self.assertTrue(self._call("isNotCifNull", "value"))
        self.assertTrue(self._call("isNotCifNull", ""))

    def testAttributePart(self) -> None:
        """Attribute extracted from item name"""
        self.assertEqual(self._call("attributePart", "citation.title"), "title")
        self.assertEqual(self._call("attributePart", "a.b.c"), "b.c")
        self.assertIsNone(self._call("attributePart", "citation"))

    def testEncodeUtf8ToCif(self) -> None:
        """Non-ascii converted to XML character references"""
        self.assertEqual(self._call("encodeUtf8ToCif", "M\u00fcller"), "M&#252;ller")
        self.assertEqual(self._call("encodeUtf8ToCif", "plain"), "plain")

    def testSortAscColIndex(self) -> None:
        """Sort column index lookup"""
        self.assertEqual(self._call("getSortAscColIndex", "audit_author", ["name", "pdbx_ordinal"]), 1)
        self.assertEqual(self._call("getSortAscColIndex", "unknown_category", ["a", "b"]), -1)
        self.assertEqual(self._call("getSortAscColIndex", "audit_author", ["name"]), -1)

    @unittest.expectedFailure
    def testSortAscColIndexFirstColumn(self) -> None:
        """Sort column in first position should return index 0 (known bug: returns -1)"""
        self.assertEqual(self._call("getSortAscColIndex", "entity", ["id", "type"]), 0)

    def testDataTblCnfgStub(self) -> None:
        """Skeleton DataTable configuration"""
        stub = self._call("getDataTblCnfgStub", ["a", "b", "c"])
        self.assertEqual(stub["COLUMN_NAMES"], ["a", "b", "c"])
        self.assertEqual(stub["COLUMN_DISPLAY_ORDER"], [0, 1, 2])
        self.assertEqual(stub["PRIMARY_KEYS"], [])
        self.assertEqual(stub["COLUMN_ENUMS"], {})

        stub = self._call("getDataTblCnfgStub")
        self.assertEqual(stub["COLUMN_NAMES"], [])
        self.assertEqual(stub["COLUMN_DISPLAY_ORDER"], [])

    def testOrderBy(self) -> None:
        """Result sets sorted by column, numeric where possible"""
        rs: List[Dict[int, List[str]]] = [{0: ["b", "10"]}, {1: ["a", "9"]}, {2: ["c", "100"]}]
        # Numeric sort on column 1
        self.assertEqual(self._call("orderBy", list(rs), [1]), [{1: ["a", "9"]}, {0: ["b", "10"]}, {2: ["c", "100"]}])
        # Descending string sort on column 0
        self.assertEqual(self._call("orderBy", list(rs), [0], [0]), [{2: ["c", "100"]}, {0: ["b", "10"]}, {1: ["a", "9"]}])
        # Non-integer column falls back to string sort
        rs2: List[Dict[int, List[str]]] = [{0: ["x", "10"]}, {1: ["y", "9"]}, {2: ["z", "?"]}]
        self.assertEqual([next(iter(d)) for d in self._call("orderBy", list(rs2), [1])], [0, 1, 2])
        # No ordering - unchanged
        self.assertEqual(self._call("orderBy", list(rs)), rs)

    def testFilterRsltSet(self) -> None:
        """Global and column specific filtering"""
        rs: List[Dict[int, List[str]]] = [{0: ["Alpha", "10"]}, {1: ["beta", "9"]}, {2: ["gamma", "100"]}]
        # Global search, case insensitive
        self.assertEqual(self._call("filterRsltSet", rs, "ALP"), [{0: ["Alpha", "10"]}])
        self.assertEqual(self._call("filterRsltSet", rs, "a"), rs)
        # Column search - all criteria must match
        self.assertEqual(self._call("filterRsltSet", rs, None, {1: "10"}), [{0: ["Alpha", "10"]}, {2: ["gamma", "100"]}])
        self.assertEqual(self._call("filterRsltSet", rs, None, {0: "gam", 1: "10"}), [{2: ["gamma", "100"]}])
        self.assertEqual(self._call("filterRsltSet", rs, None, {0: "beta", 1: "10"}), [])
        # No filter
        self.assertEqual(self._call("filterRsltSet", rs), [])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
