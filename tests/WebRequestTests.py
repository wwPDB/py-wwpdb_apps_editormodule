##
# File: WebRequestsTests.py
# Date:  07-Jan-2020  E. Peisach
#
# Updates:
##
"""Test cases for WebRequests"""

__docformat__ = "restructuredtext en"
__author__ = "Ezra Peisach"
__email__ = "peisach@rcsb.rutgers.edu"
__license__ = "Creative Commons Attribution 3.0 Unported"
__version__ = "V0.01"

import io
import json
import os
import platform
import tempfile
import unittest
from typing import Dict

from wwpdb.apps.editormodule.webapp.WebRequest import EditorInputRequest, ResponseContent, WebRequest


class MyWebRequest(WebRequest):
    """A class to provide access to methods for testing"""

    def getIntegerValue(self, myKey):
        return self._getIntegerValue(myKey)

    def getDoubleValue(self, myKey):
        return self._getDoubleValue(myKey)


class SessionTests(unittest.TestCase):
    def setUp(self):
        HERE = os.path.abspath(os.path.dirname(__file__))
        TESTOUTPUT = os.path.join(HERE, "test-output", platform.python_version())
        if not os.path.exists(TESTOUTPUT):  # pragma: no cover
            os.makedirs(TESTOUTPUT)
        self.__sessiontop = TESTOUTPUT
        sdir = os.path.join(self.__sessiontop, "sessions")
        if not os.path.exists(sdir):  # pragma: no cover
            os.makedirs(sdir)

    def testWebRequest(self):
        """Tests WebRequest access"""

        # No parameters
        wr = WebRequest()
        self.assertIn("WebRequest.printIt", str(wr))

        # With parameters to test code paths
        paramDict = {"TopSessionPath": [self.__sessiontop], "request_path": ["service/testpath"]}
        wr = WebRequest(paramDict)
        self.assertIn("WebRequest.printIt", str(wr))
        self.assertIn("WebRequest.printIt", repr(wr))
        wr.setValue("key1", "5")
        wr.setValueList("key2", ["6"])
        wr.printIt()
        self.assertIsInstance(wr.dump(format="html"), list)
        self.assertFalse(wr.exists("unknownkey"))
        js = wr.getJSON()
        wr.setJSON(js)
        self.assertEqual(wr.getValue("key1"), "5")
        # Empty spaces stripped
        wr.setValue("keyempty", " ")

        self.assertEqual(wr.getRawValue("key1"), "5")
        self.assertEqual(wr.getValueList("key1"), ["5"])

        mywr = MyWebRequest()
        mywr.setValue("key1", 5)
        mywr.setValue("key2", "5")
        mywr.setValue("key3", "2.5")
        self.assertEqual(mywr.getIntegerValue("key1"), 5)
        self.assertEqual(mywr.getIntegerValue("key2"), 5)
        self.assertEqual(mywr.getDoubleValue("key3"), 2.5)

    def testInputRequest(self):
        """Tests InputRequest access"""

        paramDict = {"TopSessionPath": [self.__sessiontop], "request_path": ["service/testpath"]}
        ir = EditorInputRequest(paramDict)
        # Test return format
        self.assertEqual(ir.getReturnFormat(), "")
        ir.setDefaultReturnFormat("html")
        ir.setReturnFormat("html")
        self.assertEqual(ir.getReturnFormat(), "html")
        self.assertEqual(ir.getRequestPath(), "service/testpath")
        sObj = ir.newSessionObj()
        self.assertNotEqual("", ir.getSessionId())
        self.assertIsNotNone(ir.getTopSessionPath())
        # No semaphore available in this interface
        self.assertEqual(ir.getSemaphore(), "")
        sid = sObj.getId()
        self.assertIsNotNone(sid)
        sObj = ir.getSessionObj()
        self.assertEqual(sid, sObj.getId())
        sObj = ir.newSessionObj()
        sid = sObj.getId()
        self.assertIsNotNone(sid)


