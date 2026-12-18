"""RPG overhaul checks: dataset integrity, then the real mLua components run under lupa with mocked MSW services.

Every .mlua in MyDesk is transpiled line-for-line to Lua (annotations dropped, `method`/`handler` -> functions,
`property` -> defaults), so a syntax error or a runtime Lua error points at the original line number.
"""
from pathlib import Path
from collections import Counter
import csv, json, re
import lupa
from lupa import LuaRuntime

w = Path(__file__).resolve().parents[1] / 'world'
desk = w / 'RootDesk/MyDesk'
def rows(name): return list(csv.DictReader((desk / (name + '.csv')).open(encoding='utf-8-sig')))
def num(v): return float(v or 0)

# ---------------- data integrity ----------------
items, skills, quests = rows('HuntItems'), rows('ClassSkills'), rows('QuestData')
npcs, shops, mobs = rows('NpcData'), rows('ShopData'), rows('MonsterData')
assert [int(r['Id']) for r in items] == list(range(1, len(items) + 1)), 'HuntItems Id must equal row number'
item = {int(r['Id']): r for r in items}
assert [item[i]['Name'] for i in (470, 471, 472, 473)] == ['검은 구슬', '검은 부적', '영웅의 오각형', '영웅의 별']

PATHS = {1: (1, 2, 3), 2: (4, 5, 6), 3: (7, 8), 4: (9, 10)}
KINDS = {'attack', 'passive', 'buff', 'party', 'debuff', 'summon', 'move', 'heal'}
skill = {int(r['Id']): r for r in skills}
assert len(skill) == len(skills), 'duplicate skill Id'
for i, s in skill.items():
    c, path, tier = int(s['Class']), int(s['Path']), int(s['Tier'])
    assert c in PATHS and 1 <= tier <= 4 and (path == 0) == (tier == 1) and (path == 0 or path in PATHS[c]), i
    assert i // 1000 == c and int(s['MaxLevel']) >= 1 and s['Kind'] in KINDS, i
    assert s['Shape'] in ('', 'melee', 'area', 'projectile', 'self'), i
    if s['Kind'] == 'attack': assert num(s['Dmg0']) > 0 and int(s['Hits']) >= 0, i
    for p in filter(None, s['Prereq'].split(';')):
        pid, plv = map(int, p.split(':'))
        r = skill[pid]
        assert int(r['Class']) == c and int(r['Tier']) <= tier and int(r['Path']) in (0, path) and plv <= int(r['MaxLevel']), (i, p)
for c, paths in PATHS.items():
    assert any(int(s['Class']) == c and int(s['Tier']) == 1 for s in skills), c
    for path in paths:
        for tier in (2, 3, 4):
            assert sum(int(s['Path']) == path and int(s['Tier']) == tier for s in skills) >= 6, (path, tier)

species = {m['Species'] for m in mobs}
assert len(species) == len(mobs)
dropped = set()
for m in mobs:
    assert int(m['MaxHp']) > 0 and int(m['MesoMax']) >= int(m['MesoMin']) >= 0 and float(m['Speed']) > 0, m['Species']
    ids = [int(d.split(':')[0]) for d in m['Drops'].split(';')]
    assert len(ids) == len(set(ids)) and set(ids) <= item.keys(), m['Species']
    dropped |= set(ids)
placed = Counter()
for f in (w / 'map').glob('*.map'):
    for e in json.loads(f.read_text())['ContentProto']['Entities']:
        if any(c['@type'].endswith('.Monster') for c in e['jsonString']['@components']):
            placed[re.match(r'Model_([A-Za-z]+)', e['jsonString']['name'])[1]] += 1
assert set(placed) <= species, set(placed) - species
assert sum(placed.values()) == 1175

npc_at = {(n['Map'], n['Name'], float(n['X']), float(n['Y'])) for n in npcs}
assert [int(n['Id']) for n in npcs] == list(range(1, len(npcs) + 1)) and not any(n['Name'].startswith('npc-') for n in npcs)
quest = {int(q['Id']): q for q in quests}
assert len(quest) == len(quests)
for i, q in quest.items():
    assert (q['Map'], q['Npc'], float(q['X']), float(q['Y'])) in npc_at, i
    assert (q['EndMap'], q['EndNpc'], float(q['EndX']), float(q['EndY'])) in npc_at, i
    assert all(int(p) in quest for p in filter(None, q['Prereq'].split(';'))), i
    assert int(q['Class']) in range(5) and q['Type'] in ('collect', 'kill', 'talk', 'advance'), i
    if q['Type'] == 'collect': assert int(q['Target']) in item and int(q['Target']) in dropped, i
    if q['Type'] == 'kill': assert q['Target'] in species, i
    if q['RewardItem']: assert int(q['RewardItem']) in item and int(q['RewardCount']) > 0, i
    for col in ('StartText', 'ProgressText', 'EndText'): assert ',' not in q[col] and '"' not in q[col], i
for c in PATHS:
    for tier in (1, 2, 3, 4):
        adv = [q for q in quests if int(q['Class']) == c and int(q['Tier']) == tier and q['Type'] == 'advance']
        assert len(adv) == 1, (c, tier)
        reward = item[int(adv[0]['RewardItem'])]
        assert reward['Kind'] == 'Weapon' and int(reward['Job']) == c, (c, tier)
assert not any(int(q['Class']) == 5 for q in quests), 'pirates are dropped'
for s in shops:
    assert (s['Map'], s['Npc'], float(s['X']), float(s['Y'])) in npc_at, s['Npc']
    assert all(int(e.split(':')[0]) in item and int(e.split(':')[1]) > 0 for e in s['Items'].split(';')), s['Npc']

for name in ('ClassSkills', 'QuestData', 'NpcData', 'ShopData', 'MonsterData', 'HuntItems'):
    meta = json.loads((desk / (name + '.userdataset')).read_text())
    j = meta['ContentProto']['Json']
    assert meta['EntryKey'] == 'userdataset://' + j['id'] and j['name'] == name and j['serveronly'] is True, name
monster_cb = json.loads((desk / 'Monster.codeblock').read_text())
for name in ('PlayerSkill', 'PlayerQuest'):
    cb = json.loads((desk / (name + '.codeblock')).read_text())
    assert cb.keys() == monster_cb.keys() and cb['EntryKey'] == 'codeblock://' + name.lower(), name
    assert cb['ContentProto']['Json']['Id'] == cb['ContentProto']['Json']['Name'] == name
components = json.loads((w / 'Global/DefaultPlayer.model').read_text())['ContentProto']['Json']['Components']
assert components[-3:] == ['script.PlayerAttack', 'script.PlayerSkill', 'script.PlayerQuest'], components
attack_src = (desk / 'PlayerAttack.mlua').read_text()
keyboard = (w / 'Environment/NativeScripts/Enum/KeyboardKey.d.mlua').read_text()
assert all('member ' + k + ' =' in keyboard for k in re.findall(r'KeyboardKey\.(\w+)', attack_src))
drop_model = json.loads((desk / 'HuntDrop.model').read_text())['EntryKey']
assert drop_model in attack_src and drop_model in (desk / 'PlayerSkill.mlua').read_text()
assert 'HuntSkills' not in attack_src + (desk / 'PlayerSkill.mlua').read_text(), 'code must read ClassSkills'
for name in ('ClassSkills', 'QuestData', 'NpcData', 'ShopData', 'MonsterData'):  # code reads their first column by name
    assert not (desk / (name + '.csv')).read_bytes().startswith(b'\xef\xbb\xbf'), name + '.csv has a BOM'
