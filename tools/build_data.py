"""Build the RPG datasets (ClassSkills, QuestData, NpcData, ShopData, MonsterData) from the spec CSVs.

Usage: python3 tools/build_data.py [spec_dir] [desk_dir]
desk_dir defaults to this repo's world/RootDesk/MyDesk (must contain HuntItems.csv/.userdataset).
Idempotent: quest items are appended to HuntItems.csv once (matched by name), everything else is rewritten.
"""
import csv, io, json, sys, uuid
from pathlib import Path

SPEC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / 'spec'
DESK = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parents[1] / 'world/RootDesk/MyDesk'


def uid(s): return str(uuid.uuid5(uuid.NAMESPACE_URL, 'mgWorld/' + s))  # same scheme as rpg_assets.py
def rows(p): return list(csv.DictReader(open(p, encoding='utf-8-sig')))
def header(p): return next(csv.reader(open(p, encoding='utf-8-sig')))


def write_dataset(name, cols, records):
    buf = io.StringIO()
    w = csv.writer(buf)  # CRLF like HuntItems.csv
    w.writerow(cols)
    for r in records:
        # ponytail: no commas/quotes in cells, so the Maker CSV loader never has to handle quoting.
        w.writerow([str(r[c]).replace(',', '，').replace('"', "'") for c in cols])
    out = DESK / (name + '.csv')
    data = buf.getvalue()  # no BOM: code reads the first column by name (Id / Species)
    if not out.exists() or out.read_text(encoding='utf-8') != data:
        out.write_text(data, encoding='utf-8', newline='')
    meta = json.loads((DESK / 'HuntItems.userdataset').read_text())
    meta['EntryKey'] = 'userdataset://' + uid(name)
    meta['ContentProto']['Json'].update(name=name, id=uid(name), serveronly=True)
    (DESK / (name + '.userdataset')).write_text(json.dumps(meta, ensure_ascii=False, indent=2) + '\n')


# ---------- ClassSkills ----------
skill_files = sorted(SPEC.glob('skills_*.csv'))
skills = [r for f in skill_files for r in rows(f)]
by_id = {int(r['Id']): r for r in skills}
PATCH = {  # id: (expected name, column overrides) -- new vocabulary keys from IMPL.md
    3002: ('아이 오브 아마존', dict(Stat='range', Val0='0.1', ValPer='0.1')),
    4001: ('킨 아이즈', dict(Stat='range', Val0='0.2', ValPer='0.2')),
    4032: ('메소 업', dict(Stat='mesoup', Val0='3', ValPer='3')),
    4025: ('스틸', dict(Stat='steal', Val0='9', ValPer='1')),
    4053: ('도발', dict(Stat='taunt', Val0='5', ValPer='0.5', Stat2='dmgup_pct', Val2_0='5', Val2Per='0.5')),
    4073: ('도발', dict(Stat='taunt', Val0='5', ValPer='0.5', Stat2='dmgup_pct', Val2_0='5', Val2Per='0.5')),
}
for i in (1012, 1013, 1072, 1073, 1132, 1133, 3022, 3042, 3061, 3081):  # final attack / mortal blow: Val = chance %
    assert by_id[i]['Val0'] not in ('', '0'), i
    PATCH[i] = (by_id[i]['Name'], dict(Stat='proc'))
for i, (name, cols) in PATCH.items():
    assert by_id[i]['Name'] == name, (i, by_id[i]['Name'])
    by_id[i].update(cols)
# Icon: an official MSW library skill icon RUID per skill (tools/spec/skill_icons.csv, Source says how it was matched)
icons = {int(r['Id']): r['Icon'] for r in rows(SPEC / 'skill_icons.csv')}
for r in skills:
    r['Icon'] = icons[int(r['Id'])]
    assert len(r['Icon']) == 32, r['Id']
write_dataset('ClassSkills', header(skill_files[0]) + ['Icon'], skills)

