##
# File: EditorWebAppWorkerTests.py
#
# Unit tests for request dispatch in EditorWebAppWorker and for EditorDataImport
##
"""Test cases for EditorWebAppWorker and EditorDataImport"""

import shutil
import tempfile
import unittest
from typing import Dict, List

from wwpdb.apps.editormodule.io.EditorDataImport import EditorDataImport
from wwpdb.apps.editormodule.webapp.EditorWebApp import EditorWebAppWorker
from wwpdb.apps.editormodule.webapp.WebRequest import EditorInputRequest


class EditorWebAppWorkerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.__topPath = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.__topPath, True)

    def _reqObj(self, requestPath: str) -> EditorInputRequest:
        paramDict: Dict[str, List[str]] = {"TopSessionPath": [self.__topPath], "request_path": [requestPath]}
        reqObj = EditorInputRequest(paramDict)
        reqObj.setDefaultReturnFormat("json")
        return reqObj

    def testUnknownOperation(self) -> None:
        """Unknown request path returns error"""
        reqObj = self._reqObj("/service/editor/nosuchop")
        rD = EditorWebAppWorker(reqObj=reqObj).doOp().get()
        self.assertEqual(rD["CONTENT_TYPE"], "application/json")
        self.assertIn('"errorflag": true', rD["RETURN_STRING"])
        self.assertIn("Unknown operation", rD["RETURN_STRING"])

    def testOperationFailure(self) -> None:
        """Mapped operation without implementation is caught"""
        reqObj = self._reqObj("/service/editor/wf/test")
        rD = EditorWebAppWorker(reqObj=reqObj).doOp().get()
        self.assertIn("Operation failure", rD["RETURN_STRING"])

    def testDumpOperation(self) -> None:
        """Environment dump returns request contents as html"""
        reqObj = self._reqObj("/service/editor/environment/dump")
        reqObj.setValue("marker", "uniquevalue123")
        reqObj.setReturnFormat("html")
        rD = EditorWebAppWorker(reqObj=reqObj).doOp().get()
        self.assertEqual(rD["CONTENT_TYPE"], "text/html")
        self.assertIn("<pre>", rD["RETURN_STRING"])
        self.assertIn("uniquevalue123", rD["RETURN_STRING"])


class EditorDataImportTests(unittest.TestCase):
    def testNoRequest(self) -> None:
        """Construction without request object does not raise"""
        self.assertIsNotNone(EditorDataImport())

    @unittest.expectedFailure
    def testNoRequestModelPath(self) -> None:
        """Model path without request object should be None (known bug: AttributeError as setup is incomplete)"""
        self.assertIsNone(EditorDataImport().getModelPdxFilePath())

    def testMissingModel(self) -> None:
        """Model file not found returns None"""
        topPath = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, topPath, True)
        reqObj = EditorInputRequest({"TopSessionPath": [topPath], "identifier": ["d_000000"], "instance": ["w_1"]})
        di = EditorDataImport(reqObj, verbose=True)
        self.assertIsNone(di.getModelPdxFilePath())


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
