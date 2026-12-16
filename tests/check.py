"""Run server bodies on Lua with mocked MSW services. Requires lupa."""
from pathlib import Path
import re
from lupa import LuaRuntime

lua = LuaRuntime()
for path in sorted((Path(__file__).resolve().parents[1] / "scripts").glob("*.mlua")):
    source = path.read_text()
    fields = re.findall(r"property (?:integer|boolean) (\w+) = (\w+)", source)
    lua.execute(path.stem + " = {" + ",".join(k+"="+v for k,v in fields) + "}")
    methods = re.findall(
        r'@ExecSpace\("ServerOnly"\)\s+(?:method \w+|handler) (\w+)\((.*?)\)\n(.*?)\n    end',
        source, re.S)
    for name, args, body in methods:
        params = ", ".join(arg.split()[-1] for arg in args.split(",") if arg)
        lua.execute(f"function {path.stem}:{name}({params})\n{body}\nend")

        if name == "IsInvited":
            # Reuse the actual access check with a test-only, in-memory roster.
            codes = ["A", "B"] + [f"friend{i}" for i in range(1, 10)]
            entries = ", ".join(f'["{code}"]=true' for code in codes)
            fixture = body.replace("local friends = {", "local friends = {" + entries)
            lua.execute(f"function GroveProgress:WithFriends(code)\n{fixture}\nend")

lua.execute("""
function isvalid(o) return o ~= nil and not o.deleted end
function log(msg) end
local saved, kicked, timers = {}, {}, {}
KickReason = {WorldContent=1}
_UserService = {KickUser=function(_,id,reason) assert(reason==1) kicked[id]=true end}
_TimerService = {SetTimerOnce=function(_,fn,d) table.insert(timers,{fn,d}) end}
local reads,writes=0,0
local readError,writeError=0,0
_DataStorageService = {}
function _DataStorageService:GetUserDataStorage(id)
    reads=reads+1
    return {
        GetAndWait=function(_,k) assert(k=="grove_points_v1") return readError,saved[id] end,
        SetAndWait=function(_,k,v)
            assert(k=="grove_points_v1")
            writes=writes+1
            if writeError==0 then saved[id]=v end
            return writeError
        end
    }
end
local function player(id,code)
    local p={PlayerComponent={UserId=id,ProfileCode=code},NameTagComponent={Name=id},CurrentMapName="forest"}
    p.GroveProgress=setmetatable({Entity=p,_T={}}, {__index=GroveProgress})
    p.GroveProgress:OnBeginPlay()
    return p
end
local stranger=player("X","unknown")
assert(kicked.X and not stranger.GroveProgress.Ready and reads==0)
assert(not GroveProgress:IsInvited("") and not GroveProgress:IsInvited(nil))
assert(not GroveProgress:IsInvited("kpidm") and not GroveProgress:IsInvited("KpldM"))
assert(not player("wrongCase","KpidM").GroveProgress.Ready and kicked.wrongCase and reads==0)
local owner=player("owner","KpIdM")
assert(owner.GroveProgress.Ready and not kicked.owner and reads==1)
-- Replace only the roster for gameplay tests.
assert(not GroveProgress:IsInvited("friend1"))
GroveProgress.IsInvited=GroveProgress.WithFriends
local a,b=player("1","A"),player("2","B")
local t=setmetatable({Entity={HitComponent={Enable=true},Visible=true,CurrentMapName="forest"},_T={}}, {__index=GroveTarget})
local function hit(p,d) t:HandleHitEvent({AttackerEntity=p,TotalDamage=d or 1}) end
local function respawn(delay)
    assert(#timers==1 and timers[1][2]==delay and not t.Entity.Visible)
    table.remove(timers)[1]()
    assert(t.Entity.Visible and t.Entity.HitComponent.Enable)
end
t:OnBeginPlay()
hit(stranger) hit(nil) hit(a,0)
assert(t.Health==3)
for i=1,3 do
    hit(a) hit(a) hit(b) hit(b)
    assert(a.GroveProgress.Coins==i*5 and b.GroveProgress.Coins==i*5)
    respawn(5)
end
assert(writes==6 and saved["1"]=="3")
a=player("1","A")
assert(a.GroveProgress.Level==2 and a.NameTagComponent.Name=="Lv.2 1")
t.Tier=2 t:OnBeginPlay()
hit(b) b.CurrentMapName="town"
for i=1,5 do hit(a) end
assert(saved["2"]=="3" and saved["1"]=="6")
respawn(10)
t.Tier=3 t:OnBeginPlay()
for i=1,30 do hit(a) end
assert(saved["1"]=="18" and a.GroveProgress.Level==4)
respawn(60)
readError=1
local failed=player("1","A")
hit(failed)
assert(not failed.GroveProgress.Ready and t.Health==60 and saved["1"]=="18")
readError=0 saved["bad"]="oops"
assert(not player("bad","B").GroveProgress.Ready)
writeError=1 a.GroveProgress:RewardHunt(1)
assert(saved["1"]=="18" and not a.GroveProgress.Saving)
writeError=0 a.GroveProgress:RewardHunt(1)
assert(saved["1"]=="20")
local team={owner}
for i=1,9 do team[i+1]=player("guest"..i,"friend"..i) end
assert(not player("extra","friend10").GroveProgress.Ready and kicked.extra)
local before=writes
for round=1,6 do
    for _,p in ipairs(team) do hit(p) end
end
hit(owner)
assert(writes==before+10)
for _,p in ipairs(team) do
    assert(p.GroveProgress.Coins==60 and saved[p.PlayerComponent.UserId]=="12")
end
respawn(60)
""")
print("PASS: owner-only access, 10-player co-op, map exit, 3 tiers, respawn, reconnect, storage errors")
