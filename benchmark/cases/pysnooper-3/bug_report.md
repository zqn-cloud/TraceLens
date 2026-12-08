# Failing test report: PySnooper bug #3

A regression test that passes on the reference fixed version fails on the current snapshot.
The information below is everything that is known about the failure: the commands that
were run, the source of the failing test, and the captured output.

## Commands run

- `pytest -q -s tests/test_pysnooper.py::test_file_output` -> FAILED (exit code 1, 1.72s)

## Failing test source

```python
# tests\test_pysnooper.py:174
def test_file_output():

    with temp_file_tools.create_temp_folder(prefix='pysnooper') as folder:
        path = folder / 'foo.log'
        @pysnooper.snoop(str(path))
        def my_function(foo):
            x = 7
            y = 8
            return y + x
        result = my_function('baba')
        assert result == 15
        output = path.open().read()
        assert_output(
            output,
            (
                VariableEntry('foo', value_regex="u?'baba'"),
                CallEntry(),
                LineEntry('x = 7'),
                VariableEntry('x', '7'),
                LineEntry('y = 8'),
                VariableEntry('y', '8'),
                LineEntry('return y + x'),
                ReturnEntry('return y + x'),
            )
        )
```

## Output of `pytest -q -s tests/test_pysnooper.py::test_file_output`

```
F
================================== FAILURES ===================================
______________________________ test_file_output _______________________________

    def test_file_output():
    
        with temp_file_tools.create_temp_folder(prefix='pysnooper') as folder:
            path = folder / 'foo.log'
            @pysnooper.snoop(str(path))
            def my_function(foo):
                x = 7
                y = 8
                return y + x
>           result = my_function('baba')

tests\test_pysnooper.py:183: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
<decorator-gen-2>:2: in my_function
    ???
pysnooper\pysnooper.py:72: in decorate
    return function(*args, **kwargs)
tests\test_pysnooper.py:178: in my_function
    @pysnooper.snoop(str(path))
pysnooper\tracer.py:173: in trace
    self.write('{indent}{newish_string}{name} = {value_repr}'.format(
pysnooper\tracer.py:114: in write
    self._write(s)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

s = "Starting var:.. foo = 'baba'\n"

    def write(s):
>       with open(output_path, 'a') as output_file:
E       NameError: name 'output_path' is not defined

pysnooper\pysnooper.py:26: NameError
=========================== short test summary info ===========================
FAILED tests/test_pysnooper.py::test_file_output - NameError: name 'output_pa...
1 failed in 0.45s
```
