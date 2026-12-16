"""Generate client HUD and server tables from the local remake. No remote dependencies."""
import csv,json,re,uuid,copy
from pathlib import Path
src=Path.home()/'msw/workspaces/빅토리아_RPG'
data=src/'Mislocated'
world=Path(__file__).resolve().parents[1]/'world'
desk=world/'RootDesk/MyDesk'
def read(p):return json.loads(p.read_text())
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def uid(s):return str(uuid.uuid5(uuid.NAMESPACE_URL,'mgWorld/'+s))
def rows(name):return list(csv.DictReader((data/(name+'.csv')).open(encoding='utf-8-sig')))
def dataset(name,header,records):
    d=read(data/'UserItemDataSet.userdataset')
    d['EntryKey']='userdataset://'+uid(name)
    d['ContentProto']['Json'].update(name=name,id=uid(name),serveronly=True)
    save(desk/(name+'.userdataset'),d)
    with (desk/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.writer(f);wr.writerow(header.split());wr.writerows(records)
weapons=rows('WeaponDataSet')
items=[]
for r in rows('UserItemDataSet'):
    if not r['id']:continue
    i=int(r['id']);job=power=0
    assert i==len(items)+1 and re.fullmatch('[a-f0-9]{32}',r['IconRUID'])
    if r['ItemType']=='Weapon':
        w=next(v for v in weapons if v['ItemName']==r['Name'])
        job={'완드':2,'스태프':2,'활':3,'석궁':3,'단검':4,'아대':4}.get(w['WeaponType'],1)
        power=max(1,int(float(w['PDamage'] or 0)),int(float(w['MDamage'] or 0)))
    items.append([i,r['Name'],r['IconRUID'],r['ItemType'] or 'Material',job,power])

models={d.get('Id'):d for p in src.rglob('*.model') for d in [read(p)['ContentProto']['Json']]}
effects={}
for name,mid in re.findall(r'self.Name == "([^"]+)"[\s\S]*?model://([\w-]+)',(data/'SkillBook.mlua').read_text()):
    effects[name]=next(v['Value'] for v in models[mid]['Values'] if v['Name']=='SpriteRUID')
levels={s:int(l) for l,s in re.findall(r'Level >= (\d+)\) then\s*skillstr = "([^"]+)"',(data/'PlayerTotalStat.mlua').read_text())}
skills=[]
for i,r in enumerate(rows('SkillBookDataSet'),1):
    n=r['Name'];assert items[309+i][1]==n
    job=1 if i<=5 else 2 if i<=11 else 4 if i<=19 else 3
    skills.append([i,n,job,levels[n],r['CoolTime'],effects[n]])
from advancements import extend
extend(items,skills)
dataset('HuntItems','Id Name Icon Kind Job Power',items)
impact={m['Name'][6:-3].replace(' ',''):next(v['Value'] for v in m['Values'] if v['Name']=='SpriteRUID')
        for m in models.values() if m.get('Name','').endswith('_타격') and m['Name'].startswith('Model_')}
projectiles={m['Name'][6:-3].replace('_','').strip():{v['Name']:v['Value'] for v in m['Values']}
             for m in models.values() if m.get('Name','').endswith('투사체')}
for r in skills:
    shot=projectiles.get({13:'표창',20:'화살'}.get(r[0],r[1]),{})
    r.extend([impact.get(r[1].replace(' ',''),''),shot.get('SpriteRUID',''),shot.get('Speed',0)])
assert sum(bool(r[-3]) for r in skills)==19
assert sum(bool(r[-2]) for r in skills)==9
dataset('HuntSkills','Id Name Job Level Cooldown Effect Tier Path Title Kind Width Hits Factor Book Impact Projectile Speed',skills)
loot=read(data/'Model_Loot0.model')
m=loot['ContentProto']['Json']
m.update(Name='HuntDrop',Id=uid('HuntDrop'),Properties=[],Children=[],EventLinks=[],thumbnail_keyname='',thumbnail_hash='')
m['Components']=['MOD.Core.TransformComponent','MOD.Core.SpriteRendererComponent']
m['Values']=[v for v in m['Values'] if v['TargetType'] in m['Components'] and v['Name'] in ('SpriteRUID','OrderInLayer','SortingLayer','Enable','Color')]
loot['EntryKey']='model://'+m['Id']
save(desk/'HuntDrop.model',loot)
print(loot['EntryKey'])
ui=world/'ui/DefaultGroup.ui'
d=read(ui);es=d['ContentProto']['Entities']
es[:]=[e for e in es if not e['path'].startswith('/ui/DefaultGroup/Hunt')]
toast=read(world/'ui/ToastGroup.ui')['ContentProto']['Entities'][1]
layout=[('HuntStatus',0,52,1260,88,20),('HuntPanel',0,440,830,510,23)]
for i in range(3):
    for suffix in ('Track','Fill'):layout.append(('Hunt'+suffix+str(i+1),(i-1)*406,109,394,12,12))
for i in range(8):
    layout.append(('HuntSlot'+str(i+1),(i%4-1.5)*192,510-(i//4)*162,182,148,16))
    layout.append(('HuntIcon'+str(i+1),(i%4-1.5)*192,540-(i//4)*162,54,54,12))
for name,x,y,width,height,size in layout:
    e=copy.deepcopy(toast);j=e['jsonString'];e['id']=uid(name)
    e['path']=j['path']='/ui/DefaultGroup/'+name
    j.update(name=name,displayOrder=len(es)+3,enable=name=='HuntStatus',localize=False)
    tr,bg,txt,canvas=j['@components']
    tr.update(AlignmentOption=6,AnchorsMin=dict(x=.5,y=0),AnchorsMax=dict(x=.5,y=0),RectSize=dict(x=width,y=height),anchoredPosition=dict(x=x,y=y),OffsetMin=dict(x=x-width/2,y=y-height/2),OffsetMax=dict(x=x+width/2,y=y+height/2),Position=dict(x=x,y=y-540,z=0))
    bg.update(RaycastTarget=False,Color=dict(r=.12,g=.19,b=.30,a=.91))
    txt.update(Text='캐릭터 정보를 불러오는 중…' if name=='HuntStatus' else '',FontSize=size,MaxSize=size,MinSize=14,Padding=dict(left=12,right=12,top=5,bottom=5))
    canvas.update(BlocksRaycasts=False,Interactable=False)
    if name.startswith(('HuntTrack','HuntFill','HuntIcon')):
        j['@components'].remove(txt)
        bg.update(Type=0,Color=dict(r=1,g=1,b=1,a=1))
        if not name.startswith('HuntIcon'):
            j['enable']=True
            rgb=[(.95,.25,.29),(.19,.64,1),(.98,.78,.2)][int(name[-1])-1] if 'Fill' in name else (.15,.18,.24)
            bg.update(Type=3,FillMethod=0,FillOrigin=0,FillAmount=0 if 'Fill' in name else 1,Color=dict(zip('rgba',(*rgb,1))))
    if name.startswith('HuntSlot'):
        bg.update(Color=dict(r=.20,g=.32,b=.48,a=.98))
        txt.update(Padding=dict(left=4,right=4,top=69,bottom=4))
    es.append(e)
save(ui,d)
