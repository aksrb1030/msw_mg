"""Build the classic (pre-Big-Bang) MapleStory UI into world/ui/DefaultGroup.ui.

Re-runnable: removes every root it owns (and the retired roots of earlier versions), then builds them again.
Classic window art (ui/uiwindow.img, statusbar.img) is not in the MSW resource library, so frames, tabs,
gauges and slots are plain color boxes in the classic palette; icons, the close button and NPC portraits are
official library RUIDs. The world map is copied from the old 빅토리아_RPG workspace (read only).
Every window is driven by PlayerAttack:RenderHunt/RenderDetails from the server's panel state.
"""
import copy, json, os, uuid
from pathlib import Path

SRC = Path(os.path.expanduser('~/msw/workspaces/빅토리아_RPG/ui'))
DST = Path(__file__).resolve().parents[1] / 'world/ui/DefaultGroup.ui'
G = '/ui/DefaultGroup'
NS = uuid.UUID('6c1e3f0a-9d1b-4f43-9a3e-1b0d7c2a5e11')
OWNED = ['StatusBar', 'ItemWin', 'SkillWin', 'StatWin', 'QuestWin', 'InfoWin', 'ShopWin', 'TalkWin', 'World_map']
RETIRED = ['UIMyInfo', 'RPGButtons', 'SkillBar', 'Inventory', 'InfoWindow', 'ShopUI', 'TalkPanel', 'HuntPanel'] + \
          [f'Hunt{k}{i}' for k in ('Track', 'Fill') for i in (1, 2, 3)] + [f'Hunt{k}{i}' for k in ('Slot', 'Icon') for i in range(1, 9)]
TOWNS = ['헤네시스', '리스항구', '엘리니아', '페리온', '커닝시티', '슬리피우드']
ALIGN = {(0.5, 0.5): 0, (0, 0.5): 1, (1, 0.5): 2, (0.5, 1): 3, (0, 1): 4, (1, 1): 5, (0.5, 0): 6, (0, 0): 7, (1, 0): 8}
CLOSE = '6fe28054744647e89038b10e0eb5c325'   # ui/basic.img BtClose3/normal/0
COOL = '3e9d52ed52d64794bbd6f72bab8ee3d9'    # round fill sprite used by the radial cooldown overlay
# classic palette
BORDER, BODY, TITLEBAR = (0.20, 0.22, 0.27, 1), (0.84, 0.85, 0.88, 1), (0.30, 0.38, 0.56, 1)
PANEL, SLOT, TAB_OFF = (0.97, 0.97, 0.95, 1), (0.88, 0.89, 0.92, 1), (0.55, 0.62, 0.76, 1)
BTN, CREAM, DARK, WHITE = (0.98, 0.73, 0.25, 1), (1, 0.97, 0.85, 1), (0.15, 0.15, 0.18, 1), (1, 1, 1, 1)
BTN_TEXT, BLUE_TEXT, GREY_TEXT = (0.30, 0.17, 0.04, 1), (0.16, 0.28, 0.55, 1), (0.42, 0.43, 0.47, 1)


def load(name):
    d = json.loads((SRC / name).read_text(encoding='utf-8'))
    return {e['path']: e for e in d['ContentProto']['Entities']}


def comp(e, kind):
    for c in e['jsonString']['@components']:
        if c['@type'].endswith('.' + kind): return c
    return None


def names(e): e['componentNames'] = ','.join(c['@type'] for c in e['jsonString']['@components'])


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


def enable(e, on): e['jsonString']['enable'] = on; e['jsonString']['visible'] = True


def img(e, ruid, color=None):
    s = comp(e, 'SpriteGUIRendererComponent')
    s['ImageRUID'] = {'DataId': ruid or ''}
    if color: s['Color'] = dict(zip('rgba', color))