tags = {(m.stem, c['Name']) for m in (w / 'map').glob('*.map')
        for e in json.loads(m.read_text())['ContentProto']['Entities']
        for c in e['jsonString'].get('@components', []) if c['@type'] == 'MOD.Core.NameTagComponent'}
for q in quests:  # quest NPCs are findable by the nametag the dialogs name
    assert (q['Map'], q['Npc']) in tags and (q['EndMap'], q['EndNpc']) in tags, q['Id']
print(f'Data OK: {len(skills)} skills, {len(quests)} quests, {len(npcs)} NPCs, {len(shops)} shops, '
      f'{len(mobs)} species covering {sum(placed.values())} placed monsters, {len(items)} items')

# ---------------- mLua -> Lua ----------------
def transpile(path):
    out, cls = [], None
    for line in path.read_text(encoding='utf-8').expandtabs(4).splitlines():
        s = line.strip()
        top = line.startswith('    ') and not line.startswith('     ')
        m = re.match(r'script (\w+) extends \w+$', s)
        if s.startswith('@'): out.append('')
        elif m:
            cls = m[1]
            out.append(f'local {cls} = {{__props = {{}}}}')
        elif top and (m := re.match(r'property\s+\S+\s+(\w+)(?:\s*=\s*(.*))?$', s)):
            out.append(f'{cls}.__props.{m[1]} = function() return {m[2] or "nil"} end')
        elif top and (m := re.match(r'(?:method\s+\S+|handler)\s+(\w+)\((.*)\)$', s)):
            args = ','.join(a.split()[-1] for a in m[2].split(',') if a.strip())
            out.append(f'function {cls}:{m[1]}({args})')
        elif line.rstrip() == 'end': out.append(f'return {cls}')
        else: out.append(line)
    return '\n'.join(out)

lua = LuaRuntime()
load = lua.eval('load')
classes = {}
for f in sorted(desk.glob('*.mlua')):
    chunk = load(transpile(f), '@' + f.name)
    assert chunk, f'{f.name} does not compile'
    classes[f.stem] = chunk()
print('Syntax OK:', ', '.join(sorted(classes)))

# JSON bridge with the same shape MSW's HttpService gives: objects keep string keys, arrays are 1-based.
def to_py(v, nested=False):
    if lupa.lua_type(v) != 'table': return v
    keys = list(v.keys())
    # MSW JSONEncode throws LuaTableToJsonType.UnknownType on an empty table below the top level
    assert keys or not nested, 'JSONEncode: nested empty table'
    if keys and all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
        return [to_py(v[k], True) for k in sorted(keys)]
    for k in keys: assert isinstance(k, str), f'JSON object key {k!r} must be a string'
    return {k: to_py(v[k], True) for k in keys}
def to_lua(v):
    if isinstance(v, dict): return lua.table_from({k: to_lua(x) for k, x in v.items()})
    if isinstance(v, list): return lua.table_from([to_lua(x) for x in v])
    return v
g = lua.globals()
g.json_encode = lambda t: json.dumps(to_py(t), ensure_ascii=False, separators=(",", ":"))
g.json_decode = lambda s: to_lua(json.loads(s))  # raises on corrupt text, like MSW
for name, cls in classes.items(): g[name] = cls
for name, data in (('HuntItems', items), ('ClassSkills', skills), ('QuestData', quests), ('NpcData', npcs),
                   ('ShopData', shops), ('MonsterData', mobs)):
    g['rows_' + name] = lua.table_from([lua.table_from(r) for r in data])

