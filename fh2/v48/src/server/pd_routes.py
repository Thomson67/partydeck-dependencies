"""Private race geometry from an installed FH2 (GPL-3.0).
Modified 2026-12-27 for local PartyDeck tests: validate curved sprint grids.
Format reference: https://fh2mods.com/developers/docs/guide/10-file-formats
No game data is bundled, transmitted as a file, or written to disk.
"""
import bisect
from contextlib import closing
import math
import os
import re
import struct
import xml.etree.ElementTree as ET

import roadtrip

MAX_BYTES = 4 * 1024 * 1024
SEGMENT = struct.Struct('<4qIII4x')
POINT = struct.Struct('<8f8h')


def child(directory, name):
    # Both Proton's virtual drive and a case-sensitive mount.
    candidate = os.path.join(directory, name)
    if os.path.exists(candidate):
        return candidate
    for entry in os.listdir(directory):
        if entry.casefold() == name.casefold():
            return os.path.join(directory, entry)
    raise FileNotFoundError(name)


def locators(root, world, route):
    """NT transforms use row vectors. Rows three and four give heading and origin."""
    try:
        path = child(child(child(child(root, 'tracks'), world), 'trackroutes'), f'Route{route}.nt')
        with open(path, 'rb') as f:
            data = f.read(1024*1024+1)
        if len(data)>1024*1024 or b'<!' in data:
            return {}
        markers = {}
        for loc in ET.fromstring(data).findall('Locator'):
            name, matrix = loc.find('Name'), loc.find('SceneTransform')
            if name is None or matrix is None:
                continue
            key = name.get('value','').lower()
            if key != 'finish_line' and not re.fullmatch('start_location_[0-9]{3}',key):
                continue
            pos, facing = (tuple(float(matrix.attrib[f'value._{row}{i}']) for i in (1,2,3))
                           for row in (4,3))
            if all(abs(x) < 1e6 for x in pos) and .9 < math.hypot(*facing) < 1.1:
                markers[key] = (pos, facing)
        return markers
    except (OSError, KeyError, ValueError, LookupError, ET.ParseError):
        return {}


