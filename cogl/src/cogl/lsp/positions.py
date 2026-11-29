"""From the path of a Problem to the place in the text to underline.

The text is composed with ``yaml.compose``, which keeps the line and column of
every node, and the path is followed from the root. A range is
``((start line, start column), (end line, end column))``, 0-based, and never
spreads over more than one line: a block is shown by its key or its first line.
"""
import re

import yaml

from cogl.lsp.context import strip_comment

_QUOTED = re.compile(r"'([^']+)'")


def compose(text):
    """(composed YAML or None, the line a syntax error belongs to or None)."""
    try:
        return yaml.compose(text, Loader=yaml.SafeLoader), None
    except yaml.YAMLError as error:
        return None, _error_line(error, text.split("\n"))


def _error_line(error, lines):
    """The line being typed when the YAML cannot be read.

    The reader often notices the problem on the line after it: an open ``{`` or
    ``[`` or quote is reported where the reader gave up, and a word without its
    colon is read as the start of a scalar that the next key breaks. The line
    where the unfinished construct starts is the one to underline.
    """
    problem = getattr(error, "problem_mark", None)
    context = getattr(error, "context_mark", None)
    if problem is None:
        return None
    if context is not None and (error.context or "").startswith(("while scanning", "while parsing a flow")):
        return context.line
    if error.problem == "mapping values are not allowed here":
        previous = problem.line - 1
        while previous >= 0 and not strip_comment(lines[previous]).strip():
            previous -= 1
        if previous >= 0:
            content = strip_comment(lines[previous]).strip()
            if ":" not in content and not content.startswith("-"):
                return previous
    return problem.line


def line_range(lines, line, column=0):
    """From `column` (or the first character) to the end of the line, without its comment."""
    if not lines:
        return (0, 0), (0, 0)
    line = min(max(line, 0), len(lines) - 1)
    text = strip_comment(lines[line]).rstrip()
    first = len(text) - len(text.lstrip())
    start = column if first < column < len(text) else first
    return (line, start), (line, max(len(text), start))


def _node_range(node, lines):
    start = (node.start_mark.line, node.start_mark.column)
    end = (node.end_mark.line, node.end_mark.column)
    if end[0] != start[0]:
        return line_range(lines, start[0], start[1])
    return start, end


def _same_key(key_node, part):
    if not isinstance(key_node, yaml.ScalarNode):
        return False
    if isinstance(part, bool):
        return key_node.value.lower() == str(part).lower()
    return key_node.value == str(part)


def _walk(root, path):
    """(node reached, key node holding it or None, whether the whole path was found)."""
    node, key_node = root, None
    for part in path:
        if isinstance(node, yaml.MappingNode):
            pair = next(((k, v) for k, v in node.value if _same_key(k, part)), None)
            if pair is None:
                return node, key_node, False
            key_node, node = pair
        elif isinstance(node, yaml.SequenceNode) and isinstance(part, int) and 0 <= part < len(node.value):
            key_node, node = None, node.value[part]
        else:
            return node, key_node, False
    return node, key_node, True


def _is_small(node):
    return isinstance(node, yaml.ScalarNode) or getattr(node, "flow_style", False)


def problem_range(problem, root, lines, error_line=None):
    """Range to underline for a Problem in a text composed as `root` (None when unreadable).

    `error_line` is the line of the syntax error found by compose(), used for the
    problem of a file that cannot be read."""
    path = getattr(problem, "path", ())
    target = getattr(problem, "target", "value")
    if problem.line is not None and not path:
        if error_line is not None and error_line != problem.line:
            return line_range(lines, error_line)
        return line_range(lines, problem.line, problem.column or 0)
    if root is None:
        return line_range(lines, 0)
    node, key_node, found = _walk(root, path)
    if target == "document" or not path:
        if found and path:
            return _node_range(key_node or node, lines)
        return line_range(lines, root.start_mark.line)
    if not found:
        return _node_range(key_node, lines) if key_node is not None else line_range(lines, node.start_mark.line)
    if target == "key" and key_node is not None:
        return _node_range(key_node, lines)
    if target == "value":
        if _is_small(node):
            return _node_range(node, lines)
        name = _QUOTED.search(str(problem))
        if name and isinstance(node, yaml.MappingNode):
            named = next((k for k, _ in node.value if _same_key(k, name.group(1))), None)
            if named is not None:
                return _node_range(named, lines)
    if key_node is not None:
        return _node_range(key_node, lines)
    return line_range(lines, node.start_mark.line, node.start_mark.column)