lua.execute(r'''
function isvalid(x) return x ~= nil and x ~= false and not (type(x) == "table" and x.gone) end
Vector2 = setmetatable({}, {__call = function(_, x, y) return {x = x, y = y} end})
Vector2.zero = Vector2(0, 0)
function Vector3(x, y, z) return {x = x, y = y, z = z or 0} end
function BoxShape(p, s, r) return {Position = p, Size = s} end
CollisionGroups = {Player = 1, Monster = 2}
KickReason = {WorldContent = 1}
EaseType = {Linear = 0}
__base = {IsAttackTarget = function() return true end}
senderUserId = "owner"
_UtilLogic = {ElapsedSeconds = 100, roll = 0.99}
function _UtilLogic:RandomDouble() return self.roll end
_HttpService = {JSONEncode = function(_, t) return json_encode(t) end, JSONDecode = function(_, s) return json_decode(s) end}

-- timers run in time order when advance() moves the clock
timers, timerId = {}, 0
_TimerService = {}
function _TimerService:SetTimerOnce(f, d) timerId = timerId + 1 timers[timerId] = {at = _UtilLogic.ElapsedSeconds + d, f = f} return timerId end
function _TimerService:SetTimerRepeat(f, every, d) assert(every > 0) timerId = timerId + 1 timers[timerId] = {at = _UtilLogic.ElapsedSeconds + (d or 0), f = f, every = every} return timerId end
function _TimerService:ClearTimer(id) timers[id] = nil end
function advance(dt)
  local stop = _UtilLogic.ElapsedSeconds + dt
  while true do
    local id, best = nil, nil
    for k, t in pairs(timers) do
      if t.at <= stop and (best == nil or t.at < best.at or (t.at == best.at and k < id)) then id, best = k, t end
    end
    if not best then break end
    _UtilLogic.ElapsedSeconds = math.max(_UtilLogic.ElapsedSeconds, best.at)
    if best.every then best.at = best.at + best.every else timers[id] = nil end
    best.f()
  end
  _UtilLogic.ElapsedSeconds = stop
end

local function dataset(list)
  local ds = {}
  function ds:GetRowCount() return #list end
  function ds:GetCell(r, c)
    assert(math.type(r) == "integer" and r >= 1 and r <= #list, "GetCell row " .. tostring(r))
    return list[r][c]
  end
  function ds:FindRow(c, v)
    for _, row in ipairs(list) do
      if row[c] == v then return {GetItem = function(_, col) return row[col] end} end
    end
    return nil
  end
  return ds
end
_DataService = {GetTable = function(_, name) return dataset(assert(_G["rows_" .. name], name)) end}

store = {data = {}}
function store:GetAndWait(k) return 0, self.data[k] end
function store:SetAndWait(k, v) self.data[k] = v self.writes = (self.writes or 0) + 1 return 0 end
_DataStorageService = {GetUserDataStorage = function() return store end}
_TeleportService = {TeleportToMapPosition = function(self, e, pos, map) self.dest = map end}
spawned = {}
_SpawnService = {SpawnByModelId = function(_, id, name, pos, parent)
  local e = {Name = name, CurrentMap = parent, TransformComponent = {WorldPosition = pos}, SpriteRendererComponent = {}}
  function e:Destroy(d) if not d then self.gone = true end end
  spawned[#spawned + 1] = e
  return e
end}
_EffectService = {PlayEffectAttached = function(self, ruid, target) assert(#ruid == 32, ruid) self.count = (self.count or 0) + 1 end}
_TweenLogic = {MoveOffset = function(_, e, off, time, ease) assert(time > 0 and ease == 0 and #e.SpriteRendererComponent.SpriteRUID == 32) end}
ui = {}
ButtonClickEvent = "ButtonClickEvent"
ButtonStateChangeEvent = "ButtonStateChangeEvent"
ButtonState = {Normal = 0, Hover = 1}
function Color(r, g, b, a) return {r = r, g = g, b = b, a = a} end
_EntityService = {GetEntityByPath = function(_, path)
  assert(path:find("^/ui/DefaultGroup/"), path)
  if not ui[path] then
    local e = {Name = path:match("[^/]+$"), Enable = not uiInit or uiInit[path] ~= false, Children = {}, TextComponent = {}, SpriteGUIRendererComponent = {},
      UITransformComponent = {anchoredPosition = Vector2(0, 0), RectSize = Vector2(0, 22)}, clicks = {}, hovers = {}}
    function e:ConnectEvent(ev, f)
      assert(ev == ButtonClickEvent or ev == ButtonStateChangeEvent)
      if ev == ButtonClickEvent then self.clicks[#self.clicks + 1] = f else self.hovers[#self.hovers + 1] = f end
    end
    ui[path] = e
  end
  return ui[path]
end}
function click(path) local e = ui["/ui/DefaultGroup/" .. path] assert(e and #e.clicks > 0, "no click handler " .. path) _UtilLogic.ElapsedSeconds = _UtilLogic.ElapsedSeconds + 0.15 for _, f in ipairs(e.clicks) do f() end end
function hover(path, state) for _, f in ipairs(ui["/ui/DefaultGroup/" .. path].hovers) do f({state = state}) end end
function uiText(path) return ui["/ui/DefaultGroup/" .. path].TextComponent.Text end
function uiOn(path) return ui["/ui/DefaultGroup/" .. path].Enable end

function new(cls, entity)
  local o = {_T = {}, Entity = entity}
  for k, f in pairs(cls.__props) do o[k] = f() end
  return setmetatable(o, {__index = cls})
end

map = {Children = {}}
group = {Children = {}}
function map:GetChildByName(n) if n == "Monster" then return group end return nil end

pe = {Name = "player", CurrentMap = map, CurrentMapName = "map01",
  PlayerComponent = {UserId = "owner", ProfileCode = "KpIdM", Hp = 1000, MaxHp = 1000, Nickname = "tester"},
  PlayerControllerComponent = {LookDirectionX = 1},
  TransformComponent = {WorldPosition = Vector3(0, 0, 0)},
  MovementComponent = {Jump = function() return true end},
  RigidbodyComponent = {}}
function pe.RigidbodyComponent:SetWorldPosition(v) pe.TransformComponent.WorldPosition = Vector3(v.x, v.y, 0) end
function pe.RigidbodyComponent:AddForce(v) self.force = v end
_UserService = {LocalPlayer = pe, KickUser = function(_, id) kicked = id end}
p, sk, pq = new(PlayerAttack, pe), new(PlayerSkill, pe), new(PlayerQuest, pe)
pe.PlayerAttack, pe.PlayerSkill, pe.PlayerQuest = p, sk, pq
msgs = {}
function p:NotifyHunt(text) self.last = text msgs[#msgs + 1] = text end

function p:Attack(shape, info, cg)
  assert(cg == CollisionGroups.Monster)
  local hits = {}
  for _, e in ipairs(group.Children) do
    local q, c, size, box = e.TransformComponent.WorldPosition, shape.Position, shape.Size, e.HitComponent.BoxSize
    if e.enable ~= false and not e.Monster.IsDead and math.abs(q.x - c.x) <= (size.x + box.x) / 2
       and math.abs(q.y + box.y / 2 - c.y) <= (size.y + box.y) / 2 and self:IsAttackTarget(e, info) then
      local dmg = self:CalcDamage(self.Entity, e, info)
      assert(math.type(dmg) == "integer" and dmg >= 1, "damage " .. tostring(dmg) .. " for " .. info)
      if self:CalcCritical(self.Entity, e, info) then dmg = math.floor(dmg * self:GetCriticalDamageRate()) end
      e.HitComponent:OnHit(self.Entity, dmg, false, info, 1)
      hits[#hits + 1] = e.HitComponent
    end
  end
  self.attacks = (self.attacks or 0) + #hits
  return hits
end

function spawnMob(kind, x, y)
  local e = {Name = "Model_" .. kind, CurrentMap = map,
    TransformComponent = {WorldPosition = Vector3(x, y or 0, 0)},
    StateComponent = {ChangeState = function(self, s) self.state = s return true end},
    RigidbodyComponent = {}, MovementComponent = {InputSpeed = 1, Stop = function() end},
    AIWanderComponent = {Enable = true}, HitComponent = {BoxSize = Vector2(0.588, 0.671)}}
  e.HitComponent.Entity = e
  function e.RigidbodyComponent:SetWorldPosition(v) e.TransformComponent.WorldPosition = Vector3(v.x, v.y, 0) end
  function e.RigidbodyComponent:AddForce(v) self.force = v end
  function e:SetVisible(v) self.visible = v end
  function e:SetEnable(v) self.enable = v end
  function e.HitComponent:OnHit(attacker, dmg, crit, info, n)
    e.hits = (e.hits or 0) + 1
    e.Monster:HandleHitEvent({AttackerEntity = attacker, TotalDamage = dmg})
  end
  e.Monster, e.MonsterAttack = new(Monster, e), new(MonsterAttack, e)
  function e.MonsterAttack:AttackFast(shape, info, cg)
    assert(cg == CollisionGroups.Player)
    local q, c = pe.TransformComponent.WorldPosition, shape.Position
    if math.abs(q.x - c.x) <= shape.Size.x / 2 + 0.3 and math.abs(q.y + 0.5 - c.y) <= shape.Size.y / 2 + 0.5 then
      p:HandleHuntDamage({AttackerEntity = e, TotalDamage = self:CalcDamage(e, pe, info)})
    end
  end
  e.Monster:OnBeginPlay()
  group.Children[#group.Children + 1] = e
  return e
end
function clearMobs() group.Children = {} end
function kill(e) e.HitComponent:OnHit(pe, 999999999, false, "0", 1) end
function key(k) _UtilLogic.ElapsedSeconds = _UtilLogic.ElapsedSeconds + 0.15 p:HuntCommand(k) end
function moveTo(mapName, x, y) pe.CurrentMapName = mapName pe.TransformComponent.WorldPosition = Vector3(x, y, 0) end
function tick(seconds)
  for i = 1, math.ceil(seconds / 0.2) do advance(0.2) p:OnUpdate(0.2) end
end
function fresh(data)
  store.data = data or {}
  timers = {}
  clearMobs()
  moveTo("map01", 0, 0)
  p:LoadHunt()
  p._T.lastMap = map
end
''')

