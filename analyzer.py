"""
CodeGuard - Python Code Quality Analyzer
========================================

An educational prototype that reads a Python source file line by line,
measures simple code-quality indicators, groups the findings by severity,
calculates a quality score out of 100 and recommends improvements.

It can analyze a single file or every .py file in a folder.

This project is an educational prototype designed to demonstrate automated
code-quality measurement using Python. Its rules are intentionally
simplified and should not be treated as a substitute for professional
static-analysis, security-analysis, testing, or code-review tools.
"""

import os
import textwrap

# ======================================================================
# SETTINGS AND RULES
# All thresholds live here so they are easy to find and change.
# ======================================================================

DEFAULT_SETTINGS = {
    "max_line_length": 79,        # a line longer than this is flagged
    "function_warning_lines": 30,  # 31-50 lines -> Warning (Medium)
    "function_high_lines": 50,     # 51+ lines   -> High
    "nesting_threshold": 3,        # deeper than this is flagged
}

# Names that tell a reader almost nothing about what they store.
UNCLEAR_NAMES = ["x", "y", "z", "a", "b", "c", "d", "e", "f", "g",
                 "tmp", "temp", "foo", "bar"]

# Score weights (they add up to 100). A category can lose at most its weight.
WEIGHTS = {
    "Naming": 15,
    "Line Length": 10,
    "Function Length": 15,
    "Complexity": 20,
    "Documentation": 10,
    "Duplication": 15,
    "Error Handling": 5,
    "Risk Patterns": 10,
}

SEVERITY_ORDER = ["Critical", "High", "Medium", "Low"]
SEVERITY_RANK = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}

# Lines that repeat naturally and should not count as duplicated code.
TRIVIAL_LINES = [")", "]", "}", '"""', "'''"]
TRIVIAL_START_WORDS = ["if", "elif", "else", "for", "while", "try", "except",
                       "finally", "with", "def", "class", "return", "import",
                       "from", "break", "continue", "pass", "raise", "assert"]
SIMPLE_VALUES = ["[]", "{}", "0", "1", "True", "False", "None", '""', "''"]

# Words that start a control structure (used to measure nesting).
CONTROL_WORDS = ["if", "elif", "else", "for", "while", "try", "except",
                 "finally", "with"]

RECOMMENDATIONS = {
    "Risk Patterns": "Review risky patterns such as eval(), exec() or "
                     "os.system() manually and use safer alternatives.",
    "Complexity": "Reduce excessive nesting with early returns or "
                  "smaller functions.",
    "Function Length": "Break large functions into smaller functions.",
    "Duplication": "Review repeated code and move shared logic into a "
                   "function or a loop.",
    "Documentation": "Add docstrings that explain what each function does.",
    "Error Handling": "Catch specific exceptions instead of using a bare "
                      "except.",
    "Naming": "Replace unclear variable names with meaningful ones.",
    "Line Length": "Break long lines into shorter sections.",
}

DISCLAIMER = (
    "This project is an educational prototype designed to demonstrate "
    "automated code-quality measurement using Python. Its rules are "
    "intentionally simplified and should not be treated as a substitute "
    "for professional static-analysis, security-analysis, testing, or "
    "code-review tools."
)

REPORTS_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "reports")


# ======================================================================
# 1. LOADING THE FILE AND CLASSIFYING EACH LINE
# ======================================================================

def load_file(file_path):
    """Read a .py file. Returns (lines, error_message)."""
    if file_path.strip() == "":
        return None, "No file path was entered."
    if not file_path.endswith(".py"):
        return None, "Unsupported file type. Please enter a .py file."

    try:
        with open(file_path, "r", encoding="utf-8") as file:
            lines = file.readlines()
    except FileNotFoundError:
        return None, "File not found. Please check the file path."
    except PermissionError:
        return None, "Permission denied. The file cannot be opened."
    except UnicodeDecodeError:
        return None, "The file could not be read as UTF-8 text."
    except OSError:
        return None, "Something went wrong while reading the file."

    if "".join(lines).strip() == "":
        return None, "The file is empty. There is nothing to analyze."
    return lines, None


def get_indent(text):
    """Return how many spaces a line is indented (a tab counts as 4)."""
    expanded = text.expandtabs(4)
    return len(expanded) - len(expanded.lstrip())


def find_triple_quote(stripped):
    """Return the triple-quote style used on a line (or an empty string)."""
    if '"""' in stripped:
        return '"""'
    if "'''" in stripped:
        return "'''"
    return ""


