if __name__ == "__main__":
    raise SystemExit("사냥터 연결을 유지하려면 python3 tools/import_fields.py 를 실행하세요.")
import json, re, uuid, copy
from pathlib import Path
root=Path(__file__).resolve().parents[1]
world=root/'world'
src=Path.home()/'msw/workspaces/빅토리아_RPG/map'
towns='헤네시스 리스항구 엘리니아 페리온 커닝시티 슬리피우드'.split()
keys='map01 lith ellinia perion kerning sleepywood'.split()
routes=[('헤네시스사냥터1','헤네시스 동쪽 언덕'),('튜토리얼 존','리스항구외곽으로 가는 길'),('엘리니아 남쪽 언덕','엘리니아 북쪽 언덕'),('페리온 서쪽령','페리온 동쪽령'),('커닝시티 건설현장','석양이지는곳'),('깊은 숲의 늪지','Portal')]
def read(p): return json.loads(p.read_text())
def save(p,v): p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def entities(d): return d['ContentProto']['Entities']
def comp(e): return {c['@type'].split('.')[-1]:c for c in e['jsonString']['@components']}
docs=[read(src/(n+'.map')) for n in towns]
ends=[[next(e for e in entities(d) if e['jsonString']['name']==name) for name in pair] for d,pair in zip(docs,routes)]
template=read(root/'tools/sign.json')
for i,(key,n,d) in enumerate(zip(keys,towns,docs)):
    target=world/'map'/(key+'.map')
    old=read(target)
    es=entities(d)
    omit=[e['path'] for e in es if re.search('script.(MonsterManager|SkillManager|HiredScript)',e['componentNames'])]
    out=[]
    for e in es:
        if any(e['path']==p or e['path'].startswith(p+'/') for p in omit): continue
        j=e['jsonString']
        cs=comp(e)
        if 'PortalComponent' in cs and e not in ends[i]: continue
        if 'Gate' in cs:
            c=copy.deepcopy(comp(ends[i][0])['PortalComponent'])
            c['PortalEntityRef']=cs['Gate']['ToGate']
            j['@components'].remove(cs['TriggerComponent'])
            j['@components'].append(c)
        j['@components']=[c for c in j['@components'] if not c['@type'].startswith('script.')]
        if not j['@components']: continue
        e['componentNames']=','.join(c['@type'] for c in j['@components'])
        if re.match(r'^[\da-f]{8}-|^bgmsound$',str(j.get('modelId'))):
            j.pop('origin',None)
            j['modelId']=None
        if e is es[0]: j['name']=key
        j['path']=e['path']='/maps/'+key+e['path'][len('/maps/'+n):]
        out.append(e)
    for side,e in enumerate(ends[i]):
        dest=(i+2*side-1)%6
        cs=comp(e)
        cs['PortalComponent']['PortalEntityRef']={'IsRelative':False,'EntityId':ends[dest][1-side]['id']}
        cs['PortalComponent']['Enable']=True
        sprite=cs['SpriteRendererComponent']
        sprite['Color']['a']=1.0
        j=e['jsonString']
        j['name']='To_'+keys[dest]
        j['path']=e['path']=f"/maps/{key}/"+j['name']
        label=copy.deepcopy(template)
        lj=label['jsonString']
        lj['name']='Sign_'+keys[dest]
        label['path']=lj['path']=f"/maps/{key}/"+lj['name']
        label['id']=str(uuid.uuid5(uuid.NAMESPACE_URL,label['path']))
        lj['displayOrder']=max(x['jsonString']['displayOrder'] for x in out)+1
        lc=comp(label)
        pos=cs['TransformComponent']['Position'].copy()
        pos['y']+=1.75
        lc['TransformComponent']['Position']=pos
        lc['TextRendererComponent'].update(Text=towns[dest]+' ↑',SortingLayer=sprite['SortingLayer'],OrderInLayer=100)
        out.append(label)
    old['ContentProto']['Entities']=out
    save(target,old)
    print(key,len(out),next(comp(e)['TransformComponent']['Position'] for e in out if 'SpawnLocationComponent' in comp(e)))
p=world/'Global/SectorConfig.config'
config=read(p)
config['ContentProto']['Json']['Sectors'][0]['entries']=['map://'+key for key in keys]
save(p,config)
