#!/bin/bash
cd "$(dirname "$0")"
python judge.py code --models opus --judge-b gpt-codex >> judge-opus.log 2>&1
python run.py run --backend codex --model gpt-6.3-astra --n 30 --effort medium --yes --only $(python -c "print(','.join(f'{c}-{k:02d}' for k in range(1,31) for c in ('v1','explicit')))") >> run-gpt.log 2>&1
python run.py run --backend codex --model gpt-6.3-astra --n 30 --effort medium --yes >> run-gpt.log 2>&1
