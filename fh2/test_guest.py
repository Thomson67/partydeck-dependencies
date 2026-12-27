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
static void exit_reply(int busy, DWORD ticket) {
    char msg[10] = "PDR2!";
    msg[5] = busy; memcpy(msg+6,&ticket,4);
    DWORD session=0;
    int mode=pd_exit_reply(msg,10,&session);
    pd_mode=pd_host_reply(mode,session);
}
int main(void){
   o_XInputGetState=real_pad; pd_read_pad=real_read;
   // The road heartbeat works with a manual host too. No car callbacks,
   // loss of driving input or a missing car must all stop the heartbeat.
   pd_split=1; pd_road_traffic=pd_split; now=100;
   assert(!pd_is_driving(now));
   drive(1); assert(pd_is_driving(now) && !pd_is_driving(now+400));
   frame.input_enabled=0; drive(1); assert(!pd_is_driving(now));
   frame.input_enabled=1; frame.car=NULL; drive(1); assert(!pd_is_driving(now));
   frame.car=&pad; now=0xfffffff0; drive(1);
   assert(pd_is_driving(now) && !pd_is_driving(now+400));
   pd_road_traffic=0; pd_split=0;
   // Same activity after both peers left. Neither missing packets nor an
   // isolated new reply nor a guest leaving alone should cause a rejoin.
   pd_role=-1; pd_consumed=1;
   assert(!pd_host_reply(1,1) && pd_host_reply(1,1)==1);
   assert(!pd_host_reply(0,0) && !pd_host_reply(1,1) && pd_host_reply(1,1)==1);
   assert(!pd_host_reply(1,2) && !pd_host_reply(0,0) && pd_consumed==1);
   assert(!pd_host_reply(1,2) && pd_host_reply(1,2)==1 && !pd_consumed);
   pd_consumed=1; assert(pd_host_reply(1,2)==1 && pd_consumed==1);
   pd_role=0; pd_consumed=0;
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
   // Split host. No XInput or Sony callback after the first press.
   pd_split=1; pd_consumed=0; pd_mode=0; g_next=PAGE_NONE;
   g_pageKind=PAGE_NONE; g_closeRequested=0; g_lastMode=1; drive(1);
   pd_mode=3; drive(62); assert(!pd_press());
   g_lastMode=2; drive(31); assert(pd_press()==0x10);
   drive(8); assert(!pd_press() && InterlockedExchange(&pd_try_wgi,0));
   pd_wine_pad=real_read;
   PdReading reading = {0};
   drive(82); assert(pd_press()==0x10);
   buttons=4;
   assert(pd_wgi_reading(&pad,&reading)==S_OK && reading.buttons==4 && !pd_start_seen);
   buttons=0;
   assert(pd_wgi_reading(&pad,&reading)==S_OK && reading.buttons==1 && pd_start_seen);
   assert(reading.timestamp==789 && reading.axes[1]==0.75);
   drive(8); assert(!pd_try_wgi);
   assert(pd_wgi_reading(&pad,&reading)==S_OK && !reading.buttons);
   drive(122); assert(pd_press()==0x10);
   drive(170); assert(pd_press()==0x10);
   drive(170); assert(pd_press()==0x10);
   drive(170); assert(!pd_press());
   pd_follow(&pad); assert(pd_consumed==3 && g_next==PAGE_PD_KIND);
   g_next=PAGE_NONE; drive(1);
   // A busy host, no race, a lost reply and a single observation must
   // never reopen the prompt. After two replies wait for offline controls.
   DWORD empty=0;
   assert(!pd_exit_reply("PDS2!\0\1\0\0\0",10,&empty));
   assert(!pd_exit_reply("PDR2!",5,&empty) && !pd_exit_reply(NULL,-1,&empty));
   exit_reply(1,1); exit_reply(1,1); exit_reply(0,0); exit_reply(0,0);
   exit_reply(0,1); exit_reply(0,0); exit_reply(0,1);
   assert(pd_consumed==3 && !pd_pending());
   exit_reply(0,1); assert(!pd_consumed && pd_pending()==3);
   g_lastMode=3; drive(80); pd_follow(&pad);
   assert(!pd_press() && !pd_consumed && g_next==PAGE_NONE);
   g_lastMode=2; frame.input_enabled=0; drive(40); assert(!pd_press());
   frame.input_enabled=1; drive(31); assert(pd_press()==0x10);
   pd_follow(&pad); assert(g_next==PAGE_PD_KIND && !pd_press());
   // Back cancels the offer. A second race can offer another one, even
   // for the same activity, including if the user already opened Pause.
   g_next=PAGE_NONE; exit_reply(0,1); exit_reply(0,1); drive(80); pd_follow(&pad);
   assert(!pd_press() && g_next==PAGE_NONE && pd_consumed==3);
   exit_reply(0,2); exit_reply(0,2); pd_follow(&pad);
   assert(g_next==PAGE_PD_KIND && pd_consumed==3);
   exit_reply(0,1); exit_reply(0,1); assert(pd_consumed==3 && pd_race_exit==2);
   pd_split=0; pd_host_reply(3,3); pd_host_reply(3,3); assert(pd_consumed==3);
   puts("Host choice, guest switches, Start retry, XInput, DualSense, WGI, gated X and race exit passed.");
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

# Simulate the private UDP hub and the two real traffic worlds. The signal
# port is separate from the game's port, but its source IP is the same.
from unittest.mock import patch
import threading
import relay

def road_test():
    sock = Mock()
    free = relay.Relay(None, threading.Lock(), sock, leader_xuid=11, traffic_models=[42])
    trip = relay.Relay(None, threading.Lock(), sock, 'roadtrip', traffic_models=[42])
    hub = relay.Hub(sock, {'freeroam':free, 'roadtrip':trip})
    free.send_all = Mock()
    free.log = Mock()
    w = free.traffic
    m = w.manager
    w.road_only = True
    def add(i):
        p = relay.Peer(('::ffff:192.168.247.'+str(i),5100,0,0), i-10, next(free.joins))
        p.user, p.synced, p.pos = i, True, (5.,0.,5.)
        free.peers[p.addr] = p
        w.join(p)
        w.on_message(p, traffic.S_CAR_MODEL_LOADED, 0, 42, 0, 0, 0, 1)
        return p
    a,b = add(11),add(12)
    def beat(p,active=True):
        addr = (p.addr[0],49522,0,0)
        sock.recvfrom.side_effect = [(b'PDT2'+bytes([active]),addr), StopIteration]
        try: hub.run()
        except StopIteration: pass
    with patch.object(traffic.time,'monotonic') as clock:
        def drive(start, n, players=(a,b)):
            for k in range(n):
                clock.return_value = start + k*.25
                for peer in players: beat(peer)
                w.tick()
        drive(100, 8)
        assert all(pl.universe == -1 for pl in m.players.values())
        drive(102, 1)
        assert all(pl.universe == 0 for pl in m.players.values())
        assert w.counters[traffic.C_TRAFFIC_LIMIT] == 4 and w.counters[traffic.C_INITIAL_JOIN_COMPLETE] == 2
        w.on_message(a,traffic.S_REQUEST_TRAFFIC,1,250,0,0,0,2)
        drive(102.25, 1)
        assert m.players[a].granted == {0}
        w.on_message(a,traffic.S_TRAFFIC_SPAWNED,0,42,0,0,0,3)
        m.car_position(a,0,(5.,0.,5.))
        drive(102.50, 1)
        assert m.players[b].held == {0}
        m.can_take(b,0)
        # Loading one player removes that copy, not the other driver's car.
        beat(a,False)
        assert m.players[a].removing == {0} and not m.players[a].held
        assert m.cars[0].owner == b and m.players[b].universe == 0
        assert w.counters[traffic.C_REMOVE_TRAFFIC] == 1
        w.on_message(a,traffic.S_REQUEST_TRAFFIC,2,250,0,0,0,4)
        assert not m.players[a].granted and not any(m.requests.values())
        drive(102.75,10)
        assert m.players[a].universe == 0 and not m.players[a].held
        w.on_message(a,traffic.S_TRAFFIC_REMOVED,0,250,0,0,0,5)
        drive(105.25,1)
        assert m.players[a].held == {0}
        # No more callbacks during a stopped simulation. Short losses are ignored.
        drive(105.50,3,(b,))
        assert m.players[a].universe == 0
        drive(106.25,2,(b,))
        assert m.players[a].universe == -1 and m.players[b].universe == 0
        # Race start with a pending grant, then the starting grid and the race.
        w.on_message(b,traffic.S_REQUEST_TRAFFIC,1,250,0,0,0,2)
        drive(106.75,1,(b,))
        assert m.players[b].granted
        b.ready,free.event_state = True,'countdown'
        drive(107,1)
        assert not m.players[b].granted and not m.cars and not m.reserved
        assert w.counters[traffic.C_SPAWN_CANCELED] == 1
        free.participants = [a,b]
        for i,state in enumerate(('loading','grid','starting','racing')):
            free.event_state = state
            drive(107.25+i*3,12)
            assert all(pl.universe == -1 for pl in m.players.values())
        free.event_state,free.participants = None,[]
        drive(119.25,9)
        assert all(pl.universe == 0 for pl in m.players.values())
        b.pos = (505., 0., 5.)
        drive(121.50, 1)
        assert m.players[b].universe == -1 and m.players[a].universe == 0
        drive(121.75,9)
        assert m.players[b].universe == 0
        # New area, disconnect, late status messages, and a new connection.
        w.join(a,True)
        assert m.players[a].universe == -1
        w.leave(a)
        beat(a)
        assert a not in w.state
        del free.peers[a.addr]
        new = add(11)
        assert new.joined != a.joined and m.players[new].universe == -1
        trip.rt.state = relay.roadtrip.DRIVE
        new.rt_pstate = relay.roadtrip.DRIVE
        assert not trip.traffic.host.in_event(new)
        new.rt_pstate = relay.roadtrip.ARRIVED
        assert trip.traffic.host.in_event(new)
        # Ordinary mode ignores the extra signals.
        w.road_only = False
        beat(b,False)
        assert m.players[b].universe == 0

road_test()
print('Road-only traffic: load, driving, handover, race, resume and reconnect passed.')


def race_recovery():
    """Both players idled out 50 seconds into a race, P2 first."""
    import nerd
    sock = Mock()
    free = relay.Relay(None, threading.Lock(), sock, leader_xuid=11)
    trip = relay.Relay(None, threading.Lock(), sock, 'roadtrip')
    hub = relay.Hub(sock, {'freeroam': free, 'roadtrip': trip})
    free.log = trip.log = Mock()
    def seat(i):
        return (f'::ffff:192.168.247.{i}',5100,0,0)
    def poll(request=b'PDR2?', seat_no=11):
        addr = (seat(seat_no)[0],42317,0,0)
        sock.sendto.reset_mock()
        sock.recvfrom.side_effect = [(request,addr), StopIteration]
        try: hub.run()
        except StopIteration: pass
        if not sock.sendto.called:
            return None
        assert sock.sendto.call_count == 1
        data, target = sock.sendto.call_args.args
        assert target == addr
        return data
    def connect(i, lobby=2):
        oc = nerd.BitWriter().bits(0,7).string('6CC152FD').string('Flagship').bits(0,2).bits(i,64)
        packet = nerd.packet(oc.bits(lobby,32).bits(0,32).bits(7,32),pid=0)
        world = hub.route(packet, seat(i))
        world.handle(packet,seat(i))
        world.handle(nerd.packet(nerd.open_response(0,6,1,7),pid=1),seat(i))
        p = world.peers[seat(i)]
        assert p.synced and p.user == i and not p.bad
        return p
    def close(world, p):
        packet = nerd.packet(nerd.BitWriter().bits(2,7).bits(5,3).bits(0,32).bits(1,32))
        world.handle(packet,p.addr)
        assert p.addr not in world.peers
    def status(busy=0,n=0):
        return b'PDR2!' + bytes([busy]) + n.to_bytes(4,'little')
    assert poll()==status() and poll(seat_no=12) is None
    p1,p2 = connect(11),connect(12)
    first = poll(b'PDS2?',12)
    assert first==b'PDS2!\x01\x01\0\0\0'
    free.participants, free.event_state = [p1,p2],'racing'
    close(free,p2)
    assert poll()==status(1) and not hub.race_exit
    close(free,p1)
    free.event_tick()
    assert free.event_state is None and poll()==poll()==status(0,1)
    assert poll(b'PDS2?',12)==b'PDS2!'+bytes(5)
    p1 = connect(11)
    assert poll()==status(1) and not hub.race_exit
    assert poll(b'PDS2?',12) != first
    close(free,p1)
    assert poll()==status()
    # Leaving a completed event, losing packets, or moving to a Road Trip
    # are not reasons to ask P1 to host again.
    p1=connect(11)
    free.participants,free.event_state=[p1],'racing'
    p1.finished=True
    close(free,p1)
    assert poll()==status()
    p1=connect(11)
    free.participants=[p1]
    free.drop(p1,'quiet for 15 s')
    assert poll()==status()
    free.participants=[connect(11)]
    p1=connect(11,1)
    assert not hub.race_exit and poll()==status(1)
    trip.participants,trip.event_state=[p1],'racing'
    close(trip,p1)
    assert poll()==status(0,2)
    print('Split host race exit, same-mode reconnect, normal exit, timeout and Road Trip passed.')


race_recovery()


def race_rivals():
    """Private relay only. Simulate a clean finish, two rematches and a disconnect."""
    import sqlite3, struct, random, math
    import pd_routes
    import pd_rivals as ai
    import gameopts, drivatars, nerd
    random.seed(1313)
    with tempfile.TemporaryDirectory() as d:
        db = str(Path(d)/'game.slt')
        c = sqlite3.connect(db)
        c.executescript('''
            CREATE TABLE Data_Car(Id,MediaName,ClassID,PerformanceIndex,ContentId);
            INSERT INTO Data_Car VALUES (1,'A',4,.82,0),(2,'B',4,.85,0),(3,'C',3,.75,0),
                (4,'OtherDivision',4,.82,0),(5,'DLC',4,.84,3),(6,'NUL_empty',4,.84,0),
                (7,'AboveRule',4,.89,0);
            CREATE TABLE Data_Car_Buckets(CarId,CarBucket);
            INSERT INTO Data_Car_Buckets VALUES (1,9),(2,9),(3,9),(4,7),(5,9),(6,9),(7,9);
        ''')
        c.close()
        profiles = [dict(GamerTag=f'P{i}', UserSkillLevel=i,
                         UserInfo=dict(base=dict(temperament=i, pace=i),timeRatioMean=20-i)) for i in range(16)]
        with patch.object(relay, '__file__', str(Path(d)/'relay.py')):
            w = relay.Relay(None, threading.Lock(), Mock(), leader_xuid=101)
            control = Path(d)/'partydeck-rivals.txt'
            for setting in ('off','???'):
                control.write_text(setting)
                relay.private_rivals((w,), db, profiles)
                assert w.rivals is None
            for setting, mode in [('expert', 'random'), ('expert last', 'last'),
                                  ('expert unknown', 'random'), ('expert random', 'random')]:
                control.write_text(setting)
                relay.private_rivals((w,), db, profiles)
                assert w.rivals.pace == ai.PACE['expert'] and w.rivals.grid_mode == mode
    assert w.rivals.styles['P1'][0] < w.rivals.styles['P9'][0]
    assert len(set(ai.PACE.values())) == 8
    sent = []
    w.log = Mock()
    w.send_all = lambda peer, msgs, sequenced=True: sent.extend((peer, m, sequenced) for m in msgs if not peer.is_bot)
    clock = 1234567
    w.now = lambda:clock
    w.leader = 1

    def human():
        idx = w.free.pop(0)
        p = relay.Peer(('127.0.0.'+str(idx),5100), idx, next(w.joins))
        p.user, p.synced, p.finalised, p.ready = 100+idx, True, True, True
        p.car_id, p.player_id, p.console_id = 1, 0, 0
        # Both consoles have already received each other's PlayerData.
        for q in w.peers.values():
            q.out_seq[idx,1,p.player_id] = 0
            p.out_seq[q.index,1,q.player_id] = 0
        w.peers[p.addr] = p
        w.names[str(p.user)] = f'J{idx}'
        pd = nerd.BitWriter().bits(3,8).bits(1,5).bits(65,16).bits(4,8).bits(p.user,64)
        pd.bits(5,8).bits(1,1).bits(81,8).bits(4,32).bits(82,8).bits(drivatars._f32_bits(.82),32)
        pd.bits(103,8).bits(1,32).bits(144,8).bits(0,1)
        for router, ident, payload in ((1,0,pd),(2,1,nerd.BitWriter().bits(0,37)),(3,0,nerd.bool_var(1,True))):
            w.history.append((idx,7,dict(router=router,id=ident,payload=payload,seq=0)))
        return p

    def options(track=856):
        size,bits=gameopts.encode({3:(4,0),4:(32,track),30:(8,4),31:(16,810),32:(16,870),419:(32,1)})
        w.lobby_log[6,0] = [nerd.BitWriter().bits(bits,size)]

    def team_option(n):
        size,bits = gameopts.encode({428:(2,n),429:(3,1)})
        w.lobby_log[6,0].append(nerd.BitWriter().bits(bits,size))

    def read_teams(messages):
        values = {}
        for to, m, sequenced in messages:
            if m.val&127 != 8:
                continue
            o = nerd.read_object(nerd.BitReader(m.buf,7),8)
            data = o['payload']
            if o['router'] != 1 or data.pos != 9 or data.val&255 != 90:
                continue
            assert sequenced and o['b'] and o['id'] == 0
            if o['a']:
                owner = to.index
            else:
                assert 1 <= o['peer'] <= 11
                owner = 12 if o['peer']==to.index else o['peer']
            values.setdefault(to.index,{})[owner] = data.val>>8
        return values

    def check_teams(messages):
        expected = {p.index:p.race_team for p in w.participants}
        people = [p for p in w.participants if not p.is_bot]
        assert w.team_race and abs(len(expected) - 2*sum(expected.values())) <= 1
        assert read_teams(messages) == {p.index:expected for p in people}
        if p1 in people and p2 in people:
            assert (p1.race_team == p2.race_team) == (len(expected)>2)
        if len(people)==2 and len(w.bots)==10:
            assert sum(b.race_team == p1.race_team for b in w.bots) == 4

    def countdown():
        for p in w.peers.values():
            p.ready = True
        w.event_state, w.event_due = 'countdown', 0
        w.event_tick()
        assert w.event_state == 'loading'

    def grid():
        nonlocal clock
        racers = [p for p in w.participants if not p.is_bot]
        for p in racers:
            p.console_vars[nerd.CONSOLE_HAS_LOADED_CARS] = 1
        start = len(sent)
        expected = list(w.participants)
        shuffled = bool(w.bots) and w.rivals.grid_mode == 'random'
        if shuffled:
            expected = expected[4:] + expected[:4]
        elif w.bots:
            expected = w.bots + [p for p in racers if p is not p1] + [p1]
        def rotate(cars):
            cars[:] = cars[4:] + cars[:4]
        with patch.object(ai.random, 'shuffle', side_effect=rotate) as shuffle:
            w.event_tick()
            assert shuffle.call_count == int(shuffled)
        assert w.event_state == 'grid'
        if w.team_race:
            check_teams(sent[start:])
        # Decode the physical grid on each console, including the remote
        # slot that maps to a different handle for each human.
        grids = [(p,m) for p,m,_ in sent[start:] if m.val&127 == nerd.MSG_STARTING_GRID]
        assert [p for p,_ in grids] == racers
        for p,m in grids:
            reader = nerd.BitReader(m.buf,7)
            nerd.read_handle(reader,2)
            handles = [nerd.read_handle(reader,7) for _ in range(reader.bits(4))]
            order = [p.index if not h['b'] else 12 if h['peer']==p.index else h['peer'] for h in handles]
            assert order == [a.index for a in expected]
        for d in w.rivals.drivers:
            slot = expected.index(d.bot)
            assert d.slot == getattr(d.line,'grid',{}).get(slot)
            assert d.s == (d.slot[0] if d.slot else -6.5*(slot//2))
            assert d.lane == (d.slot[1] if d.slot else (-1 if slot%2 else 1)*1.35)
        for p in racers:
            p.console_vars[nerd.CONSOLE_RENDER_READY] = 1
        w.event_tick()
        assert w.event_state == 'starting'
        assert w.event_start == clock + w.EVENT_START_DELAY_MS
        clock = w.event_start
        w.event_tick()
        assert w.event_state == 'racing'
        assert w.rivals.go_at == clock + 4500
        assert w.rivals.last is None

    def lights():
        nonlocal clock
        before = [(d.s, d.lane, d.v, d.next_score) for d in w.rivals.drivers]
        assert before
        n = len(sent)
        for ms in (0, 1000, 2000, 3000, 3500, 4000, 4499, 4500):
            clock = w.event_start + ms
            w.rivals.tick(w, relay.wire_index)
            assert w.rivals.last is None and len(sent)==n
            assert before == [(d.s, d.lane, d.v, d.next_score) for d in w.rivals.drivers]
        # No human input and no accumulated motion from the countdown.
        clock += 20
        w.rivals.tick(w, relay.wire_index)
        assert len(sent)>n
        assert all(0 < d.v < .4 and 0 < d.s-old[0] < .01
                   for d,old in zip(w.rivals.drivers,before))

    def route(segments, points):
        payload = struct.pack('<QQIIiI',0,0,len(segments),len(points),-1,0)
        for start,count,links,flags in segments:
            payload += struct.pack('<4qIII4x',start,*(links+[-1]*(3-len(links))),count,len(links),flags)
        for x,z,sx,sz in points:
            payload += struct.pack('<8f8h',x,5.,z,0,sx,0,sz,0,-16000,16000,8200,0,0,0,32767,-32767)
        head = struct.pack('<4sIII',b'FTWO',3,0,len(payload))
        return head+payload+head

    p1,p2 = human(),human()
    # Synthetic race with a fork. The first link goes down a side branch.
    segments = [(0,40,[2,1],1),(40,60,[],1),(100,4,[1],2)]
    pts = [(i*2,0,0,4) for i in range(100)]+[(80+i,4,0,4) for i in range(4)]
    sprint = route(segments,pts)
    circle = route([(0,100,[0],1)],[(32*math.cos(v),32*math.sin(v),-5*math.cos(v),-5*math.sin(v))
                    for v in [2*math.pi*i/100 for i in range(100)]])
    loop = pd_routes.RouteLine(circle,False,3,1,4,.82)
    assert loop.loop and 196 < loop.lap < 198 and loop.length == 3*loop.lap
    assert math.dist(loop.location(6.,0.)[0],loop.location(6.+loop.lap,0.)[0])<.001
    assert loop.location(10.,0.)[0][2]>0 and pd_routes.RouteLine(circle,True,2,1,4,.82).location(10.,0.)[0][2]<0
    assert max(loop.speed)<30
    for bad in (b'',sprint[:-1],b'BAD!'+sprint[4:],route([(0,100,[3],1)],pts),
                route([(0,10,[1],1),(10,90,[1],1)],pts),route([(0,300,[],1)],pts),
                route(segments,[(math.nan,0,0,4)]+pts[1:]),route([(0,100,[0],1)],pts)):
        try:
            pd_routes.RouteLine(bad,False,1,1,4,.82)
        except ValueError:
            pass
        else:
            raise AssertionError('malformed OWT accepted')
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)/'media'
        path = folder/'Openworld'/'anthem'/'aitracks'/'route414.owt'
        path.parent.mkdir(parents=True)
        path.write_bytes(sprint)
        game = folder/'stripped'/'gamedbRC.slt'
        game.parent.mkdir()
        c = sqlite3.connect(game)
        c.executescript("""
            CREATE TABLE Tracks(Id,Route,MediaName,IsReverse);
            INSERT INTO Tracks VALUES (859,414,'Anthem',0),(860,415,'Anthem',0),(865,486,'..',0);
        """)
        c.close()
        w.rivals.db = str(game)
        options(859)
        team_option(2)
        # One normal free roam car update before the grid. No race samples.
        body = nerd.BitWriter().bits((3000<<96) | (12345<<192) | (1<<395),nerd.CAR_BODY_BITS)
        w.handle(nerd.packet(nerd.car_msg(1,body)),p1.addr)
        assert w.rivals.poses.by_heading
        countdown()
        check_teams(sent)
        assert not w.rivals.lines and not w.rivals.traces
        assert len(w.bots)==10 and len(w.participants)==12, w.log.call_args_list[-6:]
        line=w.rivals.drivers[0].line
        assert not line.loop and len(line.points)==100 and line.length==198
        assert line.location(0.,0.)[0][2] > 0 and line.speed[10]>max(loop.speed)
        assert all(b.car in (1,2) for b in w.bots)
        grid()
        sent.clear()
        lights()
        for i in range(1,501):
            clock = w.rivals.go_at+i*50
            w.rivals.tick(w, relay.wire_index)
        assert all(b.finished for b in w.bots) and not p1.finished and not p2.finished
        for to in [p1,p2]:
            counts = {44:0,45:0}
            moved=False
            for peer,m,seq in sent:
                if peer!=to: continue
                msg=m.val&127
                reader=nerd.BitReader(m.buf,7)
                if msg==15:
                    h,b = nerd.read_car(reader)
                    x = drivatars._f32(b.val)
                    if 5 < x < 170:
                        assert (b.val>>395)&31 == 1 and (b.val>>192)&65535 == 12345
                        assert 0 < (b.val>>96)&65535 < 32768 and h['id']==1
                        moved=True
                elif msg in (43,44,45):
                    fields=nerd.read_fields(reader,nerd.MSG_FORMATS[msg])
                    assert fields[0][2]['id']==0 and fields[0][2]['peer'] in range(1,12)
                    if msg==43: assert 0<=drivatars._f32(fields[1][2])<=1
                    else:
                        assert seq
                        counts[msg]+=1
            assert counts=={44:10,45:10} and moved
        w.event_reset('first race using OWT')
        assert len(w.names)==2 and not w.bots
        sent.clear()
        # A player leaves between selection and the grid. Rebalance the
        # loaded cars and keep the non-racing client out of the team update.
        countdown()
        check_teams(sent)
        w.on_ready_request(p2, [('h',7,{}),('u',1,0)])
        assert w.participants == [p1]+w.bots
        sent.clear()
        grid()
        w.event_reset('P2 withdrew while loading')
        sent.clear()
        # P2 ignores the invite. Its live handles must stay available.
        p1.ready, p2.ready = True, False
        p2.console_vars.clear()
        w.on_request_race(p1)
        clock = w.event_due-1
        w.event_tick()
        assert w.event_state=='countdown' and not w.bots
        clock += 1
        w.event_tick()
        assert w.event_state=='loading' and w.participants == [p1]+w.bots
        check_teams(sent)
        assert len(w.bots)==10 and {b.index for b in w.bots}==set(range(3,13))
        assert not any(k[0]>=3 for k in p2.out_seq)
        w.rivals.grid_mode = 'last'
        grid()
        assert not p2.ready and not p2.console_vars
        grids = [(p,m) for p,m,_ in sent if m.val&127==nerd.MSG_STARTING_GRID]
        assert len(grids)==1 and grids[0][0] is p1
        reader=nerd.BitReader(grids[0][1].buf,7)
        nerd.read_handle(reader,2)
        assert reader.bits(4)==11
        assert {nerd.read_handle(reader,7)['peer'] for _ in range(10)} == set(range(1,12))-{p2.index}
        assert not nerd.read_handle(reader,7)['b']
        lights()
        for i in range(1,501):
            clock = w.rivals.go_at+i*50
            w.rivals.tick(w, relay.wire_index)
        assert sum(1 for p,m,_ in sent if p is p1 and m.val&127==45)==10
        assert not any(p is p2 and m.val&127 in (7,15,39,40,43,44,45) for p,m,_ in sent)
        # A reconnected console receives the human world without the AI field.
        w.drop(p2,'closed')
        p2 = human()
        p2.ready = False
        with patch.object(w,'send'):
            w.on_synced(p2)
        assert (p1.index,1,p1.player_id) in p2.out_seq
        assert not any(k[0] in range(3,13) for k in p2.out_seq)
        w.on_final_score(p1)
        clock += w.EVENT_END_DELAY_MS
        w.event_tick()
        assert w.event_state is None and not w.bots and w.rivals.go_at is None
        assert w.free==list(range(3,12)) and w.peers[p2.addr] is p2 and p2.synced
        assert len(w.history)==6
        sent.clear()
        w.drop(p2,'closed')
        countdown()
        assert len(w.bots)==11 and w.participants==[p1]+w.bots
        assert {relay.wire_index(p1,b.index) for b in w.bots}==set(range(1,12))
        grid()
        lights()
        w.event_reset('P1 alone in private relay')
        assert w.free==list(range(2,12)) and len(w.history)==3
        p2=human()
        assert p2.index==2
        sent.clear()
        print('Private starts: P1 + 10 with P2 outside the race, P1 + 11 alone, 3-2-1 and cleanup passed.')
        path.write_bytes(circle)
        nt = folder/'Tracks'/'Anthem'/'trackroutes'/'Route414.nt'
        nt.parent.mkdir(parents=True)
        # Circuit seam at an arbitrary point. The finish is a quarter
        # of the way around, driven in the opposite direction.
        def marker(name,x,z):
            return (f'<Locator Version="2"><Name value="{name}"/>'
                    f'<SceneTransform value._31="1" value._32="0" value._33="0" '
                    f'value._41="{x}" value._42="5" value._43="{z}" /></Locator>')
        nt.write_text('<TrackLocators>'+marker('finish_line',0,32)
                      +marker('start_location_002',-15,30)+'</TrackLocators>')
        options(859)
        n,bits = gameopts.encode({419:(32,2)})
        w.lobby_log[6,0].append(nerd.BitWriter().bits(bits,n))
        countdown()
        assert len(w.bots)==10
        grid()
        racer = w.rivals.drivers[2]
        assert math.dist(racer.position(racer.s,racer.lane)[0],(-15,5,30)) < .001
        assert racer.line.location(5,0)[0][0]>0
        assert math.dist(racer.line.location(0,0)[0],(0,5,32)) < 1.
        assert math.dist(racer.line.location(-.01,0)[0],racer.line.location(.01,0)[0]) < .03
        for i in range(1,651):
            clock=w.rivals.go_at+i*100
            w.rivals.tick(w, relay.wire_index)
        assert all(b.finished for b in w.bots)
        assert all(driver.laps==2 for driver in w.rivals.drivers)
        assert sum(1 for peer,m,seq in sent if m.val&127==44 and seq)==40
        w.event_reset('two laps')
        nt.write_text('<invalid')
        assert pd_routes.route_file(str(game),859)[3]=={}
        path.write_bytes(sprint[:-2])
        for track in (859,860,865):
            options(track)
            countdown()
            assert not w.bots and len(w.rivals.traces)==2
            w.event_reset('unavailable OWT')
        sent.clear()
    print('Local OWT: track lookup, main fork, reverse, NT grid and finish, private 2+10 from first grid, movement, two laps and fallback passed.')
    options()
    countdown()
    assert not w.bots and w.rivals.key[1] == 856
    grid()
    h = ('h',7,dict(a=0,b=0,id=1))
    def score(msg, fields):
        w.handle(nerd.packet(nerd.write_fields(msg,[h]+fields)),p1.addr)
    w.handle(nerd.packet(nerd.car_msg(1,body)),p1.addr)
    assert not w.rivals.traces[p1].points
    for i in range(101):
        clock = w.rivals.go_at+i*100
        body = nerd.BitWriter().bits(drivatars._f32_bits(i*2.),nerd.CAR_BODY_BITS)
        w.handle(nerd.packet(nerd.car_msg(1,body)),p1.addr)
        if i%10==0:
            score(43,[('u',32,drivatars._f32_bits(i/100)),('u',1,0)])
    times = [('blob',None,struct.pack('<d',10.))]
    score(44, times*3+[('u',32,1),('u',1,0),('u',1,0)])
    score(45, times*5+[('u',32,1),('u',24,0),('u',3,0)])
    assert p1.finished and len(w.rivals.lines)==1, w.log.call_args_list[-4:]
    w.event_reset('test rematch')
    options(865)
    countdown()
    assert not w.bots
    w.event_reset('different course')
    options()
    countdown()
    assert len(w.bots)==10 and len(w.participants)==12, w.log.call_args_list[-6:]
    assert sorted(b.car for b in w.bots)==[1]*5+[2]*5
    assert not w.free and len(w.names)==12 and len(w.peers)==2
    for p,msg,_ in sent:
        if msg.val & 127 != 7:
            continue
        o = nerd.read_object(nerd.BitReader(msg.buf,7),7)
        assert 1 <= o['peer'] <= 11
        if o['router']==1:
            assert nerd.read_player_name(o['payload'])[0].startswith('P')
            assert drivatars.player_model(o['payload']) in (1,2)
            assert drivatars.player_class(o['payload'])==4
    sent.clear()
    grid()
    grids = [(p,m) for p,m,_ in sent if m.val&127==nerd.MSG_STARTING_GRID]
    assert len(grids)==2
    for p,m in grids:
        reader=nerd.BitReader(m.buf,7)
        nerd.read_handle(reader,2)
        assert reader.bits(4)==12
        handles=[nerd.read_handle(reader,7) for _ in range(12)]
        assert sorted(h['peer'] for h in handles if h['b'])==list(range(1,12))
        assert not handles[-p.index]['b']
    sent.clear()
    # No human movement packets during the rematch.
    lights()
    for i in range(1,501):
        clock = w.rivals.go_at+i*50
        w.rivals.tick(w, relay.wire_index)
    assert all(b.finished for b in w.bots) and not p1.finished and not p2.finished
    assert len(set(d.factor for d in w.rivals.drivers))>4
    for p in (p1,p2):
        ends = []
        for to,m,seq in sent:
            if to is not p: continue
            msg=m.val&127
            r=nerd.BitReader(m.buf,7)
            if msg==15:
                handle,prediction = nerd.read_car(r)
                assert 1<=handle['peer']<=11 and not seq
            elif msg==45:
                fields=nerd.read_fields(r,nerd.MSG_FORMATS[45])
                assert 1<=fields[0][2]['peer']<=11 and seq
                ends.append(struct.unpack('<d',fields[1][2])[0])
        assert len(ends)==10 and len(set(ends))>2
    w.on_final_score(p1)
    assert w.event_due == clock+w.EVENT_FINISH_WINDOW_MS
    w.on_final_score(p2)
    clock += w.EVENT_END_DELAY_MS
    w.event_tick()
    assert not w.bots and not w.rivals.drivers and w.free==list(range(3,12)) and len(w.names)==2
    assert len(w.history)==6
    for _ in range(6): human()
    sent.clear()
    team_option(2)
    countdown()
    assert len(w.bots)==4
    check_teams(sent)
    grid()
    w.event_reset('team race over')
    # An individual rematch clears the old blue team for both the
    # owners and their opponents, even when AI has been switched off.
    w.rivals = None
    team_option(0)
    blue = {p.index:0 for p in w.peers.values() if p.race_team}
    sent.clear()
    countdown()
    assert not w.team_race and blue
    assert read_teams(sent) == {p.index:blue for p in w.peers.values()}
    w.event_reset('individual race over')
    # Ignore an apparent team choice on another lobby object.
    w.lobby_log[6,2] = w.lobby_log[6,0][-2:-1]
    sent.clear()
    countdown()
    assert not w.team_race and not read_teams(sent)
    w.event_reset('unrelated options')
    # Two entrants without AI need one opponent each.
    for p in list(w.peers.values())[2:]:
        w.drop(p,'closed')
    team_option(2)
    sent.clear()
    countdown()
    check_teams(sent)
    print('Team races: two humans together, 6v6, 6v5, 8 humans and 4 AI, individual reset and 1v1 passed.')
    for p in list(w.peers.values()): w.drop(p,'closed')
    w.event_tick()
    assert not w.bots and w.event_state is None and w.free==list(range(1,12))
    assert not w.history
    print('Private rivals: profiles, car filters, clean finish, isolated tracks, 2+10 / 8+4, scoring and cleanup passed.')


race_rivals()
