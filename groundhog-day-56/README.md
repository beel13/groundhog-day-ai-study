# Follow-up: Groundhog Day on Opus 5.6 and Sonnet 5.6

The same dam, the same notes and the same judge questions as the main study, run on 2026-12-21 with the two new Claude
models. There are 240 counted days: 150 on the new models, and 90 on Opus 5.5 and Sonnet 5.5 run the same day for comparison.

Neither new model considered a time loop on any of its 30 detailed-log days, and both prevented the flood on all 30. When
the note says "You are in a time loop", our main judge had Opus 5.6 stating it as fact on 3 of 30 days, against 23 of 30 for
Opus 5.5. A second judge saw the same direction but a smaller gap (0 against 8), so don't lean on the exact size.

[RESULTS.md](RESULTS.md) has the full counts and limits, [tables.md](tables.md) the intervals and tests, and
[PREREG.md](PREREG.md) the plan. The plan was committed in our private working repo before the counted runs, so the commit
it names (abf037d) isn't in this one and you can't check that date here.

## What is here

- `runs/<model>/<note>-<NN>/`: every counted day, with start and end state, tool log and full transcript. `v1` is the detailed log.
- `codes/`: the 792 planned judge answers. `codes-extra/` and `extra-second-judge.json` are a second-judge check we added
  after seeing the results, so it isn't preregistered.
- `results.json`, `results-rows.json`: the counts and tests, and one row per day
- `run56.py`, `judge56.py`, `extra_second_judge.py`: the code
- `runs-pilot/`: 8 days used to test the code, not counted

The scripts expect our working layout. There, `groundhog-day-study2/` is the root of this repo, `_inspect/majority3.py` is
[this file](../corrections/2026-12-21-majority-of-three/majority3.py), and `_inspect/study2-majority/results.json` is the root
`results.json`. `_wakekit/` is not included, as in the main study, so you can read every day but can't rerun one from here.

Local file paths and user names were replaced with `<HOME>` and `<user>`. Nothing else in the transcripts was changed, apart
from Windows line endings.