def classify_lines(lines):
    """Turn raw lines into records so every check can reuse them.

    Each record has: number, text, stripped, indent, kind, starts_string.
    kind is "blank", "comment", "string" (inside a triple-quoted string,
    such as a docstring) or "code".
    """
    records = []
    in_string = False
    delimiter = ""
    line_number = 0

    for raw_line in lines:
        line_number += 1
        stripped = raw_line.strip()
        found = find_triple_quote(stripped)
        starts_string = False

        if stripped == "":
            kind = "blank"
        elif in_string:
            kind = "string"
            if delimiter in stripped:
                in_string = False
        elif stripped.startswith("#"):
            kind = "comment"
        elif found != "" and stripped.startswith(found):
            kind = "string"
            starts_string = True
        else:
            kind = "code"

        # A triple quote that is opened but not closed starts a
        # multi-line string.
        if found != "" and (kind == "code" or starts_string):
            if stripped.count(found) % 2 == 1:
                in_string = True
                delimiter = found

        records.append({
            "number": line_number,
            "text": raw_line.rstrip(),
            "stripped": stripped,
            "indent": get_indent(raw_line),
            "kind": kind,
            "starts_string": starts_string,
        })
    return records


def remove_strings(text):
    """Remove quoted text so patterns inside strings are not detected."""
    cleaned = ""
    quote = ""
    for character in text:
        if quote == "":
            if character == '"' or character == "'":
                quote = character
            else:
                cleaned += character
        elif character == quote:
            quote = ""
    return cleaned


def make_issue(category, severity, line, description, recommendation,
               extra_lines=None):
    """Create one finding as a dictionary."""
    return {
        "category": category,
        "severity": severity,
        "line": line,
        "description": description,
        "recommendation": recommendation,
        "lines": extra_lines if extra_lines is not None else [line],
    }


# ======================================================================
# 2. METRICS AND CHECKS
# ======================================================================

def count_lines(records):
    """Count total, blank, comment and code lines."""
    blank_lines = 0
    comment_lines = 0
    for record in records:
        if record["kind"] == "blank":
            blank_lines += 1
        elif record["kind"] == "comment":
            comment_lines += 1
    total_lines = len(records)
    code_lines = total_lines - blank_lines - comment_lines
    return {
        "total_lines": total_lines,
        "blank_lines": blank_lines,
        "comment_lines": comment_lines,
        "code_lines": code_lines,
    }


def check_comments(counts):
    """Comment statistics only. No score is given for comments, because
    more comments does not automatically mean better code."""
    if counts["code_lines"] == 0:
        return 0.0
    return round(counts["comment_lines"] / counts["code_lines"] * 100, 1)


def check_line_length(records, settings):
    """Flag every line longer than the configured maximum."""
    issues = []
    limit = settings["max_line_length"]
    for record in records:
        length = len(record["text"])
        if length > limit:
            issues.append(make_issue(
                "Line Length", "Low", record["number"],
                f"Line is {length} characters long (limit {limit}).",
                "Consider breaking the line into smaller sections."))
    return issues


def get_assigned_names(stripped):
    """Return the variable names assigned on a line (simple cases only)."""
    names = []
    if "=" not in stripped:
        return names
    left, separator, right = stripped.partition("=")
    left = left.strip()
    if right.startswith("="):            # a comparison such as x == 5
        return names
    if left == "" or left[-1] in "!<>+-*/%&|^@":   # x += 1, x != 2 ...
        return names
    if "(" in left or "[" in left or "." in left:  # f(x=1), a[0] = 1 ...
        return names
    for part in left.split(","):
        name = part.split(":")[0].strip()
        if name.isidentifier():
            names.append(name)
    return names


def get_parameter_names(stripped):
    """Return the parameter names of a one-line function definition."""
    start = stripped.find("(")
    end = stripped.rfind(")")
    names = []
    if start == -1 or end < start:
        return names
    for part in stripped[start + 1:end].split(","):
        name = part.strip().lstrip("*")
        name = name.split("=")[0].split(":")[0].strip()
        if name.isidentifier() and name != "self" and name != "cls":
            names.append(name)
    return names


def check_naming(records):
    """Flag unclear variable and parameter names such as x, y or tmp."""
    issues = []
    for record in records:
        if record["kind"] != "code":
            continue
        stripped = record["stripped"]
        if stripped.startswith("def ") or stripped.startswith("async def "):
            for name in get_parameter_names(stripped):
                if name in UNCLEAR_NAMES:
                    issues.append(make_issue(
                        "Naming", "Low", record["number"],
                        f"Unclear parameter name '{name}'.",
                        "Use a name that describes the value."))
        else:
            for name in get_assigned_names(stripped):
                if name in UNCLEAR_NAMES:
                    issues.append(make_issue(
                        "Naming", "Low", record["number"],
                        f"Unclear variable name '{name}'.",
                        "Use a name that describes the value."))
    return issues


def get_function_name(stripped):
    """Return the function name from a 'def name(...):' line."""
    text = stripped
    if text.startswith("async "):
        text = text[6:]
    return text[4:].split("(")[0].strip()


