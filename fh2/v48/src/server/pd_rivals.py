"""Experimental PartyDeck private races (GPL-3.0).
Modified 2026-12-27 for private racing: grid height, start, orientation, finish scoring and car variety.

Use the game's offline UserInfo profiles and stock vehicles. The server has
no solo AI runtime. Follow the local OWT line when available. A clean
human finish remains a fallback on tracks without a usable route.
"""
from collections import OrderedDict, defaultdict
from contextlib import closing
import bisect
import math
import random
import sqlite3
import struct

import drivatars
import gameopts
import nerd
import roadtrip
import pd_routes

PACE = dict(novice=.70, easy=.78, average=.86, above_average=.92,
            highly_skilled=.97, expert=1.02, pro=1.07, unbeatable=1.12)
STAMP = nerd.CAR_BODY_BITS - 32
MAX_FRAMES = 18000
MAX_LINES = 6
# Keep the original estimate for recording/replay and unlocated grids.
# On a known grid wait for human progress after the countdown, with a deadline.
LIGHTS_MS = 4500
MIN_GREEN_MS = 3000
GREEN_TIMEOUT_MS = 6000


def catalog(path):
    cars, buckets = {}, defaultdict(set)
    with closing(roadtrip._db(path)) as db:
        try:
            rows = db.execute('SELECT D.CarId,D.CarBucket FROM Data_Car_Buckets D '
                              'JOIN CarBuckets B ON B.Id=D.CarBucket WHERE B.ParentBucketId<>0')
        except sqlite3.Error:
            rows = db.execute('SELECT CarId,CarBucket FROM Data_Car_Buckets')
        for car, bucket in rows:
            if bucket:
                buckets[car].add(bucket)
        for car, name, cls, pi in db.execute('SELECT Id,MediaName,ClassID,PerformanceIndex '
                                             'FROM Data_Car WHERE ContentId=0 AND PerformanceIndex>0'):
            if not name or name.upper().startswith(('NUL_', 'TRAFFIC_')) or not car or cls not in range(8):
                continue
            if pi > 2:
                pi /= 1000
            if 0 < pi <= 1.1:
                cars[car] = (car, cls, pi, buckets[car])
    return cars


def finishes(path):
    """Hints for stock cars only. Never request the host's shared designs."""
    try:
        with closing(roadtrip._db(path)) as db:
            rows = db.execute(
                'SELECT d.Id,d.MediaName,c.RGB,d.HasRaceLivery,e.HasStripe,e.HasColor2 '
                'FROM Data_Car d LEFT JOIN Combo_Colors c ON c.Ordinal=d.Id AND c.Sequence=1 '
                'LEFT JOIN Combo_Colors_Exceptions e ON e.Ordinal=d.Id AND e.Sequence=1 '
                'WHERE d.ContentId=0')
            return {car: (name.split('_')[0], rgb, bool(race or stripe or two))
                    for car, name, rgb, race, stripe, two in rows if name}
    except sqlite3.Error:
        return {}


def profile_styles(records):
    # Rank values inside the installed cache. Avoid assuming absolute units
    # or treating a wristband (experience) as a skill/difficulty setting.
    def tidy(key):
        return ''.join(c for c in key.lower() if c.isalpha())

    rows = {}
    for rec in records:
        name = rec.get('GamerTag', '').strip()[:16]
        if not name or name in rows:
            continue
        info = rec.get('UserInfo', {})
        values = {tidy(k): v for d in (info.get('base', {}), info) for k, v in d.items()
                  if isinstance(v, (int, float)) and math.isfinite(v)}
        values['skill'] = rec.get('UserSkillLevel', 0)
        rows[name] = values
    def ranks(field):
        data = sorted(set(d[field] for d in rows.values() if field in d))
        return {v: i / max(1, len(data)-1) - .5 if len(data) > 1 else 0
                for i, v in enumerate(data)}
    fields = ('pace', 'timeratiomean', 'skill', 'temperament')
    scales = [ranks(k) for k in fields]
    styles = {}
    for name, row in rows.items():
        pace, ratio, skill, temper = (s.get(row.get(k), 0.) for k, s in zip(fields, scales))
        styles[name] = (1 + .06*pace - .06*ratio + .04*skill, temper)
    return styles


