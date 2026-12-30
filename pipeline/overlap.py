# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Union of UV regions with at least two covers. Works on convex CCW fragments."""
from collections import defaultdict


def area(p):
    return abs(sum(x*v - y*u for (x, y), (u, v) in zip(p, p[1:] + p[:1]))) * 0.5


def ccw(tri):
    p = tri.tolist()
    (x, y), (u, v), (a, b) = p
    return p if (u-x)*(b-y) > (v-y)*(a-x) else p[::-1]


def split(poly, a, b):
    inside, outside = [], []
    x, y = a
    dx, dy = b[0]-x, b[1]-y
    p = poly[-1]
    last = dx*(p[1]-y)-dy*(p[0]-x)
    for q in poly:
        side = dx*(q[1]-y)-dy*(q[0]-x)
        if (last < 0) != (side < 0):
            t = last/(last-side)
            hit = [p[0]+t*(q[0]-p[0]), p[1]+t*(q[1]-p[1])]
            inside.append(hit)
            outside.append(hit)
        (inside if side >= 0 else outside).append(q)
        p, last = q, side
    return inside, outside


def partition(poly, cutter):
    rest = []
    for a, b in zip(cutter, cutter[1:] + cutter[:1]):
        poly, out = split(poly, a, b)
        if len(out) >= 3 and area(out) > 1e-16:
            rest.append(out)
        if len(poly) < 3:
            return [], rest
    return poly, rest


def cells(poly):
    xs, ys = zip(*poly)
    for x in range(int(min(xs)*64), int(max(xs)*64)+1):
        for y in range(int(min(ys)*64), int(max(ys)*64)+1):
            yield x, y


def measure(uv, a, b, charts, approved):
    # Insert each intersection once. Subtract all earlier intersections before
    # counting it so three identical UV charts do not triple the reported area.
    grid, seen = defaultdict(list), []
    union = 0.0
    pair_areas = defaultdict(float)
    unexpected = 0
    examples = []
    for i, j in zip(a, b):
        hit, _ = partition(ccw(uv[i]), ccw(uv[j]))
        if not hit:
            continue
        key = tuple(sorted((int(charts[i]), int(charts[j]))))
        pair_areas[key] += area(hit)
        if key not in approved:
            unexpected += 1
            if len(examples) < 14:
                examples.append([int(i), int(j)])
        nearby = set()
        for cell in cells(hit):
            nearby.update(grid[cell])
            grid[cell].append(len(seen))
        pieces = [hit]
        for idx in sorted(nearby):
            pieces = [q for p in pieces for q in partition(p, seen[idx])[1]]
            if not pieces:
                break
        union += sum(map(area, pieces))
        seen.append(hit)
    return union, pair_areas, unexpected, examples
