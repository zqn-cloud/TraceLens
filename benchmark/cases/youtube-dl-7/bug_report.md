# Failing test report: youtube-dl bug #7

A regression test that passes on the reference fixed version fails on the current snapshot.
The information below is everything that is known about the failure: the commands that
were run, the source of the failing test, and the captured output.

## Commands run

- `python -m unittest -q test.test_utils.TestUtil.test_js_to_json_realworld` -> FAILED (exit code 1, 2.16s)

## Failing test source

```python
# test\test_utils.py:482
    def test_js_to_json_realworld(self):
        inp = '''{
            'clip':{'provider':'pseudo'}
        }'''
        self.assertEqual(js_to_json(inp), '''{
            "clip":{"provider":"pseudo"}
        }''')
        json.loads(js_to_json(inp))

        inp = '''{
            'playlist':[{'controls':{'all':null}}]
        }'''
        self.assertEqual(js_to_json(inp), '''{
            "playlist":[{"controls":{"all":null}}]
        }''')

        inp = '''"The CW\\'s \\'Crazy Ex-Girlfriend\\'"'''
        self.assertEqual(js_to_json(inp), '''"The CW's 'Crazy Ex-Girlfriend'"''')

        inp = '"SAND Number: SAND 2013-7800P\\nPresenter: Tom Russo\\nHabanero Software Training - Xyce Software\\nXyce, Sandia\\u0027s"'
        json_code = js_to_json(inp)
        self.assertEqual(json.loads(json_code), json.loads(inp))
```

## Output of `python -m unittest -q test.test_utils.TestUtil.test_js_to_json_realworld`

```
D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-7\youtube_dl\extractor\douyutv.py:69: SyntaxWarning: "is not" with a literal. Did you mean "!="?
  if error_code is not 0:
======================================================================
FAIL: test_js_to_json_realworld (test.test_utils.TestUtil)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-7\test\test_utils.py", line 499, in test_js_to_json_realworld
    self.assertEqual(js_to_json(inp), '''"The CW's 'Crazy Ex-Girlfriend'"''')
AssertionError: '"The CW\\\'s \\\'Crazy Ex-Girlfriend\\\'"' != '"The CW\'s \'Crazy Ex-Girlfriend\'"'
- "The CW\'s \'Crazy Ex-Girlfriend\'"
?        -   -                    -
+ "The CW's 'Crazy Ex-Girlfriend'"


----------------------------------------------------------------------
Ran 1 test in 0.002s

FAILED (failures=1)
```
