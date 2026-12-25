from pathlib import Path
import tempfile, subprocess
source = Path('upstream/plugin')
menu = (source/'menu.c').read_text()
pad = (source/'input.c').read_text()
program = r"""
#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <string.h>
#define InterlockedIncrement(x) (++*(x))
#include <wchar.h>
#define WINAPI
typedef int HRESULT;
#define S_OK 0
static int g_reqSeq=50;

#define __declspec(x)
#define MAX_PATH 260
#define ERROR_SUCCESS 0
#define ERROR_DEVICE_NOT_CONNECTED 1167
#define logf(...) ((void)0)
typedef uint32_t DWORD;
typedef int32_t LONG;
typedef uint64_t ULONGLONG;
typedef int16_t SHORT;
typedef uint16_t WORD;
typedef uint8_t BYTE;
static uint64_t now;
static DWORD GetTickCount(void) {return now;}
static ULONGLONG GetTickCount64(void) {return now;}
static LONG InterlockedExchange(volatile LONG *a, LONG v) {LONG old = *a; *a=v; return old;}
static LONG InterlockedCompareExchange(volatile LONG *a, LONG v, LONG old) {
   LONG result=*a; if (result==old) *a=v; return result;
}
static void *g_page = 0;
enum {PAGE_NONE, PAGE_JOIN, PAGE_PD_KIND};
static int g_pageKind, g_closeRequested, g_joinRequested;
static int g_next, g_joinRoadTrip, g_lastMode=2, g_canStartOnline=1, g_canStartRoadTrip=1,joins;
static ULONGLONG g_nextAt;
static int ui_mode(void) {return g_lastMode;}
static int pause_free(void *p){return p!=NULL;}
static int online_set_join(const wchar_t *s) {assert(!wcscmp(s,L"192.168.247.11:5101")); joins++; return 1;}
static void garage_send(const wchar_t *s) {(void)s;}
static void close_page(int next) {g_next=next;g_closeRequested=1;}
"""
program += pad[pad.index('typedef struct { WORD wButtons'):pad.index('static int pd_dualsense(')]
program += menu[menu.index('static void join_address('):menu.index('// Join `server`')]
program += menu[menu.index('static void pd_host_choice('):menu.index('static void action_a(')]
program += menu[menu.index('static int pd_already_there('):menu.index('static void hook_pause_update(')]
program += r"""
static unsigned buttons;
static DWORD real_pad(DWORD id, XState *s) {
    if (id>1) return ERROR_DEVICE_NOT_CONNECTED;
    s->Gamepad.wButtons=buttons; s->Gamepad.sThumbLX=-300; s->dwPacketNumber=1;
    return ERROR_SUCCESS;
}
static HRESULT real_read(void *pad, PdReading *reading) {
    if (!pad) return -1;
    reading->buttons = buttons; reading->timestamp = 789; reading->axes[1]=0.75;
    return S_OK;
}
static XState pad;
static PdVehicle frame={sizeof frame,1,&pad,0};
static void drive(int ticks) {
   for(int i=0;i<ticks;i++, now+=50) FH2PluginVehicleUpdate(&frame);
}
static void check_press(WORD xb, DWORD sony) {
   PdReading reading = {0};
   assert(h_XInputGetState(2,&pad)==ERROR_DEVICE_NOT_CONNECTED);
   assert(!h_XInputGetState(1,&pad) && pad.Gamepad.wButtons==buttons);
   assert(!h_XInputGetState(0,&pad) && pad.Gamepad.wButtons==xb && pad.Gamepad.sThumbLX==-300);
   assert(pd_reading(NULL,&reading)==-1 && !reading.buttons);
   assert(!pd_reading(&pad,&reading) && reading.buttons==sony &&
          reading.timestamp==789 && reading.axes[1]==0.75);
}
int main(void){
   o_XInputGetState=real_pad; pd_read_pad=real_read;
   now=1000;
   pd_mode=1;
   pd_follow(&pad);
   assert(!joins);
   assert(!pd_session_role(L"127.0.0.1:5101",1,1,1));
   assert(!pd_session_role(L"friend.example:5101",0,2,1));
   assert(!pd_session_role(pd_relay,1,0,1));
   assert(!pd_session_role(pd_relay,1,4,1));
   assert(!pd_session_role(pd_relay,0,1,0));
   pd_role=pd_session_role(pd_relay,0,0,1);
   assert(pd_role==-1 && !pd_activity(0) && !pd_activity(3));
   assert(pd_activity(1)==1 && pd_activity(2)==2);
   pd_mode=0;
   drive(80); pd_follow(&pad); assert(!joins); check_press(0,0);
   pd_mode=1; frame.input_enabled=0;
   drive(80); check_press(0,0);
   frame.input_enabled=1; frame.buttons=8;
   drive(80); check_press(0,0);
   frame.buttons=0; pd_auto_confirm=1;
   // First join, then alternate both ways without restarting the process.
   for(int round=0;round<5;round++) {
       int target=1+round%2; pd_mode=target;
       drive(30); check_press(0,0);
       drive(1); check_press(0x10,1);
       buttons=4; check_press(4,4); buttons=0;
       now+=200; check_press(0,0);
       pd_follow(NULL); assert(joins==round);
       g_page=&pad; pd_follow(&pad); assert(joins==round);
       g_page=NULL; pd_follow(&pad);
       assert(joins==round+1 && g_joinRoadTrip==(target==2) && g_next==PAGE_JOIN);
       g_next=PAGE_NONE; pd_follow(&pad); assert(joins==round+1);
       pd_arm_confirm(target,pd_relay);
       pd_session_offer(g_reqSeq); drive(40); check_press(0,0); // stale
       assert(!pd_offer);
       pd_session_offer(++g_reqSeq); drive(24); check_press(0,0);
       frame.input_enabled=0; drive(16); check_press(0,0);
       frame.input_enabled=1; drive(1); check_press(0x4000,16);
       now+=200; check_press(0,0);
       pd_session_offer(++g_reqSeq); drive(80); check_press(0,0);
       g_lastMode=target+2;
       // A transient timeout and a stable reply for the same lobby must not rearm.
       pd_mode=0; drive(40); pd_mode=target; drive(40);
       check_press(0,0); pd_follow(&pad); assert(joins==round+1);
   }
   pd_mode=2; g_lastMode=4; drive(40); check_press(0,0); assert(pd_consumed==2);
   g_lastMode=3; pd_mode=1;
   pd_arm_confirm(1,L"other"); assert(!pd_armed);
   pd_auto_confirm=0; pd_arm_confirm(1,pd_relay); assert(!pd_armed);
   pd_auto_confirm=1; g_lastMode=2;
   for (int cancel=0;cancel<5;cancel++) {
       pd_arm_confirm(1,pd_relay); pd_session_offer(++g_reqSeq);
       if (cancel==0) pd_cancel_confirm();
       if (cancel==1) frame.buttons=0x4000;
       if (cancel==2) now+=16000;
       if (cancel==3) pd_mode=2;
       if (cancel==4) frame.buttons=0x2000;
       drive(1); pd_mode=1; frame.buttons=0;
       assert(!pd_armed); check_press(0,0);
   }
   // A missed Start gets exactly one retry. Manual Pause remains available.
   pd_mode=0; drive(1); pd_mode=1; drive(31); check_press(0x10,1);
   drive(90); check_press(0x10,1); drive(90); check_press(0,0);
   pd_follow(&pad); assert(joins==6);
   for (int host=1;host<=2;host++) {
       pd_role=pd_session_role(pd_relay,1,host,0);
       assert(pd_role==host && !pd_activity(-1) && !pd_activity(1) && !pd_activity(2) && !pd_activity(255));
       g_lastMode=2; g_next=PAGE_NONE; pd_consumed=0;
       pd_mode=0; drive(1); pd_mode=pd_activity(0);
       assert(pd_mode==host);
       drive(31); check_press(0x10,1);
       pd_follow(&pad);
       assert(joins==6+host && g_joinRoadTrip==(host==2) && g_next==PAGE_JOIN);
       g_next=PAGE_NONE; pd_follow(&pad);
       assert(joins==6+host && pd_consumed==host);
       pd_arm_confirm(host,pd_relay); pd_session_offer(++g_reqSeq);
       drive(31); check_press(0x4000,16); now+=200; pd_cancel_confirm();
   }
   pd_role=pd_session_role(pd_relay,1,3,0);
   assert(pd_role==3 && !pd_activity(-1) && !pd_activity(1) && !pd_activity(2));
   // The loaded car on the host can precede a usable Pause menu by 12 s.
   pd_consumed=0; pd_mode=0; drive(1);
   pd_mode=pd_activity(0);
   drive(31); check_press(0x10,1);
   drive(90); check_press(0x10,1);
   drive(129); check_press(0,0);
   drive(1); check_press(0x10,1);
   drive(130); check_press(0,0);
   for (int pick=0;pick<=2;pick++) {
       pd_consumed=0; g_next=PAGE_NONE; g_pageKind=PAGE_NONE; g_closeRequested=0;
       int before=joins;
       pd_follow(&pad);
       assert(g_next==PAGE_PD_KIND && pd_consumed==3 && joins==before);
       g_next=PAGE_NONE;
       pd_host_choice(1); assert(joins==before);
       if (!pick) { pd_follow(&pad); assert(g_next==PAGE_NONE && joins==before); continue; }
       g_pageKind=PAGE_PD_KIND;
       pd_host_choice(0); assert(joins==before);
       pd_host_choice(pick); pd_host_choice(pick);
       assert(joins==before+1 && g_joinRequested && g_next==PAGE_JOIN && g_joinRoadTrip==(pick==2));
   }
   puts("Host choice, guest switches, held buttons, Start retry, XInput and DualSense, gated X and cancellation passed.");
}
"""
with tempfile.TemporaryDirectory() as d:
    exe = Path(d)/'guest'
    subprocess.run(['cc','-x','c','-std=c11','-O2','-Wall','-Werror','-o',exe,'-'],input=program,text=True,check=True)
    subprocess.run([exe],check=True)