class ResponseTests(unittest.TestCase):
    def setUp(self):
        HERE = os.path.abspath(os.path.dirname(__file__))
        TESTOUTPUT = os.path.join(HERE, "test-output", platform.python_version())
        if not os.path.exists(TESTOUTPUT):  # pragma: no cover
            os.makedirs(TESTOUTPUT)
        self.__sessiontop = TESTOUTPUT
        sdir = os.path.join(self.__sessiontop, "sessions")
        if not os.path.exists(sdir):  # pragma: no cover
            os.makedirs(sdir)
        self.__paramDict = {"TopSessionPath": [self.__sessiontop], "request_path": ["service/testpath"]}

    def testResponseConent(self):
        """Tests WebRequest access"""
        reqObj = EditorInputRequest(self.__paramDict)
        rc = ResponseContent(reqObj)

        # ResponseContent
        self.assertNotEqual(rc.get(), "")

        # Misc adds
        rc.setHtmlList(["<p>Hello</p>", "<p>There</p>"])
        rc.setHtmlText("Some text")
        reqObj.setReturnFormat("html")
        self.assertNotEqual(rc.get(), "")
        reqObj.setReturnFormat("text")
        self.assertNotEqual(rc.get(), "")
        reqObj.setReturnFormat("json")
        self.assertNotEqual(rc.get(), "")
        reqObj.setReturnFormat("jsonText")
        self.assertNotEqual(rc.get(), "")
        reqObj.setReturnFormat("jsonData")
        self.assertNotEqual(rc.get(), "")
        reqObj.setReturnFormat("location")
        self.assertNotEqual(rc.get(), "")
        reqObj.setReturnFormat("jsonp")
        self.assertNotEqual(rc.get(), "")
        reqObj.setReturnFormat("jsonText")
        self.assertNotEqual(rc.get(), "")

        # Error handling
        rc.setStatusCode("ok")

        # Files
        rc.setTextFile(__file__)
        rc.setHtmlContentPath("https://wwpdb.org")
        rc.get()

        self.assertIn("dump", rc.dump()[0])


class WebRequestEdgeTests(unittest.TestCase):
    """Tests default values and error handling of request accessors"""

    def testMissingKeys(self) -> None:
        """Missing keys return documented defaults"""
        wr = MyWebRequest()
        self.assertEqual(wr.getValue("nokey"), "")
        self.assertEqual(wr.getValueList("nokey"), [])
        self.assertIsNone(wr.getRawValue("nokey"))
        self.assertIsNone(wr.getIntegerValue("nokey"))
        self.assertIsNone(wr.getDoubleValue("nokey"))

    def testBadNumbers(self) -> None:
        """Non numeric values return None"""
        wr = MyWebRequest()
        wr.setValue("key", "abc")
        self.assertIsNone(wr.getIntegerValue("key"))
        self.assertIsNone(wr.getDoubleValue("key"))
        wr.setValueList("empty", [])
        self.assertIsNone(wr.getIntegerValue("empty"))
        self.assertEqual(wr.getValue("empty"), "")

    def testStripping(self) -> None:
        """String values are stripped but raw values are not"""
        wr = WebRequest({"key": ["  padded  "]})
        self.assertEqual(wr.getValue("key"), "padded")
        self.assertEqual(wr.getRawValue("key"), "  padded  ")
        self.assertTrue(wr.exists("key"))

    def testJsonRoundTrip(self) -> None:
        """JSON serialization preserves contents"""
        wr = WebRequest({"a": ["1"], "b": ["x", "y"]})
        wr2 = WebRequest()
        wr2.setJSON(wr.getJSON())
        self.assertEqual(wr2.getValueList("b"), ["x", "y"])
        self.assertEqual(wr2.getValue("a"), "1")

    def testPrintAndDump(self) -> None:
        """Text output of request"""
        wr = WebRequest({"key": ["val"]})
        out = io.StringIO()
        wr.printIt(ofh=out)
        self.assertIn("Key: key", out.getvalue())
        txt = "".join(wr.dump())
        self.assertIn("'val'", txt)
        self.assertNotIn("<pre>", txt)
        self.assertIn("<pre>", "".join(wr.dump(format="html")))

    def testInputRequestValues(self) -> None:
        """EditorInputRequest specific accessors"""
        ir = EditorInputRequest({"num": ["42"], "semaphore": ["TMP_1"], "sessionid": ["abc"]})
        self.assertEqual(ir.getIntegerValue("num"), 42)
        self.assertEqual(ir.getSemaphore(), "TMP_1")
        self.assertEqual(ir.getSessionId(), "abc")
        with self.assertRaises(ValueError):
            ir.getIntegerValue("missing")

    def testDefaultReturnFormat(self) -> None:
        """Default return format does not override explicit format"""
        ir = EditorInputRequest({"return_format": ["json"]})
        ir.setDefaultReturnFormat("html")
        self.assertEqual(ir.getReturnFormat(), "json")
        ir = EditorInputRequest({})
        ir.setDefaultReturnFormat("text")
        self.assertEqual(ir.getReturnFormat(), "text")

    def testExistingSession(self) -> None:
        """newSessionObj reuses supplied session id"""
        with tempfile.TemporaryDirectory() as tmpdir:
            ir = EditorInputRequest({"TopSessionPath": [tmpdir], "sessionid": ["mysession"]})
            sObj = ir.newSessionObj()
            self.assertEqual(sObj.getId(), "mysession")
            self.assertTrue(os.path.isdir(sObj.getPath()))


