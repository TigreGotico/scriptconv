"""Record files: write, read and compare. No import of scriptconv."""
import json

KEY_FIELDS = ("type", "backend", "lang", "chunk", "keep_punctuation", "line")


class RecordFileError(ValueError):
    """A file that is not a complete record file."""


def _key(record):
    return [record.get(field, "") for field in KEY_FIELDS]


def _line(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"


def write(path, items, header):
    """Write *header* and the records of *items*, sorted by key; the count of records."""
    rows = sorted(((_key(item), item["result"]) for item in items), key=lambda row: repr(row[0]))
    with open(path, "w", encoding="utf-8") as out:
        out.write(_line({"header": {**header, "records": len(rows)}}))
        out.writelines(_line({"k": key, "r": result}) for key, result in rows)
    return len(rows)


def _parse(path, number, row):
    try:
        return json.loads(row)
    except json.JSONDecodeError:
        raise RecordFileError(f"{path}: line {number} is not JSON") from None


def read(path):
    """``(header, {key: result})`` of a record file, with each ``same_as`` read back.

    Raises:
        RecordFileError: If the file is cut short, has no header, holds a key twice or
            names a record that it does not hold.
    """
    try:
        with open(path, encoding="utf-8") as source:
            text = source.read()
    except (OSError, UnicodeDecodeError) as e:
        raise RecordFileError(f"{path}: {e}") from None
    # a line separator of JSON text is "\n" only: a string may hold U+2028
    rows = text.split("\n")
    if rows.pop() != "":
        raise RecordFileError(f"{path}: the file is truncated, its last line has no end")
    first = _parse(path, 1, rows[0]) if rows else None
    header = first.get("header") if isinstance(first, dict) else None
    if not isinstance(header, dict) or not {"records", "linguatag"} <= header.keys():
        raise RecordFileError(f"{path}: the first line is no header")
    if len(rows) - 1 != header["records"]:
        raise RecordFileError(f"{path}: the file is truncated or changed, its header says "
                              f"{header['records']} records and it holds {len(rows) - 1}")
    found = {}
    for number, row in enumerate(rows[1:], 2):
        record = _parse(path, number, row)
        if not (isinstance(record, dict) and isinstance(record.get("k"), list) and "r" in record
                and len(record["k"]) == len(KEY_FIELDS)
                and not any(isinstance(part, (dict, list)) for part in record["k"])):
            raise RecordFileError(f"{path}: line {number} is no record")
        key = tuple(record["k"])
        if key in found:
            raise RecordFileError(f"{path}: line {number} repeats the key {list(key)}")
        found[key] = record["r"]
    for key, result in found.items():
        if isinstance(result, dict) and "same_as" in result:
            chunk, keep = result["same_as"].split("/")
            target = (*key[:3], chunk, keep == "1", key[5])
            if target not in found:
                raise RecordFileError(f"{path}: the key {list(key)} names a record that is not there")
            found[key] = found[target]
    return header, found


def _first_difference(a, b, path="result"):
    """The path and the two values at the first place where *a* and *b* differ."""
    if isinstance(a, dict) and isinstance(b, dict):
        for name in sorted(a.keys() | b.keys()):
            if a.get(name) != b.get(name):
                return _first_difference(a.get(name), b.get(name), f"{path}.{name}")
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for index, (x, y) in enumerate(zip(a, b)):
            if x != y:
                return _first_difference(x, y, f"{path}[{index}]")
    return path, a, b


def describe(key, a, b):
    """One difference in a readable form."""
    name = " ".join(f"{field}={value!r}" for field, value in zip(KEY_FIELDS, key) if value != "")
    path, x, y = _first_difference(a, b)
    return (f"{name}\n  at {path}\n  A: {json.dumps(x, ensure_ascii=False)[:300]}"
            f"\n  B: {json.dumps(y, ensure_ascii=False)[:300]}")


def compare(path_a, path_b):
    (header_a, a), (header_b, b) = read(path_a), read(path_b)
    if header_a["linguatag"] != header_b["linguatag"]:
        print(f"linguatag: A {header_a['linguatag']}, B {header_b['linguatag']}")
    differ = [key for key in sorted(a.keys() & b.keys(), key=repr) if a[key] != b[key]]
    only_a, only_b = sorted(a.keys() - b.keys(), key=repr), sorted(b.keys() - a.keys(), key=repr)
    print(f"records: A {len(a)}, B {len(b)}; differ {len(differ)}; only in A {len(only_a)}, only in B {len(only_b)}")
    for label, keys in (("A", only_a), ("B", only_b)):
        for key in keys[:10]:
            print(f"only in {label}: {key}")
    for key in differ[:10]:
        print(describe(key, a[key], b[key]))
    return 1 if differ or only_a or only_b else 0
