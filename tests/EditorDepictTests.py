##
# File: EditorDepictTests.py
#
# Unit tests for EditorDepict helper methods
##
"""Test cases for EditorDepict"""

import json
import os
import shutil
import tempfile
import unittest
from typing import Any, Callable, Dict, List

from wwpdb.apps.editormodule.config.AccessTemplateFiles import get_template_file_path
from wwpdb.apps.editormodule.config.EditorConfig import EditorConfig
from wwpdb.apps.editormodule.depict.EditorDepict import EditorDepict
from wwpdb.apps.editormodule.webapp.WebRequest import EditorInputRequest


def _priv(obj: object, name: str) -> Callable[..., Any]:
    """Returns name-mangled private method of EditorDepict"""
    return getattr(obj, "_EditorDepict__" + name)


class EditorDepictTests(unittest.TestCase):
    def setUp(self) -> None:
        self.__depict = EditorDepict(verbose=False)

    def testTruncateForDisplay(self) -> None:
        """Truncation of long strings"""
        self.assertEqual(self.__depict.truncateForDisplay(None), "")
        self.assertEqual(self.__depict.truncateForDisplay("short"), "short")
        self.assertEqual(self.__depict.truncateForDisplay("a" * 20), "a" * 20)
        self.assertEqual(self.__depict.truncateForDisplay("abcdefghij", maxlength=5), "abcdef...")
        self.assertEqual(self.__depict.truncateForDisplay("abcdefghij", maxlength=5, suffix="~"), "abcdef~")

    def testIsWorkflow(self) -> None:
        """Workflow detection from filesource"""
        for fs in ["archive", "wf-archive", "WF_ARCHIVE", "wf-instance", "wf_instance"]:
            self.assertTrue(self.__depict.isWorkflow(EditorInputRequest({"filesource": [fs]})), fs)
        for fs in ["", "rcsb_dev"]:
            self.assertFalse(self.__depict.isWorkflow(EditorInputRequest({"filesource": [fs]})), fs)
        self.assertFalse(self.__depict.isWorkflow(EditorInputRequest({})))

    def testSessionPaths(self) -> None:
        """Session paths set from request session object"""
        topPath = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, topPath, True)
        reqObj = EditorInputRequest({"TopSessionPath": [topPath], "sessionid": ["abc"]})
        # Creates session directory
        reqObj.newSessionObj()
        self.__depict.setSessionPaths(reqObj)
        self.assertIsNotNone(self.__depict.absltSessionPath)
        self.assertTrue(str(self.__depict.absltSessionPath).endswith("abc"))
        self.assertTrue(str(self.__depict.rltvSessionPath).endswith("abc"))

        self.__depict.setAbsolutePath("/tmp/xyz")  # noqa: S108
        self.assertEqual(self.__depict.absltSessionPath, "/tmp/xyz")  # noqa: S108

    def testProcessTemplate(self) -> None:
        """Template substitution"""
        out = self.__depict.processTemplate(
            get_template_file_path(),
            "editor_jmol_tmplt.html",
            {"rowid": "7", "jmol_code_base": "/applets/jmol", "3dpath": "model.cif", "jmol_script_cmds": "select all"},
        )
        self.assertIn('id="jmolApplet_7"', out)
        self.assertIn('width="100%"', out)
        self.assertIn("load model.cif; select all", out)

        with self.assertRaises(KeyError):
            self.__depict.processTemplate(get_template_file_path(), "editor_jmol_tmplt.html")

    def testCategoryLists(self) -> None:
        """Javascript arrays of configured categories"""
        roStr = _priv(self.__depict, "getReadOnlyCategories")()
        self.assertEqual(json.loads(roStr), EditorConfig.arrReadOnlyCtgries)
        delStr = _priv(self.__depict, "getCategoriesAllowingDeleteLastRow")()
        self.assertEqual(json.loads(delStr), EditorConfig.arrAllowLastRowDeleteCtgries)

    def testFontSize(self) -> None:
        """Font size depends on label length"""
        fontSize = _priv(self.__depict, "getFontSize")
        self.assertEqual(fontSize("a" * 10), ".9em")
        self.assertEqual(fontSize("a" * 25), ".9em")
        self.assertEqual(fontSize("a" * 26), ".8em")
        self.assertEqual(fontSize("a" * 36), ".75em")

    def testDropDownMarkup(self) -> None:
        """Dropdown markup template expansion"""
        tmplt = "%(ctgry)s|%(cardinality)s|%(drpdwn_displ_lbl)s|%(selectid)s|%(ctgrygrpid)s|%(font_size)s"
        out = _priv(self.__depict, "generateDropDownMarkup")("cat1", "multi", "Label", "grp", tmplt, 3)
        self.assertEqual(out, "cat1|multi|Label|3|grp|.9em")

        tmplt2 = tmplt + "|%(ctgry_disply_lbls)s"
        out = _priv(self.__depict, "generateDropDownMarkup")("cat1", "multi", "Label", "grp", tmplt2, None, "lbls")
        self.assertEqual(out, "cat1|multi|Label|None|grp|.9em|lbls")

    def testDataTableAaDataList(self) -> None:
        """DataTables row objects"""
        colList = ["id", "name"]
        recs: List[Dict[int, List[str]]] = [{4: ["1", "foo"]}, {7: ["2", "bar"]}]
        out = _priv(self.__depict, "createDataTableAaDataList")(colList, recs, 0)
        self.assertEqual(
            out,
            [
                {"DT_RowId": "row_4", "DT_RowClass": "dt_row", "id": "1", "name": "foo"},
                {"DT_RowId": "row_7", "DT_RowClass": "dt_row", "id": "2", "name": "bar"},
            ],
        )
        self.assertEqual(_priv(self.__depict, "createDataTableAaDataList")(colList, [], 0), [])


