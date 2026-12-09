"""List the branch arms that no test takes, from lcov coverage files."""

import sys

USAGE = "usage: arms.py <lcov>..."


def _parse_taken(text):
    """Return the taken count of a BRDA field: 0 for "-", an int, or None when invalid."""
    if text == "-":
        return 0
    try:
        return int(text)
    except ValueError:
        return None


def _parse_brda(fields):
    """Return (line, block, arm, taken) from BRDA fields, or None when malformed."""
    if len(fields) < 4:
        return None
    try:
        line = int(fields[0])
    except ValueError:
        return None
    taken = _parse_taken(fields[3])
    if taken is None:
        return None
    return line, fields[1], fields[2], taken


def _read_records(path):
    """Return (file, line, block, arm, taken) for each well-formed BRDA line in one lcov file."""
    records = []
    source = None
    try:
        with open(path, encoding="utf-8") as handle:
            for raw in handle:
                text = raw.strip()
                if text.startswith("SF:"):
                    source = text[3:]
                elif text.startswith("BRDA:") and source is not None:
                    parsed = _parse_brda(text[5:].split(","))
                    if parsed is not None:
                        line, block, arm, taken = parsed
                        records.append((source, line, block, arm, taken))
    except UnicodeDecodeError as error:
        raise ValueError("%s is not valid UTF-8: %s" % (path, error)) from error
    return records


def _collect(lcov_paths):
    """Return (known, taken): known maps each arm key to its file:line place, taken is the set of taken arm keys."""
    known = {}
    taken = set()
    for path in lcov_paths:
        for source, line, block, arm, taken_count in _read_records(path):
            key = (source, line, block, arm)
            known[key] = (source, line)
            if taken_count >= 1:
                taken.add(key)
    return known, taken


def _format_place(place):
    """Return the "file:line" string for a (file, line) place."""
    return "%s:%d" % place


def untaken_arms(lcov_paths):
    """Return the sorted "file:line" entries of arms that no given lcov file takes."""
    known, taken = _collect(lcov_paths)
    places = {place for key, place in known.items() if key not in taken}
    return [_format_place(place) for place in sorted(places)]


def main(argv):
    """Print the untaken arms of the given lcov files; return the exit status."""
    if not argv:
        sys.stderr.write(USAGE + "\n")
        return 2
    try:
        entries = untaken_arms(argv)
    except (OSError, ValueError) as error:
        sys.stderr.write("arms.py: %s\n" % error)
        return 2
    for entry in entries:
        print(entry)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
