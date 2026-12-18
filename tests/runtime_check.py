"""Check scene and UI alignment against the Maker's native component conventions."""
import json
from pathlib import Path
from collections import Counter
world=Path(__file__).resolve().parents[1]/'world'
def entities(p):return json.loads(p.read_text())['ContentProto']['Entities']
def components(e):return {c['@type'].split('.')[-1]:c for c in e['jsonString']['@components']}
counts=Counter()
for f in (world/'map').glob('*.map'):
    for e in entities(f):
        j=e['jsonString']
        c=components(e)
        assert '$' not in (j.get('modelId') or ''),e['path']
        assert '$' not in (j.get('origin') or {}).get('entry_id',''),e['path']
        for name in ('StateComponent','AIWanderComponent','TriggerComponent','HitComponent','PortalComponent'):
            if name in c:
                assert c[name]['IsLegacy'] is False,(e['path'],name)
                counts[name]+=1
        if 'TextRendererComponent' in c:
            size=c['TransformComponent']['Scale']
            assert size['x']==size['y'] and 0<size['x']*c['TextRendererComponent']['FontSize']<=1.6
            counts['sign']+=1
        if 'Monster' in c:
            assert c['HitComponent']['BoxSize']['x']>0 and c['HitComponent']['BoxSize']['y']>0
            assert 'ColliderOffset' in c['HitComponent']
ents=entities(world/'ui/DefaultGroup.ui')
ui={e['path']:components(e) for e in ents}
G='/ui/DefaultGroup/'
c=ui[G+'HuntStatus']
tr=c['UITransformComponent']
assert tr['AlignmentOption']==6 and tr['AnchorsMin']==tr['AnchorsMax']==dict(x=.5,y=0)
assert 0<=tr['OffsetMin']['y']<tr['OffsetMax']['y']<=1080
assert c['CanvasGroupComponent']['GroupAlpha']==1
assert counts['sign']==98
print('Runtime scene contracts:',dict(counts),'and the key-hint line anchor OK')

# classic Maple UI (tools/port_ui.py): entity format, layout cache, start state, click targets
by={e['path']:e for e in ents}
assert len({e['id'] for e in ents})==len(ents),'duplicate entity id'
assert not [p for p in by if p.startswith(G+'Hunt') and p!=G+'HuntStatus'],'retired Hunt* entity left'
align={(.5,.5):0,(0,.5):1,(1,.5):2,(.5,1):3,(0,1):4,(1,1):5,(.5,0):6,(0,0):7,(1,0):8}
for e in ents:
    j=e['jsonString']
    assert j['path']==e['path'] and j['name']==e['path'].rsplit('/',1)[1] and j['pathConstraints']=='/'*e['path'].count('/'),e['path']
    assert e['componentNames']==','.join(x['@type'] for x in j['@components']),e['path']
    assert all(x['@type'].startswith('MOD.Core.') for x in j['@components']),('script component left',e['path'])
    assert j.get('visible') is not False,('hidden in the editor',e['path'])
    c=components(e)
    img=(c.get('SpriteGUIRendererComponent') or {}).get('ImageRUID')
    assert not (img or {}).get('DataId') or len(img['DataId'])==32,e['path']
    tr,parent=c.get('UITransformComponent'),by.get(e['path'].rsplit('/',1)[0])
    if tr and parent and tr['AnchorsMin']==tr['AnchorsMax'] and e['path'].count('/')>2:
        pt=components(parent)['UITransformComponent']
        for a in 'xy':
            want=(tr['AnchorsMin'][a]-pt['Pivot'][a])*pt['RectSize'][a]+tr['anchoredPosition'][a]
            assert abs(tr['Position'][a]-want)<.01,('stale Position',e['path'],a)
        assert tr['AlignmentOption']==align[(tr['AnchorsMin']['x'],tr['AnchorsMin']['y'])],('AlignmentOption',e['path'])
for name in ('StatusBar',):assert by[G+name]['jsonString']['enable'],name
wins=('ItemWin','SkillWin','StatWin','QuestWin','InfoWin','ShopWin','TalkWin')
for name in wins+('World_map',):assert not by[G+name]['jsonString']['enable'],name
clicks=[G+'StatusBar/Btn'+n for n in ('Bag','Stat','Skill','Quest','Map')]+[G+'StatusBar/Slot%d'%i for i in range(1,9)]
clicks+=[G+'ItemWin/Slot%d'%i for i in range(1,25)]+[G+'%s/Tab%d'%(w,i) for w in ('ItemWin','SkillWin') for i in range(1,5)]
clicks+=[G+'SkillWin/Row%d'%i for i in range(1,9)]+[G+'SkillWin/Row%d/Up'%i for i in range(1,9)]+[G+'ShopWin/Row%d'%i for i in range(1,9)]
clicks+=[G+'StatWin/Up%d'%i for i in range(1,5)]+[G+'StatWin/Batch']+[G+w+'/Next' for w in ('ItemWin','SkillWin','ShopWin')]
clicks+=[G+'TalkWin/Choice%d'%i for i in range(4)]+[G+'TalkWin/Stop']+[G+w+'/Close' for w in wins if w!='TalkWin']+[G+'World_map/btn_close']
clicks+=[G+'World_map/img_world_map/'+n for n in ('헤네시스','리스항구','엘리니아','페리온','커닝시티','슬리피우드')]
buttons={p for p in ui if 'ButtonComponent' in ui[p]}
assert not [p for p in clicks if p not in buttons],[p for p in clicks if p not in buttons]
for p,c in ui.items():
    if p not in buttons and any(p.startswith(b+'/') for b in clicks) and 'SpriteGUIRendererComponent' in c:
        assert not c['SpriteGUIRendererComponent']['RaycastTarget'],('child blocks its button',p)
    # an icon with no RUID yet would draw a white box: icons start hidden and RenderDetails shows them
    if p.endswith('/Icon') and p.startswith((G+'StatusBar/',G+'ItemWin/',G+'SkillWin/',G+'ShopWin/')) or p==G+'TalkWin/Portrait':
        assert not by[p]['jsonString']['enable'],('icon visible before it has a sprite',p)
for bar,width in (('Hp',326),('Mp',326),('Exp',712)):
    tr=ui[G+'StatusBar/%s/Fill'%bar]['UITransformComponent']
    assert tr['Pivot']['x']==0 and tr['RectSize']['x']==width,bar  # PlayerAttack:Bar scales the fill width from its left edge
for i in range(1,9):
    cool=ui[G+'StatusBar/Slot%d/Cool'%i]['SpriteGUIRendererComponent']
    assert cool['Type']==3 and cool['FillAmount']==0 and not cool['RaycastTarget']
import csv
skills=list(csv.DictReader(open(world/'RootDesk/MyDesk/ClassSkills.csv',encoding='utf-8')))
assert all(len(r['Icon'])==32 for r in skills),'skill without an icon RUID'
assert len({r['Icon'] for r in skills})==len(skills),'two skills share an icon'
roots={e['path']:e['jsonString'].get('displayOrder',0) for e in ents if e['path'].count('/')==3}
kept=max(v for k,v in roots.items() if k.rsplit('/',1)[1] not in wins+('StatusBar','World_map'))
assert kept<roots[G+'StatusBar']<min(roots[G+w] for w in wins)<roots[G+'World_map'],('draw order',roots)
print(f'Classic UI: {len(ents)} entities, {len(clicks)} click targets, bars, cooldown overlays, hidden icons, {len(skills)} skill icons and start state OK')
