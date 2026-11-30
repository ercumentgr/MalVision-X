"""Isolate test artifacts from the local installation."""
import os
import tempfile

_TEST_DATA = tempfile.TemporaryDirectory(prefix="malvision-test-")
os.environ["MALVISION_DATA"] = _TEST_DATA.name