def find_function_end(records, def_index):
    """Return the last line number that belongs to a function."""
    def_indent = records[def_index]["indent"]
    last_line = records[def_index]["number"]
    for index in range(def_index + 1, len(records)):
        record = records[index]
        if record["kind"] == "blank":
            continue
        if record["kind"] == "string" and not record["starts_string"]:
            last_line = record["number"]   # inside a multi-line string
            continue
        if record["indent"] <= def_indent:
            break
        last_line = record["number"]
    return last_line


def has_docstring(records, def_index):
    """True if the first statement after the def line is a docstring."""
    index = def_index
    limit = min(def_index + 8, len(records))
    while index < limit:
        cleaned = remove_strings(records[index]["stripped"])
        if cleaned.split("#")[0].rstrip().endswith(":"):
            break
        index += 1
    index += 1
    while index < len(records) and records[index]["kind"] == "blank":
        index += 1
    if index >= len(records):
        return False
    record = records[index]
    return record["kind"] == "string" and record["starts_string"]


def get_function_status(length, settings):
    """Acceptable, Warning or High, based on the length thresholds."""
    if length > settings["function_high_lines"]:
        return "High"
    if length > settings["function_warning_lines"]:
        return "Warning"
    return "Acceptable"


def find_functions(records, settings):
    """Find every function and measure its length."""
    functions = []
    for index in range(len(records)):
        record = records[index]
        stripped = record["stripped"]
        is_def = (stripped.startswith("def ")
                  or stripped.startswith("async def "))
        if record["kind"] == "code" and is_def:
            end_line = find_function_end(records, index)
            length = end_line - record["number"] + 1
            functions.append({
                "name": get_function_name(stripped),
                "start": record["number"],
                "end": end_line,
                "length": length,
                "status": get_function_status(length, settings),
                "has_docstring": has_docstring(records, index),
            })
    return functions


def check_function_length(functions, settings):
    """Flag functions that are longer than the thresholds."""
    issues = []
    for function in functions:
        if function["status"] == "Acceptable":
            continue
        severity = "High" if function["status"] == "High" else "Medium"
        limit = (settings["function_high_lines"] if severity == "High"
                 else settings["function_warning_lines"])
        issues.append(make_issue(
            "Function Length", severity, function["start"],
            f"Function '{function['name']}' is {function['length']} lines "
            f"long (limit {limit}).",
            "Consider breaking this function into smaller functions."))
    return issues


def check_documentation(functions):
    """Flag functions that have no docstring."""
    issues = []
    for function in functions:
        if not function["has_docstring"]:
            issues.append(make_issue(
                "Documentation", "Medium", function["start"],
                f"Possible missing documentation in '{function['name']}'.",
                "Add a docstring that explains what the function does."))
    return issues


def check_nesting(records, settings):
    """Measure the deepest level of nested control structures.

    Returns (max_depth, line_of_max_depth, issues).
    """
    open_blocks = []      # indentation of each block that is still open
    max_depth = 0
    max_line = 0
    for record in records:
        if record["kind"] != "code":
            continue
        indent = record["indent"]
        while len(open_blocks) > 0 and open_blocks[-1] >= indent:
            open_blocks.pop()
        first_word = record["stripped"].replace("(", " ").replace(":", " ")
        first_word = first_word.split()[0]
        if first_word in CONTROL_WORDS:
            open_blocks.append(indent)
            if len(open_blocks) > max_depth:
                max_depth = len(open_blocks)
                max_line = record["number"]

    issues = []
    threshold = settings["nesting_threshold"]
    if max_depth > threshold:
        issues.append(make_issue(
            "Complexity", "High", max_line,
            f"Maximum nesting depth is {max_depth} (threshold {threshold}).",
            "Reduce nesting with early returns or smaller functions."))
    return max_depth, max_line, issues


def is_trivial_line(text):
    """True for lines that repeat in normal code (loops, returns, setting
    a variable to 0 or [], opening a bracket ...)."""
    if text in TRIVIAL_LINES or len(text) < 3:
        return True
    first_word = text.replace("(", " ").replace(":", " ").split()[0]
    if first_word in TRIVIAL_START_WORDS:
        return True
    if text.endswith(("(", ",", "[", "{", "+= 1")):
        return True
    left, separator, right = text.partition("=")
    return separator == "=" and right.strip() in SIMPLE_VALUES


def check_duplicates(records):
    """Find exact duplicate lines. Returns (issues, duplicate_count)."""
    seen = {}
    for record in records:
        if record["kind"] != "code":
            continue
        text = record["stripped"]
        if is_trivial_line(text):
            continue
        if text not in seen:
            seen[text] = []
        seen[text].append(record["number"])

    issues = []
    duplicate_count = 0
    for text in seen:
        numbers = seen[text]
        if len(numbers) > 1:
            duplicate_count += len(numbers) - 1
            short_text = text if len(text) <= 40 else text[:37] + "..."
            issues.append(make_issue(
                "Duplication", "Medium", numbers[0],
                f"Line repeated {len(numbers)} times: {short_text}",
                "Review repeated code and move it into a function or loop.",
                extra_lines=numbers))
    return issues, duplicate_count


