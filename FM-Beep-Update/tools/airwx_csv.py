#!/usr/bin/env python3
r"""Airband memories for the AIR + WX build (docs/AIRWX.md): CSV files from a programming site into side A's memories and
zones, over the programming cable.

    python tools/airwx_csv.py check FILE.csv [...]                    what would be written; needs no radio
    python tools/airwx_csv.py write --port COM5 FILE.csv [...]        save what the radio has to a file, then write
    python tools/airwx_csv.py near KLSE [--radius 40]                 the airports around one, into a CSV file for check and write
    python tools/airwx_csv.py restore --port COM5 BACKUP.awx          put that file back

Reads RadioReference's CSV downloads, CHIRP's CSV files, and any other CSV with a header line that names a frequency
column. Only airband frequencies (108-137 MHz) are taken. What is left out is listed.

Zones: a "Zone" column if there is one, else RadioReference's "Agency/Category", else one zone for each file, with the
file's name. --zone-by file or --zone NAME choose otherwise. The radio holds 999 memories and 24 zones.

near takes an airport's code (KLSE, LSE) or a position (43.88,-91.26) and the distance in nautical miles. The frequencies are
OurAirports' (public domain, made by volunteers, not official). The whole list is downloaded once and kept for 30 days: where you
are is not sent to anyone.

write needs pyserial (pip install pyserial), the radio switched on normally, and the cable pushed in all the way.
"""
import argparse
import csv
import io
import math
import os
import re
import struct
import sys
import time
import unicodedata
import urllib.request

SLOTS, REC, ZONES, NAME = 999, 32, 24, 12
CH_LEN, ZONE_AT, SECTOR, BLOCK = 0x8000, 0xC000, 0x1000, 0x40
AIR_LO, AIR_HI = 10800000, 13700000             # 10 Hz units, as in the radio
MAGIC = b'AIRWXBK1'

FREQ = ('frequency output', 'output frequency', 'receive frequency', 'rx frequency', 'rx freq', 'frequency', 'freq', 'mhz',
        'frequency (mhz)', 'freq (mhz)', 'output', 'rx')
LABEL = ('alpha tag', 'name', 'channel name', 'alpha', 'label', 'description', 'comment', 'type')
ZONE = ('zone', 'zone name', 'bank', 'group')
CATEGORY = ('agency/category', 'category', 'agency', 'airport')
SKIP = ('skip', 'lockout')


class Problem(Exception):
    pass


# ---------------------------------------------------------------------------------------------- the CSV files
def column(head, names):
    low = [h.strip().lower().lstrip('\ufeff') for h in head]
    for n in names:
        if n in low:
            return low.index(n)
    return None


def text(s, n=NAME):
    """what the radio's font has, n characters at most"""
    s = unicodedata.normalize('NFKD', s or '')
    s = ''.join(c for c in s if ' ' <= c <= '~')
    return re.sub(r' +', ' ', s).strip()[:n].strip()


def frequency(s):
    """'118.3', '118.300 MHz', '118300' (kHz) or '118300000' (Hz) -> 10 Hz units, or None"""
    m = re.match(r'^\s*(\d+)(?:[.,](\d+))?\s*(mhz|khz|hz)?\s*$', s or '', re.I)
    if not m:
        return None
    whole, frac, unit = int(m[1]), m[2] or '', (m[3] or '').lower()
    unit = unit or ('mhz' if whole < 10000 else 'khz' if whole < 10000000 else 'hz')
    digits = {'mhz': 6, 'khz': 3, 'hz': 0}[unit]
    hz = whole * 10 ** digits + (int(frac[:digits].ljust(digits, '0')) if digits and frac else 0)
    return (hz + 5) // 10


def spacing_833(f):
    """In the 8.33 kHz plan a channel is called by a number that is not its frequency: 118.005 is 118.000, 118.010 is
    118.00833, 118.015 is 118.01667, and so on in every 25 kHz. Those three endings are never frequencies."""
    base, rest = f - f % 2500, f % 2500
    if f >= 11800000 and rest in (500, 1000, 1500):
        return base + {500: 0, 1000: 833, 1500: 1667}[rest]
    return f


class Plan:
    """memories: [(frequency, name, scan)], zones: [(name, [memory indexes])]"""

    def __init__(self):
        self.mem, self.zones, self.notes, self.index = [], [], [], {}

    def add(self, f, name, scan, zone):
        key = (f, name)
        if key not in self.index:
            self.index[key] = len(self.mem)
            self.mem.append((f, name, scan))
        if zone:
            for z, members in self.zones:
                if z == zone:
                    break
            else:
                members = []
                self.zones.append((zone, members))
            if self.index[key] not in members:
                members.append(self.index[key])


