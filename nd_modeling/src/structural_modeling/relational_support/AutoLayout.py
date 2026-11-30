import math

class AutoLayout:
    """Deterministic grid with related tables grouped by dependency depth."""
    WIDTH = 330
    ROW = 25
    GAP = 100

    @classmethod
    def height(cls, table):
        return cls.ROW * (1 + len(table['fields']) + len(table['indexes']))

    @classmethod
    def arrange(cls, tables):
        names = {t['name'] for t in tables}
        deps = {t['name']: {f['table'] for f in t['foreign_keys']
                 if f['table'] in names and f['table'] != t['name']} for t in tables}
        levels = {}
        remaining = set(names)
        while remaining:
            ready = sorted(n for n in remaining if deps[n] <= levels.keys())
            if not ready:
                ready = [min(remaining)]  # deterministic cycle break
            for n in ready:
                levels[n] = 1 + max((levels[d] for d in deps[n] if d in levels), default=-1)
                remaining.remove(n)
        positions = {}
        heights = {}
        for t in sorted(tables, key=lambda x:(levels[x['name']],x['name'])):
            level = levels[t['name']]
            y = heights.get(level,0)
            positions[t['name']] = (level*(cls.WIDTH+cls.GAP), y)
            heights[level] = y + cls.height(t) + cls.GAP
        return positions
