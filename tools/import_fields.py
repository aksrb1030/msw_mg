"""Build a connected hunting world from the user's local Victoria remake."""
from import_towns import *
from runtime_compat import normalize
from collections import Counter
def uid(name): return str(uuid.uuid5(uuid.NAMESPACE_URL,name))
def parts(e): return e['jsonString']['@components']
def rename(e,key,name):
    j=e['jsonString']
    j['name']=name
    j['path']=e['path']='/maps/'+key+'/'+name
    e['componentNames']=','.join(c['@type'] for c in parts(e))
def pos(e):return comp(e)['TransformComponent']['Position']
def plain(v):
    if isinstance(v,dict):return {k:plain(x) for k,x in v.items() if not k.startswith('$')}
    return v
original={p.stem:read(p) for p in src.glob('*.map')}
fields=sorted(k for k,d in original.items() if k!='디버그룸' and any('Monster' in comp(e) for e in entities(d)))
assert len(fields)==32
extras=['석양이 지는 곳','솟아오른 나무 정상','유적발굴단캠프']
names=towns+fields+extras
model={m['Id']:m for p in src.parent.rglob('*.model') for m in [read(p)['ContentProto']['Json']]}
keymap=dict(zip(towns,keys))|{n:n for n in fields+extras}
maps={n:read(world/'map'/(keymap[n]+'.map')) for n in towns}
portals={n:[e for e in entities(original[n]) if 'PortalComponent' in comp(e)] for n in names}
portal=copy.deepcopy(portals['헤네시스'][6])
spawn=next(e for e in entities(original['헤네시스']) if 'SpawnLocationComponent' in comp(e))
def hydrate(e):
    j=e['jsonString']
    mid=j.get('modelId')
    if not mid or mid not in model:return
    bytype={c['@type']:c for c in parts(e)}
    for v in model[mid].get('Values',[]):
        c=bytype.get(v['TargetType'])
        if c is None or 'Value' not in v:continue
        prop=v['Name']
        if prop not in c and prop in ('SpriteRUID','ActionSheet','MaxHp','PDamage','InputSpeed','BoxOffset','BoxSize','Gravity','Color','FlipX','FlipY','PlayRate','AudioClipRUID','OrderInLayer','SortingLayer','IsBlockVerticalLine','StateToAvatarBodyActionSheet'):
            c[prop]=plain(v['Value'])
    j.pop('origin',None)
    j['modelId']=None
for n in fields+extras:
    d=original[n]
    out=[]
    parents={e['path'].rsplit('/',1)[0] for e in entities(d)}
    for e in entities(d):
        if '/HPBar' in e['path'] or '/아이작/' in e['path'] or e['path'].endswith('/아이작'):continue
        j=e['jsonString']
        cs=comp(e)
        if 'PortalComponent' in cs:continue
        hydrate(e)
        native=[c for c in parts(e) if c['@type'].startswith('MOD.Core.')]
        if 'MonsterManager' in cs or (not native and e['path'] in parents):
            native=[copy.deepcopy(comp(portal)['TransformComponent'])]
            native[0]['Position']=dict(x=0,y=0,z=0)
            j['enable']=j['visible']=True
        if 'Monster' in cs:
            hp=int(cs['Monster']['MaxHp'])
            assert cs['SpriteRendererComponent']['SpriteRUID'] and hp>0
            damage=int(cs['MonsterAttack'].get('PDamage') or 45)
            native.extend([{'@type':'script.Monster','Enable':True,'MaxHp':hp,'RespawnOn':True,'RespawnDelay':20,'DestroyDelay':0.6},
              {'@type':'script.MonsterAttack','Enable':True,'ContactDamage':max(1,damage)}])
            j['modelId']='movemonster'
            j['origin']=dict(type='Model',entry_id='movemonster',sub_entity_id=None)
            cs['HitComponent']['CollisionGroup']={'Id':'8992acd1e8cd45838db6f10a7b41df09'}
        elif 'Gate' in cs and (cs['Gate'].get('ToGate') or {}).get('EntityId'):
            pc=copy.deepcopy(comp(portal)['PortalComponent'])
            pc['PortalEntityRef']=cs['Gate']['ToGate']
            native=[c for c in native if not c['@type'].endswith('TriggerComponent')]+[pc]
        if not native:continue
        j['@components']=native
        e['componentNames']=','.join(c['@type'] for c in native)
        out.append(e)
    if not any('SpawnLocationComponent' in comp(e) for e in out):
        sp=copy.deepcopy(spawn)
        rename(sp,n,'SpawnLocation')
        sp['id']=uid(sp['path'])
        pos(sp).update(pos(portals[n][0]))
        pos(sp)['y']+=0.2
        out.append(sp)
    d['ContentProto']['Entities']=out
    maps[n]=d