def player_values(r, p):
    result = {}
    for owner, msg, obj in r.history:
        if owner != p.index or obj['router'] != 1 or obj['id'] != p.player_id:
            continue
        payload = obj['payload']
        for k, (off, width) in (drivatars.player_fields(payload) or {}).items():
            result[k] = (payload.val >> off) & ((1 << width)-1)
    return result


def player_payload(payload, name, uid, car):
    # Rebuild sparse LobbyPlayer changes, including the stock selection.
    # Field ids as in FH2MP (GPL-3.0), native/internal/playersetup.
    fields = drivatars.player_fields(payload)
    if fields is None:
        raise ValueError('unknown PlayerData layout')
    model, cls, pi, _ = car
    stock = {1: 0, 2: 0, 4: uid, 5: 0, 7: 0, 81: cls, 82: drivatars._f32_bits(pi),
             94: (1 << 64)-1, 103: model, 106: 0, 107: 0, 144: 1}
    stock.update({k: 0 if k == 121 else 0xbf800000 for k in range(108, 144)})
    w = nerd.BitWriter()
    keys = set(fields)
    if 103 in keys:
        keys.update((81, 82, 144))
    for k in sorted(keys):
        w.bits(k, 8)
        if k == 3:
            w.bits(len(name), 5)
            for char in name:
                w.bits(ord(char) if ord(char) < 65536 else 63, 16)
        elif k in stock:
            w.bits(stock[k], drivatars.PLAYER_WIDTHS[k])
        else:
            off, width = fields[k]
            w.bits((payload.val >> off) & ((1 << width)-1), width)
    return w


def objects(r, p):
    # Only the current car, console and player. Collapse repeated updates
    # rather than replaying a session's entire history to every guest.
    ids = {1: p.player_id, 2: p.car_id, 3: p.console_id}
    creates, changes, latest = {}, {}, {}
    for owner, m, o in r.history:
        router = o['router']
        if owner != p.index or router not in ids or ids[router] != o['id']:
            continue
        if m == 7:
            creates[router] = o
        if router == 1:
            payload = o['payload']
            fields = drivatars.player_fields(payload)
            if fields is None:
                raise ValueError('unknown player update')
            for k, (off, width) in fields.items():
                latest[k] = ((payload.val >> off) & ((1 << width)-1), width)
        elif m == 8 and router == 2:
            changes[router] = o
    if len(creates) != 3 or not {3, 4, 103} <= latest.keys():
        raise ValueError('missing car, console or PlayerData')
    player = nerd.BitWriter()
    for k, (val, size) in sorted(latest.items()):
        player.bits(k, 8).bits(val, size)
    creates[1] = dict(creates[1], payload=player)
    return [(7, o) for o in creates.values()] + [(8, o) for o in changes.values()]


def event_key(r):
    state = gameopts.merge([(u.pos, u.val) for u in r.lobby_log.get((6, 0), ())])
    if not state or r.tag:
        return None
    opts = {k: v for k, (w, v) in gameopts.fields(*state).items()}
    track = opts.get(4)
    if not track or opts.get(418, 1) != 1 or not 1 <= opts.get(419, 1) <= 10:
        return None
    cls = opts.get(30, 255)
    race = None
    if r.rt:
        race = r.rt.race()
        cls = r.rt.cand['classes'][r.rt.winner]
    return (r.kind, track, race, opts.get(419, 1), opts.get(3), opts.get(5),
            cls, opts.get(31, 0), opts.get(32, 0))


