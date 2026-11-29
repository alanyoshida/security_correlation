"""Problems found in a file: the text the user reads plus where it is.

A Problem is a str, so code that prints, compares or joins messages keeps
working; editors also read where to underline it:

  path      keys and list positions from the root of the YAML, e.g.
            ("types", "Zone", "storge") or ("relationships", 0, "from", 1)
  target    "key" (underline the last key of the path), "value" (the value at
            the path), "container" (the block at the path: something is
            missing in it) or "document" (the whole file)
  severity  "error" or "warning"
  line, column   0-based position, only when there is no path (YAML syntax errors)
"""


class Problem(str):
    def __new__(cls, message, path=(), target="value", severity="error", line=None, column=None):
        problem = super().__new__(cls, message)
        problem.path = tuple(path)
        problem.target = target
        problem.severity = severity
        problem.line = line
        problem.column = column
        return problem

    def with_prefix(self, prefix):
        """The same problem with text before the message (for example the file name)."""
        return Problem(f"{prefix}{self}", self.path, self.target, self.severity, self.line, self.column)
