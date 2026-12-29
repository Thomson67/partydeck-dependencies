/* PartyDeck FH2 split. Read only the active FH2 pad's X state, during an
   offer from the local relay. No controller device access or input injection.
   Layout and PAD_X from this edition of Horizon Connect, source/menu.c. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
typedef unsigned char Byte;
typedef uint64_t U64;
typedef struct {
    DWORD size,version,adapter,imageSize;
    Byte *image;
    HMODULE plugin;
    const WCHAR *directory,*path;
    const char *versionString;
    void (*log)(const char *);
} Plugin;
typedef struct { DWORD size,foreground; Byte *car; DWORD index; float dt; void *extra; } Vehicle;
typedef struct { U64 armed,press; } Signal;
_Static_assert(sizeof(Plugin)==64 && sizeof(Vehicle)==32 && sizeof(Signal)==16,"ABI");
static volatile Signal *port;
static Byte *game;
static LONG busy;
static int released;
static DWORD checksum(const Byte *b,unsigned n) {
    DWORD h=2166136261u;
    while(n--)h=(h^*b++)*16777619u;
    return h;
}
static HANDLE shared(const WCHAR *dir,const WCHAR *tail,DWORD access) {
    WCHAR path[512];
    int i=0;
    while(i<450 && dir[i]){path[i]=dir[i];i++;}
    if(!i || i==450)return INVALID_HANDLE_VALUE;
    if(path[i-1]!=L'\\' && path[i-1]!=L'/')path[i++]=L'\\';
    while(*tail)path[i++]=*tail++;
    path[i]=0;
    return CreateFileW(path,access,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,
                       NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
}
__declspec(dllexport) BOOL WINAPI FH2PluginInitialize(const Plugin *c) {
    if(port)return TRUE;
    if(!c || c->size<sizeof *c || !c->directory || !c->version ||
       (uintptr_t)c->image!=0x140000000ull || c->imageSize!=0x3a18000 ||
       checksum(c->image+0x377820,110)!=0x77f46e42u ||
       checksum(c->image+0x12cc010,40)!=0xe1d072c3u)return FALSE;
    HANDLE f=shared(c->directory,L"PDDuel.cfg",GENERIC_READ);
    if(f==INVALID_HANDLE_VALUE)return FALSE;
    Byte settings[4];DWORD got=0;
    BOOL ok=ReadFile(f,settings,sizeof settings,&got,NULL);CloseHandle(f);
    if(!ok || got!=4 || settings[0]!='D' || settings[1]!=18 ||
       settings[2]>=8 || settings[3]!=1)return FALSE;
    f=shared(c->directory,L"PDDuel.bus",GENERIC_READ|GENERIC_WRITE);
    if(f==INVALID_HANDLE_VALUE)return FALSE;
    HANDLE map=NULL;
    if(GetFileSize(f,NULL)==4096)map=CreateFileMappingW(f,NULL,PAGE_READWRITE,0,4096,NULL);
    CloseHandle(f);
    if(!map)return FALSE;
    Signal *b=MapViewOfFile(map,FILE_MAP_READ|FILE_MAP_WRITE,0,0,4096);
    CloseHandle(map);
    if(!b)return FALSE;
    game=c->image;
    port=b+settings[2];
    if(c->log)c->log("PDDuel v18: X ready for local free roam.\r\n");
    return TRUE;
}
static int down(void){
    Byte *m=*(Byte **)(game+0x365d7c8);
    uintptr_t a=(uintptr_t)m;
    MEMORY_BASIC_INFORMATION q;
    if(a<65536 || (a&7) || a>0x7ffffffeffffULL ||
       !VirtualQuery(m,&q,sizeof q) || q.State!=MEM_COMMIT ||
       (q.Protect&PAGE_GUARD) || !(q.Protect&(PAGE_READWRITE|PAGE_WRITECOPY|PAGE_EXECUTE_READWRITE)) ||
       a+0xab30>(uintptr_t)q.BaseAddress+q.RegionSize || *(Byte **)m!=game+0x2e7a2e8)return -1;
    Byte *p=*(Byte **)(m+0xab28);
    uintptr_t offset=(uintptr_t)p-(a+16);
    if(offset>=8*0x1300 || offset%0x1300 || p[4]!=1)return -1;
    return (*(uint16_t *)(p+0xc0)&0x4000)!=0;
}
__declspec(dllexport) void WINAPI FH2PluginVehicleUpdate(const Vehicle *car) {
    if(!port || !car || car->size<sizeof *car || !car->car ||
       InterlockedCompareExchange(&busy,1,0))return;
    FILETIME ft;GetSystemTimeAsFileTime(&ft);
    U64 now=(((U64)ft.dwHighDateTime<<32)|ft.dwLowDateTime)/10000-11644473600000ULL;
    U64 armed=port->armed;
    if(armed && now>=armed && now-armed<=200 && car->dt>0 && car->dt<=.25f){
        int x=down();
        if(x==1 && released && port->armed)port->press=now;
        released=(x==0);
    }else released=0;
    InterlockedExchange(&busy,0);
}
int _fltused=0;
extern void __cdecl __security_init_cookie(void);
BOOL WINAPI _DllMainCRTStartup(HINSTANCE module,DWORD reason,LPVOID unused){
    (void)module;(void)unused;
    if(reason==DLL_PROCESS_ATTACH)__security_init_cookie();
    return TRUE;
}
