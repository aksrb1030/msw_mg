"""Normalize imported scenes without changing terrain or serialized sprite assets."""
import json
from pathlib import Path
from collections import Counter

def normalize(doc):
    stats=Counter()
    for e in doc['ContentProto']['Entities']:
        j=e['jsonString']
        parts={c['@type'].split('.')[-1]:c for c in j['@components']}
        mid=j.get('modelId') or ''
        if mid.startswith('maplestory') and '$' in mid:
            assert 'TransformComponent' in parts
            assert 'SpriteRendererComponent' in parts or 'ClimbableSpriteRendererComponent' in parts
            j.pop('origin',None)
            j['modelId']=None
            stats['detached']+=1
        if 'TextRendererComponent' in parts and j['name'].startswith(('Sign_','Destination_')):
            parts['TransformComponent']['Scale'].update(x=0.075,y=0.075,z=1.0)
            parts['TextRendererComponent'].update(FontSize=18,OutlineWidth=0.18)
            stats['labels']+=1
        for name in ['PortalComponent','StateComponent','AIWanderComponent','HitComponent','TriggerComponent']:
            if name not in parts:continue
            c=parts[name]
            if name in ('HitComponent','TriggerComponent'):
                old=c.pop('BoxOffset',None)
                if old and (c.get('IsLegacy') or not c.get('ColliderOffset') or c['ColliderOffset']=={'x':0,'y':0}):
                    c['ColliderOffset']=old
                c.setdefault('ColliderType',1)
            if c.get('IsLegacy') is not False:stats[name]+=1
            c['IsLegacy']=False
    return stats

if __name__=='__main__':
    total=Counter()
    for p in (Path(__file__).resolve().parents[1]/'world/map').glob('*.map'):
        doc=json.loads(p.read_text())
        total.update(normalize(doc))
        p.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n')
    print(total)
