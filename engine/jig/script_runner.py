"""Runs a Python Script node's script in a Python process of its own
(docs/nodes/python-script.md). The engine never imports it: `scripts.py` passes its source to
`python -c` with the path of a job file and the folder to put first on `sys.path`, so it works in
any Python from 3.8 on and uses only the standard library.

The job is JSON: `script` (a file's path, or empty for the node's Code), `code` (its text),
`inputs` (variable -> value) and `outputs` (variable -> output name). The script runs as
`__main__` with each input as a variable, and each output is read back from its variable. What
happened is written as JSON to `result` in the job: `outputs`, or `error`, with the script's
`line` when the error is in it."""

import sys

# The folder `-c` put first holds no runner modules, and could shadow the ones below.
sys.path.pop(0)

import json  # noqa: E402
import traceback  # noqa: E402


def _plain(value):
    """A value JSON can't hold as one it can: an array (NumPy's) as a list, a set as a list."""
    if hasattr(value, "tolist"):
        return value.tolist()
    if isinstance(value, (set, frozenset)):
        return list(value)
    raise TypeError(type(value).__name__)


def _line(tb, script):
    """The last line of the script a traceback passed through, if it did."""
    line = None
    for frame in traceback.extract_tb(tb):
        if frame.filename == script:
            line = frame.lineno
    return line


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        job = json.load(f)
    sys.path.insert(0, sys.argv[2])
    script = job["script"] or "<code>"
    sys.argv = [job["script"] or "-c"]
    scope = dict(job["inputs"])
    scope.update({"__name__": "__main__", "__file__": script, "__builtins__": __builtins__})
    result = {}
    try:
        try:
            code = compile(job["code"], script, "exec")
            exec(code, scope)
        except SystemExit as e:
            if e.code not in (None, 0):
                result = {"error": f"the script exited with {e.code}"}
    except SyntaxError as e:
        result = {"error": f"SyntaxError: {e.msg}", "line": e.lineno}
    except BaseException as e:  # the script's own errors, Ctrl+C and all
        tb = e.__traceback__.tb_next if e.__traceback__ else None
        traceback.print_exception(type(e), e, tb)
        message = "".join(traceback.format_exception_only(type(e), e)).strip()
        result = {"error": message, "line": _line(tb, script)}
    if not result:
        values = {}
        for variable, name in job["outputs"].items():
            if variable not in scope:
                result = {"error": f"the script didn't set {variable}, for the output {name}"}
                break
            try:
                values[variable] = json.loads(json.dumps(scope[variable], default=_plain))
            except TypeError as e:
                result = {"error": f"{name}: a {e} can't be an output's value"}
                break
            except ValueError as e:
                result = {"error": f"{name}: {e}"}
                break
        else:
            result = {"outputs": values}
    with open(job["result"], "w", encoding="utf-8") as f:
        json.dump(result, f)


main()