# ---------- NpcData ----------
NPC_NAMES = {  # map entities that only carry a raw id as nametag
    'npc-7080': '호텔 주인 웻바텀', 'npc-7429': '사우나 관리인 미미', 'npc-7575': '약초꾼 사비트라마',
    'npc-6362': '광부 도르곤', 'npc-7279': '늪지기 트리샤', 'npc-3937': '카산드라',
    'npc-6309': '조사원 엘마', 'npc-4625': '연구원 루시안', 'npc-6646': '다리 수리공 브릭',
    'npc-3031': '경비대장 그렌', 'npc-2301': '방랑 시인 로이', 'npc-6019': '슬리피우드 잡화상인',
    'npc-3246': '발굴단장 하워드', 'npc-5662': '고고학자 레이나', 'npc-1490': '발굴대원 토비',
    'npc-5900': '측량사 오스카', 'npc-2467': '캠프 요리사 반', 'npc-4132': '유물 감정사 베라',
    'npc-3935': '캠프 경비병 칼', 'npc-3183': '요정 아리엘', 'npc-2405': '요정 엘린',
    'npc-1674': '꼬마 요정 피피', 'npc-5875': '꼬마 요정 포포', 'npc-3466': '변신술사 미르',
    'npc-3870': '페리온 경비병', 'npc-5185': '광부 쿠로', 'npc-4681': '어부 피터',
    'npc-5059': '사냥꾼 로빈',
}
def npc_name(n): return NPC_NAMES.get(n, n)
npcs = [dict(Id=i, Map=r['Map'], Name=npc_name(r['Name']), X=r['X'], Y=r['Y'])
        for i, r in enumerate(rows(SPEC / 'npcs.csv'), 1)]
assert not [n for n in npcs if n['Name'].startswith('npc-')]
write_dataset('NpcData', ['Id', 'Map', 'Name', 'X', 'Y'], npcs)

# The same names on the map entities' nametags, so dialogs/quest hints match what the player sees.
# Only nametags that still read a raw NPC_NAMES id are touched (entity names/paths stay npc-xxxx).
for mp in sorted({n['Map'] for n in npcs}):
    path = DESK.parents[1] / 'map' / (mp + '.map')
    doc = json.loads(path.read_text(encoding='utf-8'))
    hit = 0
    for e in doc['ContentProto']['Entities']:
        for c in e['jsonString'].get('@components', []):
            if c['@type'] == 'MOD.Core.NameTagComponent' and c.get('Name') in NPC_NAMES:
                c['Name'] = NPC_NAMES[c['Name']]
                hit += 1
    if hit:
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

# ---------- quest items -> HuntItems ----------
monsters = rows(SPEC / 'monsters.csv')
def species_in(maps): return [m['Species'] for m in monsters if set(m['Maps'].split(';')) & set(maps)]
# name: (HuntItems id whose icon is reused, drop %, species).  Quest items drop only while their quest is active.
# ponytail: drops are per species, not per map, so a quest item also drops from that species on other maps.
NEW_ITEMS = {
    '검은 구슬': (7, 35, species_in(['거친바위지대', '지혜의 숲', '헤네시스 동쪽 숲', '헤네시스 던전 입구'])),  # x202 test maps
    '검은 부적': (37, 30, ['DarkStoneGolem', 'StoneGolem', 'Fierry']),  # x302 trial species, same maps as x303
    '영웅의 오각형': (38, 40, ['MixedStoneGolem']),
    '영웅의 별': (32, 40, ['StoneGolem']),
}
items_path = DESK / 'HuntItems.csv'
items = rows(items_path)
assert [int(r['Id']) for r in items] == list(range(1, len(items) + 1))
item_id = {r['Name']: int(r['Id']) for r in items if r['Kind'] == 'Etc'}
append = ''
for name, (icon_from, _, _) in NEW_ITEMS.items():
    if name not in item_id:
        item_id[name] = len(items) + 1
        icon = items[icon_from - 1]['Icon']
        items.append(dict(Id=str(item_id[name]), Name=name, Icon=icon, Kind='Etc', Job='0', Power='0'))
        append += f'{item_id[name]},{name},{icon},Etc,0,0\r\n'
if append:
    raw = items_path.read_bytes()
    items_path.write_bytes(raw + (b'' if raw.endswith(b'\n') else b'\r\n') + append.encode('utf-8'))

# ---------- MonsterData ----------
for name, (_, rate, species) in NEW_ITEMS.items():
    for m in monsters:
        if m['Species'] in species:
            m['Drops'] += f';{item_id[name]}:{rate}'
write_dataset('MonsterData', header(SPEC / 'monsters.csv'), monsters)