def route_file(db, track):
    with closing(roadtrip._db(db)) as c:
        row = c.execute('SELECT Route,MediaName,IsReverse FROM Tracks WHERE Id=?', (track,)).fetchone()
    if not row:
        raise ValueError('track missing from Tracks')
    route, world, reverse = row
    if not isinstance(route, int) or not 0 <= route <= 999999 or not isinstance(world, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', world):
        raise ValueError('unsupported track mapping')
    media = os.path.dirname(db)
    if os.path.basename(media).lower() == 'stripped':
        media = os.path.dirname(media)
    name = f'Route{route}.owt'
    for folder in dict.fromkeys((os.path.basename(media), 'media', 'mediapc')):
        try:
            root = child(os.path.dirname(media), folder)
            path = child(child(child(child(root, 'openworld'), world), 'aitracks'), name)
            with open(path, 'rb') as f:
                return route, bool(reverse), f.read(MAX_BYTES + 1), locators(root,world,route)
        except FileNotFoundError:
            continue
    raise ValueError(name + ' not found')


def unpack(data):
    if not 64 <= len(data) <= MAX_BYTES or data[:16] != data[-16:]:
        raise ValueError('OWT envelope')
    magic, version, _, size, a, b, ns, np, sentinel, pad = struct.unpack_from('<4sIIIQQIIiI', data)
    if (magic, version, a, b, sentinel, pad) != (b'FTWO', 3, 0, 0, -1, 0):
        raise ValueError('OWT layout')
    if size != len(data)-32 or not 1 <= ns <= 8192 or np < 3 or size != 32 + 48*(ns+np):
        raise ValueError('OWT size or counts')
    segments = []
    for i in range(ns):
        start, x, y, z, count, n, flags = SEGMENT.unpack_from(data, 48+i*48)
        links = (x, y, z)[:n]
        if (n > 3 or not count or start < 0 or start+count > np
                or any(not 0 <= k < ns for k in links) or len(set(links)) != n):
            raise ValueError('OWT invalid segment')
        segments.append((start, count, links, flags))
    # Follow the main path, never string a fork and its alternate end to end.
    seen, points = set(), []
    index = total = 0
    while index not in seen:
        seen.add(index)
        start, count, links, _ = segments[index]
        total += count
        if total > np+ns:
            raise ValueError('OWT overlapping segments')
        for k in range(start, start+count):
            p = POINT.unpack_from(data, 48*(1+ns+k))
            center, side = p[:3], p[4:7]
            width = math.hypot(*side)
            if not all(abs(v) < 1e6 for v in center) or not .1 < width < 100:
                raise ValueError('OWT coordinates')
            if points:
                step = math.dist(center, points[-1][0])
                if step > 60:
                    raise ValueError('OWT discontinuity')
                if step < .05:
                    continue
            points.append((center, side, width, max(-1., p[10]/32767)))
        if not links:
            return points, False
        index = next((k for k in links if segments[k][3] & 1), links[0])
    if index != 0 or not points or math.dist(points[-1][0], points[0][0]) > 60:
        raise ValueError('OWT broken circuit')
    if math.dist(points[-1][0], points[0][0]) < .05:
        points.pop()
    return points, True


def on_road(point, lane):
    center, side, width, chi = point
    # Reserve room for half the car on either side. Compress the ideal
    # line towards the centre where two opponents need to run abreast.
    room = max(0., width-1.)
    offset = max(-room, min(room, chi*max(0., room-1.35)+lane))/width
    return tuple(c+offset*v for c, v in zip(center, side))


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def delta(a,b):
    return tuple(x-y for x,y in zip(a,b))


def align(points, loop, markers):
    # The first sample of a circuit can be far from the finish gantry.
    # Rotate the ring at the closest 3D sample and check its heading.
    finish = markers.get('finish_line')
    start = markers.get('start_location_000')
    if not finish:
        return points
    pos, facing = finish
    i = min(range(len(points)), key=lambda k:math.dist(pos,points[k][0]))
    if math.dist(pos,points[i][0]) > 18:
        raise ValueError('finish off the OWT line')
    if loop:
        points = points[i:] + points[:i]
        direction = delta(points[3][0],points[-3][0])
        if dot(facing,direction)<0:
            points = [points[0]] + points[:0:-1]
    elif start:
        a = min(range(len(points)),key=lambda k:math.dist(start[0],points[k][0]))
        if i<a:
            points = points[::-1]
            a,i = len(points)-1-a,len(points)-1-i
        if i-a < 7:
            raise ValueError('NT start/finish too close')
        points = points[a:i+1]
    return points


class RouteLine:
    def __init__(self, data, reverse, laps, model, cls, pi, markers=None):
        points, loop = unpack(data)
        if len(points) < 8 or not 1 <= laps <= 10 or (not loop and laps != 1):
            raise ValueError('OWT incompatible laps or short track')
        if reverse:
            points = [points[0]] + points[:0:-1] if loop else points[::-1]
        points = align(points, loop, markers or {})
        if loop:
            points.append(points[0])
        self.points, self.loop, self.laps = points, loop, laps
        self.model, self.cls, self.pi = model, cls, pi
        xyz = [on_road(p, 0.) for p in points]
        dist = [0.]
        for a,b in zip(xyz,xyz[1:]):
            dist.append(dist[-1]+math.dist(a,b))
        self.dist = dist
        self.lap = dist[-1]
        self.length = self.lap*laps
        if self.lap < 50:
            raise ValueError('OWT line too short')
        self.speed = self.profile(xyz)
        self.grid, self.frames = {}, {}
        # Project each actual starting slot onto the approach. Preserve
        # exact grid coordinates, easing into the racing lane after launch.
        for slot in range(12):
            mark = (markers or {}).get(f'start_location_{slot:03d}')
            if not mark:
                continue
            pos, forward = mark
            if loop:
                i = min(range(bisect.bisect_left(dist,self.lap-220.),len(dist)),
                        key=lambda k:math.dist(pos,xyz[k]))
                s = dist[i]-self.lap
            else:
                s = min(0.,dot(delta(pos,xyz[0]),forward))
            if s < -220.:
                continue
            # A sprint has no OWT samples behind pole. Its straight-line
            # extrapolation can miss the last rows on a curved approach.
            # Admit those markers only when the previous row corroborates
            # distance, direction and order. Never relax the circuit check.
            gap = math.dist(self.location(s,0.)[0],pos)
            if gap > 16:
                prev = self.frames.get(slot-1)
                if loop or not prev or gap > 30 or s >= self.grid[slot-1][0]:
                    continue
                span = delta(prev[0],pos)
                if not (4 < dot(span,forward) < 16 and math.hypot(*span) < 18
                        and dot(prev[1],forward) > .85):
                    continue
            side = points[self.index(s)][1]
            lateral = dot(delta(pos,self.location(s,0.)[0]),side)
            # Compare the two grid columns to each other. The racing
            # line can pass to the same side of both columns.
            pair = (markers or {}).get(f'start_location_{slot ^ 1:03d}')
            if pair and dot(pair[1], forward) > .85:
                dp = delta(pos,pair[0])
                longitudinal = dot(dp,forward)/dot(forward,forward)
                cross = delta(dp,tuple(longitudinal*v for v in forward))
                across = dot(cross, side)/math.hypot(*side)
                if math.hypot(*dp) < 18 and 2 < abs(across) < 9:
                    lateral = across
            lane = 1.35 if lateral >= 0 else -1.35
            shift = delta(pos,self.location(s,lane)[0])
            self.grid[slot] = s,lane,shift
            self.frames[slot] = pos,forward

    def profile(self, xyz):
        # Curvature from a three-point circle on the horizontal plane.
        # Apply braking in advance, including the circuit seam. Units: m/s.
        speed = []
        last = len(xyz)-1
        for i, b in enumerate(xyz):
            a,c = ((xyz[(i-5)%last],xyz[(i+5)%last]) if self.loop
                   else (xyz[max(0,i-5)],xyz[min(last,i+5)]))
            ux,uz = b[0]-a[0], b[2]-a[2]
            vx,vz = c[0]-b[0], c[2]-b[2]
            denom = math.hypot(ux,uz)*math.hypot(vx,vz)*math.hypot(ux+vx,uz+vz)
            curve = 2*abs(ux*vz-uz*vx)/max(.001, denom)
            speed.append(max(8., min(29.+59.*self.pi, math.sqrt((7.+6.*self.pi)/max(.001,curve)))))
        for turn in range(2 if self.loop else 1):
            if self.loop:
                speed[-1] = speed[0] = min(speed[-1], speed[0])
            for i in range(last-1,-1,-1):
                speed[i] = min(speed[i], math.sqrt(speed[i+1]**2 + 17.*(self.dist[i+1]-self.dist[i])))
        return speed

    def along(self, s):
        if s >= self.length:
            return self.lap
        return s % self.lap if self.loop else s

    def index(self, s):
        return max(0, min(len(self.points)-2, bisect.bisect_right(self.dist, self.along(s))-1))

    def location(self, s, lane):
        i = self.index(s)
        j = self.index(6.)+1 if s < 0 and not self.loop else i+1
        a, b = on_road(self.points[i],lane), on_road(self.points[j],lane)
        f = (self.along(s)-self.dist[i])/max(.01,self.dist[j]-self.dist[i])
        return tuple(v+f*(w-v) for v,w in zip(a,b)), None