class ResponseContentEdgeTests(unittest.TestCase):
    """Tests packaging of response content"""

    def __get(self, rc: ResponseContent, reqObj: EditorInputRequest, fmt: str) -> Dict[str, str]:
        reqObj.setReturnFormat(fmt)
        return rc.get()

    def testFormats(self) -> None:
        """Content types and return strings per format"""
        reqObj = EditorInputRequest({"sessionid": ["sid1"]})
        rc = ResponseContent(reqObj)
        rc.setHtmlText("<p>hi</p>")
        rc.addDictionaryItems({"extra": "value"})

        rD = self.__get(rc, reqObj, "html")
        self.assertEqual(rD, {"CONTENT_TYPE": "text/html", "RETURN_STRING": "<p>hi</p>"})

        rD = self.__get(rc, reqObj, "text")
        self.assertEqual(rD, {"CONTENT_TYPE": "text/plain", "RETURN_STRING": ""})

        rD = self.__get(rc, reqObj, "json")
        self.assertEqual(rD["CONTENT_TYPE"], "application/json")
        jD = json.loads(rD["RETURN_STRING"])
        self.assertEqual(jD["htmlcontent"], "<p>hi</p>")
        self.assertEqual(jD["extra"], "value")
        self.assertEqual(jD["sessionid"], "sid1")
        self.assertFalse(jD["errorflag"])

        rD = self.__get(rc, reqObj, "jsonText")
        self.assertEqual(rD["CONTENT_TYPE"], "text/html")
        self.assertTrue(rD["RETURN_STRING"].startswith("<textarea>"))
        self.assertTrue(rD["RETURN_STRING"].endswith("</textarea>"))

        # Unsupported formats return empty response
        self.assertEqual(self.__get(rc, reqObj, "location"), {})

    def testHtmlList(self) -> None:
        """Html list joined with newlines"""
        reqObj = EditorInputRequest({})
        rc = ResponseContent(reqObj)
        rc.setHtmlList(["a", "b"])
        self.assertEqual(self.__get(rc, reqObj, "html")["RETURN_STRING"], "a\nb")
        rc.setHtmlList()
        self.assertEqual(self.__get(rc, reqObj, "html")["RETURN_STRING"], "")

    def testError(self) -> None:
        """Error text returned in place of content"""
        reqObj = EditorInputRequest({})
        rc = ResponseContent(reqObj)
        rc.setHtmlText("content")
        rc.setError(errMsg="bad thing", semaphore="TMP_2")
        self.assertEqual(self.__get(rc, reqObj, "html"), {"CONTENT_TYPE": "text/html", "RETURN_STRING": "bad thing"})
        self.assertEqual(self.__get(rc, reqObj, "text"), {"CONTENT_TYPE": "text/html", "RETURN_STRING": "bad thing"})
        jD = json.loads(self.__get(rc, reqObj, "json")["RETURN_STRING"])
        self.assertTrue(jD["errorflag"])
        self.assertEqual(jD["errortext"], "bad thing")
        self.assertEqual(jD["semaphore"], "TMP_2")

    def testTextFiles(self) -> None:
        """Text file content loading"""
        reqObj = EditorInputRequest({})
        rc = ResponseContent(reqObj)
        with tempfile.TemporaryDirectory() as tmpdir:
            fPath = os.path.join(tmpdir, "test.txt")
            with open(fPath, "w") as ofh:
                ofh.write("file content")
            rc.setTextFile(fPath)
            self.assertEqual(self.__get(rc, reqObj, "text")["RETURN_STRING"], "file content")

            rc.setTextFileE(os.path.join(tmpdir, "missing.txt"))
            self.assertEqual(self.__get(rc, reqObj, "text")["RETURN_STRING"], "file content")
            with self.assertRaises(IOError):
                rc.setTextFile(os.path.join(tmpdir, "missing.txt"))

    def testNoRequest(self) -> None:
        """ResponseContent without request has empty session"""
        rc = ResponseContent()
        dump = "".join(rc.dump())
        self.assertIn("key = sessionid", dump)
        self.assertIn("key = errorflag", dump)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
