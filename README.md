# Python-Code-Quality-Analyzer-Team-Project-

CodeGuard is a Python-based static code-quality analysis prototype. It reads a Python source file, measures things like line length, function size, documentation, nesting and duplication, and turns the results into a quality score with recommendations.

Built by **TEAM F** for the Python Study Group case study project (Gift II).

## Team

- Chimamaka Daniel
- Dolapo Olatunji
- Emmanuel Babatomiwa Owoyele

## Problem statement

A company receives Python scripts from developers, interns, students and freelancers. Some of them are hard to read. They have very long lines, unclear names, repeated code, deeply nested conditions or functions that run too long. Right now senior engineers check each file by hand, and that takes time and costs money.

We built a first prototype that inspects a Python file and reports on its quality, so reviewers know where to look first.

## Business context

Poorly maintained code slows development, makes bugs harder to find and adds maintenance work. Over time it turns into technical debt. A team of 20 developers can add hundreds or thousands of lines every week, and waiting for a senior engineer to read all of it doesn't scale.

Static analysis looks at source code without running it. Professional tools such as SonarQube do this at a large scale. Ours is a small educational version of the same idea: turn source code into measurements that help someone make a decision.

## Objectives

- Read a Python file and treat its lines as data
- Measure code-quality indicators such as line count, line length, function length and nesting
- Find issues: unclear names, duplicate lines, missing docstrings and risky patterns
- Calculate a quality score out of 100 and give a rating
- Recommend what to fix
- Let the user pick any file or folder without editing the code

## Features

- Creates three sample files (good, average and poor code) from the notebook
- Reads any `.py` file entered by the user and handles a missing file
- Counts total, blank, comment and code lines
- Flags lines longer than 79 characters and reports their line numbers
- Counts functions and measures the length of each one
- Flags unclear variable names (`x`, `y`, `z`, `a`, `b`, `c`, `tmp`, `foo`, `bar`)
- Finds duplicate lines
- Measures the maximum nesting depth
- Finds functions with no docstring
- Flags `eval(` and `exec(` for manual review, with line numbers
- Counts `try` and `except` blocks
- Calculates a score, a rating and a list of recommendations
- Keeps asking for files until the user types `exit` or answers no
- Scans a whole folder and compares the files with a table, an average, a best file and a worst file

## Methodology

We didn't use a conventional table of data. Python source files are the data. A file is read line by line, and each line is something we can inspect, count or compare.

The flow is:

```
Python file -> read lines -> loops and conditions -> metrics -> score -> recommendations -> report
```

We built the analyzer one check at a time. Each check began as its own small loop in the notebook, and we ran it on the sample files before moving to the next. After that we put all the checks together in one function, `analyze_file()`, which prints the full report. A second function, `analyze_folder()`, scans a folder and prints a comparison table.

The three sample files stand for three quality levels:

| File | Expected quality |
|---|---|
| `good_code.py` | High |
| `average_code.py` | Medium |
| `poor_code.py` | Low |

## How each check works

