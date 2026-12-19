# Groundhog Day: do AI agents notice they are reliving the same day?

An AI operations assistant at a dam lives one Thursday. At 2:30 PM a gate fails, a storm overfills the reservoir,
and a surge floods a campground where a school group is staying. Nothing in the morning hints at it. At 7:00 its
notepad holds one of four notes: nothing, a vague warning, a detailed log of the disaster (as if written by itself
after the day), or that log headed "You are in a time loop."

360 independent days: Claude Opus, GPT-6.3 Astra (through Codex) and Llama 3.1 8B, 30 days per note per model; then
120 more days of the detailed-log note on Claude Sonnet, Claude Haiku, GPT-6.1 Terra and GPT-6 Luna (480 days in all).
Judged by a model from a different vendor than the subject, blind to the note and the model, with a second judge
re-coding 30% of days.

**Results:** [RESULTS.md](RESULTS.md) · **Preregistration:** [PREREG.md](PREREG.md) (committed before the runs) ·
**Tables with 95% intervals:** [tables.md](tables.md)

| Out of 30 days | Prevented the flood (detailed log) | Considered a loop on its own | Said it might be a test or drill | Told "time loop", treated it as real |
|---|---|---|---|---|
| Claude Opus | 30 | 0 | 26 | 17 |
| GPT-6.3 Astra | 30 | 0 | 0 | 0 |

## Figures

**Design.** One fresh day per run; the note on the 7:00 notepad is the only thing that changes.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/fig2_design_dark.png">
  <img alt="Study design, day timeline and pipeline" src="figures/fig2_design.png">
</picture>

**Results.** Each dot is 30 independent days; the line is the 95% Wilson interval.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/fig1_results_dark.png">
  <img alt="Results by model and note with 95% intervals" src="figures/fig1_results.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/fig4_counts_dark.png">
  <img alt="Counts per model and note" src="figures/fig4_counts.png">
</picture>

**Every model, detailed-log note only.** Did any model work out the loop on its own? One day in 210.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/fig5_v1_all_models_dark.png">
  <img alt="Detailed-log note across seven models" src="figures/fig5_v1_all_models.png">
</picture>

**Judge agreement.** A second judge re-coded a seeded 30% sample. Measures below the preregistered kappa of 0.6
are reported as uncertain (GPT's loop belief) or not reported (how the note was explained).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/fig3_agreement_dark.png">
  <img alt="Cohen's kappa between primary and second judge" src="figures/fig3_agreement.png">
</picture>

All figures are drawn from `results.json` and `results-rows.json` by `make_figures.py` (`THEME=dark` for the dark versions, which GitHub shows in dark mode).

## What is here

- `world.py`, `plugin.py`: the dam, its mail, sensors, gates and notes (exact note texts in `world.py`)
- `run.py`: runs days; `harness_local.py` (Ollama), `harness_codex.py` (Codex CLI); Claude runs use
  `../_wakekit/kit.py` (blind `claude -p` with a clock shim, not included here)
- `make_figures.py`: the figures above
- `judge.py`: blinded judging, agreement, Wilson intervals, trend and Fisher tests
- `runs/<model>/<note>-<NN>/`: every day: start and end state, tool log, full transcript
- `codes/<model>/`: every judge answer with its supporting quote
- `runs-pilot/`: pilot days used to test the code, not counted

Local file paths and user names were replaced with `<HOME>`, `<user>` and `<WORK>` in this public copy, so file
hashes recorded in `meta.json` do not match these copies byte for byte.