# ---------------- boot, EXP curve, SP pools ----------------
lua.execute(r'''
p:OnBeginPlay()
local t = p._T
assert(p.Admitted and p.Ready and t.level == 1 and t.job == 0 and t.meso == 0)
assert(p:MaxHp() == 1032 and pe.PlayerComponent.MaxHp == 1032 and pe.PlayerComponent.Hp == 1032)
assert(p:ExpToNext(1) == 15 and p:ExpToNext(10) == 597 and p:ExpToNext(200) == 0)
for l = 1, 198 do assert(p:ExpToNext(l + 1) > p:ExpToNext(l)) end
p:AddExp(15 + 45)
assert(t.level == 3 and t.exp == 0 and msgs[#msgs]:find("Lv.3"))
t.level = 199 t.exp = 0
p:AddExp(10^7)
assert(t.level == 200 and t.exp == 0 and not p:GainExp(5))

t.job, t.tier, t.path, t.level, t.sp = 1, 1, 0, 30, {}
assert(sk:SpAvailable(1) == 61 and sk:SpAvailable(2) == 0)
t.job = 2
assert(sk:SpAvailable(1) == 67)
t.job, t.tier, t.path, t.level = 1, 4, 1, 150
assert(sk:SpAvailable(1) == 61 and sk:SpAvailable(2) == 121 and sk:SpAvailable(3) == 151 and sk:SpAvailable(4) == 91)
t.level = 75
assert(sk:SpAvailable(3) == 16 and sk:SpAvailable(4) == 1)
''')
pre = next(s for s in skills if s['Prereq'] and int(s['Class']) == 1 and int(s['Tier']) == 1)
pid, plv = map(int, pre['Prereq'].split(';')[0].split(':'))
lua.execute(r'''
local id, pid, plv, pmax = ...
local t = p._T
assert(sk:LearnBlock(id):find("^선행"), sk:LearnBlock(id))
for i = 1, plv do assert(sk:Learn(pid)) end
assert(sk:CanLearn(id) and sk:Learn(id) and sk:Level(id) == 1)
assert(sk:SpAvailable(1) == 61 - plv - 1)
t.sp[pid] = pmax
assert(sk:LearnBlock(pid) == "최대 레벨" and not sk:Learn(pid))
assert(sk:LearnBlock(2000) == "다른 직업의 스킬" and sk:LearnBlock(1050):find("차 전직 필요") == nil)
''', int(pre['Id']), pid, plv, int(skill[pid]['MaxLevel']))
print('Boot, EXP curve, level cap, SP pools, prereq and MaxLevel checks passed')

# ---------------- save v5 round trip and migration ----------------
bow = next(int(r['Id']) for r in items if r['Kind'] == 'Weapon' and r['Job'] == '3' and int(r['Power']) - 24 <= 42 and int(r['Id']) not in (211,))
xp, mig_level = 13500 * 10, 1
while xp >= mig_level * 30 and mig_level < 200:
    xp -= mig_level * 30
    mig_level += 1
lua.execute(r'''
local bow, migLevel = ...
fresh()
local t = p._T
t.level, t.exp, t.meso, t.ap = 42, 123, 4567, {1, 20, 3, 4}
t.bag = {[1] = 7, [470] = 2, [bow] = 1}
p:SetJob(3, 2, 8)
p:ApplyWeapon(bow)
t.sp = {[3000] = 5, [3005] = 3}
t.quests = {[1] = {s = 2, n = 0}, [3] = {s = 1, n = 4}}
t.slots = {3005, 0, 0, 0, 0, 0, 0, 0}
p:MarkDirty()
p:SaveNow()
assert(not t.dirty and store.data.victoria_rpg_v5:find('"v":5'))
local saved = store.data.victoria_rpg_v5
fresh({victoria_rpg_v5 = saved})
t = p._T
assert(t.level == 42 and t.exp == 123 and t.meso == 4567 and t.job == 3 and t.tier == 2 and t.path == 8)
assert(t.ap[2] == 20 and t.bag[1] == 7 and t.bag[470] == 2 and t.sp[3000] == 5 and t.sp[3005] == 3)
assert(t.quests[1].s == 2 and t.quests[3].s == 1 and t.quests[3].n == 4 and t.slots[1] == 3005)
assert(t.weapon == bow and t.power > 0 and p:BaseAttack() > 25)

-- v4 warrior (2nd job, 13500 points, sabre equipped, snail quest done, old skill ranks)
local v4 = "13500|1|2|1|18=3,44=1,|5,0,0,0,44,0,0,2,100|1=5,2=3,"
fresh({victoria_rpg_v4 = v4})
t = p._T
assert(t.level == migLevel and t.exp == 0 and t.meso == 13500 * 5 + 100, t.level)
assert(t.job == 1 and t.tier == 2 and t.path == 1 and next(t.sp) == nil)
assert(t.bag[18] == 3 and t.weapon == 44 and t.power == 32 and t.ap[1] == 5)
assert(t.quests[1].s == 2 and t.legacy == "victoria_rpg_v4")
assert(store.data.victoria_rpg_v4 == v4 and store.data.victoria_rpg_v5:find('"legacy":"victoria_rpg_v4"'))
assert(msgs[#msgs]:find("SP"))
fresh({victoria_rpg_v4 = v4, victoria_rpg_v5 = store.data.victoria_rpg_v5})
assert(p._T.level == migLevel and p._T.legacy == "victoria_rpg_v4" and p._T.weapon == 44)

-- pirate save -> beginner with full refund; v1 points-only save
fresh({victoria_rpg_v4 = "13500|5|2|11|18=3,|0,0,0,0,0,0,0,0,0|"})
assert(p._T.job == 0 and p._T.tier == 0 and p._T.path == 0 and p._T.weapon == 0 and p._T.bag[18] == 3)
fresh({victoria_hunt_v1 = "135"})
assert(p._T.level == 10 and p._T.meso == 675 and p._T.legacy == "victoria_hunt_v1")
assert(not p:ReadProfile("900|4|999=9,") and not p:ReadProfile("1|1|1=4,1=8,"))

-- GM sessions are never saved
fresh()
local writes = store.writes
key(17) key(1) key(1) key(1)
assert(p._T.original and p._T.job == 1 and p._T.tier == 4 and p._T.path == 1 and p._T.panel == 2)
p:SaveNow()
assert(store.writes == writes)
key(17) key(8)
assert(not p._T.original and p._T.job == 0 and p._T.level == 1)

-- unsaved progress is written before GM mode blocks saving
fresh()
p._T.meso, p._T.dirty = 777, true
key(17) key(1) key(1) key(1)
assert(p._T.original and store.data.victoria_rpg_v5:find('"meso":777'), "BeginTest saves dirty progress first")
-- GM class change restarts advance chains on the GM copy only
p._T.original.quests[1101] = {s = 2, n = 0}
p._T.quests[1101], p._T.quests[1] = {s = 2, n = 0}, {s = 2, n = 0}
p:SetTestClass(0, 120)
assert(p._T.quests[1101] == nil and p._T.quests[1].s == 2 and p._T.original.quests[1101].s == 2)
key(17) key(8)

-- a save requested while a write is in flight (leave paths) is written by that write, even if the entity is gone by then
fresh()
local real, nested = store.SetAndWait, false
function store:SetAndWait(k, v)
  if not nested then
    nested = true
    p._T.meso = 4321
    p:SaveNow()     -- HandleHuntLeave while the periodic write is in flight
    p.gone = true   -- player entity removed before the write returns
  end
  return real(self, k, v)
end
p._T.dirty = true
p:SaveNow()
store.SetAndWait, p.gone, p.Saving = real, nil, false
assert(store.data.victoria_rpg_v5:find('"meso":4321'), "save requested mid-write was lost")
''', bow, mig_level)
print('Save v5 round trip, v4/v1/pirate migration, legacy keys kept and GM no-save passed')

