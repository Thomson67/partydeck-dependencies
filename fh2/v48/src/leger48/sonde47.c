/* FH2 sous RADV. Couche Vulkan explicite réservée au processus du jeu. */
#include <vulkan/vk_layer.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <unistd.h>
#include <time.h>
#include <fcntl.h>
#include <stdarg.h>
#include <pthread.h>
#include <stdatomic.h>
#include <string.h>
#define H(x) ((unsigned long)(uintptr_t)(x))
#define VF(x) ((PFN_vkVoidFunction)(x))
#define ALL 64
static int fd=-1;
static atomic_ulong limit,frames;
static pthread_once_t once=PTHREAD_ONCE_INIT;
static void openlogfile(void){
  const char *path=getenv("FH2_REPORT47");char dest[480];
  if(!path || path[0]!='/' || strlen(path)>400)return;
  const char *logfile=getenv("VKD3D_LOG_FILE");
  const char *seat=logfile?strstr(logfile,"partydeck-vkd3d-j"):NULL;
  if(!seat)return;
  seat+=strlen("partydeck-vkd3d-");
  if(strncmp(seat,"j1-",3) && strncmp(seat,"j2-",3))return;
  snprintf(dest,sizeof dest,"%s/%.2s-%d.txt",path,seat,(int)getpid());
  fd=open(dest,O_WRONLY|O_CREAT|O_EXCL|O_APPEND|O_CLOEXEC|O_NOFOLLOW,0600);
}
static void note(const char *fmt,...) __attribute__((format(printf,1,2)));
static void note(const char *fmt,...){
  if(!strncmp(fmt,"HOLD48",6)){
    static atomic_ulong held;
    if(atomic_fetch_add_explicit(&held,1,memory_order_relaxed)%128!=0)return;
  }
  pthread_once(&once,openlogfile);
  if(fd<0||atomic_load(&limit)>=65536)return;
  struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);
  char b[384]; int n=snprintf(b,sizeof b,"%ld %lu ",t.tv_sec*1000000+t.tv_nsec/1000,atomic_load(&frames));
  va_list ap;va_start(ap,fmt);int size=vsnprintf(b+n,sizeof b-n,fmt,ap);va_end(ap);
  if(size<0)return;
  n+=size;if(n>=sizeof b-1)n=sizeof b-2;
  for(int i=0;i<n;i++)if((unsigned char)b[i]<32||(unsigned char)b[i]>126)b[i]='?';
  b[n++]='\n';
  long res=write(fd,b,n);if(res>0)atomic_fetch_add(&limit,res);
}
typedef struct { _Atomic(void*) key;VkInstance i; PFN_vkGetInstanceProcAddr fn;
  PFN_GetPhysicalDeviceProcAddr phys;
  PFN_vkDestroyInstance destroy; } Inst;
#define FUNCTIONS(X) X(DestroyDevice) X(CreateImage) X(DestroyImage) X(QueueBindSparse)
#define FIELD(s) PFN_vk##s s;
typedef struct { _Atomic(void*) key;PFN_vkGetDeviceProcAddr fn; FUNCTIONS(FIELD) } Dev;
static Inst instances[ALL];static Dev devices[ALL];static pthread_mutex_t lock=PTHREAD_MUTEX_INITIALIZER;
static Inst *instance(void *h){if(!h)return NULL;void *key=*(void**)h;
  for(int i=0;i<ALL;i++)if(instances[i].key==key)return instances+i;return NULL;}
static Dev *device(void *h){if(!h)return NULL;void *key=*(void**)h;
  for(int i=0;i<ALL;i++)if(devices[i].key==key)return devices+i;return NULL;}
