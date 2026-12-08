# Failing test report: youtube-dl bug #5

A regression test that passes on the reference fixed version fails on the current snapshot.
The information below is everything that is known about the failure: the commands that
were run, the source of the failing test, and the captured output.

## Commands run

- `python -m unittest -q test.test_utils.TestUtil.test_unified_timestamps` -> FAILED (exit code 1, 2.43s)

## Failing test source

```python
# test\test_utils.py:293
    def test_unified_timestamps(self):
        self.assertEqual(unified_timestamp('December 21, 2010'), 1292889600)
        self.assertEqual(unified_timestamp('8/7/2009'), 1247011200)
        self.assertEqual(unified_timestamp('Dec 14, 2012'), 1355443200)
        self.assertEqual(unified_timestamp('2012/10/11 01:56:38 +0000'), 1349920598)
        self.assertEqual(unified_timestamp('1968 12 10'), -33436800)
        self.assertEqual(unified_timestamp('1968-12-10'), -33436800)
        self.assertEqual(unified_timestamp('28/01/2014 21:00:00 +0100'), 1390939200)
        self.assertEqual(
            unified_timestamp('11/26/2014 11:30:00 AM PST', day_first=False),
            1417001400)
        self.assertEqual(
            unified_timestamp('2/2/2015 6:47:40 PM', day_first=False),
            1422902860)
        self.assertEqual(unified_timestamp('Feb 14th 2016 5:45PM'), 1455471900)
        self.assertEqual(unified_timestamp('25-09-2014'), 1411603200)
        self.assertEqual(unified_timestamp('27.02.2016 17:30'), 1456594200)
        self.assertEqual(unified_timestamp('UNKNOWN DATE FORMAT'), None)
        self.assertEqual(unified_timestamp('May 16, 2016 11:15 PM'), 1463440500)
```

## Output of `python -m unittest -q test.test_utils.TestUtil.test_unified_timestamps`

```
D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-5\youtube_dl\extractor\douyutv.py:104: SyntaxWarning: "is not" with a literal. Did you mean "!="?
  if error_code is not 0:
======================================================================
ERROR: test_unified_timestamps (test.test_utils.TestUtil)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-5\test\test_utils.py", line 311, in test_unified_timestamps
    self.assertEqual(unified_timestamp('May 16, 2016 11:15 PM'), 1463440500)
  File "D:\CUHK\Term3\IERG\Project\tracelens\benchmark\workspaces\youtube-dl-5\youtube_dl\utils.py", line 1118, in unified_timestamp
    return calendar.timegm(timetuple.timetuple())
AttributeError: 'tuple' object has no attribute 'timetuple'

----------------------------------------------------------------------
Ran 1 test in 0.026s

FAILED (errors=1)
```