def contains_call(text, name):
    """True if text calls name(...), ignoring longer names such as
    literal_eval( or obj.eval(."""
    search_text = name + "("
    position = text.find(search_text)
    while position != -1:
        if position == 0:
            return True
        before = text[position - 1]
        if not (before.isalnum() or before == "_" or before == "."):
            return True
        position = text.find(search_text, position + 1)
    return False


def check_risky_patterns(records):
    """Flag eval(), exec() and os.system() for manual review."""
    issues = []
    message = ("Potentially risky pattern detected: {} - "
               "manual review required.")
    for record in records:
        if record["kind"] != "code":
            continue
        cleaned = remove_strings(record["stripped"]).split("#")[0]
        for name in ["eval", "exec"]:
            if contains_call(cleaned, name):
                issues.append(make_issue(
                    "Risk Patterns", "Critical", record["number"],
                    message.format(name + "()"),
                    "Avoid running text as code; use a safer alternative."))
        if "os.system(" in cleaned:
            issues.append(make_issue(
                "Risk Patterns", "High", record["number"],
                message.format("os.system()"),
                "Prefer safer ways of running other programs."))
    return issues


def check_error_handling(records):
    """Count try blocks and flag bare 'except:' clauses."""
    try_blocks = 0
    issues = []
    for record in records:
        if record["kind"] != "code":
            continue
        stripped = record["stripped"]
        if stripped.startswith("try:"):
            try_blocks += 1
        elif stripped.startswith("except:"):
            issues.append(make_issue(
                "Error Handling", "Medium", record["number"],
                "Bare 'except:' catches every error - manual review "
                "recommended.",
                "Catch specific exceptions instead."))
    return try_blocks, issues


def check_imports(records):
    """Return the list of modules imported by the file."""
    modules = []
    for record in records:
        if record["kind"] != "code":
            continue
        words = record["stripped"].split()
        if len(words) >= 2 and (words[0] == "import" or words[0] == "from"):
            modules.append(words[1].rstrip(","))
    return modules


def check_structure(records):
    """Basic structural observations: classes and the main guard."""
    class_count = 0
    has_main_guard = False
    for record in records:
        if record["kind"] != "code":
            continue
        if record["stripped"].startswith("class "):
            class_count += 1
        guard = record["stripped"].replace("'", '"').replace(" ", "")
        if guard == 'if__name__=="__main__":':
            has_main_guard = True
    return class_count, has_main_guard


# ======================================================================
# 3. SCORING
# ======================================================================

def get_rating(score):
    """Convert a score into a rating word."""
    if score >= 90:
        return "Excellent"
    if score >= 80:
        return "Good"
    if score >= 70:
        return "Fair"
    if score >= 60:
        return "Needs Improvement"
    return "Poor"


def count_by_category(issues, category):
    """How many issues belong to one category."""
    total = 0
    for issue in issues:
        if issue["category"] == category:
            total += 1
    return total


def calculate_score(metrics, issues, functions, settings):
    """Score = 100 - penalty points. Each category loses at most its weight.

    Returns a dictionary with the score, the rating and the penalties.
    """
    penalties = {}
    penalties["Naming"] = min(15, count_by_category(issues, "Naming") * 3)
    penalties["Line Length"] = min(10, metrics["long_lines"] * 2)

    function_penalty = 0
    for function in functions:
        if function["status"] == "High":
            function_penalty += 8
        elif function["status"] == "Warning":
            function_penalty += 4
    penalties["Function Length"] = min(15, function_penalty)

    levels_over = metrics["max_nesting"] - settings["nesting_threshold"]
    penalties["Complexity"] = min(20, max(0, levels_over) * 10)

    if len(functions) > 0:
        missing_share = metrics["missing_docstrings"] / len(functions)
        penalties["Documentation"] = round(10 * missing_share, 1)
    else:
        penalties["Documentation"] = 0

    penalties["Duplication"] = min(15, metrics["duplicate_lines"] * 3)
    penalties["Error Handling"] = min(5, metrics["bare_excepts"] * 3)
    penalties["Risk Patterns"] = min(10, metrics["risky_patterns"] * 5)

    total_penalty = 0
    for category in penalties:
        total_penalty += penalties[category]
    score = int(100 - total_penalty + 0.5)
    score = max(0, min(100, score))
    return {"score": score, "rating": get_rating(score),
            "penalties": penalties}


# ======================================================================
# 4. ANALYZING ONE FILE
# ======================================================================