class Recording:
    def __init__(self):
        self.points, self.scores = [], []
        self.bad = False

    def observe(self, ms, pos, body):
        if self.bad or ms < 0:
            return
        distance = 0.
        if self.points:
            prev, old, distance, _ = self.points[-1]
            dt = ms - prev
            if dt < 80:
                return
            delta = math.dist(pos, old)
            if dt > 1200 or delta > 4 + .145 * dt:
                self.bad = True
                return
            distance += delta
        elif ms > 2500:
            self.bad = True
            return
        if len(self.points) >= MAX_FRAMES:
            self.bad = True
            return
        # The old stamp and the sender's identity are never replayed.
        self.points.append((ms, pos, distance, (body.val & ((1 << STAMP)-1)) >> 96))

    def score(self, ms, msg, fields):
        if self.bad or not self.points or len(self.scores) >= 5000:
            return False
        if msg == 43 and self.scores and self.scores[-1][1] == 43 and ms-self.scores[-1][3] < 200:
            return False
        for kind, width, val in fields[1:]:
            if kind == 'blob' and (len(val) != 8 or not math.isfinite(struct.unpack('<d', val)[0])):
                self.bad = True
                return False
        self.scores.append((self.points[-1][2], msg, fields[1:], ms))
        return (msg == 45 and ms >= 8000 and ms-self.points[-1][0] < 1200
                and self.points[-1][2] > 100 and len(self.points) >= 40)


class Line:
    def __init__(self, trace, model, cls, pi):
        self.model, self.cls, self.pi = model, cls, pi
        self.points, self.scores = trace.points, trace.scores
        self.dist = [p[2] for p in self.points]
        self.length = self.dist[-1]
        self.speed = []
        # Smooth packet jitter over a short interval, anticipate bends.
        for i in range(len(self.points)):
            a = self.points[max(0, i-4)]
            b = self.points[min(len(self.points)-1, i+5)]
            self.speed.append(max(6., min(115., 1000*(b[2]-a[2])/max(1, b[0]-a[0]))))

    def index(self, s):
        return max(0, min(len(self.points)-2, bisect.bisect_right(self.dist, s)-1))

    def location(self, s, lane):
        i = self.index(max(0, s))
        a, b = self.points[i:i+2]
        if s < 0:
            b = self.points[self.index(5.)+1]
        xyz = a[1]
        delta = [v-u for u, v in zip(xyz, b[1])]
        dx, _, dz = delta
        scale = lane / max(.01, math.hypot(dx, dz))
        f = (s-a[2])/max(.01, b[2]-a[2])
        x, y, z = (u+f*v for u, v in zip(xyz, delta))
        return (x-dz*scale, y, z+dx*scale), (a if f < .5 else b)[3]


class CarPoses:
    """Keep auxiliary fields from the game. Compute orientation from the road."""
    MASK = ((1 << (344-192))-1) << 192
    ROTATION = ((1 << 48)-1) << 192

    @staticmethod
    def rotation(tangent):
        # CarPredictionFull contains x,y,z of a unit quaternion, in signed
        # 16-bit components with nonnegative implicit w. Axis +Z is forward.
        x,y,z = tangent
        yaw = .5*math.atan2(x,z)
        pitch = -.5*math.atan2(y,math.hypot(x,z))
        sy,cy = math.sin(yaw),math.cos(yaw)
        sp,cp = math.sin(pitch),math.cos(pitch)
        # Truncate towards zero to keep length <= 1 even near +/- pi.
        q = struct.pack('<3h', *(int(32767*u) for u in (cy*sp,sy*cp,-sy*sp)))
        return int.from_bytes(q,'little') << 192

    def __init__(self):
        self.by_heading = {}
        self.nearest = {}

    @staticmethod
    def heading(x, z):
        return round(math.atan2(x, z)*36/math.pi) % 72

    def observe(self, val):
        x, _, z = struct.unpack('<hhh', ((val >> 96) & ((1<<48)-1)).to_bytes(6, 'little'))
        if 1600 < math.hypot(x,z) < 22000:
            h = self.heading(x,z)
            if h not in self.by_heading:
                self.nearest.clear()
            self.by_heading[h] = val & self.MASK

    def packet(self, base, tangent, speed, yaw_rate, throttle, brake, *, launch=False):
        x, y, z = tangent
        h = self.heading(x, z)
        if self.by_heading and not (launch and base):
            if h not in self.nearest:
                self.nearest[h] = min(self.by_heading, key=lambda a: abs((a-h+36)%72-36))
            nearest = self.nearest[h]
            if abs((nearest-h+36)%72-36) <= 6:
                base = (base & ~self.MASK) | self.by_heading[nearest]
        # Neither a reversing player nor a stale pose can set the car's nose.
        base = (base & ~self.ROTATION) | self.rotation(tangent)
        # FH2MP velocity and spin, signed int16, 200 m/s and 10 rad/s.
        v = 32767*speed/(200*max(.001, math.hypot(x,y,z)))
        spin = round(32767*max(-1.,min(1., yaw_rate/10)))
        bits = int.from_bytes(struct.pack('<6h',round(x*v),round(y*v),round(z*v),0,spin,0), 'little')
        base &= ((1<<STAMP)-1) ^ ((1<<192)-1) ^ (65535<<344) ^ (15<<408)
        return (bits | (base>>96) | (throttle<<248) | (brake<<256)
                | (min(6, 1+int(speed/13))<<312))


