/* PartyDeck FH2 split, Extra Options 0.6.1 / Anthem 1.0.0.64.
 * Uses the local vehicle callback. No worker thread, code patches or replay injection.
 * Every pointer used for an object comes from this update, never from the shared file.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <stddef.h>

typedef uint64_t U64;
typedef uint32_t U32;
typedef unsigned char Byte;
typedef struct {
    DWORD size,version,adapter,imageSize;
    Byte *image;
    HMODULE plugin;
    const WCHAR *directory,*path;
    const char *versionString;
    void (*log)(const char *);
} Plugin;
typedef struct { U32 size,foreground; Byte *car; U32 index; float dt; void *extra; } Vehicle;
typedef struct { float x,y,z; } Point;
typedef struct {
    U64 id, round, stamp;
    U32 bot, tick;
    Point target;
    float distance, speed;
    U32 reserved[3];
} Request;
typedef struct {
    U64 id;
    U32 key[4], type, slot, state, at;
    U32 reason, geometry;
} Vote;
typedef struct { Request request; Vote votes[2]; } Job;
typedef struct {
    U64 stamp, round;
    U32 frames, active, found, queued, pending, refused, released, failures;
    U32 version, slotCount, reserved[2];
} Monitor;
typedef struct {
    U32 magic,version;
    U64 round,stamp;
    U32 track,live;
    Byte padding[32];
    Monitor monitor[2];
    Job jobs[32];
} Board;
_Static_assert(sizeof(Plugin)==64 && sizeof(Vehicle)==32,"EO");
_Static_assert(sizeof(Request)==64 && sizeof(Vote)==48 && sizeof(Job)==160,"job");
_Static_assert(offsetof(Board,jobs)==192 && sizeof(Monitor)==64,"board");
enum { READY=1, REQUESTED=2, NATIVE=3, DECLINED=4, RELEASED=5, TRIAL=6 };
static volatile Board *board;
static U32 seat, mode;
static Byte *game;
static LONG busy;
static U64 accepted[32], lastRound;
static U32 slotSeen[32];
static void *worldSeen;
static U64 lastQueue;
static U32 bad;

static U32 hashcode(const Byte *b,unsigned n) {
    U32 h=2166136261u;
    while(n--) h=(h^*b++)*16777619u;
    return h;
}
static int compatible(const Plugin *c) {
    if (!c || c->size<sizeof *c || !c->version || !c->directory ||
        (uintptr_t)c->image!=0x140000000ull || c->imageSize!=0x3a18000) return 0;
    Byte *b=c->image;
    return hashcode(b+0x377820,110)==0x77f46e42u &&
           hashcode(b+0x12cc010,40)==0xe1d072c3u &&
           hashcode(b+0x384cb8,23)==0xe0963587u &&
           hashcode(b+0x36b555,34)==0x287e4a8au &&
           hashcode(b+0x3839c5,24)==0x9a54e352u &&
           hashcode(b+0x369029,171)==0xb6df756au &&
           hashcode(b+0x363704,13)==0x692fef45u;
}
static HANDLE ownfile(const WCHAR *dir,const WCHAR *tail,DWORD access) {
    WCHAR path[512];
    int i=0;
    while(i<450 && dir[i]) { path[i]=dir[i];i++; }
    if (!i || i==450) return INVALID_HANDLE_VALUE;
    if(path[i-1]!=L'\\' && path[i-1]!=L'/')path[i++]=L'\\';
    while(*tail)path[i++]=*tail++;
    path[i]=0;
    return CreateFileW(path,access,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,
                       NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
}
__declspec(dllexport) BOOL WINAPI FH2PluginInitialize(const Plugin *c) {
    if (board) return TRUE;
    if (!compatible(c)) return FALSE;
    HANDLE f=ownfile(c->directory,L"PDImpact.cfg",GENERIC_READ);
    if(f==INVALID_HANDLE_VALUE)return FALSE;
    Byte settings[4];DWORD got=0;
    BOOL ok=ReadFile(f,settings,sizeof settings,&got,NULL);CloseHandle(f);
    if(!ok || got!=4 || settings[0]!='S' || settings[1]!=3 ||
       settings[2]>1 || (settings[3]!=1 && settings[3]!=2))return FALSE;
    f=ownfile(c->directory,L"PDImpact.bus",GENERIC_READ|GENERIC_WRITE);
    if(f==INVALID_HANDLE_VALUE)return FALSE;
    HANDLE map=NULL;
    if(GetFileSize(f,NULL)==8192)map=CreateFileMappingW(f,NULL,PAGE_READWRITE,0,8192,NULL);
    CloseHandle(f);
    if(!map)return FALSE;
    volatile Board *b=MapViewOfFile(map,FILE_MAP_READ|FILE_MAP_WRITE,0,0,8192);
    CloseHandle(map);
    if(!b)return FALSE;
    seat=settings[2];mode=settings[3];game=c->image;
    board=b;
    b->monitor[seat].version=mode;
    if(c->log)c->log("PDImpact v17: private FH2 split callback ready.\r\n");
    return TRUE;
}
static inline U32 number(const Byte *p,unsigned k){return *(const U32 *)(p+k);}
static inline Byte *ptr(const Byte *p,unsigned k){return *(Byte *const *)(p+k);}
static inline float coord(const Byte *p,unsigned k){return *(const float *)(p+k);}
static inline float sq(float x){return x*x;}
static inline int fresh(U64 now,U64 t,U64 max){return t && now>=t && now-t<=max;}
/* Bound every typed view to committed, readable pages of the local game. */
typedef struct { uintptr_t start,end; } Span;
static int fits(Span *block, const Byte *p, size_t n) {
    uintptr_t a=(uintptr_t)p;
    if(a<65536 || (a&7) || a>0x7fffffffffffULL-n)return 0;
    if(a>=block->start && a+n<=block->end)return 1;
    MEMORY_BASIC_INFORMATION m;
    if(!VirtualQuery(p,&m,sizeof m) || m.State!=MEM_COMMIT ||
       (m.Protect&PAGE_GUARD) || !(m.Protect&(PAGE_READWRITE|PAGE_WRITECOPY|PAGE_EXECUTE_READWRITE)))return 0;
    block->start=(uintptr_t)m.BaseAddress;
    block->end=block->start+m.RegionSize;
    return a>=block->start && a+n<=block->end;
}
typedef struct { Byte *man,*items,*defs; U32 count; Span objects; } World;
static int world(Byte *car,World *w) {
    Span mem={0};
    if(!fits(&mem,car,0x5338) || ptr(car,0)!=game+0x2c5cb80)return 0;
    Byte *sim=ptr(car,0x5330);
    if(sim!=ptr(car,0x11d0) || !fits(&mem,sim,0x478) || ptr(sim,0)!=game+0x2c5fae0)return 0;
    Byte *m=ptr(sim,0x470);
    if(!fits(&mem,m,0x550) || ptr(m,0)!=game+0x2c6a308 || ptr(m,0x30)!=game+0x2c6a348)return 0;
    Byte *p=ptr(m,0x290);
    uintptr_t size=(uintptr_t)ptr(m,0x298)-(uintptr_t)p;
    if(!size || size%8 || size>4096*8 || !fits(&mem,p,size))return 0;
    Byte *db=ptr(m,0x4c8);
    if(!fits(&mem,db,0x18))return 0;
    w->man=m; w->items=p; w->count=(U32)(size/8); w->defs=ptr(db,8);
    return fits(&mem,w->defs,8);
}
static int same(volatile Vote *a,volatile Vote *b) {
    if(a->type!=b->type || a->geometry!=b->geometry)return 0;
    for(int k=0;k<4;k++)if(a->key[k]!=b->key[k])return 0;
    return 1;
}
#include "reperage17.h"
static int matches(volatile Vote *v,Byte *o) {
    if(number(o,0x124)!=v->type)return 0;
    for(int i=0;i<4;i++)if(number(o,0xb8+4*i)!=v->key[i])return 0;
    return 1;
}
static void step(const Vehicle *car,U64 now){
    volatile Board *b=board;
    volatile Monitor *me=&b->monitor[seat],*remote=&b->monitor[1-seat];
    U64 round=b->round;
    if(!round || b->magic!=0x33484450u || b->version!=3 || !b->live || !fresh(now,b->stamp,240))return;
    if(round!=lastRound){
        lastRound=round; worldSeen=NULL;
        me->stamp=0;me->round=0;
        me->frames=me->active=me->found=me->queued=0;
        me->pending=me->refused=me->released=me->failures=0;
        me->slotCount=0;
        for(int i=0;i<32;i++)accepted[i]=0;
    }
    World w={0};
    me->frames++;
    if(!world(car->car,&w)){me->failures++;return;}
    if(worldSeen && w.man!=worldSeen){me->failures++;return;}
    worldSeen=w.man;
    me->active++;me->slotCount=w.count;me->round=round;me->version=mode;
    MemoryBarrier();me->stamp=now;
    for(int j=0;j<32;j++){
        volatile Job *job=&b->jobs[j];
        volatile Vote *v=&job->votes[seat],*other=&job->votes[1-seat];
        U64 id=job->request.id;
        if(!id || job->request.round!=round || !fresh(now,job->request.stamp,350))continue;
        Point t=job->request.target;
        if(!(job->request.speed>=6 && job->request.speed<=110 && job->request.distance>=0 &&
             job->request.distance<.80f && job->request.bot>=3 && job->request.bot<=12))continue;
        if(accepted[j]!=id){
            v->id=0;
            v->state=identify(&w,t,v)?READY:DECLINED;
            accepted[j]=id;slotSeen[j]=v->slot;
            if(v->state==READY)me->found++;else me->refused++;
            v->at=(U32)now;
            MemoryBarrier();v->id=id;
        }
        if(v->id!=id || v->state==DECLINED || v->state==RELEASED || v->state==TRIAL)continue;
        U32 k=slotSeen[j];
        Byte *o=k<w.count?ptr(w.items,8*k):NULL;
        if(!fits(&w.objects,o,0x158) || ptr(o,0)!=game+0x2c6a208 ||
           o[0x64]!=1 || !matches(v,o)){
            if(v->state==REQUESTED || v->state==NATIVE){v->state=RELEASED;me->released++;}
            else {v->reason=CHANGED;v->state=DECLINED;me->refused++;}
            continue;
        }
        if(v->state!=READY)continue;
        U32 how=0;
        float distance=0;
        U32 why=inspect_object(&w,o,k,t,&how,&distance);
        if(why || v->geometry!=how){
            v->reason=why?why:CHANGED;v->state=DECLINED;me->refused++;continue;
        }
        if(o[0x122]&1){v->state=NATIVE;me->pending++;continue;}
        if(other->id!=id || remote->round!=round || remote->version!=mode ||
            !fresh(now,remote->stamp,120) || other->state==DECLINED || !other->state){
            v->reason=WAITING;continue;
        }
        if(!same(v,other)){v->reason=MISMATCH;v->state=DECLINED;me->refused++;continue;}
        v->reason=0;
        if(mode==1){v->state=TRIAL;continue;}
        if(!fresh(now,job->request.stamp,175) || now<lastQueue+25 || bad){
            v->reason=LIMIT;continue;
        }
        if(job->request.id!=id || b->round!=round || !b->live || other->id!=id ||
           (number(w.man,0x60+(k/32)*4)&(1u<<(k%32))) || number(w.man,0x260)>128 ||
           o[0x122]&3 || number(o,0x148)!=0 || ptr(w.items,k*8)!=o){
            v->reason=BUSY;continue;
        }
        /* Queue an existing world object for FH2's own next physics pass.
           No network index, forced transform, damage event or synthetic hit record. */
        typedef void (*Queue)(Byte *,Byte *);
        ((Queue)(game+0x377820))(w.man,o);
        if(!(o[0x122]&1) || !(number(w.man,0x60+(k/32)*4)&(1u<<(k%32)))){
            bad=1;me->failures++;v->reason=FAILED;v->state=DECLINED;return;
        }
        me->queued++;lastQueue=now;v->at=(U32)now;MemoryBarrier();v->state=REQUESTED;
    }
}
__declspec(dllexport) void WINAPI FH2PluginVehicleUpdate(const Vehicle *car){
    /* EO uses GetForegroundWindow for the second field. Both split seats
       advance even while only one of them has keyboard focus. */
    if(!board || !car || car->size<32 || !(car->dt>0 && car->dt<=.25f))return;
    if(InterlockedCompareExchange(&busy,1,0))return;
    FILETIME ft; GetSystemTimeAsFileTime(&ft);
    U64 now=(((U64)ft.dwHighDateTime<<32)|ft.dwLowDateTime)/10000-11644473600000ULL;
    step(car,now);
    InterlockedExchange(&busy,0);
}
#if defined(_MSC_VER)
int _fltused=0;
extern void __cdecl __security_init_cookie(void);
#else
DWORD _tls_index;
#endif
BOOL WINAPI _DllMainCRTStartup(HINSTANCE module,DWORD reason,LPVOID reserved){
    (void)module;(void)reason;(void)reserved;
#if defined(_MSC_VER)
    if(reason==DLL_PROCESS_ATTACH)__security_init_cookie();
#endif
    return TRUE;
}