# ---------------- kill rewards, drops, pickup, touch damage ----------------
red = next(m for m in mobs if m['Species'] == 'RedSnail')
lua.execute(r'''
local exp, mesoMin, mesoMax = ...
fresh()
local t = p._T
t.level = 50
local e = spawnMob("RedSnail", 0.3, 0)
assert(e.Monster.MaxHp == e.Monster.Hp and e.Monster.Exp == exp and e.MonsterAttack.ContactDamage > 0)
_UtilLogic.roll = 0.99
kill(e)
assert(e.Monster.IsDead and t.exp == exp * 10, t.exp)
assert(t.meso == mesoMin + math.floor((mesoMax - mesoMin + 1) * 0.99), t.meso)
assert(#t.drops == 0)
advance(20)
assert(not e.Monster.IsDead and e.Monster.Hp == e.Monster.MaxHp and e.visible)
_UtilLogic.roll = 0
kill(e)
local ids = {}
for _, d in ipairs(t.drops) do ids[d.id] = true end
assert(ids[18] and not ids[470], "regular etc drops stay free; quest-only items drop only while their quest is active")
moveTo("map01", 0.3, 0)
key(9)
for id in pairs(ids) do assert(p:CountItem(id) >= 1, id) end
assert(#t.drops == 0)
_UtilLogic.roll = 0.99

-- touch damage, frozen mobs harmless, KO returns to town
clearMobs()
advance(30)
local m = spawnMob("RedSnail", 0, 0)
tick(3)
local hp = pe.PlayerComponent.Hp
m.Monster:ApplyStatus("freeze", 3, 0, pe)
tick(1)
assert(pe.PlayerComponent.Hp == hp and m.Monster:IsDisabled() and not m.AIWanderComponent.Enable)
tick(3)
assert(not m.Monster:IsDisabled() and m.AIWanderComponent.Enable and pe.PlayerComponent.Hp < hp)
p:HandleHuntDamage({AttackerEntity = m, TotalDamage = 10^8})
assert(_TeleportService.dest == "map01" and pe.PlayerComponent.Hp == pe.PlayerComponent.MaxHp)
''', int(red['Exp']), int(red['MesoMin']), int(red['MesoMax']))
print('Kill EXP/meso, quest-gated drops, pickup, respawn, touch damage and KO passed')

# ---------------- monster ApplyStatus ----------------
lua.execute(r'''
fresh()
local t = p._T
t.level = 50
local m = spawnMob("Snail", 1, 0)
m.Monster:ApplyStatus("slow", 2, 0, pe)
assert(m.MovementComponent.InputSpeed == m.Monster.BaseSpeed * 0.5)
advance(2.1)
assert(m.MovementComponent.InputSpeed == m.Monster.BaseSpeed)
m.Monster:ApplyStatus("stun", 1, 0, pe)
assert(m.Monster:IsDisabled())
advance(1.1)
assert(not m.Monster:IsDisabled())
m.Monster.Hp = 10
m.Monster:ApplyStatus("poison", 5, 100, pe)
advance(6)
assert(m.Monster.Hp == 1 and not m.Monster.IsDead and m.Monster.DotTimer == 0)
local before = t.exp
m.Monster:ApplyStatus("burn", 3, 100, pe)
advance(1.1)
assert(m.Monster.IsDead and t.exp > before)
advance(25)
m.Monster:ApplyStatus("knockback", 0.4, 0, pe)
assert(m.RigidbodyComponent.force.x > 0)
m.Monster:ApplyStatus("knockback", 0.4, -1, pe)
assert(m.RigidbodyComponent.force.x < 0)
advance(0.5)
m.Monster.IsDead = true
m.Monster:ApplyStatus("freeze", 3, 0, pe)
assert(not m.Monster:IsDisabled())
''')
print('Monster freeze/stun/slow/poison floor/burn kill/knockback push-pull passed')

# ---------------- quests: accept -> collect/kill -> complete, log, shop ----------------
lua.execute(r'''
function talkTo(qid)
  key(9)
  assert(p._T.panel == 10, "no dialog for quest " .. qid .. " panel " .. tostring(p._T.panel))
  if pq._T.mode == "list" then
    local idx = nil
    for i, e in ipairs(pq._T.entries) do if e.id == qid then idx = i end end
    assert(idx, "quest " .. qid .. " not offered")
    key(idx)
  end
  assert(pq._T.mode == "quest" and pq._T.qid == qid, "quest " .. qid .. " not selected")
end
function startQuest(qid)
  local q = pq._T.byId[qid]
  moveTo(q.map, q.x, q.y)
  talkTo(qid)
  key(1)
end
function finishQuest(qid)
  local q = pq._T.byId[qid]
  moveTo(q.endMap, q.endX, q.endY)
  talkTo(qid)
  key(1)
  assert(pq:QuestState(qid) == 2, "quest " .. qid .. " not completed: " .. tostring(p.last))
end

fresh()
local t = p._T
assert(pq:CanDrop(18) and not pq:CanDrop(470) and pq:CanDrop(1))
t.quests[1202] = {s = 1, n = 0}
assert(pq:CanDrop(470), "quest-only item drops while its quest is active")
t.quests[1202] = nil
startQuest(1)
assert(pq:QuestState(1) == 1 and pq:CanDrop(18))
key(22)
assert(t.panel == 11 and pq:PanelText(11):find("달팽이 껍질 모으기"))
key(22)
_UtilLogic.roll = 0
for i = 1, 10 do
  local e = spawnMob("Snail", 100, 0)
  kill(e)
  moveTo("lith", 100, 0)
  key(9)
end
_UtilLogic.roll = 0.99
assert(p:CountItem(18) >= 10)
local shells, meso, potions = p:CountItem(18), t.meso, p:CountItem(1)
finishQuest(1)
assert(p:CountItem(18) == shells - 10 and t.meso == meso + 1000 and p:CountItem(1) == potions + 20)
assert(t.panel == 10 and pq._T.mode == "done" and pq:PanelText(10):find("완료"))
assert(pq:CanDrop(18), "a Material collect target keeps dropping after its quest is done")
key(16)

-- kill quest with real kills through Monster -> PlayerAttack:OnKill -> PlayerQuest:OnKill
t.level = math.max(t.level, 2)
startQuest(3)
assert(pq:QuestState(3) == 1)
for i = 1, 15 do kill(spawnMob("BlueSnail", 100, 0)) end
assert(t.quests[3].n == 15)
local level, exp = t.level, t.exp
finishQuest(3)
assert(t.level > level or t.exp > exp)

-- talk quest: accept at one NPC, complete at another
startQuest(2)
finishQuest(2)

-- shop: buy a potion bundle, sell all etc items
local shop = pq._T.shops[1]
t.meso = 10000
t.bag[19] = 5
moveTo(shop.map, shop.x, shop.y)
key(9)
if t.panel == 10 then
  for i, e in ipairs(pq._T.entries) do if e.shop then key(i) end end
end
assert(t.panel == 12 and pq:PanelText(12):find("상점"))
local red = p:CountItem(1)
key(1)
assert(p:CountItem(1) == red + 10 and t.meso == 10000 - 500)
key(8)
assert(p:CountItem(19) == 0 and t.meso > 9500)
key(15)
key(16)
''')
print('Quest accept/collect/kill/talk/complete, quest log and shop buy/sell passed')

