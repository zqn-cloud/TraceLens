# Failing test report: thefuck bug #10

A regression test that passes on the reference fixed version fails on the current snapshot.
The information below is everything that is known about the failure: the commands that
were run, the source of the failing test, and the captured output.

## Commands run

- `pytest tests/rules/test_man.py::test_get_new_command` -> FAILED (exit code 1, 2.45s)

## Failing test source

```python
# tests\rules\test_man.py:34
def test_get_new_command(command, new_command):
    assert get_new_command(command) == new_command
```

## Output of `pytest tests/rules/test_man.py::test_get_new_command`

```
============================= test session starts =============================
platform win32 -- Python 3.8.20, pytest-3.10.1, py-1.11.0, pluggy-0.13.1
rootdir: D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\thefuck-10, inifile:
plugins: mock-3.1.0
collected 8 items

tests\rules\test_man.py FF......                                         [100%]

================================== FAILURES ===================================
_________________ test_get_new_command[command0-new_command0] _________________

command = Command(script=man read, stdout=, stderr=)
new_command = ['man 3 read', 'man 2 read', 'read --help']

    @pytest.mark.parametrize('command, new_command', [
        (Command('man read'), ['man 3 read', 'man 2 read', 'read --help']),
        (Command('man missing', stderr="No manual entry for missing\n"), ['missing --help']),
        (Command('man 2 read'), 'man 3 read'),
        (Command('man 3 read'), 'man 2 read'),
        (Command('man -s2 read'), 'man -s3 read'),
        (Command('man -s3 read'), 'man -s2 read'),
        (Command('man -s 2 read'), 'man -s 3 read'),
        (Command('man -s 3 read'), 'man -s 2 read')])
    def test_get_new_command(command, new_command):
>       assert get_new_command(command) == new_command
E       AssertionError: assert ['read --help... 'man 2 read'] == ['man 3 read',...'read --help']
E         At index 0 diff: 'read --help' != 'man 3 read'
E         Use -v to get the full diff

tests\rules\test_man.py:35: AssertionError
_________________ test_get_new_command[command1-new_command1] _________________

command = Command(script=man missing, stdout=, stderr=No manual entry for missing
)
new_command = ['missing --help']

    @pytest.mark.parametrize('command, new_command', [
        (Command('man read'), ['man 3 read', 'man 2 read', 'read --help']),
        (Command('man missing', stderr="No manual entry for missing\n"), ['missing --help']),
        (Command('man 2 read'), 'man 3 read'),
        (Command('man 3 read'), 'man 2 read'),
        (Command('man -s2 read'), 'man -s3 read'),
        (Command('man -s3 read'), 'man -s2 read'),
        (Command('man -s 2 read'), 'man -s 3 read'),
        (Command('man -s 3 read'), 'man -s 2 read')])
    def test_get_new_command(command, new_command):
>       assert get_new_command(command) == new_command
E       AssertionError: assert ['missing --h...an 2 missing'] == ['missing --help']
E         Left contains more items, first extra item: 'man 3 missing'
E         Use -v to get the full diff

tests\rules\test_man.py:35: AssertionError
===================== 2 failed, 6 passed in 0.23 seconds ======================
```