def read_csv(path, plan, zone=None, zone_by='auto', freq_col=None, name_col=None, zone_col=None):
    with open(path, 'rb') as f:
        raw = f.read()
    try:
        body = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        body = raw.decode('cp1252', 'replace')
    top = body.lstrip().split('\n')[:5]
    sep = max(',;\t', key=lambda c: max(line.count(c) for line in top))
    rows = [r for r in csv.reader(io.StringIO(body), delimiter=sep) if any(c.strip() for c in r)]
    base = os.path.basename(path)
    if not rows:
        raise Problem('%s: the file is empty' % base)
    at = 0                                       # a title line or two may come before the header
    while at < min(5, len(rows)) and column(rows[at], (freq_col.lower(),) if freq_col else FREQ) is None:
        at += 1
    if at == min(5, len(rows)):
        raise Problem('%s: no frequency column. The first line has: %s. Name it with --freq-column.'
                      % (base, ', '.join(c.strip() for c in rows[0])))
    head = rows[at]

    def pick(given, names):
        if not given:
            return column(head, names)
        c = column(head, (given.lower(),))
        if c is None:
            raise Problem('%s: no column "%s"' % (base, given))
        return c

    fc = pick(freq_col, FREQ)
    labels = [pick(name_col, ())] if name_col else [c for c in (column(head, (n,)) for n in LABEL) if c is not None]
    zc = pick(zone_col, ZONE)
    if zc is None and zone_by == 'auto':
        zc = column(head, CATEGORY)
    sc = column(head, SKIP)
    loc = column(head, ('location',))
    whole = text(os.path.splitext(base)[0].replace('_', ' '))
    taken, other, unread, named = 0, [], [], 0
    for r in rows[at + 1:]:
        def cell(c):
            return r[c].strip() if c is not None and c < len(r) else ''
        f = frequency(cell(fc))
        if not f:
            if cell(fc) or loc is None:          # CHIRP leaves unused numbers empty
                unread.append(cell(fc) or '(empty)')
            continue
        if not AIR_LO <= f <= AIR_HI:
            other.append('%.4f' % (f / 1e5))
            continue
        true = spacing_833(f)
        named += true != f
        label = next((t for t in (text(cell(c)) for c in labels) if t), '') or '%.3f' % (f / 1e5)
        z = zone or (whole if zone_by == 'file' or zc is None else text(cell(zc)) or whole)
        scan = cell(sc).lower() not in ('s', 'yes', 'y', 'true', '1', 'on')
        plan.add(true, label, scan, z)
        taken += 1
    plan.notes.append('%s: %d airband frequencies' % (base, taken))
    if other:
        plan.notes.append('  left out, not 108-137 MHz: %d (%s%s)' % (len(other), ', '.join(other[:6]), ', ...' if other[6:] else ''))
    if unread:
        plan.notes.append('  left out, not a frequency: %d (%s%s)' % (len(unread), ', '.join(unread[:6]), ', ...' if unread[6:] else ''))
    if named:
        plan.notes.append('  %d were 8.33 kHz channel numbers and are tuned to their real frequency' % named)


def plan_of(files, **how):
    plan = Plan()
    for f in files:
        read_csv(f, plan, **how)
    if not plan.mem:
        raise Problem('No airband frequencies found.\n' + '\n'.join(plan.notes))
    if len(plan.mem) > SLOTS:
        raise Problem('%d memories, and the radio holds %d. Use fewer files, or take lines out.' % (len(plan.mem), SLOTS))
    if len(plan.zones) > ZONES:
        lost = sorted(plan.zones, key=lambda z: -len(z[1]))[ZONES:]
        plan.zones = [z for z in plan.zones if z not in lost]
        plan.notes.append('%d zones, and the radio holds %d. These are only in ALL: %s'
                          % (len(plan.zones) + len(lost), ZONES, ', '.join(z[0] for z in lost)))
    return plan


# ---------------------------------------------------------------------------------------------- airports near a place
DATA = 'https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/'
KINDS = {'CTAF': 'CTAF', 'UNIC': 'UNICOM', 'UNICOM': 'UNICOM', 'CLD': 'CLNC', 'CNTR': 'CENTER', 'ACC': 'CENTER', 'A/D': 'APP/DEP',
         'RDO': 'RADIO', 'MISC': ''}
STEADY = ('ATIS', 'AWOS', 'ASOS', 'AWIB', 'VOLMET', 'D-ATIS')          # they never stop sending: a scan would stay there