# ---------------- advancement chain to 4th job, one branch per class ----------------
lua.execute(r'''
local choices = {1, 3, 2, 2}
for class = 1, 4 do
  fresh()
  local t = p._T
  local chain = {}
  for _, q in ipairs(pq._T.list) do if q.class == class and q.tier > 0 then chain[#chain + 1] = q.id end end
  key(10)
  assert(t.panel == 10 and pq:PanelText(10):find("전직 안내"))
  key(16)
  for _, qid in ipairs(chain) do
    local q = pq._T.byId[qid]
    if t.level < q.minLevel then t.level = q.minLevel p:RefreshStats() end
    startQuest(qid)
    if q.kind == "advance" then
      if q.tier == 2 then
        assert(t.panel == 3, "branch choice expected")
        key(choices[class])
        assert(t.tier == 1)
        key(choices[class])
      end
      assert(pq:QuestState(qid) == 2 and t.job == class and t.tier == q.tier, "advance " .. qid .. ": " .. tostring(p.last))
      assert(t.weapon > 0 and t.power > 0 and tonumber(p:ItemCell(t.weapon, "Job")) == class)
      key(10)
      key(16)
    else
      assert(pq:QuestState(qid) == 1, "accept " .. qid .. ": " .. tostring(p.last))
      if q.kind == "kill" then for i = 1, q.count do pq:OnKill(q.target) end end
      if q.kind == "collect" then assert(p:GiveItem(tonumber(q.target), q.count)) end
      finishQuest(qid)
    end
  end
  local path = ({{1, 2, 3}, {4, 5, 6}, {7, 8}, {9, 10}})[class][choices[class]]
  assert(t.tier == 4 and t.path == path and #chain >= 10)
  assert(sk:SpAvailable(4) > 0 and sk:SpAvailable(1) > 0)
  fresh({victoria_rpg_v5 = store.data.victoria_rpg_v5})
  assert(p._T.tier == 4 and p._T.path == path and p._T.power > 0)
end
''')
print('Advancement chains beginner -> 4th job passed for paths 1, 6, 8, 10 (with 2nd-job branch choice)')

# ---------------- every skill cast at max level ----------------
lua.execute(r'''
fresh()
local t = p._T
local cast, struck, seen = 0, 0, {}
for path = 1, 10 do
  local class = ({1, 1, 1, 2, 2, 2, 3, 3, 4, 4})[path]
  fresh()
  t = p._T
  t.level = 200
  p:SetJob(class, 4, path)
  p:MasterSkills()
  local ids = {}
  for id, s in pairs(sk._T.S) do
    if s.Class == class and (s.Path == 0 or s.Path == path) then ids[#ids + 1] = id end
  end
  table.sort(ids)
  for _, id in ipairs(ids) do
    local s = sk._T.S[id]
    assert(sk:Level(id) == s.MaxLevel)
    clearMobs()
    for i = 1, 3 do
      local e = spawnMob("StoneGolem", 0.3 * i, 0)
      e.Monster.MaxHp, e.Monster.Hp = 10^12, 10^12
    end
    moveTo("map01", 0, 0)
    t.mp, t.cool, t.combo = 10^7, {}, 10
    t.charge = {element = "fire", finish = _UtilLogic.ElapsedSeconds + 100, id = 0}
    sk._T.lock = 0
    local before = p.attacks or 0
    sk:Cast(id)
    tick(2.2)
    if s.Kind == "attack" or (s.Kind == "summon" and s.Dmg0 > 0) then
      assert((p.attacks or 0) > before, "skill " .. id .. " " .. s.Name .. " hit nothing: " .. tostring(p.last))
      assert(sk:SkillDamage(id, group.Children[1]) >= 1)
      struck = struck + 1
    end
    if s.Kind ~= "passive" then assert(t.mp < 10^7 or s.Mp0 + s.MpPer * (s.MaxLevel - 1) <= 0, "no MP cost " .. id) end
    if not seen[id] then cast = cast + 1 end
    seen[id] = true
  end
  -- every passive/buff stat flows through the hub without errors
  for id, s in pairs(sk._T.S) do
    if s.Class == class and (s.Kind == "buff" or s.Kind == "party") then t.buff[id] = _UtilLogic.ElapsedSeconds + 50 end
  end
  p:RefreshStats()
  assert(p:MaxHp() > 1000 and p:MaxMp() > 100 and p:BaseAttack() > 2000)
  local e = group.Children[1]
  assert(p:CalcDamage(pe, e, "0") >= 1 and p:GetCriticalDamageRate() >= 1.5)
  p.NextAttack = 0
  p:AttackNormal()
  p:HandleHuntDamage({AttackerEntity = e, TotalDamage = 500})
  for panel = 1, 12 do
    t.panel = panel
    for tab = 1, 4 do t.tab = tab p:ShowHuntPanel() end
  end
  t.panel = 0
end
assert(cast == #rows_ClassSkills, cast)
print(cast, "skills cast", struck, "damaging skills landed hits")
''')
print('Every ClassSkills Id cast at max level (all 10 paths), passives/buffs, basic attack and every HUD panel passed')