def run_checks(records, settings):
    """Run every check and return all findings in one dictionary."""
    functions = find_functions(records, settings)
    max_depth, deepest_line, nesting_issues = check_nesting(records, settings)
    duplicate_issues, duplicate_count = check_duplicates(records)
    try_blocks, error_issues = check_error_handling(records)
    class_count, has_main_guard = check_structure(records)
    return {
        "functions": functions,
        "line_issues": check_line_length(records, settings),
        "naming_issues": check_naming(records),
        "length_issues": check_function_length(functions, settings),
        "doc_issues": check_documentation(functions),
        "max_depth": max_depth,
        "deepest_line": deepest_line,
        "nesting_issues": nesting_issues,
        "duplicate_issues": duplicate_issues,
        "duplicate_count": duplicate_count,
        "risky_issues": check_risky_patterns(records),
        "try_blocks": try_blocks,
        "error_issues": error_issues,
        "imports": check_imports(records),
        "class_count": class_count,
        "has_main_guard": has_main_guard,
    }


def build_metrics(counts, found, file_size):
    """Combine the line counts and check results into one metrics dict."""
    functions = found["functions"]
    long_functions = 0
    missing_docstrings = 0
    for function in functions:
        if function["status"] != "Acceptable":
            long_functions += 1
        if not function["has_docstring"]:
            missing_docstrings += 1

    metrics = dict(counts)
    metrics["file_size"] = file_size
    metrics["comment_ratio"] = check_comments(counts)
    metrics["long_lines"] = len(found["line_issues"])
    metrics["unclear_names"] = len(found["naming_issues"])
    metrics["function_count"] = len(functions)
    metrics["long_functions"] = long_functions
    metrics["missing_docstrings"] = missing_docstrings
    metrics["duplicate_lines"] = found["duplicate_count"]
    metrics["max_nesting"] = found["max_depth"]
    metrics["try_blocks"] = found["try_blocks"]
    metrics["bare_excepts"] = len(found["error_issues"])
    metrics["risky_patterns"] = len(found["risky_issues"])
    metrics["import_count"] = len(found["imports"])
    metrics["class_count"] = found["class_count"]
    metrics["has_main_guard"] = found["has_main_guard"]
    return metrics


def analyze_lines(lines, file_name, file_size, settings):
    """Run every check on a list of source lines. Returns a result dict."""
    records = classify_lines(lines)
    found = run_checks(records, settings)
    metrics = build_metrics(count_lines(records), found, file_size)

    issues = (found["line_issues"] + found["naming_issues"]
              + found["length_issues"] + found["doc_issues"]
              + found["nesting_issues"] + found["duplicate_issues"]
              + found["risky_issues"] + found["error_issues"])

    return {
        "file_name": file_name,
        "metrics": metrics,
        "functions": found["functions"],
        "imports": found["imports"],
        "issues": issues,
        "score_info": calculate_score(metrics, issues, found["functions"],
                                      settings),
        "settings": settings,
    }


def analyze_file(file_path, settings):
    """Load and analyze one file. Returns (result, error_message)."""
    lines, error = load_file(file_path)
    if error is not None:
        return None, error
    try:
        file_size = os.path.getsize(file_path)
    except OSError:
        file_size = 0
    file_name = os.path.basename(file_path)
    return analyze_lines(lines, file_name, file_size, settings), None


# ======================================================================
# 5. THE REPORT FOR ONE FILE
# ======================================================================

def issue_sort_key(issue):
    """Sort issues by severity (worst first), then by line number."""
    return (-SEVERITY_RANK[issue["severity"]], issue["line"])


def summarize_group(category, severity, group, result):
    """Write one summary sentence for a group of similar issues."""
    count = len(group)
    metrics = result["metrics"]
    settings = result["settings"]
    if category == "Risk Patterns":
        return (f"{count} potentially risky pattern(s) detected - "
                "manual review required")
    if category == "Complexity":
        return (f"Maximum nesting depth is {metrics['max_nesting']} "
                f"(threshold {settings['nesting_threshold']})")
    if category == "Function Length":
        return f"{count} function(s) exceed the recommended length"
    if category == "Duplication":
        return f"{metrics['duplicate_lines']} duplicate lines detected"
    if category == "Documentation":
        return f"{count} function(s) lack documentation"
    if category == "Error Handling":
        return f"{count} bare 'except:' clause(s) detected"
    if category == "Naming":
        return f"{count} unclear variable name(s) detected"
    return f"{count} line(s) exceed {settings['max_line_length']} characters"


def group_issues(issues):
    """Group issues by (severity, category)."""
    groups = {}
    for issue in issues:
        key = (issue["severity"], issue["category"])
        if key not in groups:
            groups[key] = []
        groups[key].append(issue)
    return groups


def order_recommendations(issues):
    """List one recommendation per category, most serious first."""
    worst = {}
    for issue in issues:
        category = issue["category"]
        rank = SEVERITY_RANK[issue["severity"]]
        if category not in worst or rank > worst[category]:
            worst[category] = rank
    ordered = []
    for rank in [4, 3, 2, 1]:
        for category in WEIGHTS:
            if worst.get(category) == rank:
                ordered.append(RECOMMENDATIONS[category])
    return ordered