class EditorDepictInputTypeTests(unittest.TestCase):
    """Tests the mapping of dictionary metadata to web input types"""

    def setUp(self) -> None:
        self.__depict = EditorDepict(verbose=False)

    def _configure(self, ctgry: str, colList: List[str], colTypes: Dict[int, str], enums: Dict[int, List[str]], alt: bool = False) -> Dict[str, Any]:
        catObj: Dict[str, Any] = {
            "COLUMN_TYPES": {} if alt else colTypes,
            "COLUMN_TYPES_ALT": colTypes if alt else {},
            "COLUMN_ENUMS": {} if alt else enums,
            "COLUMN_ENUMS_ALT": enums if alt else {},
        }
        _priv(self.__depict, "configureInputTypes")(ctgry, catObj, colList)
        return catObj

    def testBasicTypes(self) -> None:
        """text, textarea and date-time inputs"""
        colList = ["id", "details", "pdbx_description", "pdbx_seq_one_letter_code", "date"]
        catObj = self._configure("entity", colList, {0: "code", 1: "text", 2: "text", 3: "text", 4: "date-time"}, {})
        self.assertEqual(catObj["INPUT_TYPES"], {0: "text", 1: "textarea", 2: "textarea", 3: "textarea", 4: "date-time"})

    def testSelectTypes(self) -> None:
        """Enumerations become selection lists, sorted case insensitively"""
        enums = {0: ["b", "A", "c"]}
        catObj = self._configure("exptl", ["method"], {0: "code"}, enums)
        self.assertEqual(catObj["INPUT_TYPES"], {0: "select"})
        self.assertEqual(enums[0], ["A", "b", "c"])

    def testSelectAltSettings(self) -> None:
        """ALT settings take precedence"""
        catObj = self._configure("exptl", ["method"], {0: "select"}, {0: ["x"]}, alt=True)
        self.assertEqual(catObj["INPUT_TYPES"], {0: "select"})

    def testSelectWithOther(self) -> None:
        """Configured items allow other values"""
        catObj = self._configure("struct_keywords", ["pdbx_keywords"], {0: "code"}, {0: ["a"]})
        self.assertEqual(catObj["INPUT_TYPES"], {0: "select_w_other"})
        catObj = self._configure("entity_src_gen", ["pdbx_gene_src_scientific_name"], {0: "code"}, {0: ["a"]})
        self.assertEqual(catObj["INPUT_TYPES"], {0: "select_w_other"})

    def testAutocomplete(self) -> None:
        """Large enumerations become autocomplete"""
        many = ["v%d" % i for i in range(40)]
        catObj = self._configure("exptl", ["method"], {0: "code"}, {0: list(many)})
        self.assertEqual(catObj["INPUT_TYPES"], {0: "autocomplete"})
        catObj = self._configure("software", ["name"], {0: "code"}, {0: list(many)})
        self.assertEqual(catObj["INPUT_TYPES"], {0: "autocomplete_w_other"})
        catObj = self._configure("entity_src_nat", ["pdbx_organism_scientific"], {0: "code"}, {0: list(many)})
        self.assertEqual(catObj["INPUT_TYPES"], {0: "autocomplete_w_other"})

    def testCifNullAndExtraOptions(self) -> None:
        """Items allowing cif null and extra content types"""
        enums = {0: ["a"]}
        self._configure("struct_conn", ["pdbx_value_order"], {0: "code"}, enums)
        self.assertIn("?", enums[0])
        enums = {0: ["other"]}
        self._configure("pdbx_database_related", ["content_type"], {0: "code"}, enums)
        self.assertIn("split", enums[0])
        self.assertIn("complete structure", enums[0])

    def testIndexBeyondColumns(self) -> None:
        """Type indices beyond column list default to text"""
        catObj = self._configure("exptl", ["method"], {0: "code", 5: "select"}, {5: ["a"]})
        self.assertEqual(catObj["INPUT_TYPES"], {0: "text", 5: "text"})


class TemplateFileTests(unittest.TestCase):
    def testTemplatesPresent(self) -> None:
        """Templates used by the application are packaged"""
        tPath = get_template_file_path()
        self.assertTrue(os.path.isdir(tPath))
        for fn in ["editor_launch_tmplt.html", "editor_jmol_tmplt.html", "editor_launch_tmplt_config.html", "common_tool_beta_testing_feedback.html"]:
            self.assertTrue(os.path.isfile(os.path.join(tPath, fn)), fn)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
