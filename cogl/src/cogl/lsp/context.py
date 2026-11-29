"""Where the cursor is in a COGL file, read from the lines and their indentation.

While a file is being typed it is often not valid YAML, so nothing here parses
YAML. Each line is split into indentation, list dashes, a key and the text of
its value; the indentation of the lines above gives the stack of blocks
(``types > Zone > attributes``), and the line being typed says whether the
cursor is on a key, on a value, on a list item, or inside ``[...]`` / ``{...}``.

Two results:

  outline(text)              every block of the file with its keys, items and
                             their positions (used for names declared in the
                             file itself and for going to a definition);
  cursor_context(text, l, c) what is being typed at line l, character c.

A flow value (``[...]``, ``{...}``) is read on its own line only: COGL files
do not spread one over several lines, and a line being typed often leaves one
open.

Paths use the same convention as ``cogl.problems.Problem``: keys of mappings
and 0-based positions of list items, from the root of the file.
"""
import re
from dataclasses import dataclass, field

_KEY = re.compile(r"""^(?P<key>'[^']*'|"[^"]*"|[^\s'"{}\[\],#:][^#]*?)\s*:(?=\s|$)""")
_WORD = re.compile(r"[A-Za-z0-9_]+")


@dataclass
class Entry:
    """A key of a mapping written in block style."""
    key: str
    line: int
    column: int
    value: str | None          # text after the colon on the same line; None when empty
    value_column: int | None


@dataclass
class Item:
    """An item of a list written in block style."""
    line: int
    column: int                # column of the item's content, after the dash
    value: str | None          # the scalar written after the dash; None for a mapping or nothing


@dataclass(eq=False)
class Block:
    path: tuple
    kind: str                  # "map" or "seq"
    indent: int                # column of the keys (map) or of the dashes (seq)
    line: int                  # first line of the block
    entries: dict = field(default_factory=dict)
    items: list = field(default_factory=list)
    last_key: str | None = None


@dataclass
class Outline:
    blocks: list

    def block(self, path, before_line=None):
        """The block at a path: the last one starting at or before `before_line`, when given, else
        the first one (a block whose first key comes after the line being typed)."""
        found = first = None
        for block in self.blocks:
            if block.path == tuple(path):
                first = first or block
                if before_line is None or block.line <= before_line:
                    found = block
        return found or first

    def keys(self, path):
        block = self.block(path)
        return list(block.entries) if block and block.kind == "map" else []

    def entry(self, path, key):
        block = self.block(path)
        return block.entries.get(key) if block and block.kind == "map" else None

    def value(self, path, key):
        """The scalar or flow value of a key, read as YAML when possible."""
        entry = self.entry(path, key)
        return scalar(entry.value) if entry and entry.value is not None else None

    def item_count(self, path):
        block = self.block(path)
        return len(block.items) if block and block.kind == "seq" else 0


@dataclass
class Context:
    """What is being typed at the cursor.

    mode   "key"   a key of the mapping at `path`;
           "value" the value of `key` in the mapping at `path`;
           "item"  item `index` of the list at `path`.
    """
    mode: str
    path: tuple
    prefix: str
    start: int                         # column where the prefix starts
    key: str | None = None
    index: int | None = None
    siblings: frozenset = frozenset()  # keys already in the mapping, the one being typed excluded
    items: tuple = ()                  # items already in the list
    flow: bool = False

    @property
    def value_path(self):
        """Path of what is being typed: the mapping (key mode), the key's value or the item."""
        if self.mode == "value":
            return self.path + (self.key,)
        if self.mode == "item":
            return self.path + (self.index,)
        return self.path


def scalar(text):
    """A raw YAML value without parsing errors: quotes removed, flow lists split."""
    text = (text or "").strip()
    if text.startswith("[") and text.endswith("]"):
        return [scalar(part) for part in _split_flow(text[1:-1])]
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "'\"":
        return text[1:-1]
    if text in ("", "~", "null"):
        return None
    if text in ("true", "false"):
        return text == "true"
    return text


def _split_flow(text):
    parts, depth, current, quote = [], 0, "", None
    for ch in text:
        if quote:
            current += ch
            quote = None if ch == quote else quote
            continue
        if ch in "'\"":
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(current)
            current = ""
            continue
        current += ch
    if current.strip():
        parts.append(current)
    return parts


def _unquote(key):
    key = key.strip()
    if len(key) >= 2 and key[0] == key[-1] and key[0] in "'\"":
        return key[1:-1]
    return key