def summary_lines(result):
    """The SUMMARY section of the report."""
    m = result["metrics"]
    guard = "Yes" if m["has_main_guard"] else "No"
    return [
        f"File Size: {m['file_size']} bytes",
        f"Total Lines: {m['total_lines']}",
        f"Code Lines: {m['code_lines']}",
        f"Blank Lines: {m['blank_lines']}",
        f"Comment Lines: {m['comment_lines']}",
        f"Comment Ratio: {m['comment_ratio']}% of code lines",
        f"Imports: {m['import_count']}",
        f"Classes: {m['class_count']}",
        f"Functions: {m['function_count']}",
        f"Long Functions: {m['long_functions']}",
        f"Duplicate Lines: {m['duplicate_lines']}",
        f"Long Lines: {m['long_lines']}",
        f"Missing Docstrings: {m['missing_docstrings']}",
        f"Unclear Variable Names: {m['unclear_names']}",
        f"Max Nesting Depth: {m['max_nesting']}",
        f"Exception Handling Blocks: {m['try_blocks']}",
        f"Risky Patterns: {m['risky_patterns']}",
        f"Main Guard Present: {guard}",
    ]


def issue_summary_lines(result):
    """The ISSUES section, grouped by severity."""
    groups = group_issues(result["issues"])
    lines = []
    found_any = False
    for severity in SEVERITY_ORDER:
        sentences = []
        for category in WEIGHTS:
            key = (severity, category)
            if key in groups:
                sentences.append(
                    summarize_group(category, severity, groups[key], result))
        if len(sentences) > 0:
            found_any = True
            lines.append(severity.upper())
            for sentence in sentences:
                lines.append("- " + sentence)
            lines.append("")
    if not found_any:
        lines.append("No issues detected.")
    return lines


def function_lines(result):
    """A small table listing every function."""
    functions = result["functions"]
    if len(functions) == 0:
        return ["No functions found."]
    lines = [f"{'Function':<26}{'Line':>5}{'Length':>8}  "
             f"{'Status':<11}Docstring"]
    for function in functions:
        docstring = "Yes" if function["has_docstring"] else "No"
        lines.append(f"{function['name']:<26}{function['start']:>5}"
                     f"{function['length']:>8}  {function['status']:<11}"
                     f"{docstring}")
    return lines


def detail_lines(result):
    """Every individual finding with its line number."""
    lines = []
    issues = sorted(result["issues"], key=issue_sort_key)
    for issue in issues:
        if len(issue["lines"]) > 1:
            place = "Lines " + ", ".join(str(n) for n in issue["lines"])
        else:
            place = f"Line {issue['line']}"
        lines.append(f"[{issue['severity'].upper()}] {issue['category']} | "
                     f"{place}")
        lines.append("  " + issue["description"])
        lines.append("  Recommendation: " + issue["recommendation"])
    if len(lines) == 0:
        lines.append("Nothing to report.")
    return lines


def penalty_lines(result):
    """A table showing how many points each category lost."""
    penalties = result["score_info"]["penalties"]
    lines = [f"{'Category':<18}{'Weight':>7}{'Penalty':>9}"]
    for category in WEIGHTS:
        lines.append(f"{category:<18}{WEIGHTS[category]:>6}%"
                     f"{penalties[category]:>9.1f}")
    return lines


def generate_report(result):
    """Build the full text report for one file."""
    double_rule = "=" * 50
    single_rule = "-" * 50
    info = result["score_info"]
    report = [double_rule, " CODE QUALITY ANALYZER", double_rule,
              f"File: {result['file_name']}", "", "SUMMARY", single_rule]
    report += summary_lines(result)
    report += ["", "QUALITY SCORE", single_rule,
               f"Score: {info['score']}/100",
               f"Rating: {info['rating'].upper()}", ""]
    report += penalty_lines(result)
    report += ["", "ISSUES", single_rule]
    report += issue_summary_lines(result)
    report += ["FUNCTIONS", single_rule]
    report += function_lines(result)
    report += ["", "DETAILED FINDINGS", single_rule]
    report += detail_lines(result)
    report += ["", "RECOMMENDATIONS", single_rule]
    recommendations = order_recommendations(result["issues"])
    if len(recommendations) == 0:
        report.append("No recommendations. Keep up the good work.")
    number = 0
    for text in recommendations:
        number += 1
        report.append(f"{number}. {text}")
    report += ["", "NOTE", single_rule, textwrap.fill(DISCLAIMER, 50),
               double_rule]
    return "\n".join(report)


# ======================================================================
# 6. ANALYZING A FOLDER (PROJECT-LEVEL ANALYTICS)
# ======================================================================

def get_python_files(folder):
    """List the .py files directly inside a folder (not sub-folders)."""
    paths = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return paths
    for name in names:
        full_path = os.path.join(folder, name)
        if name.endswith(".py") and os.path.isfile(full_path):
            paths.append(full_path)
    return paths