# ---------- QuestData ----------
quests = rows(SPEC / 'quests.csv')
for q in quests:
    if q['Target'].startswith('NEW:'):
        q['Target'] = str(item_id[q['Target'][4:]])
    q['Npc'], q['EndNpc'] = npc_name(q['Npc']), npc_name(q['EndNpc'])
write_dataset('QuestData', header(SPEC / 'quests.csv'), quests)

# ---------- ShopData ----------
POTIONS = {1: 50, 2: 100, 334: 160, 335: 320, 3: 3000}
STARTERS = {44, 180, 211, 249, 466}  # PlayerAttack:RequiredLevel forces these to 1
def req(r): return 1 if int(r['Id']) in STARTERS else max(1, int(r['Power']) - 24)
def ladder(job, levels):  # one weapon of the class per target required level, cheapest first
    pool = [r for r in items if r['Kind'] == 'Weapon' and r['Job'] == str(job) and '보드' not in r['Name']]  # no joke boards
    picked = []
    for lv in levels:
        picked.append(min((r for r in pool if r not in picked), key=lambda r: (abs(req(r) - lv), int(r['Id']))))
    return [(int(r['Id']), round(int(r['Power']) ** 2 * 4, -2)) for r in sorted(picked, key=req)]
HOME = [1, 10, 20, 30, 40, 50]
SHOPS = [  # (npc name, map, weapons): each class's home town sells its ladder; lith/sleepywood sell all classes
    ('리스항구 잡화상점', 'lith', [w for j in (1, 2, 3, 4) for w in ladder(j, [1, 10])]),
    ('헤네시스 잡화상점', 'map01', ladder(3, HOME)),
    ('엘리니아 장비상인', 'ellinia', ladder(2, HOME)),
    ('페리온 장비상인', 'perion', ladder(1, HOME)),
    ('커닝시티 잡화상인', 'kerning', ladder(4, HOME)),
    ('슬리피우드 잡화상인', 'sleepywood', [w for j in (1, 2, 3, 4) for w in ladder(j, [60, 70])]),
]
shops = []
for i, (name, mp, weapons) in enumerate(SHOPS, 1):
    n = next(n for n in npcs if n['Name'] == name and n['Map'] == mp)
    stock = list(POTIONS.items()) + weapons
    shops.append(dict(Id=i, Npc=name, Map=mp, X=n['X'], Y=n['Y'], Items=';'.join(f'{a}:{b}' for a, b in stock)))
write_dataset('ShopData', ['Id', 'Npc', 'Map', 'X', 'Y', 'Items'], shops)

# ---------- checks ----------
item_ids = {int(r['Id']) for r in items}
species = {m['Species'] for m in monsters}
npc_at = {(n['Map'], n['Name']) for n in npcs}
assert len(by_id) == len(skills) and len(species) == len(monsters)
for s in skills:
    for p in filter(None, s['Prereq'].split(';')):
        assert int(p.split(':')[0]) in by_id, (s['Id'], p)
qids = [int(q['Id']) for q in quests]
assert len(set(qids)) == len(qids)
for q in quests:
    assert (q['Map'], q['Npc']) in npc_at and (q['EndMap'], q['EndNpc']) in npc_at, q['Id']
    for p in filter(None, q['Prereq'].split(';')):
        assert int(p) in qids, (q['Id'], p)
    if q['Type'] == 'collect': assert int(q['Target']) in item_ids, q['Id']
    if q['Type'] == 'kill': assert q['Target'] in species, q['Id']
    if q['RewardItem']: assert int(q['RewardItem']) in item_ids, q['Id']
dropped = set()
for m in monsters:
    ids = [int(d.split(':')[0]) for d in m['Drops'].split(';')]
    assert len(ids) == len(set(ids)) and set(ids) <= item_ids, m['Species']
    dropped |= set(ids)
for q in quests:
    if q['Type'] == 'collect': assert int(q['Target']) in dropped, ('no drop source', q['Id'])
for s in shops:
    assert all(int(e.split(':')[0]) in item_ids for e in s['Items'].split(';'))
print(f'ClassSkills {len(skills)}, QuestData {len(quests)}, NpcData {len(npcs)}, ShopData {len(shops)}, '
      f'MonsterData {len(monsters)}, HuntItems {len(items)} (quest items {[item_id[n] for n in NEW_ITEMS]})')