# ---------------- special mechanics ----------------
lua.execute(r'''
local function find(test) for id, s in pairs(sk._T.S) do if test(s) then return id, s end end end
local function setup(path)
  local class = ({1, 1, 1, 2, 2, 2, 3, 3, 4, 4})[path]
  fresh()
  p._T.level = 200
  p:SetJob(class, 4, path)
  p:MasterSkills()
  local e = spawnMob("StoneGolem", 0.3, 0)
  e.Monster.MaxHp, e.Monster.Hp = 10^12, 10^12
  p._T.mp = 10^7
  return p._T, e
end
local function cast(id) sk._T.lock = 0 p._T.cool = {} p._T.mp = 10^7 sk:Cast(id) tick(1) end

-- combo: the buff collects orbs on hits, a finisher spends them
local t, e = setup(1)
local comboBuff = find(function(s) return s.Kind == "buff" and s.Stat == "combo" and s.Path == 1 end)
local finisher, fs = find(function(s) return s.Stat2 == "combo" and s.Val2_0 < 0 and s.Val2_0 > -5 and s.Path == 1 end)
cast(comboBuff)
for i = 1, 6 do advance(0.3) sk:OnBasicHit(e) end
assert(t.combo >= 2, t.combo)
local orbs = t.combo
cast(finisher)
assert(t.combo == orbs - math.floor(-(fs.Val2_0 + fs.Val2Per * (fs.MaxLevel - 1))), t.combo)

-- charge: a charge buff arms the weapon, Charge Blow needs and (usually) consumes it
t, e = setup(2)
local chargeBuff = find(function(s) return s.Kind == "buff" and s.Stat == "charge" and s.Path == 2 end)
local blow = find(function(s) return s.Stat2 == "charge" and s.Val2_0 < 0 end)
cast(blow)
assert(p.last:find("차지 스킬을 먼저"), p.last)
cast(chargeBuff)
assert(t.charge and t.charge.id == chargeBuff)
local keeper = find(function(s) return s.Kind == "passive" and s.Stat == "charge" end)
t.sp[keeper] = 1  -- Advanced Charge keeps the charge 10 + 3*level %, i.e. always at max level
_UtilLogic.roll = 0.999
cast(blow)
assert(t.charge == nil, "charge blow consumes the charge")
_UtilLogic.roll = 0.99

-- final attack proc adds a second hit after a basic hit
t, e = setup(1)
local hits = e.hits or 0
_UtilLogic.roll = 0
sk._T.basicAt = 0
sk:OnBasicHit(e)
advance(0.2)
_UtilLogic.roll = 0.99
assert((e.hits or 0) > hits, "final attack proc")

-- teleport moves the player through the owner client; dark sight blocks touch damage until an attack
t, e = setup(4)
local tp, ts = find(function(s) return s.Kind == "move" and s.Stat == "teleport" and s.Path == 4 and s.Val0 > 0 end)
moveTo("map01", 0, 0)
cast(tp)
assert(pe.TransformComponent.WorldPosition.x > 1, "teleport")
t, e = setup(9)
local dark = find(function(s) return s.Stat == "stealth" and s.Class == 4 end)
cast(dark)
local hp = pe.PlayerComponent.Hp
p:HandleHuntDamage({AttackerEntity = e, TotalDamage = 500})
assert(pe.PlayerComponent.Hp == hp, "stealth")
p.NextAttack = 0
moveTo("map01", 0, 0)
p:AttackNormal()
p:HandleHuntDamage({AttackerEntity = e, TotalDamage = 500})
assert(pe.PlayerComponent.Hp < hp, "attacking ends stealth")

-- summons strike on their own and vanish on map change
t, e = setup(6)
local summon = find(function(s) return s.Kind == "summon" and s.Dmg0 > 0 and s.Path == 6 end)
cast(summon)
hits = e.hits or 0
tick(3)
assert((e.hits or 0) > hits and t.summons[summon])
pe.CurrentMap = {GetChildByName = map.GetChildByName}
tick(0.4)
assert(t.summons[summon] == nil)
pe.CurrentMap = map

-- a summon's status (Ifrit burn) is not a player-wide proc
t, e = setup(4)
local ifrit = find(function(s) return s.Kind == "summon" and s.Stat == "burn" end)
t.sp[ifrit] = 1
t.buff[ifrit] = _UtilLogic.ElapsedSeconds + 30
assert(sk:Bonus("burn") == 0, "summon burn leaked into Bonus")

-- weapon variants (sword/axe mastery, booster, final attack) are mutually exclusive
fresh()
t = p._T
t.level = 70
p:SetJob(1, 2, 1)
t.sp[1010] = 1
assert(sk:LearnBlock(1011):find("다른 무기"), sk:LearnBlock(1011))
assert(not sk:LearnBlock(1010):find("다른 무기"))

-- steal never yields a quest-only item outside its quest
t, e = setup(10)
local bag = {}
for id, n in pairs(t.bag) do bag[id] = n end
_UtilLogic.roll = 0.9
for i = 1, 20 do sk:Steal(e) end
_UtilLogic.roll = 0.99
for _, id in ipairs({470, 471, 473}) do assert((t.bag[id] or 0) == (bag[id] or 0), "stole quest item " .. id) end

-- skill tier tab and bag filter are separate
t.panel, t.tab, t.page = 2, 1, 0
sk:PanelKey(20)
assert(t.tab == 1 and t.skillTab)
''')
print('Combo orbs/finisher, charge arm/consume, final attack proc, teleport, dark sight and summons passed')

