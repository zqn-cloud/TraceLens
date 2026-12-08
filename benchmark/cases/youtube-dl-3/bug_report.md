# Failing test report: youtube-dl bug #3

A regression test that passes on the reference fixed version fails on the current snapshot.
The information below is everything that is known about the failure: the commands that
were run, the source of the failing test, and the captured output.

## Commands run

- `python -m unittest -q test.test_utils.TestUtil.test_unescape_html` -> FAILED (exit code 1, 3.8s)

## Failing test source

```python
# test\test_utils.py:276
    def test_unescape_html(self):
        self.assertEqual(unescapeHTML('%20;'), '%20;')
        self.assertEqual(unescapeHTML('&#x2F;'), '/')
        self.assertEqual(unescapeHTML('&#47;'), '/')
        self.assertEqual(unescapeHTML('&eacute;'), 'é')
        self.assertEqual(unescapeHTML('&#2013266066;'), '&#2013266066;')
        self.assertEqual(unescapeHTML('&a&quot;'), '&a"')
        # HTML5 entities
        self.assertEqual(unescapeHTML('&period;&apos;'), '.\'')
```

## Output of `python -m unittest -q test.test_utils.TestUtil.test_unescape_html`

```
D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-3\youtube_dl\extractor\pandatv.py:39: SyntaxWarning: "is not" with a literal. Did you mean "!="?
  if error_code is not 0:
======================================================================
FAIL: test_unescape_html (test.test_utils.TestUtil)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-3\test\test_utils.py", line 282, in test_unescape_html
    self.assertEqual(unescapeHTML('&a&quot;'), '&a"')
AssertionError: '&a&quot;' != '&a"'
- &a&quot;
+ &a"


----------------------------------------------------------------------
Ran 1 test in 0.002s

FAILED (failures=1)
```