# Exercise the exact local session-directory response, without booting a game.
import ast, datetime, hashlib, http.server, io, json, threading, uuid
from types import SimpleNamespace
from unittest.mock import Mock

srv = source.parent/'server/fh2srv.py'
tree = ast.parse(srv.read_text())
definitions = {'merge', 'partydeck_offer', 'mpsd_sessions', 'profile', 'Handler'}
tree.body = [node for node in tree.body if getattr(node, 'name', None) in definitions]
DEFAULT_XUID = '17'
MPSD_LOCK = threading.Lock()
MPSD = {}
PREALLOCATE = True
LOCATION, SERVER_ADDRESS, SERVER_HOST = 'local', 'loopback', 'private'
exec(compile(tree, str(srv), 'exec'))
args = SimpleNamespace(captures=False)
lock, seq, LSP, GAMERTAGS = threading.Lock(), [0], {}, {}
REST = [('sessiondirectory.xboxlive.com', '/serviceconfigs/', mpsd_sessions)]
def request(method, name, data):
    handler = object.__new__(Handler)
    body = json.dumps(data).encode()
    handler.command, handler.path = method, '/serviceconfigs/fh2/sessions/'+name
    handler.headers = {'Content-Length':len(body),'Host':'127.0.0.1:5101',
                       'X-Horizon-Host':REST[0][0], 'X-Horizon-Xuid':DEFAULT_XUID}
    handler.rfile, handler.wfile = io.BytesIO(body), io.BytesIO()
    handler.send_response, handler.send_header, handler.end_headers = Mock(), Mock(), Mock()
    handler.handle_any()
    return any(c.args == ('X-PartyDeck-Session','active') for c in handler.send_header.call_args_list)