static VkResult VKAPI_CALL pCreateInstance(const VkInstanceCreateInfo *ci,const VkAllocationCallbacks *a,VkInstance *out){
  VkLayerInstanceCreateInfo *c=(void*)ci->pNext;
  while(c&&(c->sType!=VK_STRUCTURE_TYPE_LOADER_INSTANCE_CREATE_INFO||c->function!=VK_LAYER_LINK_INFO))c=(void*)c->pNext;
  if(!c||!c->u.pLayerInfo)return VK_ERROR_INITIALIZATION_FAILED;
  PFN_vkGetInstanceProcAddr g=c->u.pLayerInfo->pfnNextGetInstanceProcAddr;
  PFN_GetPhysicalDeviceProcAddr phys=c->u.pLayerInfo->pfnNextGetPhysicalDeviceProcAddr;
  c->u.pLayerInfo=c->u.pLayerInfo->pNext;
  PFN_vkCreateInstance call=(PFN_vkCreateInstance)g(NULL,"vkCreateInstance");
  VkResult r=call(ci,a,out);if(r!=VK_SUCCESS)return r;
  PFN_vkDestroyInstance destroy=(PFN_vkDestroyInstance)g(*out,"vkDestroyInstance");
  pthread_mutex_lock(&lock);int j=0;while(j<ALL&&instances[j].key)j++;
  if(j==ALL){pthread_mutex_unlock(&lock);destroy(*out,a);return VK_ERROR_TOO_MANY_OBJECTS;}
  Inst *v=instances+j;
  v->fn=g;v->phys=phys;v->i=*out;v->destroy=destroy;
  v->key=*(void**)*out;pthread_mutex_unlock(&lock);
  return r;
}
static void VKAPI_CALL pDestroyInstance(VkInstance h,const VkAllocationCallbacks *a){
  if(!h)return;
  Inst *v=instance(h);
  v->destroy(h,a);v->key=NULL;note("E %lx",H(h));
}
#include "../fix48/keep48.h"
static VkResult VKAPI_CALL pCreateDevice(VkPhysicalDevice ph,const VkDeviceCreateInfo *ci,const VkAllocationCallbacks *a,VkDevice *out){
  Inst *v=instance(ph);
  VkLayerDeviceCreateInfo *c=(void*)ci->pNext;
  while(c&&(c->sType!=VK_STRUCTURE_TYPE_LOADER_DEVICE_CREATE_INFO||c->function!=VK_LAYER_LINK_INFO))c=(void*)c->pNext;
  if(!v||!c||!c->u.pLayerInfo)return VK_ERROR_INITIALIZATION_FAILED;
  PFN_vkGetInstanceProcAddr g=c->u.pLayerInfo->pfnNextGetInstanceProcAddr;
  PFN_vkGetDeviceProcAddr f=c->u.pLayerInfo->pfnNextGetDeviceProcAddr;
  c->u.pLayerInfo=c->u.pLayerInfo->pNext;
  PFN_vkCreateDevice call=(PFN_vkCreateDevice)g(v->i,"vkCreateDevice");
  VkResult r=call(ph,ci,a,out);if(r!=VK_SUCCESS)return r;
  pthread_mutex_lock(&lock);int j=0;while(j<ALL&&devices[j].key)j++;
  if(j==ALL){pthread_mutex_unlock(&lock);((PFN_vkDestroyDevice)f(*out,"vkDestroyDevice"))(*out,a);return VK_ERROR_TOO_MANY_OBJECTS;}
  Dev *d=devices+j;d->fn=f;
#define INIT(s) d->s=(PFN_vk##s)f(*out,"vk" #s);
  FUNCTIONS(INIT)
  d->key=*(void**)*out;pthread_mutex_unlock(&lock);
  VkPhysicalDeviceProperties props={0};
  PFN_vkGetPhysicalDeviceProperties get=(PFN_vkGetPhysicalDeviceProperties)g(v->i,"vkGetPhysicalDeviceProperties");
  if(get)get(ph,&props);
  init44(d,*out,props.vendorID==0x1002 && props.sparseProperties.residencyNonResidentStrict,
    (PFN_vkGetImageMemoryRequirements)f(*out,"vkGetImageMemoryRequirements"));
  return r;
}
static void VKAPI_CALL pDestroyDevice(VkDevice h,const VkAllocationCallbacks *a){
  if(!h)return;Dev *d=device(h);finish44(d,h);d->DestroyDevice(h,a);d->key=NULL;note("F %lx",H(h));
}
static VkResult VKAPI_CALL pCreateImage(VkDevice h,const VkImageCreateInfo *i,const VkAllocationCallbacks *a,VkImage *out){
  VkResult r=device(h)->CreateImage(h,i,a,out);
  if(r==VK_SUCCESS)created44(device(h),h,*out,i,a);
  return r;
}
static void VKAPI_CALL pDestroyImage(VkDevice h,VkImage i,const VkAllocationCallbacks *a){
  if(i && hold44(device(h),h,i,a))return;
  device(h)->DestroyImage(h,i,a);
}
static VkResult VKAPI_CALL pQueueBindSparse(VkQueue h,uint32_t count,const VkBindSparseInfo *info,VkFence f){
  for(uint32_t k=0;k<count;k++){
    const VkBindSparseInfo *p=info+k;
    Dev *v=device(h);
    for(uint32_t j=0;j<p->imageBindCount;j++)mapped44(v,p->pImageBinds[j].image);
    for(uint32_t j=0;j<p->imageOpaqueBindCount;j++)mapped44(v,p->pImageOpaqueBinds[j].image);
  }
  return device(h)->QueueBindSparse(h,count,info,f);
}
static PFN_vkVoidFunction VKAPI_CALL gdpa(VkDevice h,const char *name){
  Dev *d=device(h);if(!d)return NULL;
  if(!strcmp(name,"vkGetDeviceProcAddr"))return VF(gdpa);
#define DEV(s) if(!strcmp(name,"vk" #s))return d->s?VF(p##s):NULL;
  FUNCTIONS(DEV)
  return d->fn(h,name);
}
static PFN_vkVoidFunction VKAPI_CALL gipa(VkInstance h,const char *name){
  if(!strcmp(name,"vkGetInstanceProcAddr"))return VF(gipa);
  if(!strcmp(name,"vkGetDeviceProcAddr"))return VF(gdpa);
  if(!strcmp(name,"vkCreateInstance"))return VF(pCreateInstance);
  /* Older overlays also query the next layer for vkCreateDevice with a null
     instance. pCreateDevice resolves the instance from the physical device. */
  if(!strcmp(name,"vkCreateDevice"))return VF(pCreateDevice);
  Inst *v=instance(h);if(!v)return NULL;
  if(!strcmp(name,"vkDestroyInstance"))return VF(pDestroyInstance);
#define INST(s) if(!strcmp(name,"vk" #s))return v->fn(h,name)?VF(p##s):NULL;
  FUNCTIONS(INST)
  return v->fn(h,name);
}
static PFN_vkVoidFunction VKAPI_CALL physfn(VkInstance h,const char *name){
  Inst *v=instance(h);return v&&v->phys?v->phys(h,name):NULL;
}
__attribute__((visibility("default"))) VkResult VKAPI_CALL vkNegotiateLoaderLayerInterfaceVersion(VkNegotiateLayerInterface *v){
  if(!v||v->loaderLayerInterfaceVersion<2)return VK_ERROR_INITIALIZATION_FAILED;
  v->loaderLayerInterfaceVersion=2;v->pfnGetInstanceProcAddr=gipa;v->pfnGetDeviceProcAddr=gdpa;v->pfnGetPhysicalDeviceProcAddr=physfn;
  return VK_SUCCESS;
}