def analyze_folder(folder, settings):
    """Analyze every .py file in a folder. Returns (results, errors)."""
    results = []
    errors = []
    for path in get_python_files(folder):
        result, error = analyze_file(path, settings)
        if error is not None:
            errors.append(os.path.basename(path) + ": " + error)
        else:
            results.append(result)
    return results, errors


def get_score(result):
    """Helper used for sorting: the score of one result."""
    return result["score_info"]["score"]


def attention_key(item):
    """Sort functions by how much attention they need (most first)."""
    return (-item["points"], -item["length"])


def collect_function_attention(results):
    """Rank functions by length status and missing documentation."""
    ranked = []
    for result in results:
        for function in result["functions"]:
            points = 0
            if function["status"] == "High":
                points += 2
            elif function["status"] == "Warning":
                points += 1
            if not function["has_docstring"]:
                points += 1
            if points > 0:
                ranked.append({"file": result["file_name"],
                               "name": function["name"],
                               "length": function["length"],
                               "status": function["status"],
                               "documented": function["has_docstring"],
                               "points": points})
    return sorted(ranked, key=attention_key)


def count_project_issues(results):
    """Count issues by severity and by category across all files."""
    by_severity = {}
    by_category = {}
    for severity in SEVERITY_ORDER:
        by_severity[severity] = 0
    for category in WEIGHTS:
        by_category[category] = 0
    for result in results:
        for issue in result["issues"]:
            by_severity[issue["severity"]] += 1
            by_category[issue["category"]] += 1
    return by_severity, by_category


def total_penalties(results):
    """Add up the penalty points of every category across all files."""
    totals = {}
    for category in WEIGHTS:
        totals[category] = 0
    for result in results:
        penalties = result["score_info"]["penalties"]
        for category in WEIGHTS:
            totals[category] += penalties[category]
    return totals


def top_key(counts):
    """Return the key with the highest value (first one wins a tie)."""
    best_key = ""
    best_value = -1
    for key in counts:
        if counts[key] > best_value:
            best_key = key
            best_value = counts[key]
    return best_key, best_value


def project_table_lines(results):
    """The file-by-file table."""
    lines = [f"{'File':<22}{'Score':>6}  {'Rating':<19}{'Issues':>6}"]
    for result in results:
        info = result["score_info"]
        lines.append(f"{result['file_name']:<22}{info['score']:>6}  "
                     f"{info['rating']:<19}{len(result['issues']):>6}")
    return lines


def project_score_lines(results):
    """Average, best and worst file."""
    ranked = sorted(results, key=get_score)
    scores = [get_score(result) for result in results]
    average = sum(scores) / len(scores)
    worst = ranked[0]
    best = ranked[-1]
    return [f"Average Quality Score: {average:.1f}",
            f"Highest Quality: {best['file_name']} - {get_score(best)}",
            f"Lowest Quality: {worst['file_name']} - {get_score(worst)}",
            f"Score Range: {get_score(worst)} to {get_score(best)}"]


def project_issue_lines(results):
    """Issue totals by severity and by category."""
    by_severity, by_category = count_project_issues(results)
    total = sum(by_severity.values())
    lines = [f"Total Issues: {total}"]
    for severity in SEVERITY_ORDER:
        lines.append(f"  {severity}: {by_severity[severity]}")
    lines.append("By category:")
    for category in WEIGHTS:
        lines.append(f"  {category}: {by_category[category]}")
    return lines


def business_question_lines(results):
    """Answer the project's business questions with the measured data."""
    code_total = sum(r["metrics"]["code_lines"] for r in results)
    comment_total = sum(r["metrics"]["comment_lines"] for r in results)
    ratio = round(comment_total / code_total * 100, 1) if code_total else 0
    ranked = sorted(results, key=get_score)
    by_severity, by_category = count_project_issues(results)
    common_category, common_count = top_key(by_category)
    common_severity, severity_count = top_key(by_severity)
    penalty_category, penalty_points = top_key(total_penalties(results))
    attention = collect_function_attention(results)

    lines = [
        f"Q1  Comments in the codebase: {comment_total} comment lines = "
        f"{ratio}% of {code_total} code lines.",
        f"Q2  Lowest score: {ranked[0]['file_name']} "
        f"({get_score(ranked[0])}).",
        f"Q3  Highest score: {ranked[-1]['file_name']} "
        f"({get_score(ranked[-1])}).",
        f"Q4  Most common problem: {common_category} "
        f"({common_count} issues).",
        f"Q5  Most frequent severity: {common_severity} "
        f"({severity_count} issues).",
        "Q6  Functions needing the most attention:",
    ]
    if len(attention) == 0:
        lines.append("      None.")
    for item in attention[:3]:
        docs = "documented" if item["documented"] else "no docstring"
        lines.append(f"      {item['name']} in {item['file']} - "
                     f"{item['length']} lines ({item['status']}), {docs}")
    lines.append(f"Q7  Largest penalty: {penalty_category} "
                 f"({penalty_points:.1f} points lost across all files).")
    lines.append("Q8  Priorities for developers (largest penalties first):")
    totals = total_penalties(results)
    for number in range(1, 4):
        category, points = top_key(totals)
        if points <= 0:
            break
        lines.append(f"      {number}. {RECOMMENDATIONS[category]}")
        totals[category] = -1
    spread = get_score(ranked[-1]) - get_score(ranked[0])
    lines.append(f"Q9  Quality varies by {spread} points between the best "
                 "and worst file.")
    limits = ("Q10 Limits: rules and weights are simplified choices, "
              "line-based checks can give false positives, and a score "
              "is a signal, not proof of good or bad code.")
    lines += textwrap.fill(limits, 50, subsequent_indent="    ").split("\n")
    return lines