# ---------------- classic Maple UI: status bar, quickslots, item/skill/stat/quest/shop/talk windows, world map ----------------
ui_ents = json.loads((w / 'ui/DefaultGroup.ui').read_text(encoding='utf-8'))['ContentProto']['Entities']
lua.globals().uiInit = lua.table_from({e['path']: e['jsonString']['enable'] for e in ui_ents})
lua.execute(r'''
fresh()
local t = p._T
ui, t.uiWired = {}, nil  -- client wires once; earlier sections' fresh() dropped its cooldown timer
t.panel = 0 t.resend = 0
p:ShowHuntPanel()
assert(uiText("StatusBar/Level") == "1" and uiText("StatusBar/Job") == "초보자" and uiText("StatusBar/Name") == "tester")
assert(uiText("StatusBar/Hp/Text") == "[1032 / 1032]", uiText("StatusBar/Hp/Text"))
assert(ui["/ui/DefaultGroup/StatusBar/Hp/Fill"].UITransformComponent.RectSize.x == 326)
assert(uiText("HuntStatus"):find("I 가방"))
for _, w in ipairs({"ItemWin", "SkillWin", "StatWin", "QuestWin", "ShopWin", "TalkWin", "InfoWin"}) do assert(uiOn(w) == false, w) end
-- item window: tabs, slot icons + counts, hover name, slot click uses the item
t.bag[1] = 5 t.bag[44] = 1
click("StatusBar/BtnBag")
assert(t.panel == 1 and uiOn("ItemWin") and not uiOn("InfoWin"))
local potion, sword
for i = 1, 24 do
  local icon = ui["/ui/DefaultGroup/ItemWin/Slot" .. i .. "/Icon"]
  if icon.Enable and icon.SpriteGUIRendererComponent.ImageRUID == p:ItemCell(1, "Icon") then potion = i end
  if icon.Enable and icon.SpriteGUIRendererComponent.ImageRUID == p:ItemCell(44, "Icon") then sword = i end
end
assert(potion and sword, "bag items not shown")
assert(uiText("ItemWin/Slot" .. potion .. "/Count") == "5" and uiOn("ItemWin/Slot3/Icon") == false)
hover("ItemWin/Slot" .. potion, ButtonState.Hover) assert(uiText("ItemWin/Info"):find("빨간포션"))
hover("ItemWin/Slot" .. potion, ButtonState.Normal) assert(uiText("ItemWin/Info") == "")
hover("ItemWin/Slot" .. potion, ButtonState.Hover) t.resend = 0 p:ShowHuntPanel() assert(uiText("ItemWin/Info") == "", "stale hover name after refresh")
t.level = 99
p:SetJob(1, 0, 1)
click("ItemWin/Slot" .. sword) assert(t.weapon == 44 and uiOn("ItemWin/Slot" .. sword .. "/Equip"))
click("ItemWin/Tab3") assert(t.tab == 3 and ui["/ui/DefaultGroup/ItemWin/Tab3"].SpriteGUIRendererComponent.Color.r > 0.9)
assert(ui["/ui/DefaultGroup/ItemWin/Slot1/Icon"].SpriteGUIRendererComponent.ImageRUID == p:ItemCell(1, "Icon") and not uiOn("ItemWin/Slot2/Icon"))
click("ItemWin/Close")
assert(t.panel == 0 and not uiOn("ItemWin"))
-- stat window: + spends AP on that stat
t.level = 10
click("StatusBar/BtnStat") assert(t.panel == 8 and uiOn("StatWin") and uiText("StatWin/NameValue") == "tester")
local ap, str = p:ApAvailable(), p:Stat(1)
assert(ap > 0 and uiText("StatWin/Ap") == "AP   " .. ap and uiText("StatWin/Stat1") == tostring(str))
click("StatWin/Up1") assert(p:Stat(1) == str + 1 and uiText("StatWin/Stat1") == tostring(str + 1))
click("StatWin/Close") assert(t.panel == 0)
-- quest window
click("StatusBar/BtnQuest") assert(t.panel == 11 and uiOn("QuestWin") and uiText("QuestWin/Tab1/Label"):find("진행 중"))
click("QuestWin/Close")
-- NPC talk: portrait from the map entity, quest offer shows choice buttons, clicking one answers the dialog
-- a portal on the same spot and a neighbouring NPC must not win over the NPC itself
map.Children = {{Name = "npc-chef", TransformComponent = {WorldPosition = Vector3(4.41, -4.0, 0)}, SpriteRendererComponent = {SpriteRUID = "0123456789abcdef0123456789abcdef"}, ChatBalloonComponent = {}},
  {Name = "npc-next", TransformComponent = {WorldPosition = Vector3(4.49, -3.97, 0)}, SpriteRendererComponent = {SpriteRUID = "ffffffffffffffffffffffffffffffff"}, ChatBalloonComponent = {}},
  {Name = "portal", TransformComponent = {WorldPosition = Vector3(4.41, -4.0, 0)}, SpriteRendererComponent = {SpriteRUID = "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"}}}
moveTo("lith", 4.41, -4.0)
key(9)
assert(t.panel == 10 and uiOn("TalkWin") and uiText("TalkWin/NpcName"):find("체프"), uiText("TalkWin/NpcName"))
assert(uiOn("TalkWin/Portrait") and ui["/ui/DefaultGroup/TalkWin/Portrait"].SpriteGUIRendererComponent.ImageRUID == "0123456789abcdef0123456789abcdef")
assert(uiOn("TalkWin/Choice0") and uiText("TalkWin/Choice0/Label") == "수락", uiText("TalkWin/Choice0/Label"))
assert(not uiText("TalkWin/Text"):find("%[1%]"))
click("TalkWin/Choice0")
assert(t.quests[2] and t.quests[2].s == 1)
click("TalkWin/Stop") assert(t.panel == 0 and not uiOn("TalkWin"))
-- shop window: rows with icons and prices, a row click buys
moveTo("lith", 27.48, -4.0)
key(9)
assert(t.panel == 12 and uiOn("ShopWin") and uiText("ShopWin/Row1/Name"):find("빨간포션") and uiText("ShopWin/Row1/Price"):find("메소"))
assert(ui["/ui/DefaultGroup/ShopWin/Row1/Icon"].SpriteGUIRendererComponent.ImageRUID == p:ItemCell(1, "Icon") and uiOn("ShopWin/Row8"))
local before = t.bag[1] or 0
t.meso = 100000
click("ShopWin/Row1") assert((t.bag[1] or 0) > before, "shop row click did not buy")
click("ShopWin/Close") assert(t.panel == 0 and not uiOn("ShopWin"))
-- skill window: tier tabs, icons, + invests SP, a row click puts the skill in the quickslot
t.level = 70
p:SetJob(1, 3, 3)
click("StatusBar/BtnSkill") assert(t.panel == 2 and uiOn("SkillWin") and uiOn("SkillWin/Tab3") and not uiOn("SkillWin/Tab4"))
click("SkillWin/Tab1") assert(t.skillTab == 1)
local first = sk:PageRows().rows[1]
assert(uiText("SkillWin/Row1/Name") == sk:Sk(first).Name and #ui["/ui/DefaultGroup/SkillWin/Row1/Icon"].SpriteGUIRendererComponent.ImageRUID == 32)
local lv = t.sp[first] or 0
t.batch = 5  -- the AP step from the stat window must not leak into the K window's +
click("SkillWin/Row1/Up") assert((t.sp[first] or 0) == lv + 1 and uiText("SkillWin/Row1/Level"):find("Lv. " .. (lv + 1)))
click("SkillWin/Tab3")
local roarRow
for i, id in ipairs(sk:PageRows().rows) do if id == 1156 then roarRow = i end end
assert(roarRow, "dragon roar not on the 3rd-job page")
t.sp[1156] = 1 t.target = 1
click("SkillWin/Row" .. roarRow) assert(t.slots[1] == 1156)
click("SkillWin/Close")
-- quickslot: icon, click casts, radial cooldown runs down
local cd = sk:Sk(1156)
assert(cd and cd.Cooldown > 0, "dragon roar has no cooldown")
t.mp = 9999 t.resend = 0
p:ShowHuntPanel()
assert(uiOn("StatusBar/Slot1/Icon") and ui["/ui/DefaultGroup/StatusBar/Slot1/Icon"].SpriteGUIRendererComponent.ImageRUID == cd.Icon)
click("StatusBar/Slot1")
assert((t.cool[cd.Id] or 0) > _UtilLogic.ElapsedSeconds, "slot click did not cast " .. cd.Name)
local fill = ui["/ui/DefaultGroup/StatusBar/Slot1/Cool"].SpriteGUIRendererComponent.FillAmount
assert(fill > 0.5 and fill <= 1, "cooldown fill " .. tostring(fill))
advance(cd.Cooldown + 0.2)
assert(ui["/ui/DefaultGroup/StatusBar/Slot1/Cool"].SpriteGUIRendererComponent.FillAmount == 0)
-- world map: toggle, town click teleports
click("StatusBar/BtnMap") assert(uiOn("World_map"))
_TeleportService.dest = nil
click("World_map/img_world_map/페리온")
assert(_TeleportService.dest == "perion" and not uiOn("World_map"))
map.Children = {}
''')
touched = sorted(lua.eval('function() local r = {} for k in pairs(ui) do r[#r + 1] = k end return r end')().values())
ui_paths = {e['path'] for e in ui_ents}
missing = [p for p in touched if p not in ui_paths and not p.endswith('/icon_pin')]
assert not missing, f'UI paths used by scripts but missing from DefaultGroup.ui: {missing}'
print(f'Classic UI: status bar, quickslot cast + cooldown, item/stat/quest/talk/shop/skill windows, world map passed ({len(touched)} UI paths exist)')
