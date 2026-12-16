"""Read-only inventory of town candidates and dependencies from local Maker exports."""
from pathlib import Path
import json, re, sys
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
TOWNS = {
    '헤네시스': ('헤네시스','henesys','henesis'),
    '리스항구': ('리스항구','lithharbor','lithharbour'),
    '엘리니아': ('엘리니아','ellinia'),
    '페리온': ('페리온','perion'),
    '커닝시티': ('커닝시티','kerning'),
    '슬리피우드': ('슬리피우드','sleepywood'),
    '노틸러스': ('노틸러스','nautilus'),
}

def inventory(folder):
    scripts = {p.stem for p in (ROOT/'world/RootDesk').rglob('*.mlua')}
    files = sorted(folder.rglob('*.map'))
    if not files:
        print('No local .map files in', folder)
        return
    for path in files:
        try:
            obj=json.loads(path.read_text(encoding='utf-8-sig'))
            entities=obj['ContentProto']['Entities']
        except (KeyError, ValueError, UnicodeError) as exc:
            print(path.name, 'inspect in Maker:', exc)
            continue
        names=' '.join([path.stem]+[e.get('path','') for e in entities])
        normalized=re.sub(r'[ _-]', '',names.lower())
        towns=[name for name,words in TOWNS.items() if any(w in normalized for w in words) or (name=='리스항구' and path.stem.lower()=='lith')]
        types=Counter(c for e in entities for c in e.get('componentNames','').split(','))
        custom=sorted({c[7:] for c in types if c.startswith('script.')} - scripts)
        print(json.dumps(dict(file=str(path.relative_to(folder)),candidates=towns,
            entities=len(entities),portals=types['MOD.Core.PortalComponent'],
            spawns=types['MOD.Core.SpawnLocationComponent'],external_scripts=custom),ensure_ascii=False))

if __name__=='__main__':
    inventory(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'remakes/victoria')