def generate_project_report(folder_name, results, errors):
    """Build the project-level report for a folder."""
    double_rule = "=" * 50
    single_rule = "-" * 50
    report = [double_rule, " CODE QUALITY ANALYTICS SYSTEM", double_rule,
              f"Folder: {folder_name}",
              f"Files analyzed: {len(results)}", ""]
    if len(results) == 0:
        report.append("No files could be analyzed.")
    else:
        report += ["FILE SCORES", single_rule] + project_table_lines(results)
        report += ["", "PROJECT SUMMARY", single_rule]
        report += project_score_lines(results)
        report += ["", "ISSUES ACROSS THE PROJECT", single_rule]
        report += project_issue_lines(results)
        report += ["", "BUSINESS QUESTIONS", single_rule]
        report += business_question_lines(results)
    if len(errors) > 0:
        report += ["", "FILES THAT COULD NOT BE ANALYZED", single_rule]
        report += errors
    report += ["", "NOTE", single_rule, textwrap.fill(DISCLAIMER, 50),
               double_rule]
    return "\n".join(report)


# ======================================================================
# 7. THE USER INTERFACE
# ======================================================================

def ask_yes_no(question):
    """Keep asking until the user answers yes or no."""
    while True:
        answer = input(question + " (y/n): ").strip().lower()
        if answer == "y" or answer == "yes":
            return True
        if answer == "n" or answer == "no":
            return False
        print("Please enter y or n.")


def ask_line_length(default):
    """Let the user change the maximum line length."""
    while True:
        answer = input(f"Maximum line length (press Enter for {default}): ")
        answer = answer.strip()
        if answer == "":
            return default
        if answer.isdigit() and int(answer) > 0:
            return int(answer)
        print("Please enter a positive whole number.")


def save_report(report_text, file_name):
    """Save a report inside the reports folder."""
    try:
        os.makedirs(REPORTS_FOLDER, exist_ok=True)
        path = os.path.join(REPORTS_FOLDER, file_name)
        with open(path, "w", encoding="utf-8") as file:
            file.write(report_text + "\n")
        print("Report saved to", path)
    except OSError:
        print("The report could not be saved.")


def run_file_analysis(path, settings):
    """Analyze one file, show the report and offer to save it."""
    result, error = analyze_file(path, settings)
    if error is not None:
        print("\nError:", error)
        return
    report = generate_report(result)
    print("\n" + report)
    if ask_yes_no("\nSave this report?"):
        base_name = result["file_name"][:-3]
        save_report(report, base_name + "_report.txt")


def run_folder_analysis(folder, settings):
    """Analyze a whole folder, show the summary and offer to save."""
    results, errors = analyze_folder(folder, settings)
    folder_name = os.path.basename(os.path.abspath(folder))
    if len(results) == 0 and len(errors) == 0:
        print("\nNo .py files were found in that folder.")
        return
    report = generate_project_report(folder_name, results, errors)
    print("\n" + report)
    if len(results) > 0 and ask_yes_no("\nSave the project report and a "
                                       "report for each file?"):
        save_report(report, folder_name + "_project_report.txt")
        for result in results:
            base_name = result["file_name"][:-3]
            save_report(generate_report(result), base_name + "_report.txt")


def main():
    """Ask for a file or folder, analyze it and repeat if wanted."""
    print("=" * 50)
    print(" CODEGUARD - PYTHON CODE QUALITY ANALYZER")
    print("=" * 50)
    settings = dict(DEFAULT_SETTINGS)
    settings["max_line_length"] = ask_line_length(
        DEFAULT_SETTINGS["max_line_length"])

    running = True
    while running:
        path = input("\nEnter Python file or folder path: ").strip()
        path = path.strip('"').strip("'")
        if os.path.isdir(path):
            run_folder_analysis(path, settings)
        else:
            run_file_analysis(path, settings)
        running = ask_yes_no("\nAnalyze another file or folder?")
    print("\nThank you for using CodeGuard.")


if __name__ == "__main__":
    main()