def strip_comment(text):
    """The line without its comment ('#' at the start or after a space, outside quotes)."""
    quote = None
    for i, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = None
            continue
        if ch in "'\"" and (i == 0 or text[i - 1] in " [{,:"):
            quote = ch
        elif ch == "#" and (i == 0 or text[i - 1] in " \t"):
            return text[:i]
    return text


def _split(text):
    """(indent, columns of the dashes, column of the content, content) of a line."""
    indent = len(text) - len(text.lstrip(" "))
    column, dashes = indent, []
    while text[column:column + 2] == "- " or text[column:] == "-":
        dashes.append(column)
        column += 1
        while column < len(text) and text[column] == " ":
            column += 1
    return indent, dashes, column, text[column:]


class _Builder:
    def __init__(self):
        self.root = Block((), "map", 0, 0)
        self.stack = [self.root]
        self.blocks = [self.root]
        self.skip_deeper_than = None   # inside a block scalar (| or >) started at this column

    def snapshot(self):
        return [(b.path, b.kind, b.indent, b.last_key, len(b.items)) for b in self.stack]

    def _push(self, block):
        self.stack.append(block)
        self.blocks.append(block)
        return block

    def _child_path(self, top):
        if top.kind == "map":
            return top.path + (top.last_key,)
        return top.path + (max(len(top.items) - 1, 0),)

    def _dash(self, column, line):
        """Opens a new item of the list whose dashes are at `column`; returns the list."""
        while len(self.stack) > 1 and self.stack[-1].indent > column:
            self.stack.pop()
        top = self.stack[-1]
        if not (top.kind == "seq" and top.indent == column):
            top = self._push(Block(self._child_path(top), "seq", column, line))
        return top

    def _key(self, column, line, key, value, value_column):
        while len(self.stack) > 1 and (self.stack[-1].indent > column
                                       or (self.stack[-1].kind == "seq" and self.stack[-1].indent == column)):
            self.stack.pop()
        top = self.stack[-1]
        if top is self.root and not top.entries:
            top.indent = column
        if not (top.kind == "map" and top.indent == column):
            top = self._push(Block(self._child_path(top), "map", column, line))
        top.entries.setdefault(key, Entry(key, line, column, value, value_column))
        top.last_key = key
        if value is not None and value[:1] in "|>":
            self.skip_deeper_than = column

    def line(self, number, raw):
        text = strip_comment(raw).rstrip()
        if not text.strip():
            return
        indent, dashes, column, content = _split(text)
        if self.skip_deeper_than is not None:
            if indent > self.skip_deeper_than:
                return
            self.skip_deeper_than = None
        for position, dash in enumerate(dashes):
            seq = self._dash(dash, number)
            is_last = position == len(dashes) - 1
            match = _KEY.match(content) if is_last else None
            seq.items.append(Item(number, column, None if match or not is_last else (content or None)))
        match = _KEY.match(content)
        if match:
            rest = content[match.end():]
            value = rest.strip() or None
            value_column = column + match.end() + (len(rest) - len(rest.lstrip())) if value else None
            if dashes:
                seq = self.stack[-1]
                item_map = self._push(Block(seq.path + (len(seq.items) - 1,), "map", column, number))
                item_map.indent = column
            self._key(column, number, _unquote(match.group("key")), value, value_column)


def outline(text):
    builder = _Builder()
    for number, raw in enumerate(text.split("\n")):
        builder.line(number, raw)
    return Outline(builder.blocks)


# --- Cursor -------------------------------------------------------------------------
def _place_key(stack, column):
    """Path of the mapping a key written at `column` belongs to, from a snapshot of the stack."""
    stack = list(stack)
    while len(stack) > 1 and (stack[-1][2] > column or (stack[-1][1] == "seq" and stack[-1][2] == column)):
        stack.pop()
    path, kind, indent, last_key, count = stack[-1]
    if kind == "map" and (indent == column or len(stack) == 1 and last_key is None):
        return path
    if kind == "map":
        return path + (last_key,)
    return path + (max(count - 1, 0),)


def _place_dash(stack, column):
    """(path of the list, index of the new item) for a dash written at `column`."""
    stack = list(stack)
    while len(stack) > 1 and stack[-1][2] > column:
        stack.pop()
    path, kind, indent, last_key, count = stack[-1]
    if kind == "seq" and indent == column:
        return path, count
    if kind == "map":
        return path + (last_key,), 0
    return path + (max(count - 1, 0),), 0


