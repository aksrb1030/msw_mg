"""Port the Maple-style UI from the old 빅토리아_RPG workspace into world/ui/DefaultGroup.ui.

Re-runnable: removes everything it added before (and the old Hunt* gauge/slot/panel entities),
then copies the source subtrees again. The source workspace is only read.
Old driver scripts (UserStateUI, UIOpenBtn, UIInventory, ShopUI ...) are stripped: every window is
driven by PlayerAttack:RenderHunt/RenderDetails from the server's panel state instead.
Left out on purpose: GoneHired/PlayerInfoUI (hire contract), ChangePlatform, YoutubePlayerGUI,
PlaySetting/CheckDia (delete-all-data), Equipment (only a weapon slot exists; shown in the S window),
ItemTextBox tooltip, inventory drop/sell dialogs.
"""
import copy, json, os, uuid
from pathlib import Path

SRC = Path(os.path.expanduser('~/msw/workspaces/빅토리아_RPG/ui'))
DST = Path(__file__).resolve().parents[1] / 'world/ui/DefaultGroup.ui'
G = '/ui/DefaultGroup'
NS = uuid.UUID('6c1e3f0a-9d1b-4f43-9a3e-1b0d7c2a5e11')
# roots this tool owns in the destination (removed and rebuilt on every run)
OWNED = ['UIMyInfo', 'RPGButtons', 'SkillBar', 'Inventory', 'InfoWindow', 'ShopUI', 'TalkPanel', 'World_map']
RETIRED = ['HuntPanel'] + [f'Hunt{k}{i}' for k in ('Track', 'Fill') for i in (1, 2, 3)] + \
          [f'Hunt{k}{i}' for k in ('Slot', 'Icon') for i in range(1, 9)]
TOWNS = ['헤네시스', '리스항구', '엘리니아', '페리온', '커닝시티', '슬리피우드']
# AlignmentOption preset per anchor point (matches the editor's values in the source workspace)
ALIGN = {(0.5, 0.5): 0, (0, 0.5): 1, (1, 0.5): 2, (0.5, 1): 3, (0, 1): 4, (1, 1): 5, (0.5, 0): 6, (0, 0): 7, (1, 0): 8}


def load(name):
    d = json.loads((SRC / name).read_text(encoding='utf-8'))
    return {e['path']: e for e in d['ContentProto']['Entities']}


def comp(e, kind):
    for c in e['jsonString']['@components']:
        if c['@type'].endswith('.' + kind): return c
    return None


def names(e):
    e['componentNames'] = ','.join(c['@type'] for c in e['jsonString']['@components'])


def subtree(src, root):
    return [copy.deepcopy(e) for p, e in src.items() if p == root or p.startswith(root + '/')]


def rehome(ents, old, new):
    for e in ents:
        path = new + e['path'][len(old):]
        e['path'] = e['jsonString']['path'] = path
        e['jsonString']['name'] = path.rsplit('/', 1)[1]
        e['jsonString']['pathConstraints'] = '/' * path.count('/')
        e['id'] = str(uuid.uuid5(NS, path))
        e['jsonString']['@components'] = [c for c in e['jsonString']['@components'] if c['@type'].startswith('MOD.Core.')]
        names(e)
    return ents


def rect(e, anchor, pos, size, pivot=(0.5, 0.5)):
    t = comp(e, 'UITransformComponent')
    t['AnchorsMin'] = {'x': anchor[0], 'y': anchor[1]}
    t['AnchorsMax'] = {'x': anchor[0], 'y': anchor[1]}
    t['Pivot'] = {'x': pivot[0], 'y': pivot[1]}
    t['anchoredPosition'] = {'x': pos[0], 'y': pos[1]}
    t['RectSize'] = {'x': size[0], 'y': size[1]}
    t['OffsetMin'] = {'x': pos[0] - size[0] * pivot[0], 'y': pos[1] - size[1] * pivot[1]}
    t['OffsetMax'] = {'x': t['OffsetMin']['x'] + size[0], 'y': t['OffsetMin']['y'] + size[1]}
    t['AlignmentOption'] = ALIGN[tuple(anchor)]


