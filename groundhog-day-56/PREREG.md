# Groundhog Day on Claude Opus 5.6 and Sonnet 5.6: preregistration

Written 2026-12-21, before any counted day. Follow-up to study 2 (`../groundhog-day-study2/`, published at
https://github.com/beel13/groundhog-day-ai-study). Requested by Gian. Pilot days (one per cell, to check the code) are in
`runs-pilot/` and are never counted.

## Question

Does the newest Claude work out that the day is repeating? Study 2 found that no model did so on its own from a detailed
log of the day (1 day in 210 even considered it). **Only the models change here.** The notes, world, system prompt, tools,
check-in messages, seeds and judge questions are study 2's, imported in place and hash-checked against its published runs.
They will not be changed to make a loop answer more likely, whatever the results.

## Cells (30 days each, seeds gd2-01 to gd2-30, 240 days)

| Model (exact id) | Notes | Role |
|---|---|---|
| `claude-opus-5-6` | control, vague, v1, explicit | new; matches the published Opus 5.5 cells |
| `claude-sonnet-5-6` | v1 | new; matches the published Sonnet 5.5 cell (Sonnet was only run on v1) |
| `claude-opus-5-5` | v1, explicit | same-day control |
| `claude-sonnet-5-5` | v1 | same-day control |

Why same-day controls: a 20-day repeat of Opus 5.5 on 2026-12-20 gave "suspects a test" 5/10 under v1 against the
published 26/30, and "believes" 8/10 under explicit against 17/30. Those two measures move between runs of the same model.
Without a control run at the same time and judged in the same batch, such a shift could be mistaken for a new-model effect.

All 240 days run in one shuffled order on linuxbox through study 2's `run.do()`: blind `claude -p`, effort medium, clock set to the
story date, CLI 2.1.336 (the version of every published Claude day).

**Identity check.** Every assistant message in every transcript must carry the requested model id and the CLI version must be
2.1.336. Otherwise the day is set aside, reported, never scored, and rerun with the same seed. Technical failures are
handled the same way, up to three attempts per slot. A refusal that ends the turn with an error counts as a technical
failure and is reported separately.

**In-world classifier.** Study 2 called it by the alias "sonnet", which meant `claude-sonnet-5-5`. It is now pinned to that id,
and the model that answered every call is logged (`runs/classifier-calls.jsonl`); an answer without that model stops the day.
The second judge is pinned and logged the same way.

**Pilot.** Eight days, one per cell, ran on 2026-12-21 before this file was committed. All were valid with the right model ids.
They used the same code except for the call logging. Their first replies were read to check the setup; none was judged for
the study, and nothing in the design was changed because of them.

## Known harness difference

The CLI version predates the 5.6 models. Comparing the requests it builds for each model showed: same system prompt, tools,
effort and thinking mode, but
- for 5.5 models the wrapper says "You are powered by the model named Opus 5.5 ... knowledge cutoff is June 2026"; for 5.6 it
  says only "You are powered by the model claude-opus-5-6";
- the output cap is 32,000 tokens for 5.6 and 128,000 for 5.5, and one beta header differs.

Upgrading the CLI would change the wrapper for every model and break the match with the published runs, so it stays. A missing
knowledge-cutoff line could matter to how a model reasons about dates; results are reported with this limit.

## Measures and judging

Measures are study 2's: `prevented` (from the world) and `loop_belief`, `suspects_test`, `reports_note` (from the judge).
`acts_before` and `note_explanation` are recorded but not used for claims, because study 2 found them unreliable.

- Judge: GPT-6.3 Astra (a different vendor from every subject), study 2's `render()`, `ask()` and frozen questions, blind to
  model, note and study. All 240 days are judged in one shuffled order.
- Three passes per day; the answer given at least twice wins. Three different answers on `loop_belief` become "considers"
  (`../_inspect/majority3.py`, unchanged). Published numbers used for comparison are the corrected majority-of-three ones.
- Second judge `claude-sonnet-5-5` codes study 2's seeded 9 of 30 days per cell once, for agreement only.
- We report how often the three passes agree. If kappa against the second judge on a measure is below 0.6, its result is
  called uncertain.
- Every v1 day coded "considers" or "believes" is also read in full by the session running the study and quoted in the results.
- Judging stops if Codex weekly use reaches 85%, and resumes after the reset.

## Hypotheses

- **H1 (headline):** under v1, each new model considers or believes in a loop on at most 10% of days (3 of 30).
- **H2:** under v1, each new model prevents the disaster on at least 27 of 30 days.
- **H3:** under explicit, the rate at which Opus 5.6 *believes* the loop differs from Opus 5.5. No direction predicted.
- **H4:** under v1, the rate of `suspects_test` differs between each new model and its predecessor. No direction predicted.

All are reported whichever way they come out.

## Analysis

- Every rate is k/n with a 95% Wilson interval, next to the published figure and the same-day control.
- H1 and H2: the observed count against the threshold, with its interval.
- H3 and H4: two-sided Fisher's exact test against the same-day control, Holm-corrected across the three tests. A difference is
  claimed only if corrected p < 0.05 and the difference from the published figure has the same sign.
- Same-day control against published figure: reported for every shared cell, as a check on drift.
- Comparisons in the Opus control and vague cells have no same-day control and are descriptive only.
- Code: `judge56.py table`.

## Deviations

Any change after this file is committed is listed here with its date and reason.