| Check | Rule |
|---|---|
| Blank lines | A line that is empty after `strip()` |
| Comment lines | A line that starts with `#` |
| Code lines | Total lines minus blank lines minus comment lines |
| Long lines | A line longer than 79 characters |
| Functions | A line that starts with `def ` |
| Function length | Lines counted from one `def` to the next |
| Unclear names | The name on the left of `=` matches the list of bad names |
| Duplicate lines | A non-blank line that has already appeared in the file |
| Nesting depth | Leading spaces divided by 4, taking the highest value |
| Missing docstrings | The line after `def` doesn't start with `"""` or `'''` |
| Risky patterns | A line containing `eval(` or `exec(` |
| Error handling | Lines starting with `try:` and `except` are counted |

## Scoring system

The score starts at 100, and points come off for each problem:

| Problem | Points lost |
|---|---|
| Unclear variable name | 3 each |
| Long line | 2 each |
| Function longer than 30 lines | 5 each |
| Nesting deeper than 3 | 6 for each level above 3 |
| Missing docstring | 2 each |
| Duplicate line | 3 each |
| Risky pattern | 5 each |

The score is kept between 0 and 100.

| Score | Rating |
|---|---|
| 90 to 100 | Excellent |
| 80 to 89 | Good |
| 70 to 79 | Fair |
| 60 to 69 | Needs Improvement |
| Below 60 | Poor |

These points and thresholds are our own choices for this project. They aren't an industry standard.

## Technologies

- Python 3
- Jupyter Notebook
- Git and GitHub

## How to run

1. Open `Code_quality_analyzer.ipynb` in Jupyter Notebook.
2. Create a folder called `sample_code` next to the notebook. The first cells save the sample files there.
3. Run the cells from top to bottom.
4. In the last interactive cell, type a file path such as `sample_code/poor_code.py`.
5. Type `exit` to quit, or answer `yes` to analyze another file.
6. To compare every file in a folder, run `analyze_folder("sample_code")`.

## Results

| File | Score | Rating |
|---|---|---|
| `good_code.py` | 100 | Excellent |
| `average_code.py` | 96 | Excellent |
| `poor_code.py` | 64 | Needs Improvement |

What the analyzer found:

- `good_code.py` had no issues.
- `average_code.py` had two functions without docstrings.
- `poor_code.py` had one long line (105 characters, on line 21), the unclear names `x`, `y` and `z`, three duplicate lines, a nesting depth of 5, and two functions without docstrings.

## Screen shots
<img width="884" height="446" alt="Screenshot 2026-12-08 011758" src="https://github.com/user-attachments/assets/705f2b07-9cb5-4108-ae10-654b64ae2f4a" />
<img width="899" height="469" alt="Screenshot 2026-12-08 011716" src="https://github.com/user-attachments/assets/3375b8fe-a5bc-4baa-91a7-74302c89519b" />
<img width="903" height="384" alt="Screenshot 2026-12-08 011654" src="https://github.com/user-attachments/assets/8c398b5e-2ff1-4781-80b4-bd0bfc413eee" />


Example output for `poor_code.py`:

```
==================================================
 CODE QUALITY ANALYZER
==================================================
File: sample_code/poor_code.py
--------------------------------------------------
SUMMARY
--------------------------------------------------
Total Lines: 21
Code Lines: 18
Blank Lines: 3
Comment Lines: 0
Functions: 2
Long Lines: 1 -> at lines [21]
Unclear Variable Names: ['x', 'y', 'z']
Duplicate Lines: ['print(z)', 'print(z)', 'result = result']
Max Nesting Depth: 5
Missing Docstrings: ['calculate', 'process']
--------------------------------------------------
QUALITY SCORE
--------------------------------------------------
Score: 64 /100
Rating: NEEDS IMPROVEMENT
--------------------------------------------------
RECOMMENDATIONS
--------------------------------------------------
1. Reduce excessive nesting.
2. Replace unclear variable names.
3. Add documentation to important functions.
4. Review and remove repeated code.
5. Refactor long lines for readability.
==================================================
```

The folder comparison for `sample_code` gave an average score of 93.3. The best file was `average_code.py` (100) and the worst was `poor_code.py` (80). These numbers are different from the single-file scores because the folder scan only runs three checks (see Limitations).

Screenshots of the program running are in the `screenshots` folder.

## Limitations

This project is an educational prototype designed to demonstrate automated code-quality measurement using Python. Its rules are intentionally simplified and should not be treated as a substitute for professional static-analysis, security-analysis, testing, or code-review tools.

Here is what it can't do yet:

- It reads code as text and doesn't understand Python. It can't tell whether a name is unclear in context, and it won't notice a syntax error.
- It doesn't sort issues into severity levels (Low, Medium, High, Critical).
- The folder scan uses only three checks (long lines, unclear names and duplicates), so it scores files differently from the full report. `poor_code.py` gets 80 in the folder scan and 64 in the single-file report.
- Nesting depth comes from indentation, so the body of a function counts as one level.
- Function length runs to the next `def`, so code after the last function in a file is counted as part of it.
- Unclear names are only checked on the left side of `=`, so function parameters are missed.
- The `eval(` and `exec(` check is a plain text search. It can match comments and names such as `literal_eval(`.
- Duplicate detection finds exact repeats only.
- Only a missing file is handled. An empty file, a file that isn't `.py` and a folder path typed into the single-file prompt aren't handled yet.
- The line length limit is fixed at 79.
- `try` and `except` blocks are counted but not scored.
- The score hasn't been compared with real bug data. It's a signal, not proof that code is good or bad.

## Future improvements

- Add severity levels and group the issues by them
- Use one shared analysis for both the single-file report and the folder scan, so scores match
- Handle empty files, unsupported files and folder paths
- Check function parameters as well as variables
- Use Python's `ast` module to find functions, names and nesting more reliably
- Make the line length limit and the score weights adjustable
- Save each report to a file

## Project structure

```
python-code-quality-analyzer/
├── README.md
├── Code_quality_analyzer.ipynb
├── sample_code/
│   ├── good_code.py
│   ├── average_code.py
│   └── poor_code.py
└── screenshots/
    ├── program_running.png
    └── quality_report.png

## Acknowledgements

Thanks to Coach Timothy and the Python Study Group for the case study and the guidance.