driver={'members':{'me':{'properties':{'system':{'active':True}}}}}
assert not request('PUT','lobby',driver)
game={'constants':{'custom':{'gameServerPlatform':{'location':LOCATION}}}}
assert not request('PUT','empty',game)
assert request('PUT','first',dict(game,**driver))
assert not request('GET','first',{})
assert not request('PUT','first',{'members':{'me':None}})
assert request('PUT','second',dict(game,**driver))
assert not request('DELETE','second',{})
print('Only allocated game sessions with this player signal an offer.')

# Exercise the packaged traffic manager and the real traffic message types.
import sys
sys.path.insert(0, str(Path('upstream/server').resolve()))
import traffic
from unittest.mock import Mock


def busy_map():
    m = traffic.Manager(Mock())
    for key in ('J1', 'J2'):
        m.join(key)
        m.set_universe(key, 0)
        m.set_position(key, (1., 0., 1.))
        for vid in range(15):
            m.model_loaded(key, vid)
    for vid in range(15):
        key = 'J1' if vid < 14 else 'J2'
        p = m.players[key]
        p.granted.add(vid)
        m.reserved[vid] = key
        assert m.spawned(key, vid, vid, None, 0)
        m.car_position(key, vid, (2., 0., 1.))
        if vid < 12:
            m.hold(m.players['J2'], m.cars[vid])
    # A map jump retires vehicles before the second copy is ready.
    for vid in range(12):
        m.despawn('J1', vid, 100000)
    for vid in range(8):
        m.removed('J1', vid)
    return m


m = busy_map()
end = 100000 + traffic.ORPHAN_GRACE_MS
m.tick(100000)
assert len(m.cars) == 15 and sum(c.owner is None for c in m.cars.values()) == 12
assert all(m.cars[v].holders == ['J2'] for v in range(12))
assert not m.players['J2'].settled()
m.out.reset_mock()
m.tick(end - 1)
m.out.remove.assert_not_called()
m.tick(end)
assert m.retired == 12 and set(m.cars) == {12, 13, 14}
assert m.out.remove.call_count == 12
assert m.players['J2'].removing == set(range(12))
assert [m.cars[n].owner for n in (12, 13, 14)] == ['J1', 'J1', 'J2']
# Retired ids are not reused until the client acknowledges their removal.
for vid in list(m.players['J2'].held):
    m.can_take('J2', vid)
assert m.players['J2'].settled()
m.request('J2', 1)
m.tick(end + 200)
assert m.players['J2'].granted == {15}
m.removed('J2', 0)
m.withdraw('J2')
m.request('J2', 1)
m.tick(end + 400)
assert m.players['J2'].granted == {0}
# A late acknowledgement for one car is enough to get an owner again,
# even if the player is still waiting for the rest.
m = busy_map()
m.tick(100000)
m.can_take('J2', 1)
m.tick(end)
assert m.cars[1].owner == 'J2' and m.reassigned == 1 and m.retired == 11
m.out.take.assert_any_call('J2', 1)
m.tick(end + 60000)
assert m.cars[1].owner == 'J2' and m.retired == 11
m.leave('J2')
m.leave('J1')
assert not m.cars and not m.players and not m.reserved
print('Traffic: late handover, 12 stalled cars, active owners and removal acknowledgements passed.')
