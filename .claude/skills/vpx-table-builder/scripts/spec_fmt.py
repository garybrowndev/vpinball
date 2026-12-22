"""Write a title spec in its house format, so a scripted edit shows as a small diff.

The format: json indent 2, except each item of "parts" and "shots" sits on one line. Use dump_spec() from an edit
script, or run this file on a spec to reformat it in place:  python spec_fmt.py titles/<title>/spec.json
"""
import json
import sys

ONE_LINE_LISTS = ('parts', 'shots', 'lamps', 'unplaced')   # 'lamps': a lights file (titles/<set>/lights-*.json), one lamp a line; 'unplaced': new_title.py


def dumps_spec(spec):
    lines = ['{']
    keys = list(spec)
    for i, k in enumerate(keys):
        comma = ',' if i < len(keys) - 1 else ''
        v = spec[k]
        if k in ONE_LINE_LISTS and isinstance(v, list):
            lines.append('  %s: [' % json.dumps(k))
            for j, item in enumerate(v):
                lines.append('    ' + json.dumps(item, ensure_ascii=False) + (',' if j < len(v) - 1 else ''))
            lines.append('  ]' + comma)
        else:
            body = json.dumps(v, indent=2, ensure_ascii=False).replace('\n', '\n  ')
            lines.append('  %s: %s%s' % (json.dumps(k), body, comma))
    lines.append('}')
    return '\n'.join(lines) + '\n'


def dump_spec(spec, path):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(dumps_spec(spec))


if __name__ == '__main__':
    p = sys.argv[1]
    with open(p, encoding='utf-8') as f:
        dump_spec(json.load(f), p)
