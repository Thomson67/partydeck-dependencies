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
static void *g_page = 0;
enum {PAGE_NONE, PAGE_JOIN, PAGE_PD_KIND};
static int g_pageKind, g_closeRequested, g_joinRequested;
static int g_next, g_joinRoadTrip, g_lastMode=2, g_canStartOnline=1, g_canStartRoadTrip=1,joins;
static ULONGLONG g_nextAt;
static int pause_free(void *p){return p!=NULL;}
static int online_set_join(const wchar_t *s) {assert(!wcscmp(s,L"192.168.247.11:5101")); joins++; return 1;}
static void garage_send(const wchar_t *s) {(void)s;}
static void close_page(int next) {g_next=next;g_closeRequested=1;}
"""
program += pad[pad.index('typedef struct { WORD wButtons'):pad.index('typedef FARPROC')]
program += menu[menu.index('static void join_address('):menu.index('// Join `server`')]
program += menu[menu.index('static void pd_host_choice('):menu.index('static void action_a(')]
program += menu[menu.index('typedef struct { DWORD size, input_enabled;'):menu.index('static void hook_pause_update(')]
program += r"""
static DWORD real_pad(DWORD id, XState *s) {
    if (id>1) return ERROR_DEVICE_NOT_CONNECTED;
    s->Gamepad.wButtons=4; s->Gamepad.sThumbLX=-300; s->dwPacketNumber=1;
    return ERROR_SUCCESS;
}
int main(void){
   o_XInputGetState=real_pad;
   XState pad={0};
   PdVehicle f={sizeof f,1,&pad,0};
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
   for(int i=0;i<80;i++, now+=50) FH2PluginVehicleUpdate(&f);
   pd_follow(&pad);
   assert(!pd_tapped && !joins);
   pd_mode=2; f.input_enabled=0;
   for(int i=0;i<80;i++, now+=50) FH2PluginVehicleUpdate(&f);
   assert(!pd_tapped);
   f.input_enabled=1; f.buttons=8;
   for(int i=0;i<80;i++, now+=50) FH2PluginVehicleUpdate(&f);
   assert(!pd_tapped);
   f.buttons=0;
   for(int i=0;i<30;i++, now+=50) FH2PluginVehicleUpdate(&f);
   assert(!pd_tapped);
   FH2PluginVehicleUpdate(&f);
   assert(pd_tapped);
   assert(h_XInputGetState(2,&pad)==ERROR_DEVICE_NOT_CONNECTED);
   assert(!h_XInputGetState(1,&pad) && pad.Gamepad.wButtons==4);
   assert(!h_XInputGetState(0,&pad) && pad.Gamepad.wButtons==20 && pad.Gamepad.sThumbLX==-300);
   now+=200;
   for(int i=0;i<60;i++,now+=50) {
       FH2PluginVehicleUpdate(&f);
       assert(!h_XInputGetState(0,&pad) && pad.Gamepad.wButtons==4);
   }
   pd_follow(NULL); assert(!joins);
   g_page=&pad; pd_follow(&pad); assert(!joins);
   g_page=NULL; pd_follow(&pad);
   assert(joins==1 && g_joinRoadTrip && g_next==PAGE_JOIN);
   g_next=PAGE_NONE; pd_follow(&pad); assert(joins==1);
   pd_done=0; pd_mode=1; pd_follow(&pad); assert(joins==2 && !g_joinRoadTrip);
   pd_done=0; g_next=PAGE_NONE; g_lastMode=3; pd_follow(&pad); assert(joins==2 && pd_done);
   for (int host=1;host<=2;host++) {
       pd_role=pd_session_role(pd_relay,1,host,0);
       assert(pd_role==host && !pd_activity(-1) && !pd_activity(1) && !pd_activity(2) && !pd_activity(255));
       g_lastMode=2; g_next=PAGE_NONE; pd_done=0; pd_tapped=0;
       pd_mode=pd_activity(0);
       assert(pd_mode==host);
       now+=500;
       for(int i=0;i<31;i++, now+=50) FH2PluginVehicleUpdate(&f);
       assert(pd_tapped && !h_XInputGetState(0,&pad) && pad.Gamepad.wButtons==20);
       pd_follow(&pad);
       assert(joins==2+host && g_joinRoadTrip==(host==2) && g_next==PAGE_JOIN);
       g_next=PAGE_NONE; pd_follow(&pad);
       assert(joins==2+host && pd_done);
   }
   pd_role=pd_session_role(pd_relay,1,3,0);
   assert(pd_role==3 && !pd_activity(-1) && !pd_activity(1) && !pd_activity(2));
   pd_mode=pd_activity(0);
   for (int pick=0;pick<=2;pick++) {
       pd_done=0; g_next=PAGE_NONE; g_pageKind=PAGE_NONE; g_closeRequested=0;
       int before=joins;
       pd_follow(&pad);
       assert(g_next==PAGE_PD_KIND && pd_done && joins==before);
       g_next=PAGE_NONE;
       pd_host_choice(1); assert(joins==before);
       if (!pick) { pd_follow(&pad); assert(g_next==PAGE_NONE && joins==before); continue; }
       g_pageKind=PAGE_PD_KIND;
       pd_host_choice(0); assert(joins==before);
       pd_host_choice(pick); pd_host_choice(pick);
       assert(joins==before+1 && g_joinRequested && g_next==PAGE_JOIN && g_joinRoadTrip==(pick==2));
   }
   puts("Private host and guest roles, one Start pulse, no phantom pad, prompt, cancel, both modes and one-shot joins passed.");
}
"""
with tempfile.TemporaryDirectory() as d:
    exe = Path(d)/'guest'
    subprocess.run(['cc','-x','c','-std=c11','-O2','-Wall','-Werror','-o',exe,'-'],input=program,text=True,check=True)
    subprocess.run([exe],check=True)
