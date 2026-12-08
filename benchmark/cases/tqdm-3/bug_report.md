# Failing test report: tqdm bug #3

A regression test that passes on the reference fixed version fails on the current snapshot.
The information below is everything that is known about the failure: the commands that
were run, the source of the failing test, and the captured output.

## Commands run

- `python -m pytest tqdm/tests/tests_tqdm.py::test_bool` -> FAILED (exit code 1, 2.4s)

## Failing test source

```python
# tqdm\tests\tests_tqdm.py:1711
def test_bool():
    """Test boolean cast"""

    def internal(our_file, disable):
        with trange(10, file=our_file, disable=disable) as t:
            assert t
        with trange(0, file=our_file, disable=disable) as t:
            assert not t

        def get_bool_for_tqdm(*args, **kwargs):
            kwargs['file'] = our_file
            kwargs['disable'] = disable
            with tqdm(*args, **kwargs) as t:
                return bool(t)

        assert get_bool_for_tqdm(total=10)
        assert not get_bool_for_tqdm(total=0)
        assert not get_bool_for_tqdm([])
        assert get_bool_for_tqdm([0])
        assert get_bool_for_tqdm((x for x in []))
        assert get_bool_for_tqdm((x for x in [1,2,3]))
        try:
            get_bool_for_tqdm()
        except TypeError:
            pass
        else:
            raise TypeError(
                "Expected tqdm() with neither total nor iterable to fail")

    # test with and without disable
    with closing(StringIO()) as our_file:
        internal(our_file, False)
        internal(our_file, True)
```

## Output of `python -m pytest tqdm/tests/tests_tqdm.py::test_bool`

```
============================= test session starts =============================
platform win32 -- Python 3.8.20, pytest-5.4.3, py-1.8.1, pluggy-0.13.1
rootdir: D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\tqdm-3
collected 1 item

tqdm\tests\tests_tqdm.py F                                               [100%]

================================== FAILURES ===================================
__________________________________ test_bool __________________________________

    @with_setup(pretest, posttest)
    def test_bool():
        """Test boolean cast"""
    
        def internal(our_file, disable):
            with trange(10, file=our_file, disable=disable) as t:
                assert t
            with trange(0, file=our_file, disable=disable) as t:
                assert not t
    
            def get_bool_for_tqdm(*args, **kwargs):
                kwargs['file'] = our_file
                kwargs['disable'] = disable
                with tqdm(*args, **kwargs) as t:
                    return bool(t)
    
            assert get_bool_for_tqdm(total=10)
            assert not get_bool_for_tqdm(total=0)
            assert not get_bool_for_tqdm([])
            assert get_bool_for_tqdm([0])
            assert get_bool_for_tqdm((x for x in []))
            assert get_bool_for_tqdm((x for x in [1,2,3]))
            try:
                get_bool_for_tqdm()
            except TypeError:
                pass
            else:
                raise TypeError(
                    "Expected tqdm() with neither total nor iterable to fail")
    
        # test with and without disable
        with closing(StringIO()) as our_file:
>           internal(our_file, False)

tqdm\tests\tests_tqdm.py:1742: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
tqdm\tests\tests_tqdm.py:1730: in internal
    assert get_bool_for_tqdm((x for x in []))
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

args = (<generator object test_bool.<locals>.internal.<locals>.<genexpr> at 0x0000026C5562A900>,)
kwargs = {'disable': False, 'file': <_io.StringIO object at 0x0000026C55620430>}
t = 0it [00:00, ?it/s]

    def get_bool_for_tqdm(*args, **kwargs):
        kwargs['file'] = our_file
        kwargs['disable'] = disable
        with tqdm(*args, **kwargs) as t:
>           return bool(t)
E           TypeError: 'NoneType' object cannot be interpreted as an integer

tqdm\tests\tests_tqdm.py:1724: TypeError
============================== warnings summary ===============================
D:\CUHK\Term3\IERG\Project\tracelens\benchmark\venvs\tqdm-3\lib\site-packages\nose\config.py:142
  D:\CUHK\Term3\IERG\Project\tracelens\benchmark\venvs\tqdm-3\lib\site-packages\nose\config.py:142: DeprecationWarning: invalid escape sequence \.
    """nose configuration.

D:\CUHK\Term3\IERG\Project\tracelens\benchmark\venvs\tqdm-3\lib\site-packages\nose\importer.py:12
  D:\CUHK\Term3\IERG\Project\tracelens\benchmark\venvs\tqdm-3\lib\site-packages\nose\importer.py:12: DeprecationWarning: the imp module is deprecated in favour of importlib; see the module's documentation for alternative uses
    from imp import find_module, load_module, acquire_lock, release_lock

-- Docs: https://docs.pytest.org/en/latest/warnings.html
=========================== short test summary info ===========================
FAILED tqdm/tests/tests_tqdm.py::test_bool - TypeError: 'NoneType' object can...
======================== 1 failed, 2 warnings in 1.27s ========================
```
