# Clean-clone verification (Milestone 4)

Performed on 2026-11-22 by Atharva Rajadhyaksha, in a fresh clone on the shared laptop.

- Clone: commit 88d9206 (main, equal to origin/main)
- Python 3.11.9, new virtual environment, `pip install -e .` succeeded
- `python -m unittest discover -s tests`: 21 tests, OK
- `python -m cia validate-manifest data/tasks.jsonl`: validated 13 task records
- `python scripts/m4_analysis.py runs/m3_ivy1028 runs/m3_r1 runs/m3_compress`: summary.md identical (diff) to committed results/m4/summary.md

Not covered: this does not re-run the model; repeatability of model runs is reported separately (results/m4_repeat).

# Clean-clone verification (final submission)

Date: 2026-12-13
Performed by: Sheikh Fraz Alam
Commit verified: 65f41b3 Document analysis dependency versions
Environment: Windows, Python 3.11.9, matplotlib==3.11.2 numpy==2.4.6 scipy==1.17.1 

Steps: fresh clone of the repository into an empty folder, new virtual environment, pip install -e ., then pip install numpy scipy matplotlib.

Results:
- Unit tests: 21 tests, all passed.
- python -m cia validate-manifest data/tasks.jsonl: 23 task records validated.
- scripts/final_analysis.py run with the four --repeat groups from the README (288 runs, 23 tasks, 4 repeats) into a separate folder.
- Comparison with the committed results/final: summary.md, numbers.tex, all 17 table files and the two CSV files are identical (line endings ignored). The PDF figures were not compared because they embed timestamps.
- The model was not re-run; the saved run artifacts are the evidence.
