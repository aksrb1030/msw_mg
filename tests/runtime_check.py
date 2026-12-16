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
ui={e['path']:components(e) for e in entities(world/'ui/DefaultGroup.ui')}
for name in ('HuntStatus','HuntPanel'):
    c=ui['/ui/DefaultGroup/'+name]
    tr=c['UITransformComponent']
    assert tr['AlignmentOption']==6 and tr['AnchorsMin']==tr['AnchorsMax']==dict(x=.5,y=0)
    assert 0<=tr['OffsetMin']['y']<tr['OffsetMax']['y']<=1080
    assert c['CanvasGroupComponent']['GroupAlpha']==1
assert counts['sign']==98
print('Runtime scene contracts:',dict(counts),'and both HUD anchors OK')
for i in range(1,4):
    gauge=ui['/ui/DefaultGroup/HuntFill'+str(i)]['SpriteGUIRendererComponent']
    assert gauge['Type']==3 and gauge['FillMethod']==0
for i in range(1,9):
    icon=ui['/ui/DefaultGroup/HuntIcon'+str(i)]
    card=ui['/ui/DefaultGroup/HuntSlot'+str(i)]
    assert 'TextComponent' in card and 'TextComponent' not in icon
    assert not icon['SpriteGUIRendererComponent']['RaycastTarget']
print('Three gauge fills and eight inventory cards OK')
