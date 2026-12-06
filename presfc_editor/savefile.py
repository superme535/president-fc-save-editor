"""President FC 存档读写核心。

存档格式（逆向所得，已在游戏中实测）：
  .sav = 多段 gzip，每段解压后 1MB；每段头部带 'PS' 扩展字段：
         u16 版本和末段标志(1 或 0x101) | u16 log2(块大小)=20 |
         u32 段序号 | u32 本段压缩长度
  解压后 = 'PRES' 开头的自定义二进制，整数小端，字符串为 1 字节长度前缀 UTF-8。

本模块只做“定长字段原地修改”，不会改变任何记录的长度，
修改后只重新压缩被改动的段，其余段按原字节保留。
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import shutil
import struct
import tempfile
import zlib
from dataclasses import dataclass

EPOCH = _dt.date(1970, 1, 1)
CHUNK = 1 << 20
YOUTH_HEIGHT_RANGE = (80, 220)
CONTRACT_DAY_MIN, CONTRACT_DAY_MAX = 15000, 39999
# 出生日（距 1970-01-01 的天数）的硬性上下限：保证改完后扫描仍能读出该记录
# （扫描要求生日高字节 <= 0x60）。目前只开放职业球员。
BIRTH_DAY_RANGE = {"pro": (0, 0x60FF)}

# 球探报告表：游戏界面上职业球员的“潜力 a–b”来自这里，而不是球员记录里的潜力字段。
# u32 行数，每行 29 字节：
#   u32 球员ID | u32 报告日期 | u32 当时能力 ×2 | u32 潜力下限 | u32 潜力上限 | u8 超出上限 | u32 1
# “超出上限”=1 时下限=上限=球探能看到的最高值（实测 65），游戏显示为看不清。
SCOUT_ROW = 29
SCOUT_WIDTH = 10            # 普通报告的区间宽度（实测全部为 10）
SCOUT_CAP_DEFAULT = 65

# PRES 后的 u16 schema 标识存档布局。紧随其后的 8 个字节会因生涯而异。
KNOWN_SCHEMAS = {16573}

# 俱乐部记录：球场名 | u32 容量 | 昵称 | 6×u32 设施等级 | i64 资金（分）
# 设施顺序与游戏的 FacilityKind 一致（已在游戏里核对球探为第 5 项）
FACILITY_KEYS = ["training", "fitness", "academy", "medical", "scouting", "commercial"]
FACILITY_LEVEL_RANGE = (1, 12)
MONEY_CENTS_RANGE = (0, 100_000_000_000)        # 0 – 10 亿欧元
# 球场容量：全部俱乐部都是 100 的倍数，最大 105,000
STADIUM_CAP_RANGE = (500, 105_000)
STADIUM_CAP_STEP = 100
# 施工项目（ActiveConstruction）在资金后固定 100 字节处：
#   u8 有无项目 | [u8 是否设施 | (u8 设施序号) | u32 目标值 | u32 完工日 | i64 花费]
#   目标值：设施是目标等级，球场扩建是目标容量
_CONS_OFF = 100
CONSTRUCTION_MAX_DAYS = 3650
# 主教练（Manager）：u32 ID | 名 | 姓 | u32 国籍 | u32 生日 | u8 肤色 | i32 头像 | u32 能力 | u32 ? |
#   u32 潜力 | u8 赛季末退休 | u32 特质数 | 特质×u8 | u8 有俱乐部 | u32 俱乐部 | ...
# 特质顺序即游戏 ManagerTrait 枚举（已在游戏里核对 11 = 忠仆 LoyalServant）
MANAGER_TRAITS = [
    "YouthBeliever", "VeteranLover", "Tactician", "Motivator", "ColdFish", "DefensiveMind",
    "AttackingMind", "CupSpecialist", "LeagueGrinder", "RotationMaster", "FixedXi", "LoyalServant",
    "MercenaryBoss", "MediaFriendly", "YouthAcademyAlly", "Stubborn", "DerbyDevil", "DerbyFreezer",
    "FortressBuilder", "RoadTactician", "GiantKiller", "BigGameFreezer", "FormationPurist", "Tinkerman",
    "FitnessFirst", "Flogger", "PenaltyProfessor", "KeeperGuru", "ManManager", "IronSergeant",
    "WonderkidWhisperer", "VeteranRestorer", "CrisisSurgeon", "DoomSpiral", "LightningRod", "FanBaiter",
    "LuckyOmen", "Entertainer", "ParkTheBus", "Economist",
]
MANAGER_ABI_RANGE = (1, 100)
# 主席：u32 经验 | 12 字节 | 名字 | 32 位主席ID | 32 位生涯ID
XP_RANGE = (0, 10_000_000)
_XP_BACK = 16

POSITIONS = ["GK", "DC", "DR", "DL", "DMC", "DMR", "DML", "MC", "MR", "ML",
             "AMC", "AMR", "AML", "FC"]
POS_KEYS = ["gk", "dc", "dr", "dl", "dmc", "dmr", "dml", "mc", "mr", "ml",
            "amc", "amr", "aml", "fc"]

# 由数据库与存档交叉比对得到的特点编号（0-202）→ 英文内部名，见 traits.json
_HERE = os.path.dirname(os.path.abspath(__file__))


def day_to_date(n: int) -> _dt.date:
    return EPOCH + _dt.timedelta(days=n)


def date_to_day(d: _dt.date) -> int:
    return (d - EPOCH).days


CONTRACT_DATE_MIN = day_to_date(CONTRACT_DAY_MIN)
CONTRACT_DATE_MAX = day_to_date(CONTRACT_DAY_MAX)


_SCOUT_ROW_PAT = re.compile(
    rb"(?s).{4}"                              # player id
    rb"[\x00-\xff][\x3a-\x60]\x00\x00"       # report date
    rb"(?:[\x00-\x64]\x00\x00\x00){4}"        # ability x2, pot low, pot high
    rb"[\x00\x01]\x01\x00\x00\x00")

_NAME_OK = re.compile(r"[^\x00-\x1f]+")


# --------------------------------------------------------------------------- #
# 记录
# --------------------------------------------------------------------------- #
@dataclass
class YouthPlayer:
    off: int            # 记录起点（ID 所在位置）
    base: int           # 名字之后定长区起点
    id: int
    first: str
    last: str
    nat: int
    birth: int
    look: int
    pos: int
    club: int
    pot: int
    t_true: int
    k_true: int
    k_lo: int
    k_hi: int
    t_lo: int
    t_hi: int
    abi: int
    h: int
    w: int
    adult_h: int
    adult_w: int

    kind = "youth"

    @property
    def name(self):
        return f"{self.first} {self.last}"

    # 字段名 -> (相对 base 的偏移, struct 格式)
    FIELDS = {
        "nat": (0, "<I"), "birth": (4, "<I"), "look": (8, "<B"), "pos": (9, "<B"),
        "club": (10, "<I"), "pot": (14, "<I"),
        "t_true": (18, "<I"), "k_true": (22, "<I"), "k_lo": (26, "<I"),
        "k_hi": (30, "<I"), "t_lo": (34, "<I"), "t_hi": (38, "<I"),
        "abi": (44, "<I"), "h": (48, "<I"), "w": (52, "<I"),
        "adult_h": (56, "<I"), "adult_w": (60, "<I"),
    }
    EDITABLE = ("pot", "abi", "t_true", "t_lo", "t_hi", "k_true", "k_lo", "k_hi",
                "pos", "h", "w", "adult_h", "adult_w")


@dataclass
class ProPlayer:
    off: int
    base: int
    id: int
    first: str
    last: str
    nat: int
    birth: int
    look: int
    dbid: int
    h: int
    w: int
    abi: int
    pot: int
    pos: int
    pos2: list
    traits: list
    traits_off: int     # 特点字节列表的起点
    fitness: int
    sharpness: int
    club: int
    club_off: int
    wage: int           # 欧分/周
    contract: int       # 合同到期（天数）
    contract_off: int

    kind = "pro"

    @property
    def name(self):
        return f"{self.first} {self.last}"

    EDITABLE = ("birth", "abi", "pot", "pos", "h", "w", "wage", "contract", "traits")


@dataclass
class Club:
    idx: int
    name: str
    short: str


# --------------------------------------------------------------------------- #
# 存档
# --------------------------------------------------------------------------- #
class SaveError(Exception):
    """key 对应 i18n.STRINGS 里的 err.* 条目，params 为格式化参数。"""

    def __init__(self, key: str, **params):
        super().__init__(key)
        self.key = key
        self.params = params


# 职业球员：名字后定长区  nat u32 | birth u32 | look u8 | dbid i32 | h,w,abi,pot u32 | pos u8 | n_pos2 u32
_PRO_PAT = re.compile(
    rb"(?s)[\x00-\xff]\x00\x00\x00"          # nat
    rb"[\x00-\xff][\x00-\x60]\x00\x00"       # birth
    rb"[\x00-\x09]"                          # look
    rb".{4}"                                 # dbid
    rb"[\x8c-\xd7]\x00\x00\x00"              # height
    rb"[\x1e-\x82]\x00\x00\x00"              # weight
    rb"[\x01-\x64]\x00\x00\x00"              # abi
    rb"[\x01-\x64]\x00\x00\x00"              # pot
    rb"[\x00-\x0d]"                          # pos
    rb"[\x00-\x05]\x00\x00\x00"              # n_pos2
)

# 青训：nat u32 | birth u32 | look u8 | pos u8 | club u32 | pot u32 | 6×u32 | u16 | abi,h,w,ah,aw u32
_YOUTH_PAT = re.compile(
    rb"(?s)[\x00-\xff]\x00\x00\x00"          # nat
    rb"[\x00-\xff][\x00-\x60]\x00\x00"       # birth
    rb"[\x00-\x09]"                          # look
    rb"[\x00-\x0d]"                          # pos
    rb"[\x00-\xff][\x00-\xff]\x00\x00"       # club
    rb"[\x01-\x64]\x00\x00\x00"              # pot
    rb"(?:[\x00-\x0f]\x00\x00\x00){6}"       # grades
    rb"\x00\x00"                             # u16
    rb"[\x00-\x64]\x00\x00\x00"              # abi
    rb"[%c-%c]\x00\x00\x00"                  # h
    rb"[\x0a-\x82]\x00\x00\x00"              # w
    rb"[\x8c-\xd7]\x00\x00\x00"              # adult h
    rb"[\x1e-\x82]\x00\x00\x00"              # adult w
    % YOUTH_HEIGHT_RANGE
)

_CLUB_PAT = re.compile(rb"([\x02-\x05])([A-Z0-9]{2,5})[\x00-\xff]\x00\x00\x00")
_NATION_PAT = re.compile(
    rb"([\x02-\x04])([a-z\-]{2,4})([\x03-\x30])([^\x00-\x1f]{3,48}?)"
    rb"([\x03-\x08])(UEFA|AFC|CAF|OFC|CONMEBOL|CONCACAF)")


class SaveFile:
    def __init__(self, path: str):
        self.path = path
        self.meta_path = path + ".meta"
        self._raw = open(path, "rb").read()
        self._members = self._split(self._raw)
        self.data = bytearray(b"".join(m["out"] for m in self._members))
        self._orig = bytes(self.data)
        if len(self.data) < 6 or self.data[:4] != b"PRES":
            raise SaveError("err.not_save")
        self.meta = {}
        self._meta_raw = None
        try:
            with open(self.meta_path, "rb") as f:
                raw = f.read()
            meta = json.loads(raw)
            if isinstance(meta, dict):
                self.meta = meta
                self._meta_raw = raw
        except (OSError, ValueError):
            pass
        self.dirty: set[int] = set()
        self.youth: list[YouthPlayer] = []
        self.pros: list[ProPlayer] = []
        self.clubs: dict[int, Club] = {}
        self.nations: list[tuple[str, str]] = []
        self.my_club: int | None = None
        self.scout: dict[int, int] = {}      # 球员ID -> 球探报告行的偏移
        self.scout_cap = SCOUT_CAP_DEFAULT
        self.money_off: int | None = None    # 我的俱乐部资金（i64，分）
        self.fac_off: int | None = None      # 6×u32 设施等级
        self.xp_off: int | None = None       # 主席经验（u32）
        self.cap_off: int | None = None      # 球场容量（u32）
        self.cons_known = False              # 施工记录是否解析成功（无项目也算成功）
        self.cons_off: int | None = None     # 施工项目：目标值的偏移（其后为完工日、花费）
        self.cons_kind: int | None = None    # 设施序号；None 表示球场扩建
        self.mgr: dict | None = None         # 主教练：id、名字、各字段偏移
        self.schema = struct.unpack_from("<H", self.data, 4)[0]
        self._scan()
        self.version_known = self.schema in KNOWN_SCHEMAS
        # 结构抽查：版本号相同但解析结果明显异常，也按未知处理
        self.structure_ok = (self._known_container() and len(self.pros) >= 1000
                             and len(self.youth) >= 10 and self.my_club is not None
                             and len(self.nations) >= 50)

    @property
    def writable(self) -> bool:
        return self.version_known and self.structure_ok

    # ---------------- gzip 分段 ----------------
    @staticmethod
    def _split(raw: bytes):
        members, pos = [], 0
        while pos < len(raw):
            if raw[pos:pos + 2] != b"\x1f\x8b":
                raise SaveError("err.gzip_header", pos=pos)
            flg = raw[pos + 3]
            if not flg & 4:
                raise SaveError("err.no_ps")
            xlen = struct.unpack_from("<H", raw, pos + 10)[0]
            p = pos + 12 + xlen
            hdr = raw[pos:p]
            if hdr[12:14] != b"PS":
                raise SaveError("err.no_ps")
            do = zlib.decompressobj(-15)
            out = do.decompress(raw[p:])
            used = len(raw) - p - len(do.unused_data)
            crc, isize = struct.unpack_from("<II", raw, p + used)
            if zlib.crc32(out) != crc or len(out) != isize:
                raise SaveError("err.crc", n=len(members))
            members.append(dict(start=pos, end=p + used + 8, hdr=hdr, out=out))
            pos = p + used + 8
        return members

    def _known_container(self) -> bool:
        for idx, member in enumerate(self._members):
            hdr = member["hdr"]
            last = idx == len(self._members) - 1
            size = len(member["out"])
            if len(hdr) != 28 or hdr[:4] != b"\x1f\x8b\x08\x04":
                return False
            if not 0 < size <= CHUNK or (not last and size != CHUNK):
                return False
            compressed_size = member["end"] - member["start"] - len(hdr) - 8
            expected = (b"PS", 12, 0x101 if last else 1, 20, idx, compressed_size)
            if struct.unpack_from("<2sHHHII", hdr, 12) != expected:
                return False
        return True

    # ---------------- 解析 ----------------
    def _names_before(self, s: int):
        d = self.data
        for l2 in range(1, 48):
            if s - 1 - l2 < 0 or d[s - 1 - l2] != l2:
                continue
            try:
                ln = bytes(d[s - l2:s]).decode()
            except UnicodeDecodeError:
                continue
            if not _NAME_OK.fullmatch(ln):
                continue
            e = s - 1 - l2
            for l1 in range(1, 48):
                if e - 1 - l1 < 4 or d[e - 1 - l1] != l1:
                    continue
                try:
                    fn = bytes(d[e - l1:e]).decode()
                except UnicodeDecodeError:
                    continue
                if _NAME_OK.fullmatch(fn):
                    return e - 1 - l1 - 4, fn, ln
        return None

    def _scan(self):
        d = bytes(self.data)
        u32 = lambda o: struct.unpack_from("<I", d, o)[0]

        # 国家（存档开头的国家表，顺序即编号）
        for m in _NATION_PAT.finditer(d, 0, min(len(d), 4_000_000)):
            if (m.group(1)[0] == len(m.group(2)) and m.group(3)[0] == len(m.group(4))
                    and m.group(5)[0] == len(m.group(6))):
                self.nations.append((m.group(2).decode(), m.group(4).decode("utf-8", "replace")))

        # 俱乐部：u32 编号 | 名称 | 简称
        for m in _CLUB_PAT.finditer(d):
            if m.group(1)[0] != len(m.group(2)):
                continue
            s = m.start()
            for L in range(2, 64):
                if s - 1 - L < 4 or d[s - 1 - L] != L:
                    continue
                try:
                    nm = d[s - L:s].decode()
                except UnicodeDecodeError:
                    continue
                if not _NAME_OK.fullmatch(nm):
                    continue
                idx = u32(s - 1 - L - 4)
                if idx < 10000 and idx not in self.clubs:
                    self.clubs[idx] = Club(idx, nm, m.group(2).decode())
                break

        # 职业球员
        seen = set()
        for m in _PRO_PAT.finditer(d):
            s = m.start()
            r = self._names_before(s)
            if not r:
                continue
            off, fn, ln = r
            try:
                i = s
                nat, birth = struct.unpack_from("<II", d, i); i += 8
                look = d[i]; i += 1
                dbid, h, w, abi, pot = struct.unpack_from("<iIIII", d, i); i += 20
                pos = d[i]; i += 1
                n2 = u32(i); i += 4
                pos2 = list(d[i:i + n2]); i += n2
                nt = u32(i)
                if nt > 12:
                    continue
                i += 4
                tr_off = i
                traits = list(d[i:i + nt]); i += nt
                fit, sharp = struct.unpack_from("<II", d, i); i += 20
                i += 1
                club_off = i
                club, wage = struct.unpack_from("<II", d, i); i += 8
                i += 4 + 1
                con_off = i
                con = u32(i)
            except struct.error:
                continue
            if off in seen or not 0 <= birth < 25000:
                continue
            if con != 0 and not CONTRACT_DAY_MIN <= con <= CONTRACT_DAY_MAX:
                continue
            if any(p > 13 for p in pos2) or any(t > 250 for t in traits):
                continue
            seen.add(off)
            self.pros.append(ProPlayer(off, s, u32(off), fn, ln, nat, birth, look, dbid,
                                       h, w, abi, pot, pos, pos2, traits, tr_off, fit,
                                       sharp, club, club_off, wage, con, con_off))

        # 青训
        for m in _YOUTH_PAT.finditer(d):
            s = m.start()
            r = self._names_before(s)
            if not r:
                continue
            off, fn, ln = r
            if off in seen:
                continue
            vals = {k: struct.unpack_from(f, d, s + o)[0] for k, (o, f) in YouthPlayer.FIELDS.items()}
            if not (10000 <= vals["birth"] < 25000):
                continue
            seen.add(off)
            self.youth.append(YouthPlayer(off=off, base=s, id=u32(off), first=fn, last=ln, **vals))

        # 球探报告表：连续若干行，且行数正好等于前面的 u32 计数
        pro_ids = {p.id for p in self.pros}
        starts = [m.start() for m in _SCOUT_ROW_PAT.finditer(d)]
        sset = set(starts)
        for o in starts:
            if o - SCOUT_ROW in sset:
                continue
            n = 0
            while o + SCOUT_ROW * n in sset:
                n += 1
            rows = [o + SCOUT_ROW * k for k in range(n)]
            if u32(o - 4) == n and all(u32(r) in pro_ids for r in rows):
                self.scout = {u32(r): r for r in rows}
                caps = [u32(r + 16) for r in rows if d[r + 24] == 1]
                if caps:
                    self.scout_cap = max(caps)
                break

        # 我的俱乐部：按 meta 的队名匹配，否则取青训人数最多的俱乐部
        team = self.meta.get("team")
        if team:
            for c in self.clubs.values():
                if c.name == team:
                    self.my_club = c.idx
                    break
        if self.my_club is None and self.youth:
            from collections import Counter
            self.my_club = Counter(y.club for y in self.youth).most_common(1)[0][0]

        self._scan_club(d)
        self._scan_president(d)
        self._scan_manager(d)

    def _scan_manager(self, d: bytes):
        """找我的俱乐部的主教练：记录里的俱乐部字段指向我的俱乐部，且 ID 出现在俱乐部记录里。"""
        if self.my_club is None or self.money_off is None:
            return
        tail = d[self.money_off:self.money_off + 600]
        pat = re.compile(rb"[\x00\x01]([\x01-\x06])\x00\x00\x00([\x00-\x27]{1,6}?)\x01"
                         + re.escape(struct.pack("<I", self.my_club)))
        found = []
        for m in pat.finditer(d):
            n = m.group(1)[0]
            if len(m.group(2)) != n:
                continue
            r = m.start()                      # “赛季末退休”字节
            if r < 64:
                continue
            abi, pot = struct.unpack_from("<I", d, r - 12)[0], struct.unpack_from("<I", d, r - 4)[0]
            if not (1 <= abi <= pot <= 100):
                continue
            nm = self._names_before(r - 25)
            if not nm:
                continue
            off, first, last = nm
            mid = struct.unpack_from("<I", d, off)[0]
            if b"\x01" + struct.pack("<I", mid) not in tail:
                continue
            found.append(dict(id=mid, off=off, first=first, last=last, abi_off=r - 12, pot_off=r - 4,
                              traits_off=m.start(2), n_traits=n))
        if len(found) == 1:
            self.mgr = found[0]

    @property
    def manager(self) -> dict | None:
        """主教练：name、abi、pot、traits（特质序号列表）。"""
        g = self.mgr
        if g is None:
            return None
        return {"name": f"{g['first']} {g['last']}", "id": g["id"],
                "abi": struct.unpack_from("<I", self.data, g["abi_off"])[0],
                "pot": struct.unpack_from("<I", self.data, g["pot_off"])[0],
                "traits": list(self.data[g["traits_off"]:g["traits_off"] + g["n_traits"]])}

    def set_manager(self, abi=None, pot=None, traits=None):
        self._check_writable()
        g = self.mgr
        if g is None:
            raise SaveError("err.manager_missing")
        if struct.unpack_from("<I", self.data, g["off"])[0] != g["id"]:
            raise SaveError("err.identity", name=f"{g['first']} {g['last']}")
        cur = self.manager
        a = cur["abi"] if abi is None else int(abi)
        p = cur["pot"] if pot is None else int(pot)
        lo, hi = MANAGER_ABI_RANGE
        if not (lo <= a <= hi and lo <= p <= hi):
            raise SaveError("err.mgr_range", lo=lo, hi=hi)
        if a > p:                       # 游戏里所有主教练都满足 能力 ≤ 潜力
            raise SaveError("v.mgr_abi_gt_pot")
        if traits is not None:
            traits = [int(x) for x in traits]
            if len(traits) != g["n_traits"]:
                raise SaveError("err.trait_count")
            if not all(0 <= x < len(MANAGER_TRAITS) for x in traits):
                raise SaveError("err.field", field="traits")
        if abi is not None:
            self._put(g["abi_off"], "<I", a)
        if pot is not None:
            self._put(g["pot_off"], "<I", p)
        if traits is not None:
            for j, x in enumerate(traits):
                self._put(g["traits_off"] + j, "<B", x)

    def _scan_club(self, d: bytes):
        """用 meta 里的资金、昵称、球场容量三重定位我的俱乐部记录；不唯一就放弃。"""
        m = self.meta
        try:
            money, nick, cap = int(m["moneyCents"]), str(m["nickname"]).encode(), int(m["stadiumCap"])
            anchor = struct.pack("<IB", cap, len(nick)) + nick
        except (KeyError, TypeError, ValueError, OverflowError, struct.error):
            return
        lo, hi = FACILITY_LEVEL_RANGE
        found = []
        i = d.find(anchor)
        while i >= 0:
            fac = i + len(anchor)
            money_off = fac + 24
            if (money_off + 8 <= len(d) and struct.unpack_from("<q", d, money_off)[0] == money
                    and all(lo <= v <= hi for v in struct.unpack_from("<6I", d, fac))):
                found.append(money_off)
            i = d.find(anchor, i + 1)
        if len(found) == 1:
            self.money_off = found[0]
            self.fac_off = found[0] - 24
            self.cap_off = self.fac_off - len(anchor)
            self._scan_construction(d)

    def game_day(self) -> int | None:
        try:
            return date_to_day(_dt.date.fromisoformat(str(self.meta.get("date", ""))))
        except ValueError:
            return None

    def _scan_construction(self, d: bytes):
        """解析我的俱乐部的施工项目；任何一项对不上就当作不可编辑。"""
        o = self.money_off + _CONS_OFF
        today = self.game_day()
        if today is None or o + 2 > len(d):
            return
        if d[o] == 0:
            self.cons_known = True
            return
        if d[o] != 1 or d[o + 1] not in (0, 1):
            return
        if d[o + 1] == 1:
            kind, p = d[o + 2], o + 3
        else:
            kind, p = None, o + 2
        if p + 16 > len(d):
            return
        target, completes = struct.unpack_from("<II", d, p)
        cost = struct.unpack_from("<q", d, p + 8)[0]
        if not (today - 31 <= completes <= today + CONSTRUCTION_MAX_DAYS and cost >= 0):
            return
        if kind is None:
            cur = struct.unpack_from("<I", d, self.cap_off)[0]
            ok = cur < target <= 1_000_000
        else:
            lo, hi = FACILITY_LEVEL_RANGE
            ok = kind < len(FACILITY_KEYS) and lo <= target <= hi
        if ok:
            self.cons_known = True
            self.cons_off = p
            self.cons_kind = kind

    def _scan_president(self, d: bytes):
        m = self.meta
        try:
            name, career = str(m["president"]).encode(), str(m["careerId"]).encode()
        except KeyError:
            return
        if not name or len(name) > 255 or not re.fullmatch(rb"[0-9a-f]{32}", career):
            return
        pat = re.compile(re.escape(bytes([len(name)]) + name) + rb"\x20[0-9a-f]{32}\x20" + re.escape(career))
        hits = [x.start() for x in pat.finditer(d)]
        if len(hits) == 1 and hits[0] >= _XP_BACK:
            o = hits[0] - _XP_BACK
            if XP_RANGE[0] <= struct.unpack_from("<I", d, o)[0] <= XP_RANGE[1]:
                self.xp_off = o

    # ---------------- 俱乐部 / 主席 ----------------
    @property
    def money(self) -> int | None:
        return None if self.money_off is None else struct.unpack_from("<q", self.data, self.money_off)[0]

    @property
    def facilities(self) -> list[int] | None:
        return None if self.fac_off is None else list(struct.unpack_from("<6I", self.data, self.fac_off))

    @property
    def xp(self) -> int | None:
        return None if self.xp_off is None else struct.unpack_from("<I", self.data, self.xp_off)[0]

    @property
    def stadium_cap(self) -> int | None:
        return None if self.cap_off is None else struct.unpack_from("<I", self.data, self.cap_off)[0]

    @property
    def construction(self) -> dict | None:
        """当前施工项目：kind（设施序号或 None=球场）、target、completes（天）、cost（分）。"""
        if self.cons_off is None:
            return None
        target, completes = struct.unpack_from("<II", self.data, self.cons_off)
        cost = struct.unpack_from("<q", self.data, self.cons_off + 8)[0]
        return {"kind": self.cons_kind, "target": target, "completes": completes, "cost": cost}

    def set_club(self, money=None, facilities=None, xp=None, stadium_cap=None,
                 cons_completes=None, cons_target=None):
        self._check_writable()
        if stadium_cap is not None:
            if self.cap_off is None:
                raise SaveError("err.club_missing")
            lo, hi = STADIUM_CAP_RANGE
            if not lo <= int(stadium_cap) <= hi or int(stadium_cap) % STADIUM_CAP_STEP:
                raise SaveError("err.cap_range", lo=lo, hi=hi, step=STADIUM_CAP_STEP)
        if cons_completes is not None or cons_target is not None:
            if self.cons_off is None:
                raise SaveError("err.no_construction")
        if cons_completes is not None:
            today = self.game_day()
            if not today + 1 <= int(cons_completes) <= today + CONSTRUCTION_MAX_DAYS:
                raise SaveError("err.cons_days", lo=1, hi=CONSTRUCTION_MAX_DAYS)
        if cons_target is not None:
            if self.cons_kind is not None:
                raise SaveError("err.field", field="cons_target")
            lo, hi = STADIUM_CAP_RANGE
            if not lo <= int(cons_target) <= hi or int(cons_target) % STADIUM_CAP_STEP:
                raise SaveError("err.cap_range", lo=lo, hi=hi, step=STADIUM_CAP_STEP)
        construction = self.construction
        if construction is not None and construction["kind"] is None and (stadium_cap is not None or cons_target is not None):
            capacity = self.stadium_cap if stadium_cap is None else int(stadium_cap)
            target = construction["target"] if cons_target is None else int(cons_target)
            if target <= capacity:
                raise SaveError("err.cons_target_capacity")
        if money is not None:
            if self.money_off is None:
                raise SaveError("err.club_missing")
            lo, hi = MONEY_CENTS_RANGE
            if not lo <= int(money) <= hi:
                raise SaveError("err.money_range", lo=lo // 100, hi=hi // 100)
        if facilities is not None:
            if self.fac_off is None:
                raise SaveError("err.club_missing")
            lo, hi = FACILITY_LEVEL_RANGE
            if len(facilities) != len(FACILITY_KEYS) or not all(lo <= int(v) <= hi for v in facilities):
                raise SaveError("err.facility_range", lo=lo, hi=hi)
        if xp is not None:
            if self.xp_off is None:
                raise SaveError("err.president_missing")
            lo, hi = XP_RANGE
            if not lo <= int(xp) <= hi:
                raise SaveError("err.xp_range", lo=lo, hi=hi)
        if money is not None:
            self._put(self.money_off, "<q", int(money))
        if facilities is not None:
            for j, v in enumerate(facilities):
                self._put(self.fac_off + 4 * j, "<I", int(v))
        if xp is not None:
            self._put(self.xp_off, "<I", int(xp))
        if stadium_cap is not None:
            self._put(self.cap_off, "<I", int(stadium_cap))
        if cons_target is not None:
            self._put(self.cons_off, "<I", int(cons_target))
        if cons_completes is not None:
            self._put(self.cons_off + 4, "<I", int(cons_completes))

    # ---------------- 查询 ----------------
    def club_name(self, idx: int) -> str:
        c = self.clubs.get(idx)
        return c.name if c else f"#{idx}"

    def nation_code(self, idx: int) -> str:
        return self.nations[idx][0] if 0 <= idx < len(self.nations) else ""

    def nation_name(self, idx: int) -> str:
        return self.nations[idx][1] if 0 <= idx < len(self.nations) else f"#{idx}"

    # ---------------- 写入 ----------------
    def _put(self, off: int, fmt: str, value: int):
        size = struct.calcsize(fmt)
        struct.pack_into(fmt, self.data, off, value)
        for c in range(off // CHUNK, (off + size - 1) // CHUNK + 1):
            self.dirty.add(c)

    def _check_identity(self, p):
        """写入前确认记录仍在原位（ID 与名字一致）。"""
        d = self.data
        if struct.unpack_from("<I", d, p.off)[0] != p.id:
            raise SaveError("err.identity", name=p.name)
        n = d[p.off + 4]
        if bytes(d[p.off + 5:p.off + 5 + n]).decode("utf-8", "replace") != p.first:
            raise SaveError("err.identity", name=p.name)

    @staticmethod
    def _check_birth(kind: str, days: int):
        lo, hi = BIRTH_DAY_RANGE[kind]
        if not lo <= days <= hi:
            raise SaveError("err.birth_range", earliest=day_to_date(lo), latest=day_to_date(hi))

    def scout_report(self, p) -> tuple[int, int, bool] | None:
        """(潜力下限, 上限, 是否超出球探上限)；没有报告时返回 None。"""
        r = self.scout.get(p.id)
        if r is None:
            return None
        lo, hi = struct.unpack_from("<II", self.data, r + 16)
        return lo, hi, self.data[r + 24] == 1

    def scout_stale(self, p) -> bool:
        """球探报告与当前潜力不一致（例如旧版修改器改过潜力）。"""
        rep = self.scout_report(p)
        if not rep:
            return False
        lo, hi, beyond = rep
        if p.pot > self.scout_cap:
            return not beyond
        return beyond or not lo <= p.pot <= hi

    def _sync_scout(self, p, pot: int):
        """改潜力时同步球探报告，让游戏显示的潜力区间跟着变。"""
        r = self.scout.get(p.id)
        if r is None:
            return
        if pot > self.scout_cap:
            lo = hi = self.scout_cap
            beyond = 1
        else:
            lo = max(0, min(pot - SCOUT_WIDTH // 2, self.scout_cap - SCOUT_WIDTH))
            hi = lo + SCOUT_WIDTH
            beyond = 0
        self._put(r + 16, "<I", lo)
        self._put(r + 20, "<I", hi)
        self._put(r + 24, "<B", beyond)

    def _check_writable(self):
        if not self.version_known:
            raise SaveError("err.unknown_version", schema=self.schema)
        if not self.structure_ok:
            raise SaveError("ro.banner_struct")

    def set_youth(self, p: YouthPlayer, **changes):
        self._check_writable()
        self._check_identity(p)
        lo, hi = YOUTH_HEIGHT_RANGE
        if "h" in changes and not lo <= int(changes["h"]) <= hi:
            raise SaveError("err.youth_height", lo=lo, hi=hi)
        for k, v in changes.items():
            if k not in YouthPlayer.EDITABLE:
                raise SaveError("err.field", field=k)
            o, f = YouthPlayer.FIELDS[k]
            v = int(v)
            self._put(p.base + o, f, v)
            setattr(p, k, v)

    def set_pro(self, p: ProPlayer, **changes):
        self._check_writable()
        self._check_identity(p)
        if "contract" in changes:
            days = int(changes["contract"])
            if days != 0 and not CONTRACT_DAY_MIN <= days <= CONTRACT_DAY_MAX:
                raise SaveError("err.contract_range", earliest=CONTRACT_DATE_MIN, latest=CONTRACT_DATE_MAX)
        if "birth" in changes:
            self._check_birth("pro", int(changes["birth"]))
        for k, v in changes.items():
            if k == "birth":
                self._put(p.base + 4, "<I", int(v))
            elif k == "abi":
                self._put(p.base + 21, "<I", int(v))
            elif k == "pot":
                self._put(p.base + 25, "<I", int(v))
                self._sync_scout(p, int(v))
            elif k == "h":
                self._put(p.base + 13, "<I", int(v))
            elif k == "w":
                self._put(p.base + 17, "<I", int(v))
            elif k == "pos":
                self._put(p.base + 29, "<B", int(v))
            elif k == "wage":
                self._put(p.club_off + 4, "<I", int(v))
            elif k == "contract":
                self._put(p.contract_off, "<I", int(v))
            elif k == "traits":
                v = [int(x) for x in v]
                if len(v) != len(p.traits):
                    raise SaveError("err.trait_count")
                for j, t in enumerate(v):
                    self._put(p.traits_off + j, "<B", t)
            else:
                raise SaveError("err.field", field=k)
            setattr(p, k, list(v) if k == "traits" else int(v))

    @property
    def modified(self) -> bool:
        return bytes(self.data) != self._orig

    def save(self, backup_root: str) -> str:
        """备份原档后写回。返回备份目录。"""
        self._check_writable()
        if not self.modified:
            raise SaveError("err.no_changes")
        self._check_disk()
        meta = None
        meta_raw = None
        # 读档列表的资金和球场容量来自 .meta；容量也是下次打开时定位俱乐部的依据，必须同步
        updates = {}
        if self.money_off is not None:
            if self.money != struct.unpack_from("<q", self._orig, self.money_off)[0]:
                updates["moneyCents"] = self.money
        if self.cap_off is not None:
            if self.stadium_cap != struct.unpack_from("<I", self._orig, self.cap_off)[0]:
                updates["stadiumCap"] = self.stadium_cap
        if updates:
            self._check_meta(self.meta_path)
            meta = dict(self.meta, **updates)
            meta_raw = json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

        parts = []
        for idx, m in enumerate(self._members):
            chunk = bytes(self.data[idx * CHUNK: idx * CHUNK + len(m["out"])])
            if chunk == m["out"]:
                parts.append(self._raw[m["start"]:m["end"]])
                continue
            c = zlib.compressobj(6, zlib.DEFLATED, -15)
            comp = c.compress(chunk) + c.flush()
            h = bytearray(m["hdr"])
            struct.pack_into("<I", h, 24, len(comp))
            parts.append(bytes(h) + comp + struct.pack("<II", zlib.crc32(chunk), len(chunk)))
        new = b"".join(parts)

        # 写前完整校验
        members = self._split(new)
        check = b"".join(x["out"] for x in members)
        if check != self.data:
            raise SaveError("err.verify")

        stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        os.makedirs(backup_root, exist_ok=True)
        bdir = tempfile.mkdtemp(prefix=stamp + "_", dir=backup_root)
        try:
            backup = shutil.copy2(self.path, bdir)
            with open(backup, "rb") as f:
                if f.read() != self._raw:
                    raise SaveError("err.changed_on_disk")
            if meta_raw is not None:
                meta_backup = shutil.copy2(self.meta_path, bdir)
                self._check_meta(meta_backup)
            elif os.path.exists(self.meta_path):
                shutil.copy2(self.meta_path, bdir)
        except (OSError, SaveError):
            shutil.rmtree(bdir, ignore_errors=True)
            raise

        target_dir = os.path.dirname(os.path.abspath(self.path))
        with tempfile.TemporaryDirectory(dir=target_dir, prefix=".presfc-", ignore_cleanup_errors=True) as tmp:
            save_tmp = os.path.join(tmp, "save.editing")
            with open(save_tmp, "wb") as f:
                f.write(new)
            if meta_raw is not None:
                meta_tmp = os.path.join(tmp, "metadata.editing")
                rollback = os.path.join(tmp, "rollback.editing")
                with open(meta_tmp, "wb") as f:
                    f.write(meta_raw)
                shutil.copy2(backup, rollback)
                self._check_meta(self.meta_path)
            self._check_disk()
            os.replace(save_tmp, self.path)
            if meta_raw is not None:
                try:
                    self._check_meta(self.meta_path)
                    os.replace(meta_tmp, self.meta_path)
                except (OSError, SaveError) as error:
                    try:
                        self._check_disk(new)
                        os.replace(rollback, self.path)
                    except (OSError, SaveError) as rollback_error:
                        raise SaveError("err.meta_rollback", backup=bdir) from rollback_error
                    raise SaveError("err.meta_rolled_back", backup=bdir) from error
                self.meta = meta
                self._meta_raw = meta_raw

        self._raw = new
        self._members = members
        self._orig = check
        self.dirty.clear()
        return bdir

    def _check_meta(self, path: str):
        try:
            with open(path, "rb") as f:
                if f.read() != self._meta_raw:
                    raise SaveError("err.meta_changed")
        except FileNotFoundError as error:
            raise SaveError("err.meta_changed") from error

    def _check_disk(self, expected: bytes | None = None):
        with open(self.path, "rb") as f:
            if f.read() != (self._raw if expected is None else expected):
                raise SaveError("err.changed_on_disk")
