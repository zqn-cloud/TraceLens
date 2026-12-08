# Failing test report: PySnooper bug #1

A regression test that passes on the reference fixed version fails on the current snapshot.
The information below is everything that is known about the failure: the commands that
were run, the source of the failing test, and the captured output.

## Commands run

- `pytest -q -s tests/test_chinese.py::test_chinese` -> FAILED (exit code 1, 1.98s)

## Failing test source

```python
# tests\test_chinese.py:24
def test_chinese():
    with temp_file_tools.create_temp_folder(prefix='pysnooper') as folder:
        path = folder / 'foo.log'
        @pysnooper.snoop(path)
        def foo():
            a = 1
            x = '失败'
            return 7

        foo()
        with path.open(encoding='utf-8') as file:
            output = file.read()
        assert_output(
            output,
            (
                CallEntry(),
                LineEntry(),
                VariableEntry('a'),
                LineEntry(u"x = '失败'"),
                VariableEntry(u'x', (u"'失败'" if pycompat.PY3 else None)),
                LineEntry(),
                ReturnEntry(),
                ReturnValueEntry('7')
            ),
        )
```

## Output of `pytest -q -s tests/test_chinese.py::test_chinese`

```
F
================================== FAILURES ===================================
________________________________ test_chinese _________________________________

    def test_chinese():
        with temp_file_tools.create_temp_folder(prefix='pysnooper') as folder:
            path = folder / 'foo.log'
            @pysnooper.snoop(path)
            def foo():
                a = 1
                x = '失败'
                return 7
    
            foo()
            with path.open(encoding='utf-8') as file:
>               output = file.read()

tests\test_chinese.py:35: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = <encodings.utf_8.IncrementalDecoder object at 0x000001C49E4C2520>
input = b"19:42:55.582717 call        28         def foo():\r\n19:42:55.586715 line        29             a = 1\r\nNew var:......52 line        31             return 7\r\n19:42:55.599852 return      31             return 7\r\nReturn value:.. 7\r\n"
final = True

    def decode(self, input, final=False):
        # decode input (taking the buffer into account)
        data = self.buffer + input
>       (result, consumed) = self._buffer_decode(data, self.errors, final)
E       UnicodeDecodeError: 'utf-8' codec can't decode byte 0xb0 in position 174: invalid start byte

C:\Users\HUAWEI\AppData\Roaming\uv\python\cpython-3.8-windows-x86_64-none\lib\codecs.py:322: UnicodeDecodeError
============================== warnings summary ===============================
pysnooper\variables.py:3
pysnooper\variables.py:3
  D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\pysnooper-1\pysnooper\variables.py:3: DeprecationWarning: Using or importing the ABCs from 'collections' instead of from 'collections.abc' is deprecated since Python 3.3, and in 3.10 it will stop working
    from collections import Mapping, Sequence

-- Docs: https://docs.pytest.org/en/latest/warnings.html
=========================== short test summary info ===========================
FAILED tests/test_chinese.py::test_chinese - UnicodeDecodeError: 'utf-8' code...
1 failed, 2 warnings in 0.51s
```