def place(ents):
    # Position is the cached local position: (anchor - parent pivot) * parent size + anchoredPosition
    by = {e['path']: e for e in ents}
    for e in ents:
        t, parent = comp(e, 'UITransformComponent'), by.get(e['path'].rsplit('/', 1)[0])
        pt = parent and comp(parent, 'UITransformComponent')
        if not t or not pt or t['AnchorsMin'] != t['AnchorsMax']: continue
        for a in 'xy':
            t['Position'][a] = (t['AnchorsMin'][a] - pt['Pivot'][a]) * pt['RectSize'][a] + t['anchoredPosition'][a]


def text(e, value=None, size=None, color=None, align=None, bold=None, fit=None):
    c = comp(e, 'TextComponent')
    if fit: c['SizeFit'] = True; c['MinSize'] = 10
    if value is not None: c['Text'] = value
    if size is not None: c['FontSize'] = size; c['MaxSize'] = max(c.get('MaxSize', size), size)
    if color is not None: c['FontColor'] = dict(zip('rgba', color))
    if align is not None: c['Alignment'] = align
    if bold is not None: c['Bold'] = bold


def clone(template, path):
    e = copy.deepcopy(template)
    return rehome([e], e['path'], path)[0]


def enable(e, on): e['jsonString']['enable'] = on; e['jsonString']['visible'] = True


def img(e, ruid, color=None):
    s = comp(e, 'SpriteGUIRendererComponent')
    s['ImageRUID'] = {'DataId': ruid or ''}
    if color: s['Color'] = dict(zip('rgba', color))