# Relocate town shortcuts to spare doorways so the original exits lead to fields.
for n,slots in zip(towns,[(3,1),(6,2),(2,4),(3,2),(6,16),(4,0)]):
    es=entities(maps[n])
    for e,slot in zip([e for e in es if e['jsonString']['name'].startswith('To_')],slots):
        pos(e).update(pos(portals[n][slot]))
        sign=next(x for x in es if x['jsonString']['name']==e['jsonString']['name'].replace('To_','Sign_'))
        pos(sign).update(pos(e))
        pos(sign)['y']+=1.75
used=set()
def link(a,i,b,j):
    for n,slot,target,other in ((a,i,b,j),(b,j,a,i)):
        assert (n,slot) not in used,(n,slot)
        used.add((n,slot))
        es=entities(maps[n])
        e=copy.deepcopy(portal)
        e['id']=uid('field/'+n+'/'+str(slot)) if n in towns else portals[n][slot]['id']
        rename(e,keymap[n],'Exit_'+str(slot))
        pos(e).update(pos(portals[n][slot]))
        layer=comp(portals[n][slot]).get('SpriteRendererComponent',{}).get('SortingLayer') or 'MapLayer0'
        comp(e)['SpriteRendererComponent'].update(SortingLayer=layer,OrderInLayer=20)
        comp(e)['PortalComponent']['PortalEntityRef']['EntityId']=uid('field/'+target+'/'+str(other)) if target in towns else portals[target][other]['id']
        label=copy.deepcopy(template)
        rename(label,keymap[n],'Destination_'+str(slot))
        label['id']=uid(label['path'])
        pos(label).update(pos(e))
        pos(label)['y']+=1.75
        comp(label)['TextRendererComponent'].update(Text=target+' ↑',SortingLayer=layer,OrderInLayer=100)
        for item in (e,label):
            item['jsonString']['displayOrder']=max(x['jsonString']['displayOrder'] for x in es)+1
            es.append(item)
for line in """리스항구:0:리스항구 외곽:0
리스항구 외곽:1:오솔길1:0
오솔길1:1:오솔길2:0
오솔길2:1:오솔길3:1
오솔길3:0:세 갈레길:1
세 갈레길:3:헤네시스 서쪽 숲:0
헤네시스 서쪽 숲:1:헤네시스:6
세 갈레길:2:니은숲3:0
니은숲3:1:니은숲2:0
니은숲2:1:커닝시티:15
커닝시티:7:석양이 지는 곳:1
석양이 지는 곳:0:서쪽바위산1:0
서쪽바위산1:1:페리온:0
페리온:1:동쪽 바위산1:0
동쪽 바위산1:1:작은 바위길:0
작은 바위길:1:페리온 동쪽 영역:2
페리온 동쪽 영역:1:거친바위지대:2
거친바위지대:1:유적발굴단캠프:0
페리온 동쪽 영역:0:엘리니아 북쪽 숲:0
엘리니아 북쪽 숲:1:바람과 가까운 곳:2
바람과 가까운 곳:0:엘리니아 북쪽 언덕:1
엘리니아 북쪽 언덕:0:엘리니아:0
바람과 가까운 곳:1:새들과 가까운 곳:1
새들과 가까운 곳:0:하늘과 가까운 곳:1
하늘과 가까운 곳:0:솟아오른 나무 정상:0
솟아오른 나무 정상:1:나무줄기둥지:0
엘리니아:1:엘리니아 남쪽 언덕:1
엘리니아 남쪽 언덕:0:지혜의 숲:0
지혜의 숲:1:엘리니아 남쪽 숲:0
엘리니아 남쪽 숲:1:헤네시스 동쪽 숲:2
헤네시스 동쪽 숲:0:비오는 숲:1
비오는 숲:0:헤네시스:5
헤네시스:4:헤네시스 던전 입구:0
헤네시스 던전 입구:1:슬리피우드:3
헤네시스 던전 입구:2:숨쉬는바위지대:0
숨쉬는바위지대:1:골렘의사원1:0
골렘의사원1:2:골렘의사원2:0
골렘의사원1:3:골렘의사원3:0
골렘의사원2:1:골렘의사원3:1
골렘의사원3:2:골렘의사원4:2
골렘의사원3:3:골렘의사원4:0
골렘의사원4:5:골렘의사원5:1
골렘의사원5:2:골렘의사원6:0""".splitlines():
    a,i,b,j=line.split(':')
    link(a,int(i),b,int(j))
allids={e['id'] for d in maps.values() for e in entities(d)}
for n,d in maps.items():
    for e in entities(d):
        pc=comp(e).get('PortalComponent')
        if pc and pc['PortalEntityRef']['EntityId'] not in allids:
            print('missing internal gate',e['path'])
    normalize(d)
    save(world/'map'/(keymap[n]+'.map'),d)
config['ContentProto']['Json']['Sectors'][0]['entries']=['map://'+keymap[n] for n in names]
save(world/'Global/SectorConfig.config',config)
print(len(maps),'maps',len(used),'field endpoints')