class Driver:
    def __init__(self, bot, number, line, pace, style, poses):
        self.bot, self.line = bot, line
        self.temper = style[1]
        self.factor = pace * style[0] * (1 + .012*(number % 3 - 1))
        self.poses, self.base, self.heading = poses, None, None
        self.laps, self.progress_at = 0, 0.
        self.next_score, self.last_lap, self.best = 0, 0., math.inf

    def place(self, slot):
        self.s, self.v = -6.5*(slot//2), 0.
        self.target = self.lane = (-1 if slot%2 else 1) * 1.35
        self.slot = getattr(self.line,'grid',{}).get(slot)
        self.frame = getattr(self.line,'frames',{}).get(slot)
        self.grid_base = None
        self.ride_height = 0.
        if self.slot:
            self.s, self.lane, _ = self.slot
            self.target = self.lane
        self.origin = self.s
        self.slope = (0.,0.,0.)
        self.blend_distance = 45.
        if self.frame and self.slot:
            ahead = self.line.location(self.s + 1., self.lane)[0]
            rear = self.line.location(self.s - 1., self.lane)[0]
            self.slope = tuple(v-(a-b)*.5 for v,a,b in zip(self.frame[1],ahead,rear))
            if not self.line.loop:
                self.blend_distance = max(45., 15.-self.s)

    def position(self, s, lane):
        pos, pose = self.line.location(s,lane)
        if self.slot:
            start, _, shift = self.slot
            # Hermite correction matches the locator's position and
            # tangent on launch, then joins the road with zero residual.
            f = min(1.,max(0.,(s-start)/self.blend_distance))
            blend = 1.-f*f*(3.-2.*f)
            slope = (s-start)*(1.-f)**2
            pos = tuple(v+blend*d+slope*m for v,d,m in zip(pos,shift,self.slope))
        return pos, pose

    def network_position(self, xyz):
        # Route locators are at road level. CarPrediction uses the car origin.
        x,y,z = xyz
        return int.from_bytes(struct.pack('<fff', x,y+self.ride_height,z), 'little')

    def stationary(self, ms):
        body = self.poses.packet(self.grid_base, self.frame[1], 0., 0., 0, 0, launch=True)
        xyz = self.network_position(self.frame[0])
        return nerd.BitWriter().bits(xyz | (body << 96) | ((ms & 0xffffffff) << STAMP),
                                     nerd.CAR_BODY_BITS)

    def move(self, ms, dt, traffic, humans):
        line = self.line
        i = line.index(self.s)
        ahead = line.index(self.s + max(8., self.v*.9))
        speed = self.factor * min(line.speed[i], line.speed[ahead]+4.)
        lane = self.target
        # Close up safely or pass on the other side. The reference line
        # supplies road direction and velocity hints, never a live leader.
        gaps = [s-self.s for s, x in traffic if s > self.s and abs(x-lane) < 2.]
        if gaps and min(gaps) < 7 + self.v*.3:
            if all(abs(s-self.s)>9 or abs(x+lane)>2 for s, x in traffic):
                lane = -lane
            else:
                speed *= max(.1, min(gaps)/(8+self.v*.3))
        forecast = self.position(self.s + 5. + .2*self.v, lane)[0]
        if any(math.dist(forecast, p)<3 for p in humans):
            lane = -lane
            speed *= .78
        self.target = lane
        self.lane += max(-2*dt, min(2*dt, lane-self.lane))
        prev = self.v
        self.v += max(-13*dt, min((7.5 + 2*self.temper)*self.factor*dt, speed-self.v))
        self.s = min(line.length, self.s+self.v*dt)
        xyz, pose = self.position(self.s, self.lane)
        if pose is None:
            aim = self.position(self.s + 1., self.lane)[0]
            rear = self.position(self.s - 1., self.lane)[0]
            tangent = tuple(a-b for a,b in zip(aim,rear))
            heading = math.atan2(tangent[0],tangent[2])
            turn = 0 if self.heading is None else math.remainder(heading-self.heading, 2*math.pi)/dt
            self.heading = heading
            launch = self.s-self.origin < 12.
            pose = self.poses.packet(self.grid_base or self.base or 0, tangent, self.v, turn,
                                     235 if self.v>prev else 0, 180 if self.v<prev else 0,
                                     launch=launch)
            # Retain auxiliary fields for the next tick, without session bits.
            if not launch:
                self.base = ((self.base or 0) & ~CarPoses.MASK) | ((pose << 96) & CarPoses.MASK)
                self.grid_base = None
        val = self.network_position(xyz) | (pose << 96)
        return nerd.BitWriter().bits(val | ((ms & 0xffffffff) << STAMP), nerd.CAR_BODY_BITS)

    def route_scores(self, elapsed):
        out = []
        if self.s >= 0 and elapsed >= self.progress_at:
            self.progress_at = elapsed + .2
            out.append((43, [('u',32,drivatars._f32_bits(self.s/self.line.length)),('u',1,0)]))
        if self.s >= (self.laps+1)*self.line.lap:
            self.laps += 1
            lap = elapsed-self.last_lap
            self.best, self.last_lap = min(self.best,lap),elapsed
            times = [('blob',None,struct.pack('<d',t)) for t in (elapsed,self.best,lap)]
            out.append((44, times+[('u',32,self.laps),('u',1,0),('u',1,0)]))
            if self.laps == self.line.laps:
                self.bot.finished = True
                # A completed FH2 race needs the finish flag in its final keyframe.
                # Without it the client leaves the car at 99% with no time.
                key = times + times[:2]
                key[1] = ('blob', None, struct.pack('<d', -1.0))
                out.append((45, key + [('u',32,self.laps),('u',24,1 << 16),('u',3,0)]))
        return out

    def scores(self, elapsed):
        if isinstance(self.line, pd_routes.RouteLine):
            return self.route_scores(elapsed)
        out = []
        while self.next_score < len(self.line.scores):
            s, msg, template, ref = self.line.scores[self.next_score]
            if self.s < s:
                break
            self.next_score += 1
            fields = list(template)
            if msg == 44:
                lap = elapsed-self.last_lap
                self.best, self.last_lap = min(self.best, lap), elapsed
                for i, t in enumerate((elapsed, self.best, lap)):
                    fields[i] = ('blob', None, struct.pack('<d', t))
            elif msg == 45:
                # Preserve flags and sentinel values. Times in this
                # keyframe use seconds, as in the race's lap messages.
                for i in range(5):
                    t, = struct.unpack('<d', fields[i][2])
                    if 0 < t <= ref*.001+2:
                        fields[i] = ('blob', None, struct.pack('<d', t * elapsed / max(.001, ref*.001)))
                self.bot.finished = True
            out.append((msg, fields))
        return out


class Rivals:
    def __init__(self, level, db, profiles, grid_mode='random'):
        self.grid_mode = 'last' if grid_mode == 'last' else 'random'
        self.pace, self.cars, self.styles = PACE[level], catalog(db), profile_styles(profiles)
        self.db, self.poses = db, CarPoses()
        self.finishes = finishes(db)
        self.lines = OrderedDict()
        self.clear()

    def clear(self):
        self.key = self.last = self.go_at = None
        self.traces, self.drivers = {}, []
        self.armed_at = self.deadline = self.grid_sent = None
        self.grid_humans, self.grid_samples = {}, {}

    def eligible(self, key, line):
        cls, lo, hi = key[-3:]
        if cls == 255:
            cls = line.cls
        if cls != line.cls:
            return []
        return self.candidates(line.model, cls, line.pi, lo, hi)

    def candidates(self, model, cls, pi, lo, hi):
        divisions = self.cars.get(model, (0, 0, 0, set()))[3]
        cars = [c for c in self.cars.values() if c[1] == cls and lo <= int(1000*c[2]+.5) <= (hi or 1100)
                and (not divisions or c[3] & divisions)]
        random.shuffle(cars)
        return sorted(cars, key=lambda car: abs(pi-car[2]))

    def fleet(self, cars, count):
        """Keep the original division first. Fill repeated slots only."""
        team = cars[:count]
        if len(team) == count:
            return team
        _, lo, hi = self.key[-3:]
        _, cls, ref, _ = cars[0]
        used = {c[0] for c in team}
        # Respect class and PI limits even for upgraded human cars. Compare
        # only with the closest eligible stock car in the original division.
        pool = [c for c in self.cars.values() if c[1] == cls and c[0] not in used
                and lo <= int(c[2]*1000+.5) <= (hi or 1100)
                and abs(c[2]-ref) <= .045]
        looks = getattr(self, 'finishes', {})
        def look(c):
            return looks.get(c[0], ('', None, False))
        # Prefer new body colours, stripes and makes. Individual cars can
        # also have baked-in graphics not described by Combo_Colors.
        def contrast(rgb, other):
            if rgb is None or other is None:
                return 0
            return sum(abs(((rgb >> n) & 255) - ((other >> n) & 255)) for n in (0,8,16))
        rng = random.Random()
        while pool and len(team) < count:
            occupied = [look(c) for c in team]
            def score(c):
                make, rgb, trim = look(c)
                gap = min(contrast(rgb, other) for _, other, _ in occupied)
                return (min(180,gap) + 60*trim + 45*all(m != make for m,_,_ in occupied)
                        - 850*abs(c[2]-ref) + rng.uniform(0,55))
            choice = max(pool, key=score)
            team.append(choice)
            pool.remove(choice)
        return [team[k % len(team)] for k in range(count)]

    def pose(self, peer, val):
        peer.rival_pose = val
        self.poses.observe(val)

    def stock_line(self, r, src):
        track, laps = self.key[1], self.key[3]
        route, reverse, data, markers = pd_routes.route_file(self.db, track)
        # Read the host's current selection, or the next known participant.
        # A forced event class takes priority over a car still in free roam.
        for p in sorted(r.participants, key=lambda p:p is not src):
            values = player_values(r,p)
            car = self.cars.get(values.get(103))
            if not car:
                continue
            cls = self.key[-3]
            if cls == 255:
                cls = values.get(81, car[1])
            pi = drivatars._f32(values[82]) if 82 in values else car[2]
            if not 0 < pi <= 1.1:
                pi = car[2]
            cars = self.candidates(car[0], cls, pi, *self.key[-2:])
            if cars:
                line = pd_routes.RouteLine(data, reverse, laps, car[0], cls, cars[0][2], markers)
                r.log(f'PartyDeck rivals: track {track} from Route{route}.owt, '
                      f'{len(line.points)} points, {round(line.lap)} m x {laps}, '
                      f'{len(line.grid)} grid slots, {len(cars)} eligible models')
                return line, cars
        raise ValueError('no eligible stock car for this class, PI and division')

    def begin(self, r, limit):
        self.clear()
        # The invite has closed. Even consoles staying in free roam keep
        # their remote handles, but only racers take a grid position.
        count = limit - len(r.peers)
        if count <= 0 or not r.participants or any(
                not p.synced or r.peers.get(p.addr) is not p for p in r.participants):
            return
        self.key = event_key(r)
        if not self.key:
            r.log('PartyDeck rivals: unsupported rules, humans only')
            return
        src = next((p for p in r.participants if p.index == r.leader), r.participants[0])
        try:
            line, cars = self.stock_line(r, src)
        except (OSError, sqlite3.Error, ValueError, struct.error) as error:
            reason = type(error).__name__ if isinstance(error,OSError) else str(error)
            r.log(f'PartyDeck rivals: track {self.key[1]} local route unavailable ({reason})')
            self.traces = {p: Recording() for p in r.participants}
            line = self.lines.get(self.key)
            if not line:
                r.log(f'PartyDeck rivals: learning track {self.key[1]} from a clean finish')
                return
            cars = self.eligible(self.key, line)
        names = [name for name in self.styles if name not in r.names.values()]
        if not cars or len(names) < count or len(r.free)+1 < count or not src.user:
            r.log('PartyDeck rivals: insufficient eligible cars, profiles or slots')
            return
        fleet = self.fleet(cars, count) if not r.rt and self.key[0] == 'freeroam' else [cars[k % len(cars)] for k in range(count)]
        plan = list(zip(random.sample(names, count), fleet))
        r.bots_add(src, plan, objects(r, src))
        self.drivers = [Driver(b, k, line, self.pace, self.styles[plan[k][0]], self.poses)
                        for k, b in enumerate(r.bots)]
        r.log(f'PartyDeck rivals: track {self.key[1]}, {len(self.drivers)} offline profiles, class {line.cls}, '
              f'{len(r.participants)} racing humans, {len(r.peers)-len(r.participants)} reserved')

    def place_grid(self, cars, host):
        # Decide once after loading. Both clients get this order, with
        # different local/remote handles. Session and scoring IDs stay put.
        if self.grid_mode == 'last':
            cars.sort(key=lambda p: (not p.is_bot, p.user == host))
        else:
            random.shuffle(cars)
        slots = {p: i for i, p in enumerate(cars)}
        for driver in self.drivers:
            driver.place(slots[driver.bot])
        frames = getattr(self.drivers[0].line, 'frames', {}) if self.drivers else {}
        self.grid_humans = {p: frames[i] for p,i in slots.items() if not p.is_bot and i in frames}

    def start(self, now):
        self.last = None
        self.grid_sent = self.armed_at = self.deadline = None
        self.grid_samples.clear()
        if self.grid_humans and self.drivers and isinstance(self.drivers[0].line, pd_routes.RouteLine):
            self.armed_at, self.deadline = now, now + GREEN_TIMEOUT_MS
            self.go_at = None
        else:
            self.go_at = now + LIGHTS_MS

    def observe(self, p, now, pos, body):
        if self.armed_at is not None and self.go_at is None and p in self.grid_humans:
            # A stopped car on its own NT slot supplies a known orientation
            # even when the heading cache contains only the opposite direction.
            point, facing = self.grid_humans[p]
            v = struct.unpack('<hhh', ((body.val >> 96) & ((1<<48)-1)).to_bytes(6,'little'))
            if (not p.finished and math.dist(pos,point) <= 4. and math.hypot(*v) <= 320
                    and body.val & CarPoses.MASK):
                self.grid_samples[p] = (facing,body.val,pos[1]-point[1])
        if self.go_at is not None and p in self.traces and not p.finished:
            self.traces[p].observe(now-self.go_at, pos, body)

    def score(self, r, p, msg, fields):
        if p.finished or fields[0][2]['b'] or fields[0][2]['a']:
            return
        if self.armed_at is not None and self.go_at is None:
            if (msg == nerd.MSG_IN_PROGRESS_SCORE and p in r.participants and not p.is_bot
                    and p.synced and fields[0][2].get('id') == p.player_id):
                now = r.now()
                if self.armed_at + MIN_GREEN_MS <= now < self.deadline:
                    self.go_at = now
            return
        if p not in self.traces:
            return
        trace = self.traces[p]
        now = r.now()
        if self.go_at is None or now < self.go_at:
            return
        if not trace.score(now-self.go_at, msg, fields):
            if msg == 45:
                r.log(f'PartyDeck rivals: incomplete line for peer {p.index}, {len(trace.points)} samples')
            return
        values = player_values(r, p)
        model = values.get(103)
        car = self.cars.get(model)
        if not car:
            r.log('PartyDeck rivals: no matching base model at finish')
            return
        cls = values.get(81, car[1])
        pi = drivatars._f32(values[82]) if 82 in values else car[2]
        if not 0 < pi <= 1.1:
            pi = car[2]
        prior = self.lines.get(self.key)
        if prior and prior.cls == cls and prior.scores[-1][3] <= trace.scores[-1][3]:
            return
        self.lines[self.key] = Line(trace, model, cls, pi)
        self.lines.move_to_end(self.key)
        if len(self.lines) > MAX_LINES:
            self.lines.popitem(last=False)
        r.log(f'PartyDeck rivals: learned track {self.key[1]}, class {cls}, {round(trace.points[-1][2])} m')

    def tick(self, r, wire):
        now = r.now()
        if r.event_state != 'racing':
            return
        if self.armed_at is not None and self.last is None:
            samples = [sample for p,sample in self.grid_samples.items()
                       if p in r.participants and p.synced and not p.finished]
            heights = [h for _,_,h in samples if .10 <= h <= 1.20]
            height = sum(heights)/len(heights) if heights else 0.
            for d in self.drivers:
                if d.frame and samples:
                    facing, val, _ = max(samples, key=lambda s: pd_routes.dot(d.frame[1],s[0]))
                    if pd_routes.dot(d.frame[1],facing) > .85:
                        d.grid_base = val
                        d.ride_height = height
            if self.go_at is None and now >= self.deadline:
                self.go_at = self.deadline
            if self.go_at is None:
                if self.grid_sent is None or now-self.grid_sent >= 100:
                    self.grid_sent = now
                    still = [(d.bot,d.stationary(now)) for d in self.drivers if d.grid_base]
                    for to in r.peers.values():
                        if still and to.synced and to in r.participants:
                            r.send_all(to, [nerd.car_msg(b.car_id, body, peer=wire(to,b.index))
                                            for b,body in still], sequenced=False)
                return
        if self.go_at is None or now <= self.go_at:
            return
        if self.last is None:
            signal = ('timer' if self.armed_at is None else
                      'timeout' if self.go_at == self.deadline else 'progress')
            r.log(f'PartyDeck rivals: green after {(now-r.event_start)*.001:.2f} s for '
                  f'{len(self.drivers)} drivers, signal={signal}, '
                  f'grid_poses={sum(d.grid_base is not None for d in self.drivers)}, '
                  f'ride_height_m={max((d.ride_height for d in self.drivers),default=0.):.3f}')
        dt = max(0., min(.15, (now-(self.last or self.go_at))*.001))
        self.last = now
        active = [d for d in self.drivers if not d.bot.finished]
        if not active or not dt:
            return
        cars = [(d.s, d.lane) for d in active]
        humans = [p.pos for p in r.participants if not p.is_bot and not p.finished and p.pos]
        changes = []
        for driver in active:
            if driver.base is None:
                driver.base = next((p.rival_pose for p in r.participants if not p.is_bot
                                    and not p.finished and getattr(p, 'rival_pose', None)), None)
            body = driver.move(now, dt, cars, humans)
            scores = driver.scores((now-self.go_at)*.001)
            if driver.bot.finished:
                body = nerd.car_in_universe(body, r.HIDDEN_UNIVERSE)
            changes.append((driver.bot, body, scores))
        for to in r.peers.values():
            if not to.synced or to not in r.participants:
                continue
            reliable, movement = [], []
            for bot, body, scores in changes:
                idx = wire(to, bot.index)
                movement.append(nerd.car_msg(bot.car_id, body, peer=idx))
                for msg, fields in scores:
                    h = dict(a=0, b=1, id=bot.player_id, peer=idx)
                    packet = nerd.write_fields(msg, [('h', 7, h)] + fields)
                    (movement if msg == 43 else reliable).append(packet)
            r.send_all(to, movement, sequenced=False)
            if reliable:
                r.send_all(to, reliable)
