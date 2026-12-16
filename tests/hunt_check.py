"""Offline end-to-end graph validation and mocked execution of actual mLua methods."""
from pathlib import Path
from collections import Counter,defaultdict
import json,re
from lupa import LuaRuntime
w=Path(__file__).resolve().parents[1]/'world'
import csv
with (w/'RootDesk/MyDesk/HuntSkills.csv').open(encoding='utf-8-sig') as f:
    titles=Counter((int(r['Path']),int(r['Tier']),r['Title']) for r in csv.DictReader(f) if int(r['Tier'])>1)
assert titles==Counter({(path,tier,title):3 for path,line in enumerate('''파이터 크루세이더 히어로
페이지 나이트 팔라딘
스피어맨 용기사 다크나이트
위자드(불독) 메이지(불독) 아크메이지(불독)
위자드(썬콜) 메이지(썬콜) 아크메이지(썬콜)
클레릭 프리스트 비숍
헌터 레인저 보우마스터
사수 저격수 신궁
어쌔신 허밋 나이트로드
시프 시프마스터 섀도어
인파이터 버커니어 바이퍼
건슬링거 발키리 캡틴'''.splitlines(),1) for tier,title in enumerate(line.split(),2)})
src=Path.home()/'msw/workspaces/빅토리아_RPG/map'
def cs(e):return {c['@type'].split('.')[-1]:c for c in e['jsonString']['@components']}
def load(p):return json.loads(p.read_text())['ContentProto']['Entities']
def mobs(es):return {e['id']:cs(e)['TransformComponent']['Position'] for e in es if 'Monster' in cs(e)}
original={p.stem:mobs(load(p)) for p in src.glob('*.map') if p.stem!='디버그룸'}
fields={k for k,v in original.items() if v}
maps={p.stem:load(p) for p in (w/'map').glob('*.map')}
assert len(maps)==41 and len(fields)==32
ids={}
portals={}
links=defaultdict(set)
refs=set()
for k,es in maps.items():
    paths={e['path'] for e in es}
    assert any('SpawnLocationComponent' in cs(e) for e in es)
    if k in fields:
        assert mobs(es)==original[k]
        assert len([e for e in es if e['path'] in ('/maps/'+k+'/Monster','/maps/'+k+'/Monsters')])==1
    for e in es:
        j=e['jsonString']
        assert e['id'] not in ids and e['path']==j['path'] and e['path'].split('/')[2]==k
        ids[e['id']]=k
        if e['path'].count('/')>3:assert e['path'].rsplit('/',1)[0] in paths
        c=cs(e)
        if 'Monster' in c:
            assert c['Monster']['MaxHp']>0 and c['MonsterAttack']['ContactDamage']>0
            assert c['SpriteRendererComponent']['SpriteRUID'] and c['StateAnimationComponent']['ActionSheet']
            assert c['HitComponent']['CollisionGroup']['Id']=='8992acd1e8cd45838db6f10a7b41df09'
            assert j['enable'] and j['visible'] and c['Monster']['RespawnOn']
        if 'PortalComponent' in c:
            assert j['enable'] and c['PortalComponent']['Enable']
            portals[e['id']]=c['PortalComponent']['PortalEntityRef']['EntityId']
    refs.update(re.findall(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}',str(es)))
assert not refs-ids.keys(),refs-ids.keys()
for a,b in portals.items():
    assert b in portals
    if ids[a]!=ids[b]:
        assert portals[b]==a
        links[ids[a]].add(ids[b])
seen={'map01'}
while True:
    more=set.union(seen,*(links[n] for n in seen))
    if seen==more:break
    seen=more
assert seen==set(maps),set(maps)-seen
print(len(seen),'reachable maps,',len(fields),'fields,',sum(map(len,original.values())),'original monster positions,',len(portals),'portal endpoints')
lua=LuaRuntime()
lua.execute("""
function isvalid(x) return x~=nil end
function Vector2(x,y) return {x=x,y=y} end
function Vector3(x,y,z) return {x=x,y=y,z=z} end
function BoxShape(p,s,r) return {Position=p,Size=s} end
CollisionGroups={Player=1,Monster=2}
_UtilLogic={ElapsedSeconds=20}
_TimerService={SetTimerOnce=function(self,f,t) self[t]=f end}
_TeleportService={TeleportToMapPosition=function(self,e,pos,k) self.dest=k end}
store={GetAndWait=function(self,k) return 0,self[k] end,SetAndWait=function(self,k,v) self[k]=v return 0 end}
_DataStorageService={GetUserDataStorage=function() return store end}
p={Admitted=true,Ready=false,Points=0,Level=1,_T={},SafeUntil=0,NextScan=0,NextAttack=0,Entity={PlayerComponent={UserId='owner'},CurrentMap={},TransformComponent={WorldPosition=Vector3(1,2,0)}}}
p.Entity.PlayerAttack=p
function p:NotifyHunt(text) self.last=text end
m={MaxHp=45,RespawnOn=true,RespawnDelay=20,DestroyDelay=0.6,IsDead=false,Entity={CurrentMap=p.Entity.CurrentMap,TransformComponent={WorldPosition=Vector3(1,2,0)},StateComponent={ChangeState=function(self,s) self.state=s end},RigidbodyComponent={SetWorldPosition=function(self,pos) self.pos=pos end},HitComponent={BoxSize=Vector2(1,1)}}}
m.Entity.Monster=m
function m.Entity:SetVisible(v) self.visible=v end
function m.Entity:SetEnable(v) self.enable=v end
a={Entity=m.Entity,ContactDamage=35,NextContact=0}
m.Entity.MonsterAttack=a
function a:AttackFast(shape,info,group) assert(group==1) p:HandleHuntDamage({AttackerEntity=m.Entity,TotalDamage=self:CalcDamage()}) end
function p.Entity.CurrentMap:GetChildByName(name) return {Children={m.Entity}} end
p._T.lastMap=p.Entity.CurrentMap
""")
for obj,name in [('p','PlayerAttack'),('m','Monster'),('a','MonsterAttack')]:
    s=(w/'RootDesk/MyDesk'/(name+'.mlua')).read_text().expandtabs(4)
    for f,args,body in re.findall(r'(?m)^    (?:method \w+ |handler )(\w+)\(([^\n]*)\)\n([\s\S]*?)^    end\s*$',s):
        if f=='NotifyHunt':continue
        args=','.join(x.split()[-1] for x in args.split(',') if x)
        lua.execute('function '+obj+':'+f+'('+args+')\n'+body+'\nend')
import csv
for name in ('HuntItems','HuntSkills'):
    with (w/'RootDesk/MyDesk'/(name+'.csv')).open(encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==(469 if name=='HuntItems' else 134)
    lua.globals()[name]=lua.table_from([lua.table_from(r) for r in rows])
lua.execute("""
_DataService={GetTable=function(self,name) local tbl=_G[name] tbl.GetCell=function(s,i,k) return s[i][k] end return tbl end}
function _UtilLogic:RandomDouble() return self.roll or 0.9 end
_SpawnService={SpawnByModelId=function(self,id,n,p,map)
  return {CurrentMap=map,TransformComponent={WorldPosition=p},SpriteRendererComponent={},Destroy=function(self,d) if not d then self.gone=true end end}
end}
_EffectService={PlayEffectAttached=function(self,id,target) assert(#id==32) if target==p.Entity then self.id=id else self.impact=id end end}
EaseType={Linear=0}
_TweenLogic={MoveOffset=function(self,sprite,offset,time,ease)
 assert(#sprite.SpriteRendererComponent.SpriteRUID==32 and time>0 and ease==0)
 self.flight=time
end}
function landShot(id)
 if HuntSkills[id].Projectile~="" then
   assert(_TweenLogic.flight)
   _TimerService[_TweenLogic.flight]()
 end
end
m.Entity.Name="Model_RedSnail"
m.Entity.AIWanderComponent={Enable=true}
m.Entity.RigidbodyComponent.AddForce=function(self,v) self.force=v end
m.Entity.HitComponent.OnHit=function(self,e,amount) self.dot=amount end
p.Entity.PlayerControllerComponent={LookDirectionX=1}
p.Entity.MovementComponent={Jump=function() return true end}
p.Entity.RigidbodyComponent={AddForce=function() end}
p.Entity.CurrentMapName="map01"
function p:Attack(shape,tag,group)
 assert(group==2 and self:CalcDamage(self.Entity,m.Entity,tag)>0)
 self.attacks=(self.attacks or 0)+1
 return {{Entity=m.Entity}}
end
_UserService={LocalPlayer=p.Entity}
bar={TextComponent={}}
menu={TextComponent={}}
_EntityService={GetEntityByPath=function(self,path)
 if path=="/ui/DefaultGroup/HuntStatus" then return bar end
 if path=="/ui/DefaultGroup/HuntPanel" then return menu end
 if path:find("/ui/DefaultGroup/Hunt") then
    cards=cards or {}
    cards[path]=cards[path] or {SpriteGUIRendererComponent={},TextComponent={}}
    return cards[path]
 end
 error(path)
end}
local render=p.RenderHunt
function p:RenderHunt(text,panel,recipient)
 assert(recipient==self.Entity.PlayerComponent.UserId)
 render(self,text,panel)
 self.hud=bar.TextComponent.Text
 self.panel=menu.TextComponent.Text
 assert(menu.Enable==(panel~=""))
end
senderUserId="owner"
""")
lua.execute("""
p:LoadHunt()
m:OnBeginPlay()
assert(p.Ready and p.Level==1 and p.Points==0)
p:OnUpdate(0.2)
assert(p.Entity.PlayerComponent.Hp==965)
local hit={AttackerEntity=p.Entity,TotalDamage=p:CalcDamage()}
for i=1,3 do
 m:HandleHitEvent(hit)
 assert(not m.IsDead)
 m:HandleHitEvent(hit)
 m:HandleHitEvent(hit)
 assert(m.IsDead and p.Points==i)
 _TimerService[0.6]()
 assert(not m.Entity.visible)
 _TimerService[20]()
 assert(not m.IsDead and m.Hp==45 and m.Entity.visible and m.Entity.RigidbodyComponent.pos.x==1)
end
assert(p.Level==2 and p.Experience==0 and p:CalcDamage()==37)
p.Points=0
p:LoadHunt()
assert(p.Points==3 and p.Level==2)
p:HandleHuntDamage({AttackerEntity=m.Entity,TotalDamage=2000})
assert(_TeleportService.dest=='map01' and p.Entity.PlayerComponent.Hp==1075)
""")
print('Mock combat, contact, KO, respawn, score, level and reload passed')
lua.execute("""
local function advance(n) _UtilLogic.ElapsedSeconds=_UtilLogic.ElapsedSeconds+n end
local function key(k) advance(0.3) p:HuntCommand(k) end
store.victoria_rpg_v4=nil
store.victoria_rpg_v2=nil
store.victoria_hunt_v1="135"
p:LoadHunt()
assert(p.Level==10 and p.Points==135)
for _,roll in ipairs({0.9,0.01,0.08,0.2}) do
  _UtilLogic.roll=roll
  p:DropLoot(m.Entity)
end
assert(#p._T.drops==4)
senderUserId="other"
key(9)
assert(#p._T.drops==4)
senderUserId="owner"
p.Entity.TransformComponent.WorldPosition.x=100
key(9)
assert(#p._T.drops==4)
p.Entity.TransformComponent.WorldPosition.x=1
key(9)
assert(#p._T.drops==0 and p._T.bag[18]==1 and p._T.bag[311]==1 and p._T.bag[1]==1)
key(9)
assert(p._T.bag[18]==1)
p._T.mp=0
p._T.bag[2]=1
key(14)
assert(p._T.mp==200 and p._T.bag[2]==0)
p:LoadHunt()
assert(p._T.bag[18]==1 and p._T.bag[2]==nil)
key(11)
assert(string.find(p._T.cards,"달팽이"))
key(12)
assert(string.find(p.panel,"마법사"))
local function mentor(j)
 p.Entity.TransformComponent.WorldPosition=Vector3(({7.605,-8.8,14.674,-17.68,8.948})[j],({-16.575,-0.22,-3.265,-0.62,-2.795})[j],0)
end
local tested=0
for j,map in ipairs({"perion","ellinia","map01","kerning"}) do
  store.victoria_rpg_v4=nil
  store.victoria_rpg_v2="0|0|"
  p:LoadHunt()
  p.Entity.CurrentMapName=map
  mentor(j)
  key(10) key(10)
  assert(p._T.job==0)
  p.Level=(j==2 and 8 or 10)
  key(10)
  assert(p._T.job==0)
  key(10)
  assert(p._T.job==j and p._T.power>0)
  key(2)
  assert(not p._T.cool[p._T.slots[j][2]])
  p.Entity.CurrentMapName="lith"
  key(10) key(10)
  assert(p._T.job==j)
  p:LoadHunt()
  assert(p._T.job==j and p._T.power>0)
  p.Level=30
  for slot,id in ipairs(p._T.slots[j]) do
    advance(5)
    p._T.mp=0
    key(slot)
    assert(not p._T.cool[id])
    p._T.mp=400
    key(slot)
    landShot(id)
    assert(p._T.cool[id] and p._T.mp<400 and _EffectService.id==HuntSkills[id].Effect)
    local after=p._T.mp
    advance(1)
    key(slot)
    assert(p._T.mp==after)
    if id==8 then _TimerService[1]() assert(m.Entity.HitComponent.dot>0) end
    if id==10 then assert(not m.Entity.AIWanderComponent.Enable) advance(4) _TimerService[3]() assert(m.Entity.AIWanderComponent.Enable) end
    tested=tested+1
  end
end
assert(tested==23)
assert(not p:ReadProfile("900|4|999=9,"))
assert(not p:ReadProfile("1|1|1=4,1=8,"))
""")
print('Mock inventory, profile migration, pickup checks, 4 jobs and all 23 skill casts passed')
lua.execute("""
p.Entity.CurrentMapName="map01"
p._T.job=1
p._T.bag={[1]=1,[3]=1,[311]=5}
p.Entity.PlayerComponent.Hp=500
p:Drink(false)
assert(p.Entity.PlayerComponent.Hp==600)
assert(p:CalcDamage(nil,nil,"1")==math.floor(p:CalcDamage()*2*1.5))
p._T.buff={}
p._T.buff[5]=_UtilLogic.ElapsedSeconds+5
p:HandleHuntDamage({AttackerEntity=m.Entity,TotalDamage=100})
assert(p.Entity.PlayerComponent.Hp==555,tostring(p.Entity.PlayerComponent.Hp))
p._T.buff[14]=_UtilLogic.ElapsedSeconds+5
p:HandleHuntDamage({AttackerEntity=m.Entity,TotalDamage=100})
assert(p.Entity.PlayerComponent.Hp==555,tostring(p.Entity.PlayerComponent.Hp))
p:DropLoot(m.Entity)
_UtilLogic.ElapsedSeconds=_UtilLogic.ElapsedSeconds+61
p:Pickup()
assert(#p._T.drops==0 and p._T.bag[2]==nil)
local previous=store.victoria_rpg_v4
store.victoria_rpg_v4="corrupt"
p:LoadHunt()
p:SaveProfile()
assert(not p._T.storage and store.victoria_rpg_v4=="corrupt")
store.victoria_rpg_v4=previous
""")
ui=load(w/'ui/DefaultGroup.ui')
assert {e['path'] for e in ui if 'Hunt' in e['path']}>={'/ui/DefaultGroup/HuntPanel','/ui/DefaultGroup/HuntStatus'}
desk=w/'RootDesk/MyDesk'
attack=(desk/'PlayerAttack.mlua').read_text()
assert json.loads((desk/'HuntDrop.model').read_text())['EntryKey'] in attack
assert all('member '+key+' =' in (w/'Environment/NativeScripts/Enum/KeyboardKey.d.mlua').read_text() for key in re.findall(r'KeyboardKey\.(\w+)',attack))
print('HUD, controls, drop expiry, potion, buffs and corrupt-save protection passed')
lua.execute("""
local function key(k)
  _UtilLogic.ElapsedSeconds=_UtilLogic.ElapsedSeconds+0.5
  p:HuntCommand(k)
end
local function level(l)
  p.Points=math.floor(1.5*l*(l-1))
  p:RefreshStats()
  assert(p.Level==l)
end
local seen={}
local visited={}
local function checkSkills()
  for slot,id in ipairs(p:PageSkills()) do
    _UtilLogic.ElapsedSeconds=_UtilLogic.ElapsedSeconds+50
    p._T.mp=2000
    local before=p.attacks or 0
    key(slot)
    landShot(id)
    assert(p._T.cool[id] and p._T.cool[id]>_UtilLogic.ElapsedSeconds, id)
    assert(p._T.mp<2000 and _EffectService.id==HuntSkills[id].Effect)
    if HuntSkills[id].Impact~="" then assert(p.attacks>before and _EffectService.impact==HuntSkills[id].Impact,id) end
    seen[id]=true
  end
end
for j,home in ipairs({"perion","ellinia","map01","kerning","lith"}) do
  for choice=1,({3,3,2,2,2})[j] do
    store.victoria_rpg_v4=nil
    store.victoria_rpg_v2="135|0|18=3,"
    p.Entity.CurrentMapName=home
    p.Entity.TransformComponent.WorldPosition=Vector3(({7.605,-8.8,14.674,-17.68,8.948})[j],({-16.575,-0.22,-3.265,-0.62,-2.795})[j],0)
    p:LoadHunt()
    assert(p.Level==10 and p._T.bag[18]==3)
    key(10) key(10)
    assert(p._T.job==j and p._T.tier==1 and p._T.power>0)
    level(30)
    checkSkills()
    local path=p._T.options[j][choice]
    for stage,need in ipairs({30,70,120}) do
      level(need-1)
      key(10) key(10)
      assert(p._T.tier==stage)
      level(need)
      p.Entity.CurrentMapName="sleepywood"
      key(10) key(10)
      assert(p._T.tier==stage)
      p.Entity.CurrentMapName=home
      key(10)
      assert(p._T.panel==10 and p._T.offer==j)
      key(1)
      assert(p._T.trial==stage+1)
      key(10)
      assert(p._T.tier==stage)
      m.Entity.Monster.MaxHp=8500
      for n=1,stage*10 do p:DropLoot(m.Entity) end
      assert(p._T.kills==stage*10)
      key(10)
      if stage==1 then
        assert(p._T.panel==3)
        key(8) key(10)
        assert(p._T.tier==1)
        key(choice)
        _UtilLogic.ElapsedSeconds=_UtilLogic.ElapsedSeconds+7
        key(10)
        assert(p._T.tier==1)
        key(choice)
      end
      key(10)
      assert(p._T.tier==stage+1 and p._T.path==path and p._T.active==stage+1)
      p:LoadHunt()
      assert(p._T.tier==stage+1 and p._T.path==path and p._T.job==j and p._T.bag[18]==3)
      assert(p._T.storage and p.Level==need and p._T.power>0)
      checkSkills()
      key(16)
      assert(p._T.active==1 and p:PageSkills()[1]==p._T.slots[j][1])
      key(16)
      assert(p._T.active==stage+1)
    end
    key(10) key(10)
    assert(p._T.tier==4 and p._T.path==path)
    visited[path]=true
  end
end
for id=1,23 do assert(seen[id],id) end
for id=24,134 do assert(not seen[id] and HuntSkills[id].Effect=="") end
for path=1,12 do assert(visited[path]) end
assert(not p:ReadProfile("21420|1|4|12|"))
assert(not p:ReadProfile("21419|1|4|1|"))
assert(not p:ReadProfile("21420|5|4|13|"))
store.victoria_rpg_v4=nil
store.victoria_rpg_v2="21420|2|180=1,318=2,"
p:LoadHunt()
assert(p._T.tier==1 and p._T.job==2 and p._T.bag[318]==2)
p:SaveProfile()
assert(store.victoria_rpg_v2=="21420|2|180=1,318=2," and store.victoria_rpg_v4=="21420|2|1|0|180=1,318=2,|0,0,0,0,180,0,0,0,0|")
""")
print('All 12 paths, 23 source skills, 36 promotion trials, level gates, page cycling, class lock and v2 migration passed')
lua.execute("""
local function key(k)
  _UtilLogic.ElapsedSeconds=_UtilLogic.ElapsedSeconds+0.4
  p:HuntCommand(k)
end
local t=p._T
local player=p.Entity.PlayerComponent
local original=p:ProfileText()
local writes=0
function store:SetAndWait(k,v) writes=writes+1 self[k]=v return 0 end
player.ProfileCode="guest"
key(17)
assert(t.panel==0 and not p:BeginTest())
player.ProfileCode="KpIdM"
senderUserId="guest"
key(17)
assert(t.panel==0)
senderUserId="owner"
key(17)
assert(t.panel==4 and not t.original)
p.Saving=true
key(3)
assert(not t.original)
p.Saving=false
player.Hp=357
t.mp=83
local oldDrops=t.drops
local oldBag=t.bag
local oldBuff=t.buff
local paths=0
for family,opts in ipairs(t.options) do
  for choice,path in ipairs(opts) do
    if t.panel~=4 then key(17) end
    key(1) key(family) key(choice)
    assert(p.Level==120 and t.path==path and t.job==family and t.tier==4 and t.active==4)
    assert(t.original and t.bag~=oldBag and t.drops~=oldDrops)
    assert(string.find(p.hud,"GM"))
    paths=paths+1
  end
end
assert(paths==12)
key(17) key(3) key(4) key(5) key(6)
assert(t.invincible and t.freeCast and t.bonus==1000000 and t.bag[1]==100)
assert(t.bag[311]==5 and t.bag[333]==5 and not t.bag[465])
key(17)
local hp=player.Hp
p:HandleHuntDamage({AttackerEntity=m.Entity,TotalDamage=950})
assert(player.Hp==hp)
local mp=t.mp
key(1)
local first=p:PageSkills()[1] or 0
assert(not t.cool[first] and t.mp==mp)
key(17) key(1) key(4) key(1) key(1)
local delayed=_TimerService[0.13]
p:RewardHunt(200)
p:DropLoot(m.Entity)
p:Pickup()
p:DropLoot(m.Entity)
local drop=t.drops[1].entity
p:SaveProfile()
assert(writes==0)
key(17) key(2) key(2)
assert(p.Level==8 and t.job==0)
key(7)
assert(p.Level==120 and t.tier==0)
key(8)
assert(not t.original and t.panel==0 and t.bonus==0 and not t.freeCast and not t.invincible)
assert(p:ProfileText()==original and t.bag==oldBag and t.drops==oldDrops and t.buff==oldBuff)
assert(player.Hp==357 and t.mp==83 and writes==0 and drop.gone)
local attacks=p.attacks
delayed()
assert(p.attacks==attacks)
p:SaveProfile()
assert(writes==1 and store.victoria_rpg_v4==original)
""")
print('GM owner/sender guards, 12 fourth jobs, invulnerability, free cast, drop isolation, no writes, restoration and delayed hits passed')

keys=dict(re.findall(r"member (\w+) = (\d+)",(w/'Environment/NativeScripts/Enum/KeyboardKey.d.mlua').read_text()))
lua.globals().KeyboardKey=lua.table_from({k:int(v) for k,v in keys.items()})
lua.execute("""
local function press(k)
 _UtilLogic.ElapsedSeconds=_UtilLogic.ElapsedSeconds+0.5
 p:HandleTownKey({key=k})
end
press(KeyboardKey.G)
assert(menu.Enable and string.find(menu.TextComponent.Text,"4차 직업 선택"))
press(KeyboardKey.Alpha1)
press(KeyboardKey.Alpha1)
press(KeyboardKey.Alpha1)
assert(p._T.tier==4 and string.find(bar.TextComponent.Text,"히어로"))
press(KeyboardKey.G)
press(KeyboardKey.Alpha8)
assert(not menu.Enable and p._T.original==nil)
""")
print('G through native key enum to HUD/menu text, fourth-job selection and exit passed in mock')
lua.execute("""
local function key(k)
 _UtilLogic.ElapsedSeconds=_UtilLogic.ElapsedSeconds+1.5
 p:HuntCommand(k)
end
store.victoria_rpg_v4=nil
store.victoria_rpg_v3="1305|1|1|0|44=1,45=1,180=1,355=1,"
p:LoadHunt()
local t=p._T
assert(p.Level==30 and t.weapon==45)
key(11)
assert(cards["/ui/DefaultGroup/HuntIcon1"].Enable and cards["/ui/DefaultGroup/HuntIcon1"].SpriteGUIRendererComponent.ImageRUID==HuntItems[44].Icon)
key(1) assert(t.weapon==44 and t.power==32)
key(3) assert(t.weapon==44)
key(1) assert(t.weapon==0)
p:LoadHunt()
assert(t.weapon==0 and t.power==0)
key(11) key(1) key(11)
local damage=p:CalcDamage(nil,nil,"1")
key(18) key(21) key(1)
assert(t.ap[1]==5 and p:Available(false)==140)
key(19) key(1)
assert(t.sp[1]==5 and p:Available(true)==56 and p:CalcDamage(nil,nil,"1")>damage)
local before=p:ProfileText()
key(17) key(3) key(17) key(18) key(2) key(19) key(2) key(17) key(8)
assert(before==p:ProfileText() and t.ap[2]==0 and not t.sp[2])
p:LoadHunt()
assert(t.sp[1]==5 and t.weapon==44 and t.ap[1]==5)
p.Entity.CurrentMapName="lith"
p.Entity.TransformComponent.WorldPosition=Vector3(11.15,-2.195,0)
key(9) key(1)
assert(t.quest==1)
key(9) key(1)
assert(t.quest==1)
t.bag[18]=10
local previous=p.Points
key(9) key(1) key(9) key(1)
assert(t.quest==2 and t.bag[18]==0 and t.bag[44]==2 and p.Points==previous+5 and t.cash==975)
p:LoadHunt()
assert(t.quest==2 and t.cash==975 and not t.bag[18] and t.ap[1]==5 and t.sp[1]==5)
assert(not p:ReadProfile("135|1|1|0||46,0,0,0,0,0,0,0,0|"))
assert(not p:ReadProfile("135|1|1|0||0,0,0,0,0,0,0,0,0|1=2,"))
assert(not p:ReadProfile("135|1|1|0||0,0,0,0,0,0,0,0,0|8=1,"))
assert(store.victoria_rpg_v3=="1305|1|1|0|44=1,45=1,180=1,355=1,")
""")
print('AP/SP budgets, legacy data, GM isolation, equipment, icon rendering and one-time NPC quest passed')

# Check source asset provenance independently of the table generator.
src_root=src.parent
with (src_root/'Mislocated/SkillBookDataSet.csv').open(encoding='utf-8-sig') as f:
    originals=list(csv.DictReader(f))
with (desk/'HuntSkills.csv').open(encoding='utf-8-sig') as f:
    active=[r for r in csv.DictReader(f) if r['Kind']!='reserved']
assert len(active)==len(originals)==23
models={}
for path in src_root.rglob('*.model'):
    model=json.loads(path.read_text())['ContentProto']['Json']
    models[model.get('Id')]=model
book=(src_root/'Mislocated/SkillBook.mlua').read_text()
for row,original_skill in zip(active,originals):
    assert row['Name']==original_skill['Name'] and row['Cooldown']==original_skill['CoolTime']
    block=book.split('self.Name == "'+row['Name']+'"')[1]
    mid=block.split('model://')[1].split('"')[0]
    assert row['Effect']==next(v['Value'] for v in models[mid]['Values'] if v['Name']=='SpriteRUID')
    if row['Impact']:
        impact=next(m for m in models.values() if m.get('Name','').replace(' ','')=='Model_'+row['Name'].replace(' ','')+'_타격')
        assert row['Impact']==next(v['Value'] for v in impact['Values'] if v['Name']=='SpriteRUID')
assert sum(bool(r['Impact']) for r in active)==19
print('All 23 cast clips and 19 impact clips match the uploaded project')
shots=[r for r in active if r['Projectile']]
assert len(shots)==9
for row in shots:
    name={'13':'표창','20':'화살'}.get(row['Id'],row['Name'])
    model=next(m for m in models.values() if m.get('Name','').replace('_','').replace(' ','')=='Model'+name.replace(' ','')+'투사체')
    values={v['Name']:v['Value'] for v in model['Values']}
    assert row['Projectile']==values['SpriteRUID'] and float(row['Speed'])==values['Speed']
lua.execute("""
p._T.job=2
p._T.tier=1
p._T.active=1
p._T.cool={}
p._T.mp=300
p.Entity.TransformComponent.WorldPosition=Vector3(0,2,0)
m.Entity.TransformComponent.WorldPosition=Vector3(3,2,0)
_UtilLogic.ElapsedSeconds=_UtilLogic.ElapsedSeconds+50
local before=p.attacks
p:Cast(1)
assert(p.attacks==before and _TweenLogic.flight==0.75)
local map=p.Entity.CurrentMap
p.Entity.CurrentMap={}
landShot(6)
assert(p.attacks==before)
p.Entity.CurrentMap=map
_UtilLogic.ElapsedSeconds=_UtilLogic.ElapsedSeconds+50
p:Cast(1)
landShot(6)
assert(p.attacks==before+1)
""")
print('Nine original projectile sprites and speeds, delayed hit and map-change cancellation passed')

# Confirm the combat table actually covers the map's full spawn population.
species={re.search('Model_([A-Za-z]+)',e['path'])[1] for es in maps.values() for e in es if 'Monster' in cs(e)}
for script,table in [('PlayerAttack','drops'),('Monster','rewards')]:
    content=(desk/(script+'.mlua')).read_text()
    pairs=re.search(r'local '+table+r' = \{([^}]+)\}',content)[1]
    values={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',pairs)}
    assert species==set(values) and min(values.values())>0
print(len(species),'monster species covered by rewards and material drops')
