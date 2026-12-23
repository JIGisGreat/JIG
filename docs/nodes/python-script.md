# Python Script

> Status: **Implemented**. The System pack's Python Script. How a node is written is [graph/nodes/README.md](../graph/nodes/README.md), and every pack is listed in [packs.md](packs.md).

System › Python Script runs Python code on the engine's computer, as Blender's Script node runs a script (review Q5). It's a way to write a node without a node pack.

- **Mode** is File or Code.
  - **File** runs **Script**, a `.py` file: a text from the Text Editor, or any file on disk, picked with the file button. Relative paths start in the files folder.
  - **Code** runs **Code**, written on the node, for a few lines or an agent's.
- **Inputs and Outputs** are item lists ([item lists](../graph/nodes/item-lists.md), [output items](../graph/nodes/item-lists.md#output-items)): String, Float, Integer, Boolean, JSON, Vector 2D, 3D and 4D, Media and Any. They're named and typed in the Node tab, or added by linking their empty sockets.
  - Each input is a variable named after it. The script sets a variable named after each output.
  - A name that isn't a Python name becomes one, each other character a `_`: `Value.001` is `Value_001`, `2nd` is `_2nd` and `class` is `class_`. Two names that make the same variable are an error.
- **Values cross as JSON.** An output that's a set, or has `tolist()` (a NumPy array), becomes a list. One JSON can't hold is an error naming it, and so is an output the script doesn't set. Each is converted to its item's type.
- **It runs as Python runs a file:** as `__main__`, with `__file__` the script's path and `sys.argv[0]` the script. Its folder is first on `sys.path`, so it imports the modules beside it (Code's folder is Folder). `sys.exit(0)` ends it as finishing does; another code fails the node.
- **In a process of its own,** in **Python**:
  - empty is the engine's own Python, which has JIG's packages;
  - otherwise a program's path, a virtual environment's folder, or a name on the PATH such as `python3`. Relative paths start in the files folder.

  It runs in **Folder** (empty is the files folder), with the engine's environment variables. What it prints streams onto the node as it arrives, and is **Standard Output**. What it writes to standard error streams too. It outputs its **Folder**, to link to the next step's.
- **Stopping it.** Cancelling the run stops it. So does **Timeout** (60 seconds; 0 waits as long as it takes), which says which script took too long.
- **An error fails the node** with its last line and where it was in the script: "ValueError: nope, at line 2 of clean.py". The traceback streams onto the node, without the runner's own lines. A syntax error gives its line too.
- **A side-effect node** ("Runs Python code"). It's never cached, it runs only when linked toward the Group Output, and an agent asks before running it as a tool. It can do anything the user running JIG can, as Run Command can ([editors/terminal.md](../editors/terminal.md#security)).
  - Each run is logged ("Ran “clean.py” with /usr/bin/python3 in …"), and File Browsers showing its folder refresh.
  - Importing a workflow lists what each one runs, its code or its file, with what can act ([library/sharing/importing.md](../library/sharing/importing.md#trust-at-import)).
- **It travels with its files.** Exporting a workflow carries a File mode script, and the modules beside it that it imports. They're found by reading its imports, never by running it. Importing puts them in the files folder's `scripts/`, and the Script follows, so a script of several files works where it lands. A script whose Script comes from links can't go, and the export says so ([library/sharing/packages.md](../library/sharing/packages.md#scripts-carried)).

**How it's built.** The `run_script` operation runs it over `engine/jig/scripts.py`. `script_runner.py` is passed to `python -c` with a job file (the code, the inputs, the outputs' names). It uses only the standard library, so any Python from 3.8 on runs it. The outputs come back in a file of their own, so what the script prints never mixes with them.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| The language | The Script node runs Open Shading Language; Python runs inside Blender, from the Text Editor | Python Script runs Python in a process of its own | A crash or a loop can't take the engine down, a run can stop it, and another Python can have other packages |
| Sockets | Read from the shader's parameters (Script Node Update) | Item lists, named and typed by hand; inputs are variables, outputs are read from variables | Any Python file runs as it is, with nothing JIG asks of it, and a link adds a socket |
| Where the code is | Internal (a text in the .blend) or External (a file's path) | File (a text or any file: texts are files in JIG) or Code (written on the node) | A few lines, or an agent's, need no file |

## Open questions

- None for now.