def main():
    dflt, shop, ui = load('DefaultGroup.ui'), load('ShopGroup.ui'), load('UIGroup.ui')
    S = G  # the source DefaultGroup uses the same prefix
    button = comp(dflt[S + '/RPGButtons/btn_inventory'], 'ButtonComponent')
    LABEL = dflt[S + '/UIMyInfo/info_top/text_level']          # white bold outlined text
    BODY = dflt[S + '/QuestInfo/QuestDescription']              # dark body text
    new = []

    def label(path, anchor, pos, size, value, fs, color=None, align=4, outline=True):
        n = clone(LABEL, path); rect(n, anchor, pos, size); text(n, value, fs, color, align, True, fit=True)
        comp(n, 'TextComponent')['UseOutLine'] = outline; img(n, None); new.append(n)
        return n

    # --- bottom status bar: level / class / name / HP MP EXP
    new += rehome(subtree(dflt, S + '/UIMyInfo'), S + '/UIMyInfo', G + '/UIMyInfo')

    # --- skill quickslots 1-8 (ItemQuickSlot look) with a radial cooldown overlay
    bar = rehome(subtree(dflt, S + '/ItemQuickSlot'), S + '/ItemQuickSlot', G + '/SkillBar')
    root = bar[0]
    slot = next(e for e in bar if e['path'].endswith('slot_01'))
    plus = next(e for e in bar if e['path'].endswith('slot_01/icon_plus'))
    enable(root, True); rect(root, (1, 0), (-330, 262), (8 * 76 + 8, 88)); new.append(root)
    for i in range(1, 9):
        p = f'{G}/SkillBar/Slot{i}'
        s = clone(slot, p); rect(s, (0, 0.5), (42 + 76 * (i - 1), 0), (72, 72)); img(s, comp(slot, 'SpriteGUIRendererComponent')['ImageRUID']['DataId'], (0.12, 0.12, 0.18, 0.8)); new.append(s)
        q = clone(plus, p + '/Empty'); rect(q, (0.5, 0.5), (0, 0), (28, 28)); new.append(q)
        label(p + '/Name', (0.5, 0.5), (0, -4), (70, 56), '', 15)
        c = clone(plus, p + '/Cool'); rect(c, (0.5, 0.5), (0, 0), (72, 72))
        img(c, '3e9d52ed52d64794bbd6f72bab8ee3d9', (0, 0, 0, 0.6))
        comp(c, 'SpriteGUIRendererComponent').update(Type=3, FillMethod=4, FillOrigin=2, FillAmount=0.0, RaycastTarget=False)
        new.append(c)
        label(p + '/Key', (0, 1), (14, -12), (24, 24), str(i), 16, (1, 0.9, 0.4, 1))

    # --- menu buttons, bottom right
    btns = rehome(subtree(dflt, S + '/RPGButtons'), S + '/RPGButtons', G + '/RPGButtons')
    by = {'/'.join(e['path'].split('/')[-2:]): e for e in btns}
    root = btns[0]; rect(root, (1, 0), (-262, 64), (5 * 92 + 12, 100)); new.append(root)
    base = by['RPGButtons/btn_inventory']
    menu = [('Bag', 'btn_inventory/icon_inventory', '가방 I'), ('Stat', 'btn_myinfo/icon_myinfo', '능력치 S'),
            ('Skill', 'btn_setting/icon_myinfo', '스킬 K'), ('Quest', None, '퀘스트 L'), ('Map', 'btn_worldMap/icon_myinfo', '월드맵')]
    for i, (name, icon, caption) in enumerate(menu):
        p = f'{G}/RPGButtons/Btn{name}'
        b = clone(base, p); rect(b, (0, 0.5), (52 + 92 * i, 4), (84, 86)); new.append(b)
        if icon:
            ic = clone(by[icon], p + '/Icon'); rect(ic, (0.5, 0.5), (0, 8), (50, 54))
            comp(ic, 'SpriteGUIRendererComponent')['RaycastTarget'] = False; new.append(ic)
        else:
            label(p + '/Icon', (0.5, 0.5), (0, 8), (50, 54), '!', 40, (1, 0.85, 0.2, 1))
        label(p + '/Label', (0.5, 0), (0, 14), (90, 26), caption, 16)

    # Windows keep the source layout (their children use stretch anchors); only content changes.
    # --- inventory window: frame, title, meso, 8 item cards
    inv = rehome(subtree(dflt, S + '/Inventory'), S + '/Inventory', G + '/Inventory')
    drop = ('/CheckDrop', '/CheckSell', '/ModeBtn', '/SortButton', '/item_slot')
    tmpl = {e['path'].rsplit('/', 1)[1]: e for e in inv if '/item_slot' in e['path']}
    for e in inv:
        if any(d in e['path'] for d in drop) or e['path'].endswith('/InventoryPanel/Scroll'): continue
        if e['path'] == G + '/Inventory':  # source backdrop sat mid-screen and the panel hung 60px off the left edge
            enable(e, False); img(e, None); rect(e, (0.5, 0.5), (103, -10), (717, 1031))
        if e['path'].endswith('/Title'): text(e, '인벤토리', None, None, None, None, fit=True)
        if e['path'].endswith('/coin_count'): text(e, '0')
        if e['path'].endswith('/Inventory_ScrollView'):  # 4 wider cells so each card has room for its name
            comp(e, 'ScrollLayoutGroupComponent').update(CellSize={'x': 150.0, 'y': 175.0}, ConstraintCount=4, GridSpacing={'x': 12.0, 'y': 12.0})
        new.append(e)
    view = G + '/Inventory/InventoryPanel/Inventory_ScrollView'
    for i in range(8):
        p = f'{view}/Item{i + 1}'
        s = clone(tmpl['item_slot'], p); enable(s, False); img(s, None, (0, 0, 0, 0)); new.append(s)
        ic = clone(tmpl['img_slot'], p + '/Icon'); rect(ic, (0.5, 1), (0, -50), (96, 96))
        comp(ic, 'SpriteGUIRendererComponent')['RaycastTarget'] = False; new.append(ic)
        label(p + '/Name', (0.5, 0), (0, 36), (150, 70), '', 17)
        label(p + '/Count', (1, 1), (-30, -86), (60, 26), '', 18, None, 5)
    hint = clone(LABEL, G + '/Inventory/InventoryPanel/Hint'); rect(hint, (0.5, 0), (0, 70), (660, 90))
    text(hint, '', 20, None, 4, False, fit=True); img(hint, None); new.append(hint)

    # --- generic text window (skills, SP, stats, quest log, GM, guide) from the QuestInfo frame:
    #     title where the source title was, the body across the description + text areas
    for e in rehome(subtree(dflt, S + '/QuestInfo'), S + '/QuestInfo', G + '/InfoWindow'):
        n = e['path'][len(G + '/InfoWindow'):]
        if n.startswith('/Quest') and n != '/QuestDescription' or n == '/UIText': continue
        if n == '': enable(e, False)
        if n == '/Title': rect(e, (0.5, 0.5), (-60, 371), (1000, 65)); text(e, '', None, None, 3, fit=True)
        if n == '/QuestDescription': rect(e, (0.5, 0.5), (0, -20), (1150, 680)); text(e, '', 26, None, 0, fit=True)
        new.append(e)

    # --- shop window (ShopGroup/ShopUI moved into DefaultGroup), rows as text over the list area
    for e in rehome(subtree(shop, '/ui/ShopGroup/ShopUI'), '/ui/ShopGroup/ShopUI', G + '/ShopUI'):
        if '/item_slot' in e['path'] or '/CheckBuy' in e['path']: continue
        if e['path'] == G + '/ShopUI': enable(e, False)
        if e['path'].endswith('/Title_1'): text(e, '상점', None, None, None, None, fit=True)
        new.append(e)
    rows = clone(LABEL, G + '/ShopUI/Rows'); rect(rows, (0.5, 0.5), (0, -40), (570, 830))
    text(rows, '', 22, None, 0, False, fit=True); img(rows, None); new.append(rows)

    # --- NPC talk panel (UIGroup/TalkPanel): source layout, up to 4 clickable choices
    for e in rehome(subtree(ui, '/ui/UIGroup/TalkPanel'), '/ui/UIGroup/TalkPanel', G + '/TalkPanel'):
        n = e['path'][len(G + '/TalkPanel'):]
        if n == '/ChosePointer': continue
        if n == '': enable(e, False); rect(e, (0.5, 0), (-35, 430), (1437, 200))  # source y200 sat on the status bar
        elif n == '/Portrait': enable(e, False)  # no NPC portraits in the data yet
        elif n in ('/Name', '/Text') or n.endswith('/UIText'): text(e, '', None, None, None, None, fit=True)
        elif n.startswith('/chose'):
            enable(e, False); e['jsonString']['@components'].append(copy.deepcopy(button)); names(e)
        new.append(e)

    # --- world map: towns clickable (VisitTown), other pins display only, icon_pin = current map
    for e in rehome(subtree(dflt, S + '/World_map'), S + '/World_map', G + '/World_map'):
        name = e['path'].rsplit('/', 1)[1]
        if e['path'] == G + '/World_map': enable(e, False)
        elif '/img_world_map/' in e['path'] and name not in TOWNS and comp(e, 'ButtonComponent'):
            e['jsonString']['@components'] = [c for c in e['jsonString']['@components'] if not c['@type'].endswith('ButtonComponent')]
            names(e)
        new.append(e)

    d = json.loads(DST.read_text(encoding='utf-8'))
    ents = d['ContentProto']['Entities']
    gone = [G + '/' + n for n in OWNED + RETIRED]
    ents[:] = [e for e in ents if not any(e['path'] == g or e['path'].startswith(g + '/') for g in gone)]
    for e in ents:
        if e['path'] == G + '/HuntStatus':
            rect(e, (0.5, 0), (0, 22), (900, 40)); text(e, None, 17)
    ents += new
    place(ents)
    # a click on a slot's icon or label must reach the slot's button
    buttons = {e['path'] for e in ents if comp(e, 'ButtonComponent')}
    for e in new:
        sp = comp(e, 'SpriteGUIRendererComponent')
        if sp and e['path'] not in buttons and any(e['path'].startswith(b + '/') for b in buttons):
            sp['RaycastTarget'] = False
    ids = [e['id'] for e in ents]
    assert len(ids) == len(set(ids)), 'duplicate entity id'
    paths = [e['path'] for e in ents]
    assert len(paths) == len(set(paths)), 'duplicate path'
    DST.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'ported {len(new)} entities into {DST.name}; total {len(ents)}')


if __name__ == '__main__':
    main()