def ourairports(name, folder, say=print):
    path = os.path.join(folder, name)
    if not os.path.exists(path) or time.time() - os.path.getmtime(path) > 30 * 86400:
        say('Downloading %s ...' % name)
        try:
            os.makedirs(folder, exist_ok=True)
            with urllib.request.urlopen(DATA + name, timeout=60) as r:
                body = r.read()
            if not body.startswith(b'"id"'):
                raise OSError('not the list that was expected')
            with open(path + '.part', 'wb') as f:
                f.write(body)
            os.replace(path + '.part', path)
        except OSError as e:
            if not os.path.exists(path):
                raise Problem('Cannot download %s: %s' % (name, e))
            say('  no answer (%s): the older copy is used' % e)
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def miles(a, b):
    """nautical miles"""
    la, lo, lb, mo = map(math.radians, (*a, *b))
    h = math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin((mo - lo) / 2) ** 2
    return 6880.1 * math.asin(math.sqrt(min(1, h)))


def near(place, radius, airports, freqs, limit=ZONES):
    """[(miles, code, airport, [(10 Hz, name, scanned)])], the nearest first, and how many more there are"""
    pos = {}
    for a in airports:
        if a['type'] != 'closed' and '[CLOSED]' not in a['name'].upper():
            try:
                pos[a['ident']] = (float(a['latitude_deg']), float(a['longitude_deg'])), a
            except ValueError:
                pass
    m = re.match(r'^\s*(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)\s*$', place)
    if m:
        here = float(m[1]), float(m[2])
        if abs(here[0]) > 90 or abs(here[1]) > 180:
            raise Problem('%s is not a position: latitude, then longitude (west is minus)' % place)
    else:
        code = place.strip().upper()
        for key in ('ident', 'icao_code', 'gps_code', 'iata_code', 'local_code'):
            hit = [p for p, a in pos.values() if (a.get(key) or '').upper() == code]
            if len(hit) > 1:
                raise Problem('%s is the code of %d airports. Use the four-letter code, or a position.' % (code, len(hit)))
            if hit:
                here = hit[0]
                break
        else:
            raise Problem('No airport has the code %s. A position works too: 43.88,-91.26' % place)
    found = {}
    for r in freqs:
        if r['airport_ident'] in pos:
            f = frequency(r['frequency_mhz'])
            if f and AIR_LO <= f <= AIR_HI:
                found.setdefault(r['airport_ident'], []).append((spacing_833(f), r))
    out = []
    for code, rows in found.items():
        d = miles(here, pos[code][0])
        if d > radius:
            continue
        a, lines = pos[code][1], {}
        for f, r in rows:                        # one line a frequency: "KLSE TWR/CTAF"
            kind = r['type'].strip().upper()
            lines.setdefault(f, []).append(KINDS.get(kind, kind) or text(r['description']).upper())
        mem = []
        for f, kinds in sorted(lines.items(), key=lambda x: (any(k in STEADY for k in x[1]), x[0])):
            kinds = sorted(dict.fromkeys(k for k in kinds if k), key=lambda k: ('TWR', 'CTAF').index(k) if k in ('TWR', 'CTAF') else 9)
            name = code
            for k in kinds:                      # whole words, as many as fit
                if len(name) + 1 + len(k) <= NAME or name == code:
                    name += (' ' if name == code else '/') + k
            mem.append((f, text(name), not any(k in STEADY for k in kinds)))
        out.append((d, code, a, mem))
    out.sort(key=lambda x: (x[0], x[1]))
    return out[:limit], len(out) - len(out[:limit])


