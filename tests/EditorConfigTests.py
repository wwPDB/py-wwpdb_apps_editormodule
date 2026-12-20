##
# File: EditorConfigTests.py
#
# Consistency checks for the static editor configuration
##
"""Test cases for EditorConfig and packaged configuration files"""

import os
import unittest
from typing import List

from wwpdb.apps.editormodule.config.AccessConfigCifFiles import get_display_view_info_cif, get_display_view_info_master_cif
from wwpdb.apps.editormodule.config.EditorConfig import EditorConfig
from wwpdb.apps.editormodule.io.PdbxMasterViewDictionary import PdbxMasterViewDictionary


class EditorConfigTests(unittest.TestCase):
    def _assertNoDuplicates(self, lst: List[str], name: str) -> None:
        dups = sorted({x for x in lst if lst.count(x) > 1})
        self.assertEqual(dups, [], "Duplicates in %s" % name)

    def _assertItemNames(self, lst: List[str], name: str) -> None:
        for item in lst:
            parts = item.split(".")
            self.assertEqual(len(parts), 2, "Bad item name %s in %s" % (item, name))
            self.assertTrue(parts[0] and parts[1], "Bad item name %s in %s" % (item, name))

    def testNoDuplicates(self) -> None:
        """Configuration lists contain no duplicates"""
        for name in [
            "autoIncrDecrList",
            "autoIncrExclList",
            "purgeSkeletonRowList",
            "itemsInCsvListForm",
            "itemsAllowingCifNullOption",
            "itemsAllowingUnicodeAccommodation",
            "arrReadOnlyCtgries",
            "arrAllowLastRowDeleteCtgries",
            "itemsAllowingOverrideRegex",
        ]:
            self._assertNoDuplicates(getattr(EditorConfig, name), name)

    def testItemNames(self) -> None:
        """Item lists are of form category.attribute"""
        for name in [
            "autoIncrDecrList",
            "autoIncrExclList",
            "itemsInCsvListForm",
            "itemsAllowingCifNullOption",
            "itemsAllowingUnicodeAccommodation",
            "itemsAllowingOverrideRegex",
        ]:
            self._assertItemNames(getattr(EditorConfig, name), name)

    def testCategoryNames(self) -> None:
        """Category lists do not contain item names"""
        for name in ["purgeSkeletonRowList", "arrReadOnlyCtgries", "arrAllowLastRowDeleteCtgries"]:
            for cat in getattr(EditorConfig, name):
                self.assertNotIn(".", cat, "%s in %s" % (cat, name))

    def testAutoIncrDecrDict(self) -> None:
        """Dictionary derived from autoIncrDecrList"""
        self.assertEqual(len(EditorConfig.autoIncrDecrDict), len(EditorConfig.autoIncrDecrList))
        for item in EditorConfig.autoIncrDecrList:
            cat, attr = item.split(".")
            self.assertEqual(EditorConfig.autoIncrDecrDict[cat], attr)

    def testAutoIncrNotExcluded(self) -> None:
        """An item cannot be both auto incremented and excluded"""
        self.assertEqual(set(EditorConfig.autoIncrDecrList) & set(EditorConfig.autoIncrExclList), set())

    def testReadOnlyNotDeletable(self) -> None:
        """Read only categories should not allow deletion of last row"""
        self.assertEqual(set(EditorConfig.arrReadOnlyCtgries) & set(EditorConfig.arrAllowLastRowDeleteCtgries), set())

    def testSortColumns(self) -> None:
        """Sort columns that are ordinals match auto increment configuration"""
        for cat, attr in EditorConfig.sortColDict.items():
            if cat in EditorConfig.autoIncrDecrDict:
                self.assertEqual(EditorConfig.autoIncrDecrDict[cat], attr, cat)

    def testOverrideRegexUnicode(self) -> None:
        """Regex override items are author names that also accommodate unicode"""
        for item in EditorConfig.itemsAllowingOverrideRegex:
            self.assertIn(item, EditorConfig.itemsAllowingUnicodeAccommodation)


class PackagedConfigTests(unittest.TestCase):
    def testFilesExist(self) -> None:
        """Packaged view configuration files exist"""
        self.assertTrue(os.path.isfile(get_display_view_info_cif()))
        self.assertTrue(os.path.isfile(get_display_view_info_master_cif()))

    def testMasterViewDictionary(self) -> None:
        """Packaged master view file is consistent"""
        dV = PdbxMasterViewDictionary(verbose=False)
        self.assertTrue(dV.read(get_display_view_info_master_cif()))

        methods = dV.getMethods()
        self.assertGreater(len(methods), 0)
        for meth in methods:
            # Every method has a default view and a generated, non-empty container
            self.assertIsNotNone(dV.getDefaultViewName(meth), meth)
            container = dV.generateMethodsView(meth)
            self.assertTrue(container, meth)
            self.assertGreater(container.getObj("pdbx_display_view_item_info").getRowCount(), 0, meth)

        # Every translated experimental method maps to a known method combination
        for exptl in ["X-RAY DIFFRACTION", "NEUTRON DIFFRACTION", "SOLUTION NMR", "SOLID-STATE NMR", "ELECTRON MICROSCOPY", "ELECTRON CRYSTALLOGRAPHY"]:
            self.assertIn(dV.methodsToView([exptl]), methods, exptl)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
