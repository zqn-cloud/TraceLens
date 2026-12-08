# Failing test report: youtube-dl bug #4

A regression test that passes on the reference fixed version fails on the current snapshot.
The information below is everything that is known about the failure: the commands that
were run, the source of the failing test, and the captured output.

## Commands run

- `python -m unittest -q test.test_jsinterp.TestJSInterpreter.test_call` -> FAILED (exit code 1, 3.08s)

## Failing test source

```python
# test\test_jsinterp.py:107
    def test_call(self):
        jsi = JSInterpreter('''
        function x() { return 2; }
        function y(a) { return x() + a; }
        function z() { return y(3); }
        ''')
        self.assertEqual(jsi.call_function('z'), 5)
```

## Output of `python -m unittest -q test.test_jsinterp.TestJSInterpreter.test_call`

```
D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-4\youtube_dl\extractor\douyutv.py:115: SyntaxWarning: "is not" with a literal. Did you mean "!="?
  if error_code is not 0:
D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-4\youtube_dl\extractor\pandatv.py:36: SyntaxWarning: "is not" with a literal. Did you mean "!="?
  if error_code is not 0:
======================================================================
ERROR: test_call (test.test_jsinterp.TestJSInterpreter)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-4\test\test_jsinterp.py", line 113, in test_call
    self.assertEqual(jsi.call_function('z'), 5)
  File "D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-4\youtube_dl\jsinterp.py", line 248, in call_function
    return f(args)
  File "D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-4\youtube_dl\jsinterp.py", line 254, in resf
    res, abort = self.interpret_statement(stmt, local_vars)
  File "D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-4\youtube_dl\jsinterp.py", line 55, in interpret_statement
    v = self.interpret_expression(expr, local_vars, allow_recursion)
  File "D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-4\youtube_dl\jsinterp.py", line 209, in interpret_expression
    return self._functions[fname](argvals)
  File "D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-4\youtube_dl\jsinterp.py", line 254, in resf
    res, abort = self.interpret_statement(stmt, local_vars)
  File "D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-4\youtube_dl\jsinterp.py", line 55, in interpret_statement
    v = self.interpret_expression(expr, local_vars, allow_recursion)
  File "D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-4\youtube_dl\jsinterp.py", line 188, in interpret_expression
    x, abort = self.interpret_statement(
  File "D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-4\youtube_dl\jsinterp.py", line 55, in interpret_statement
    v = self.interpret_expression(expr, local_vars, allow_recursion)
  File "D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-4\youtube_dl\jsinterp.py", line 211, in interpret_expression
    raise ExtractorError('Unsupported JS expression %r' % expr)
youtube_dl.utils.ExtractorError: Unsupported JS expression 'x()'; please report this issue on https://yt-dl.org/bug . Make sure you are using the latest version; see  https://yt-dl.org/update  on how to update. Be sure to call youtube-dl with the --verbose flag and include its complete output.

----------------------------------------------------------------------
Ran 1 test in 0.008s

FAILED (errors=1)
```