def _flow_context(value_path, text, start_column):
    """Context inside a flow value: `text` is the value at `value_path` up to the cursor."""
    base = value_path
    frames = []   # [kind, path, key, keys, items, state, token, token_start]
    quote = None
    for offset, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = None
            if frames:
                frames[-1][6] += ch
            continue
        top = frames[-1] if frames else None
        if ch in "{[":
            if top is None:
                value_path = base
            elif top[0] == "map":
                value_path = top[1] + (top[2],)
            else:
                value_path = top[1] + (len(top[4]),)
            kind = "map" if ch == "{" else "seq"
            frames.append([kind, value_path, None, set(), [], "key" if kind == "map" else "item", "",
                           start_column + offset + 1])
        elif ch in "}]" and top is not None:
            frames.pop()
            if frames:
                frames[-1][6] = ""
                frames[-1][5] = "done"
        elif top is None:
            continue
        elif ch == ",":
            if top[0] == "seq" and top[5] != "done":
                top[4].append(scalar(top[6]))
            top[5] = "key" if top[0] == "map" else "item"
            top[6], top[7] = "", start_column + offset + 1
        elif ch == ":" and top[0] == "map" and top[5] == "key" and (offset + 1 == len(text) or text[offset + 1] == " "):
            top[2] = _unquote(top[6])
            top[3].add(top[2])
            top[5], top[6], top[7] = "value", "", start_column + offset + 1
        else:
            if ch in "'\"" and not top[6].strip():
                quote = ch
            top[6] += ch
    if not frames:
        return None
    kind, frame_path, frame_key, keys, items, state, token, token_start = frames[-1]
    prefix = token.lstrip().lstrip("'\"")
    start = start_column + len(text) - len(prefix)
    if state == "done":
        return None
    if kind == "map" and state == "key":
        return Context("key", frame_path, prefix, start, siblings=frozenset(keys - {_unquote(token)}), flow=True)
    if kind == "map":
        return Context("value", frame_path, prefix, start, key=frame_key, siblings=frozenset(keys), flow=True)
    return Context("item", frame_path, prefix, start, index=len(items), items=tuple(items), flow=True)


def cursor_context(text, line, character, tree=None):
    """Context of the cursor at (line, character), both 0-based; None in a comment."""
    lines = text.split("\n")
    builder = _Builder()
    snapshot = None
    for number, raw in enumerate(lines):
        if number == line:
            snapshot = builder.snapshot()
        builder.line(number, raw)
    if snapshot is None:
        snapshot = builder.snapshot()
    tree = tree or Outline(builder.blocks)
    current = lines[line] if line < len(lines) else ""
    before = current[:character]
    if strip_comment(before) != before:
        return None
    indent, dashes, column, content = _split(before)
    stack = list(snapshot)
    list_path = index = None
    for dash in dashes:
        list_path, index = _place_dash(stack, dash)
        stack.append((list_path, "seq", dash, None, index + 1))
        stack.append((list_path + (index,), "map", column, None, 0))
    match = _KEY.match(content)
    if match:
        key = _unquote(match.group("key"))
        map_path = list_path + (index,) if dashes else _place_key(stack, column)
        rest = content[match.end():]
        value_start = column + match.end() + (len(rest) - len(rest.lstrip()))
        block = tree.block(map_path, line)
        siblings = frozenset(block.entries) if block and block.kind == "map" else frozenset()
        if rest.lstrip()[:1] in ("{", "["):
            return _flow_context(map_path + (key,), rest.lstrip(), value_start)
        prefix = rest.strip().lstrip("'\"")
        return Context("value", map_path, prefix, character - len(prefix), key=key, siblings=siblings)
    if content.lstrip()[:1] in ("{", "[") and dashes:
        return _flow_context(list_path + (index,), content.lstrip(), column + len(content) - len(content.lstrip()))
    prefix = content.strip().lstrip("'\"")
    start = character - len(prefix)
    if dashes:
        block = tree.block(list_path, line)
        items = tuple(scalar(i.value) for i in block.items if i.line != line) if block and block.kind == "seq" else ()
        return Context("item", list_path, prefix, start, index=index, items=items)
    map_path = _place_key(stack, len(before) if not content else column)
    block = tree.block(map_path, line)
    siblings = frozenset(k for k, e in block.entries.items() if e.line != line) if block and block.kind == "map" \
        else frozenset()
    return Context("key", map_path, prefix, start, siblings=siblings)


def word_at(text, line, character):
    """(word, start, end) of the name under the cursor, or None."""
    lines = text.split("\n")
    if line >= len(lines):
        return None
    for match in _WORD.finditer(lines[line]):
        if match.start() <= character <= match.end():
            return match.group(), match.start(), match.end()
    return None