def main():
    dflt = load('DefaultGroup.ui')
    S = G
    BUTTON = comp(dflt[S + '/RPGButtons/btn_inventory'], 'ButtonComponent')
    LABEL = dflt[S + '/UIMyInfo/info_top/text_level']                 # uitext entity
    SPRITE = dflt[S + '/ItemQuickSlot/slot_01/icon_plus']             # uisprite entity
    d = json.loads(DST.read_text(encoding='utf-8'))
    ents = d['ContentProto']['Entities']
    gone = [G + '/' + n for n in OWNED + RETIRED]
    ents[:] = [e for e in ents if not any(e['path'] == g or e['path'].startswith(g + '/') for g in gone)]
    # new roots draw above the kept ones (joystick, chat, key-hint line), in the order they are added
    top = max(e['jsonString'].get('displayOrder', 0) for e in ents if e['path'].count('/') == 3)
    new, order = [], {G: top}

    def add(template, path, xywh, color=None, ruid='', root=None):
        """xywh = top-left x, y (down), width, height inside the parent; root = (anchor, pos, size) for window roots"""
        e = copy.deepcopy(template)
        rehome([e], e['path'], path)
        if root: rect(e, root[0], root[1], root[2])
        else:
            x, y, w, h = xywh
            rect(e, (0, 1), (x, -y), (w, h), (0, 1))
        img(e, ruid, color or (1, 1, 1, 0))
        enable(e, True)
        parent = path.rsplit('/', 1)[0]
        e['jsonString']['displayOrder'] = order[parent] = order.get(parent, -1) + 1
        new.append(e)
        return e

    def box(path, xywh, color, ruid='', button=False, root=None):
        e = add(SPRITE, path, xywh, color, ruid, root)
        sp = comp(e, 'SpriteGUIRendererComponent'); sp['RaycastTarget'] = button; sp['Type'] = 0
        if button: e['jsonString']['@components'].append(copy.deepcopy(BUTTON)); names(e)
        return e

    def label(path, xywh, value, fs, color=DARK, align=3, bold=False, outline=False):
        e = add(LABEL, path, xywh)
        c = comp(e, 'TextComponent')
        c.update(Text=value, FontSize=fs, MaxSize=fs, MinSize=10, SizeFit=False,  # SizeFit shrinks the rect to the text at its pivot
                 Alignment=align, Bold=bold, UseOutLine=outline,
                 FontColor=dict(zip('rgba', color)), Padding={'left': 2, 'right': 2, 'top': 0, 'bottom': 0})
        if outline: c.update(OutlineColor={'r': 0, 'g': 0, 'b': 0, 'a': 1}, OutlineWidth=1.0, OutlineDistance={'x': 1.0, 'y': -1.0})
        comp(e, 'SpriteGUIRendererComponent')['RaycastTarget'] = False
        return e

    def button(path, xywh, caption, fs=18, color=BTN, text=BTN_TEXT):
        e = box(path, xywh, color, button=True)
        label(path + '/Label', (0, 0, xywh[2], xywh[3]), caption, fs, text, 4, True)
        return e

    def window(name, anchor, pos, size, title):
        w, h = size
        root = box(f'{G}/{name}', None, BORDER, root=(anchor, pos, size)); enable(root, False)
        comp(root, 'SpriteGUIRendererComponent')['RaycastTarget'] = True   # clicks on a window never fall through
        box(f'{G}/{name}/Back', (3, 3, w - 6, h - 6), BODY)
        box(f'{G}/{name}/TitleBar', (3, 3, w - 6, 38), TITLEBAR)
        label(f'{G}/{name}/Title', (16, 5, w - 80, 34), title, 20, WHITE, 3, True)
        box(f'{G}/{name}/Close', (w - 38, 8, 28, 28), WHITE, CLOSE, button=True)
        return f'{G}/{name}'

    def tabs(win, captions, y, width, gap=4):
        for i, cap in enumerate(captions):
            t = box(f'{win}/Tab{i + 1}', (12 + i * (width + gap), y, width, 30), PANEL if i == 0 else TAB_OFF, button=True)
            label(f'{win}/Tab{i + 1}/Label', (0, 0, width, 30), cap, 16, DARK, 4, True)

    # ---------------- status bar: level, job/name, HP MP EXP, menu buttons, 8 quickslots
    bar = box(f'{G}/StatusBar', None, (0.13, 0.14, 0.17, 0.96), root=((0.5, 0), (0, 48), (1920, 96)))
    comp(bar, 'SpriteGUIRendererComponent')['RaycastTarget'] = True
    B = f'{G}/StatusBar'
    box(B + '/Edge', (0, 0, 1920, 3), (0.62, 0.64, 0.70, 1))
    box(B + '/LevelBox', (12, 10, 150, 76), (0.07, 0.08, 0.10, 1))
    label(B + '/LevelTag', (20, 12, 60, 24), 'LV.', 16, (1, 0.84, 0.22, 1), 3, True)
    label(B + '/Level', (20, 32, 136, 50), '1', 38, (1, 0.84, 0.22, 1), 5, True, True)
    label(B + '/Job', (172, 14, 220, 32), '', 20, WHITE, 3, True)
    label(B + '/Name', (172, 50, 220, 30), '', 18, (0.80, 0.86, 1, 1), 3)
    for name, x, y, w, color, tag in (('Hp', 446, 14, 330, (0.93, 0.18, 0.18, 1), 'HP'), ('Mp', 842, 14, 330, (0.22, 0.47, 0.96, 1), 'MP'),
                                      ('Exp', 456, 54, 716, (0.98, 0.82, 0.20, 1), 'EXP')):
        label(f'{B}/{name}Tag', (x - 54, y, 50, 30), tag, 17, (1, 0.9, 0.5, 1), 5, True)
        box(f'{B}/{name}', (x, y + 2, w, 26), (0.04, 0.04, 0.06, 1))
        f = box(f'{B}/{name}/Fill', (2, 2, w - 4, 22), color)
        label(f'{B}/{name}/Text', (0, 0, w, 26), '', 16, WHITE, 4, True, True)
    for i, (name, caption) in enumerate((('Bag', '아이템 (I)'), ('Stat', '능력치 (S)'), ('Skill', '스킬 (K)'), ('Quest', '퀘스트 (L)'), ('Map', '월드맵'))):
        button(f'{B}/Btn{name}', (1196 + i * 100, 18, 94, 60), caption, 17)
    box(B + '/QuickBox', (1704, 2, 212, 92), (0.07, 0.08, 0.10, 1))
    for i in range(8):
        r, cidx = divmod(i, 4)
        p = f'{B}/Slot{i + 1}'
        box(p, (1712 + cidx * 50, 4 + r * 46, 44, 44), (0.30, 0.32, 0.38, 1), button=True)
        icon = box(p + '/Icon', (4, 4, 36, 36), WHITE); enable(icon, False)
        c = box(p + '/Cool', (0, 0, 44, 44), (0, 0, 0, 0.6), COOL)
        comp(c, 'SpriteGUIRendererComponent').update(Type=3, FillMethod=4, FillOrigin=2, FillAmount=0.0)
        label(p + '/Key', (1, 0, 16, 16), str(i + 1), 13, (1, 0.9, 0.4, 1), 0, True, True)

    # ---------------- item window: 4 tabs, 4x6 slot grid, page, meso, hovered-item info
    W = window('ItemWin', (1, 0.5), (-200, 60), (330, 644), '아이템')
    tabs(W, ['전체', '장비', '소비', '기타'], 50, 74)
    box(W + '/Grid', (10, 84, 310, 440), PANEL)
    for i in range(24):
        r, cidx = divmod(i, 4)
        p = f'{W}/Slot{i + 1}'
        box(p, (28 + cidx * 70, 96 + r * 70, 64, 64), SLOT, button=True)
        icon = box(p + '/Icon', (6, 6, 52, 52), WHITE); enable(icon, False)  # stretched like the source inventory: AspectOnly keeps some icons' offset pivots
        label(p + '/Count', (20, 42, 44, 22), '', 15, DARK, 8, True)
        e = label(p + '/Equip', (2, 0, 22, 20), 'E', 14, (0.85, 0.1, 0.1, 1), 0, True); enable(e, False)
    label(W + '/Page', (14, 532, 200, 28), '1 / 1', 16, DARK, 3, True)
    button(W + '/Next', (240, 530, 80, 30), '다음 ▶', 15)
    box(W + '/MesoBox', (10, 566, 310, 30), CREAM)
    label(W + '/MesoTag', (16, 566, 80, 30), '메소', 16, (0.55, 0.40, 0.05, 1), 3, True)
    label(W + '/Meso', (90, 566, 222, 30), '0', 17, DARK, 5, True)
    label(W + '/Info', (10, 600, 310, 36), '', 15, BLUE_TEXT, 4, True)

    # ---------------- skill window: tier tabs, SP, 8 skill rows (icon, name, level, note, + button)
    W = window('SkillWin', (0.5, 0.5), (-300, 60), (480, 700), '스킬')
    tabs(W, ['1차', '2차', '3차', '4차'], 50, 84)
    box(W + '/SpBox', (12, 88, 456, 36), CREAM)
    label(W + '/Sp', (22, 88, 150, 36), 'SP   0', 19, (0.55, 0.40, 0.05, 1), 3, True)
    label(W + '/Page', (230, 88, 150, 36), '1 / 1', 16, DARK, 5, True)
    button(W + '/Next', (390, 91, 74, 30), '다음 ▶', 15)
    for i in range(8):
        p = f'{W}/Row{i + 1}'
        box(p, (12, 130 + i * 62, 456, 58), PANEL, button=True)
        icon = box(p + '/Icon', (6, 5, 48, 48), WHITE); enable(icon, False)
        label(p + '/Name', (62, 3, 330, 28), '', 18, DARK, 3, True)
        label(p + '/Level', (62, 30, 120, 24), '', 15, BLUE_TEXT, 3, True)
        label(p + '/Note', (184, 30, 216, 24), '', 14, GREY_TEXT, 3)
        button(p + '/Up', (408, 12, 40, 34), '+', 22)
    label(W + '/Hint', (12, 630, 456, 58), '', 15, DARK, 4)

    # ---------------- stat window: character info, AP, STR/DEX/INT/LUK with + buttons
    W = window('StatWin', (0, 0.5), (240, 60), (400, 560), '능력치')
    box(W + '/InfoBox', (12, 50, 376, 172), PANEL)
    for i, (key, cap) in enumerate((('Name', '이름'), ('Job', '직업'), ('Level', '레벨'), ('Hp', 'HP'), ('Mp', 'MP'))):
        label(f'{W}/{key}Tag', (24, 56 + i * 32, 90, 30), cap, 17, BLUE_TEXT, 3, True)
        label(f'{W}/{key}Value', (120, 56 + i * 32, 256, 30), '', 17, DARK, 3)
    box(W + '/ApBox', (12, 230, 376, 38), CREAM)
    label(W + '/Ap', (24, 230, 200, 38), 'AP   0', 19, (0.55, 0.40, 0.05, 1), 3, True)
    button(W + '/Batch', (300, 234, 80, 30), '+1', 16)
    box(W + '/StatBox', (12, 276, 376, 170), PANEL)
    for i, (cap, desc) in enumerate((('STR', '최대 HP'), ('DEX', '피해 감소'), ('INT', '최대 MP'), ('LUK', '치명타'))):
        y = 284 + i * 40
        label(f'{W}/Stat{i + 1}Tag', (24, y, 70, 32), cap, 18, BLUE_TEXT, 3, True)
        label(f'{W}/Stat{i + 1}', (100, y, 90, 32), '', 18, DARK, 3, True)
        label(f'{W}/Stat{i + 1}Desc', (190, y, 140, 32), desc, 14, GREY_TEXT, 3)
        button(f'{W}/Up{i + 1}', (336, y + 1, 40, 30), '+', 20)
    box(W + '/ExtraBox', (12, 454, 376, 94), PANEL)
    label(W + '/Extra', (22, 458, 356, 86), '', 16, DARK, 3)

    # ---------------- quest window: progress tab + quest list
    W = window('QuestWin', (0, 0.5), (300, 60), (560, 600), '퀘스트')
    tabs(W, ['진행 중'], 50, 160)
    box(W + '/List', (12, 84, 536, 504), PANEL)
    label(W + '/Body', (24, 92, 512, 488), '', 18, DARK, 0)

    # ---------------- generic text window (GM tools)
    W = window('InfoWin', (0.5, 0.5), (0, 60), (900, 640), '')
    box(W + '/Panel', (12, 50, 876, 578), PANEL)
    label(W + '/Body', (24, 58, 852, 562), '', 20, DARK, 0)

    # ---------------- shop window: 7 goods + sell-all row, page, meso
    W = window('ShopWin', (0.5, 0.5), (0, 40), (600, 700), '상점')
    label(W + '/Page', (14, 50, 200, 34), '1 / 1', 16, DARK, 3, True)
    button(W + '/Next', (506, 52, 82, 30), '다음 ▶', 15)
    for i in range(8):
        p = f'{W}/Row{i + 1}'
        box(p, (12, 90 + i * 66, 576, 62), PANEL if i < 7 else CREAM, button=True)
        icon = box(p + '/Icon', (6, 6, 50, 50), WHITE); enable(icon, False)
        label(p + '/Name', (66, 4, 500, 30), '', 18, DARK, 3, True)
        label(p + '/Price', (66, 32, 500, 26), '', 16, (0.55, 0.40, 0.05, 1), 3, True)
    box(W + '/MesoBox', (12, 622, 576, 32), CREAM)
    label(W + '/Meso', (22, 622, 556, 32), '', 17, DARK, 5, True)
    label(W + '/Hint', (12, 658, 576, 34), '클릭: 구매   ·   N 다음   ·   K 닫기', 15, GREY_TEXT, 4)

    # ---------------- NPC talk: portrait + name plate, text, up to 4 choices, end-chat button
    W = window('TalkWin', (0.5, 0.5), (0, 40), (1000, 330), '')
    for e in new:
        if e['path'] in (W + '/TitleBar', W + '/Title', W + '/Close'): enable(e, False)
    box(W + '/Panel', (6, 6, 988, 318), PANEL)
    box(W + '/PortraitBox', (16, 16, 220, 250), SLOT)
    # NPC sprites pivot at their feet and AspectOnly draws that pivot at the rect centre: the rect sits half a height low
    pic = box(W + '/Portrait', (26, 122, 200, 200), WHITE); enable(pic, False)
    comp(pic, 'SpriteGUIRendererComponent')['PreserveSprite'] = 1
    box(W + '/NamePlate', (26, 228, 200, 32), TITLEBAR)
    label(W + '/NpcName', (26, 228, 200, 32), '', 17, WHITE, 4, True)
    label(W + '/Text', (252, 18, 730, 240), '', 20, DARK, 0)
    for i in range(4):
        e = button(f'{W}/Choice{i}', (252 + i * 186, 274, 176, 42), '', 17); enable(e, False)
    button(W + '/Stop', (16, 274, 220, 42), '대화 그만하기', 16, TAB_OFF, WHITE)

    # ---------------- world map: towns clickable (VisitTown), other pins display only, icon_pin = current map
    for e in rehome([copy.deepcopy(e) for p, e in dflt.items() if p == S + '/World_map' or p.startswith(S + '/World_map/')], S + '/World_map', G + '/World_map'):
        name = e['path'].rsplit('/', 1)[1]
        if e['path'] == G + '/World_map': enable(e, False); e['jsonString']['displayOrder'] = order[G] = order[G] + 1
        elif '/img_world_map/' in e['path'] and name not in TOWNS and comp(e, 'ButtonComponent'):
            e['jsonString']['@components'] = [c for c in e['jsonString']['@components'] if not c['@type'].endswith('ButtonComponent')]
            names(e)
        new.append(e)

    for e in ents:
        if e['path'] == G + '/HuntStatus':
            rect(e, (0.5, 0), (0, 116), (1100, 34)); comp(e, 'TextComponent')['FontSize'] = 16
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
    print(f'built {len(new)} entities into {DST.name}; total {len(ents)}')


if __name__ == '__main__':
    main()
