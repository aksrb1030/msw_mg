"""Run with Python and lupa against the two local Maker workspaces."""
from pathlib import Path
import re,json
from lupa import LuaRuntime
w=Path(__file__).resolve().parents[1]/'world'
src=Path.home()/'msw/workspaces/빅토리아_RPG/map'
towns='헤네시스 리스항구 엘리니아 페리온 커닝시티 슬리피우드'.split()
keys='map01 lith ellinia perion kerning sleepywood'.split()
sector=json.loads((w/'Global/SectorConfig.config').read_text())['ContentProto']['Json']['Sectors'][0]
assert sector['entries'][:6]==['map://'+k for k in keys] and sector['maxUserNo']>=10
assert {p.stem for p in (w/'map').glob('*.map')}=={k[6:] for k in sector['entries']}
def geometry(es):
    return {(e['id'],c['@type']):c for e in es for c in e['jsonString']['@components'] if c['@type'].split('.')[-1] in ('MapComponent','FootholdComponent','CustomFootholdComponent','MapLayerComponent','TileMapComponent','BackgroundComponent','ClimbableComponent','SpawnLocationComponent','SoundComponent')}
ids=set()
refs=set()
portals={}
spawn=[]
for i,k in enumerate(keys):
    raw=(w/'map'/(k+'.map')).read_text()
    d=json.loads(raw)
    assert d['EntryKey']=='map://'+k and 'TownArt' not in raw and 'script.' not in raw
    es=d['ContentProto']['Entities']
    original=json.loads((src/(towns[i]+'.map')).read_text())['ContentProto']['Entities']
    assert geometry(original)==geometry(es)
    refs.update(re.findall(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}',raw))
    for e in es:
        j=e['jsonString']
        assert e['id'] not in ids and e['path']==j['path'] and e['path'].split('/')[2]==k
        ids.add(e['id'])
        cs={c['@type'].split('.')[-1]:c for c in j['@components']}
        if 'SpawnLocationComponent' in cs and len(spawn)==i: spawn.append(cs['TransformComponent']['Position'])
        if 'PortalComponent' in cs and not j['name'].startswith('Exit_'):
            assert j['enable'] and j['visible'] and cs['PortalComponent']['Enable']
            portals[e['id']]=(i,cs['PortalComponent']['PortalEntityRef']['EntityId'])
    print(towns[i],len(es),'entities, geometry matched')
field_ids={e['id'] for p in (w/'map').glob('*.map') if p.stem not in keys for e in json.loads(p.read_text())['ContentProto']['Entities']}
assert not refs-ids-field_ids
for a,(i,b) in portals.items(): assert portals[b][1]==a
for i in range(6):
    assert sorted(portals[b][0] for j,b in portals.values() if j==i and portals[b][0]!=i)==sorted([(i-1)%6,(i+1)%6])
print(len(portals),'reciprocal endpoints, no missing UUIDs')
s=(w/'RootDesk/MyDesk/PlayerAttack.mlua').read_text()
assert 'self:CheckVisitor()' in s and 'script.PlayerAttack' in (w/'Global/DefaultPlayer.model').read_text()
lua=LuaRuntime()
lua.execute("""
p={Entity={PlayerComponent={UserId='owner'}},NextTrip=0}
_UserService={LocalPlayer=p.Entity,KickUser=function(self,id) kicked=id end}
KickReason={WorldContent=1}
_UtilLogic={ElapsedSeconds=10}
_TeleportService={TeleportToMapPosition=function(self,entity,pos,name) dest=name point=pos end}
Vector3=function(x,y,z) return {x=x,y=y} end
KeyboardKey={F1=1,F2=2,F3=3,F4=4,F5=5,F6=6}
senderUserId='owner'
""")
for fn,args in [('CheckVisitor',''),('HandleTownKey','event'),('VisitTown','i')]:
    body=re.search(r'(?m)^    (?:method void |handler )'+fn+r'\(.*?\)\n([\s\S]*?)^    end',s)[1]
    lua.execute('function p:'+fn+'('+args+')\n'+body+'\nend')
lua.execute("""
p.Entity.PlayerComponent.ProfileCode='other'
p:CheckVisitor()
p:VisitTown(1)
assert(kicked=='owner' and not p.Admitted and not dest)
p.Entity.PlayerComponent.ProfileCode='KpIdM'
p:CheckVisitor()
assert(p.Admitted and not p.Entity.PlayerComponent.PVPMode)
senderUserId='other'
p:VisitTown(1)
senderUserId='owner'
p:VisitTown(7)
assert(not dest)
""")
for i,k in enumerate(keys):
    lua.execute('_UtilLogic.ElapsedSeconds=_UtilLogic.ElapsedSeconds+2 p:HandleTownKey({key=%d})'%(i+1))
    assert lua.globals().dest==k
    for coord in ('x','y'): assert abs(lua.globals().point[coord]-spawn[i][coord])<0.00001
print('Mock access and F1-F6 passed')
