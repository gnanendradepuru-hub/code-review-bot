from reviewbot.diff import commentable_lines, is_test_file, missing_tests, number_patch

PATCH = """@@ -1,3 +10,4 @@
 context
-removed
+added one
+added two
 tail"""


def test_commentable_lines():
    assert commentable_lines(PATCH) == {10, 11, 12, 13}


def test_number_patch_skips_numbering_removed():
    out = number_patch(PATCH).splitlines()
    assert out[1].strip().startswith("10 |")
    assert out[2].startswith("      | -removed")
    assert "12 | +added two" in out[4]


def test_is_test_file():
    assert is_test_file("tests/test_x.py")
    assert is_test_file("src/app.test.ts")
    assert not is_test_file("src/app.py")


def test_missing_tests():
    src = {"filename": "app/core.py", "status": "modified", "additions": 20}
    assert missing_tests([src]) == ["app/core.py"]
    assert missing_tests([src, {"filename": "tests/test_core.py", "status": "added"}]) == []