def near_csv(found, path):
    with open(path, 'x', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(('Zone', 'Name', 'Frequency', 'Skip', 'Airport', 'Miles'))
        for d, code, a, mem in found:
            for hz, name, scan in mem:
                w.writerow((text('%s %s' % (code, a['municipality'] or a['name'])), name, '%.5f' % (hz / 1e5), '' if scan else 'S',
                            a['name'], '%.0f' % d))


# ---------------------------------------------------------------------------------------------- the radio's flash
def bcd(f):
    return bytes.fromhex('%08d' % f)[::-1]


def rx_of(rec):
    if rec[0] == 0xFF:
        return 0
    s = bytes(rec[:4])[::-1].hex()
    return int(s) if s.isdigit() else 0


def record(f, name, scan):
    r = bytearray(REC)
    r[0:4] = bcd(f)
    r[4:8] = b'\xFF' * 4                         # no transmit frequency: receive only, for any firmware
    r[15] = 0x40 | (0x04 if scan else 0)
    r[20:20 + len(name)] = name.encode('ascii')
    return bytes(r)


def crc16(b, crc=0):
    for x in b:
        crc ^= x << 8
        for _ in range(8):
            crc = (crc << 1 ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return crc


def zone_table(zones):
    """store/zones.h: zones is [(name, [slot, 0-based])]"""
    t = bytearray(b'\xFF' * SECTOR)
    head = bytearray(64)
    head[:6] = b'MMZ1' + bytes([1, len(zones)])
    struct.pack_into('<H', head, 8, SLOTS)
    names = bits = b''
    for name, members in zones:
        names += name.encode('ascii').ljust(NAME, b'\0') + struct.pack('<HH', len(members), 0)
        m = bytearray(128)
        for n in members:
            m[n >> 3] |= 1 << (n & 7)
        bits += bytes(m)
    struct.pack_into('<H', head, 62, crc16(bytes(head[:62]) + names + bits))
    t[0:64] = head
    t[0x200:0x200 + len(names)] = names
    t[0x400:0x400 + len(bits)] = bits
    return bytes(t)


def image(plan, now, keep=True):
    """(channel area, zone sector) with the plan in; now: the channel area as it is. keep: memories of other bands stay in
    their slots (this build does not show them; another firmware does), and the airband ones are replaced."""
    ch = bytearray(now)
    free = []
    for n in range(SLOTS):
        rx = rx_of(ch[n * REC:n * REC + 4])
        if keep and rx and not AIR_LO <= rx <= AIR_HI:
            continue
        ch[n * REC:(n + 1) * REC] = b'\xFF' * REC
        free.append(n)
    if len(free) < len(plan.mem):
        raise Problem('%d memories to write, %d free: the rest hold memories of other bands. --clear removes those.'
                      % (len(plan.mem), len(free)))
    slot = free[:len(plan.mem)]
    for n, m in zip(slot, plan.mem):
        ch[n * REC:(n + 1) * REC] = record(*m)
    return bytes(ch), zone_table([(z, [slot[i] for i in members]) for z, members in plan.zones])


# ---------------------------------------------------------------------------------------------- the cable
KEY = b'CO 7'


def scramble(b):
    out = bytearray(b)
    for i, x in enumerate(out):
        k = KEY[i & 3]
        if k != 0x20 and x not in (0, 0xFF, k, k ^ 0xFF):
            out[i] = x ^ k
    return bytes(out)


class Link:
    """src/app/program.c's protocol. port: read(n) gives up to n bytes, or fewer after its time-out; write(b)"""

    def __init__(self, port):
        self.p = port

    def get(self, n, what):
        b, quiet = b'', 0
        while len(b) < n:
            got = self.p.read(n - len(b))
            b += got
            quiet = 0 if got else quiet + 1
            if quiet >= 5:
                raise Problem('The radio did not answer (%s). Is it on, and the cable all the way in?' % what)
        return b

    def ok(self, what):
        if self.get(1, what) != b'\x06':
            raise Problem('The radio refused: ' + what)

    def begin(self):
        self.p.write(b'PROGRAMCOLORPROU')
        self.ok('the start')
        self.p.write(b'F')
        self.get(16, 'F')
        self.p.write(b'M')
        self.get(15, 'M')
        self.p.write(b'SEND!' + bytes(20))
        self.ok('SEND')

    def read(self, addr, n):
        out = b''
        for a in range(addr, addr + n, BLOCK):
            self.p.write(b'R' + struct.pack('>HB', a, BLOCK))
            r = self.get(4 + BLOCK, 'reading %04X' % a)
            if r[:4] != b'R' + struct.pack('>HB', a, BLOCK):
                raise Problem('A wrong answer while reading %04X' % a)
            out += scramble(r[4:])
        return out

    def write(self, addr, data):
        for i in range(0, len(data), BLOCK):
            self.p.write(b'W' + struct.pack('>HB', addr + i, BLOCK) + scramble(data[i:i + BLOCK]))
            self.ok('writing %04X' % (addr + i))

    def end(self):
        self.p.write(b'E')


def put(link, old_ch, old_z, new_ch, new_z, say=print):
    """write the sectors that differ, then read everything back"""
    for a in range(0, CH_LEN, SECTOR):
        if old_ch[a:a + SECTOR] != new_ch[a:a + SECTOR]:
            link.write(a, new_ch[a:a + SECTOR])
    if old_z != new_z:
        link.write(ZONE_AT, new_z)               # its first block empties the table, so it goes from the start
    say('Written. Reading it back...')
    link.end()                                   # the last sector is stored here
    time.sleep(getattr(link.p, 'settle', 1.5))
    link.begin()
    if link.read(0, CH_LEN) != new_ch or link.read(ZONE_AT, SECTOR) != new_z:
        raise Problem('What the radio holds now is not what was written. Run the command again, or restore the backup.')
    link.end()


def open_port(name):
    try:
        import serial
    except ImportError:
        raise Problem('The cable needs pyserial: pip install pyserial')
    try:
        return serial.serial_for_url(name, baudrate=115200, timeout=1)
    except Exception as e:                       # no such port, or another program has it
        raise Problem('Cannot open %s: %s' % (name, e))


def show(plan, say=print):
    for n in plan.notes:
        say(n)
    say('%d memories, %d zones' % (len(plan.mem), len(plan.zones)))
    for z, members in plan.zones:
        say('  %-12s  %d' % (z, len(members)))
        for i in members:
            f, name, scan = plan.mem[i]
            say('      %10.5f  %s%s' % (f / 1e5, name, '' if scan else '  (not scanned)'))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    for c in ('check', 'write'):
        p = sub.add_parser(c)
        p.add_argument('files', nargs='+')
        p.add_argument('--zone', type=lambda s: text(s) or None, help='put everything in one zone of this name')
        p.add_argument('--zone-by', choices=('auto', 'file'), default='auto', help='file: one zone for each file')
        for n in ('freq', 'name', 'zone'):
            p.add_argument('--%s-column' % n, dest=n + '_col', help='the title of that column')
        if c == 'write':
            p.add_argument('--port', required=True, help='COM5, /dev/ttyUSB0, ...')
            p.add_argument('--clear', action='store_true', help='also remove the memories of other bands')
            p.add_argument('--backup', help='the file for what the radio had (default: airwx-DATE-TIME.awx here)')
    p = sub.add_parser('near')
    p.add_argument('files', nargs=1, metavar='PLACE', help='an airport (KLSE) or a position (43.88,-91.26)')
    p.add_argument('--radius', type=float, default=40, help='nautical miles (default 40)')
    p.add_argument('-o', '--out', help='the CSV file (default: near-PLACE.csv here)')
    p.add_argument('--data', default=os.path.join(os.path.expanduser('~'), '.airwx'), help='where the downloaded lists are kept')
    p = sub.add_parser('restore')
    p.add_argument('files', nargs=1, metavar='BACKUP')
    p.add_argument('--port', required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == 'near':
            found, more = near(a.files[0], a.radius, ourairports('airports.csv', a.data), ourairports('airport-frequencies.csv', a.data))
            if not found:
                raise Problem('No airport with an airband frequency within %g miles. Try a larger --radius.' % a.radius)
            path = a.out or 'near-%s.csv' % re.sub(r'[^A-Za-z0-9.-]+', '_', a.files[0].strip())
            near_csv(found, path)
            for d, code, port, mem in found:
                print('%4.0f miles  %-5s %-34s %d frequencies' % (d, code, port['name'][:34], len(mem)))
            if more:
                print('%d more airports are farther away and left out: the radio holds %d zones' % (more, ZONES))
            print('Written to %s. Check it against a chart, then: write --port ... %s' % (path, path))
            print('From OurAirports: not official, and not always up to date.')
            return 0
        if a.cmd == 'restore':
            with open(a.files[0], 'rb') as f:
                b = f.read()
            if b[:8] != MAGIC or len(b) != 8 + CH_LEN + SECTOR:
                raise Problem('%s is not a backup made by this program' % a.files[0])
            link = Link(open_port(a.port))
            link.begin()
            put(link, link.read(0, CH_LEN), link.read(ZONE_AT, SECTOR), b[8:8 + CH_LEN], b[8 + CH_LEN:])
            print('Restored.')
            return 0
        plan = plan_of(a.files, zone=a.zone, zone_by=a.zone_by, freq_col=a.freq_col, name_col=a.name_col, zone_col=a.zone_col)
        show(plan)
        if a.cmd == 'check':
            return 0
        link = Link(open_port(a.port))
        link.begin()
        print('Reading the radio...')
        ch, z = link.read(0, CH_LEN), link.read(ZONE_AT, SECTOR)
        new = image(plan, ch, keep=not a.clear)
        path = a.backup or time.strftime('airwx-%Y%m%d-%H%M%S.awx')
        with open(path, 'xb') as f:
            f.write(MAGIC + ch + z)
        print('What it had is saved in %s' % path)
        put(link, ch, z, *new)
        print('Done: the memories are in the radio, checked.')
        return 0
    except (Problem, OSError) as e:
        print('Error: %s' % e, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
