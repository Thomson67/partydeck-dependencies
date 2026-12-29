/* Expérience FH2 sur AMD. Seul l'appel de destruction d'une image creuse
 * sans aucun rattachement est différé. Aucune allocation de tuiles,
 * aucune lecture des pixels, aucune modification des commandes de rendu. */
#define MAX44 16384
#define OBS44 8192
#define BUDGET48 (UINT64_C(16)<<30)
#define SINGLE48 (UINT64_C(32)<<20)
typedef struct {
  VkDevice owner;
  PFN_vkGetImageMemoryRequirements requirements;
  VkImage active[OBS44],held[MAX44];
  unsigned n,used,skipped,full;
  uint64_t bytes;
} Pool44;
static Pool44 pools44[ALL];
static pthread_mutex_t lock44=PTHREAD_MUTEX_INITIALIZER;
static Pool44 *pool44(Dev *v){return pools44+(v-devices);}
static void init44(Dev *v,VkDevice dev,VkBool32 strict,PFN_vkGetImageMemoryRequirements requirements){
  Pool44 *p=pool44(v);
  memset(p,0,sizeof(*p));
  if(strict && requirements){
    p->requirements=requirements;
    p->owner=dev;
  }
  note("MODE48 %d %u %lu",p->owner!=VK_NULL_HANDLE,MAX44,(unsigned long)BUDGET48);
}
static int wanted44(const VkImageCreateInfo *ci){
  /* Drapeaux et usages constatés dans les relevés des deux joueurs. */
  return ci->flags==0x40000fu && ci->usage==7 && ci->imageType==VK_IMAGE_TYPE_2D &&
         ci->extent.depth==1 && ci->extent.width<=4096 && ci->extent.height<=4096 &&
         ci->arrayLayers==1 && ci->samples==VK_SAMPLE_COUNT_1_BIT &&
         ci->tiling==VK_IMAGE_TILING_OPTIMAL;
}
static void created44(Dev *v,VkDevice h,VkImage image,const VkImageCreateInfo *ci,
                      const VkAllocationCallbacks *a){
  if(a || !image || !wanted44(ci))return;
  Pool44 *p=pool44(v);
  if(p->owner!=h)return;
  pthread_mutex_lock(&lock44);
  if(p->n<OBS44)p->active[p->n++]=image;
  else if(++p->skipped==1)note("LIMIT48 active");
  pthread_mutex_unlock(&lock44);
}
static int pop44(Pool44 *p,VkImage image){
  int found=0;
  pthread_mutex_lock(&lock44);
  for(unsigned j=p->n;j>0;j--){
    if(p->active[j-1]==image){
      p->active[j-1]=p->active[--p->n];
      found=1;
      break;
    }
  }
  pthread_mutex_unlock(&lock44);
  return found;
}
static void mapped44(Dev *v,VkImage image){
  Pool44 *p=pool44(v);
  if(p->owner) (void)pop44(p,image);
}
static int hold44(Dev *v,VkDevice h,VkImage image,const VkAllocationCallbacks *a){
  Pool44 *p=pool44(v);
  if(!image || p->owner!=h || !pop44(p,image) || a)return 0;
  VkMemoryRequirements req={0};
  p->requirements(h,image,&req);
  int keep=0;
  pthread_mutex_lock(&lock44);
  if(req.size && req.size<=SINGLE48 && req.size<=BUDGET48-p->bytes && p->used<MAX44){
    p->bytes+=req.size;
    p->held[p->used++]=image;
    note("HOLD48 %lx %lu %u %lu",H(image),(unsigned long)req.size,p->used,(unsigned long)p->bytes);
    keep=1;
  }else if(++p->full==1)note("LIMIT48 kept");
  pthread_mutex_unlock(&lock44);
  return keep;
}
/* VkDevice est synchronisé par son propriétaire pendant sa destruction. */
static void finish44(Dev *v,VkDevice h){
  Pool44 *p=pool44(v);
  if(p->owner!=h)return;
  note("END48 %u %u %u %lu",p->used,p->skipped,p->full,(unsigned long)p->bytes);
  while(p->used){
    VkImage image=p->held[--p->used];
    note("X %lx",H(image));
    v->DestroyImage(h,image,NULL);
  }
  p->owner=VK_NULL_HANDLE;
  p->n=0;
  p->bytes=0;
}
