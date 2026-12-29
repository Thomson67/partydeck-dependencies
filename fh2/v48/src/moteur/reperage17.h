/* v17. Monitor and Vote keep their v3 sizes. Never follow an address from a vote.
 * The diagnostic for a missing object describes the closest local candidate.
 * Object coordinates and type data always come from this instance of FH2. */
enum {
    EMPTY_WORLD=1, NO_NEIGHBOUR, OUTSIDE, UNSUPPORTED, DEFINITION, NOT_BREAKABLE,
    LINKED, UNAVAILABLE, NO_KEY, AMBIGUOUS, CHANGED, WAITING, MISMATCH, LIMIT,
    BUSY, FAILED, INACTIVE_SLOT, PART_LIMIT
};
enum { RAW=1, PLACEMENT=2 };

/* The world loader subtracts basis * local offset from the placement before
 * constructing an object (Anthem 1.0.0.64, 369029..3690d4). Apply the inverse
 * for recognition only. The game itself owns the physics transform. */
static float component(Byte *o,Byte *def,unsigned axis) {
    return coord(o,0x70+axis)*coord(def,0x68)
         + coord(o,0x80+axis)*coord(def,0x6c)
         + coord(o,0x90+axis)*coord(def,0x70);
}
static U32 inspect_object(World *w,Byte *o,U32 k,Point t,U32 *how,float *distance) {
    if(!o || !fits(&w->objects,o,0x158) || ptr(o,0)!=game+0x2c6a208)
        return EMPTY_WORLD;
    float x=coord(o,0xa0)-t.x,y=coord(o,0xa4)-t.y,z=coord(o,0xa8)-t.z;
    float horiz=sq(x)+sq(z);
    if(!(horiz<2.5f*2.5f && sq(y)<3.f*3.f))return NO_NEIGHBOUR;
    *distance=horiz+sq(y);
    if(o[0x64]!=1 || ptr(o,0x40)!=w->man || number(o,0x128)!=k)return INACTIVE_SLOT;
    U32 type=number(o,0x124);
    if((type>>16)!=65535 || (type&65535)>=270)return UNSUPPORTED;
    Span mem={0};
    unsigned off=(type&65535)*8;
    if(!fits(&mem,w->defs,off+8))return DEFINITION;
    Byte *def=ptr(w->defs,off);
    if(!fits(&mem,def,0x98))return DEFINITION;
    if(horiz<.40f*.40f && sq(y)<1.25f*1.25f)*how=RAW;
    else {
        float u=component(o,def,0),v=component(o,def,4),p=component(o,def,8);
        float dx=x+u,dy=y+v,dz=z+p;
        if(!(sq(u)+sq(p)<=2.f*2.f && sq(v)<=2.5f*2.5f &&
             sq(dx)+sq(dz)<.12f*.12f && sq(dy)<.35f*.35f))return OUTSIDE;
        *distance=sq(dx)+sq(dy)+sq(dz);
        *how=PLACEMENT;
    }
    if(number(o,0xc8)!=UINT32_MAX || number(o,0xcc)!=UINT32_MAX ||
       number(o,0xd0)!=UINT32_MAX || (o[0x122]&2))return LINKED;
    U32 state=number(o,0x148);
    if(state!=0 && !(state==4 && (o[0x122]&1)))return UNAVAILABLE;
    if((number(o,0xb8)&number(o,0xbc)&number(o,0xc0)&number(o,0xc4))==UINT32_MAX)
        return NO_KEY;
    if(number(def,0x74)!=0)return NOT_BREAKABLE;
    if(number(def,0x94)>96)return PART_LIMIT;
    return 0;
}

static int identify(World *w,Point t,volatile Vote *v) {
    U32 found=UINT32_MAX,reason=EMPTY_WORLD;
    float best=20.f;
    v->geometry=0;v->slot=UINT32_MAX;v->type=UINT32_MAX;
    for(int i=0;i<4;i++)v->key[i]=0;
    for(U32 k=0;k<w->count;k++){
        Byte *o=ptr(w->items,8*k);
        if(!o)continue;
        U32 how=0;
        float distance=20.f;
        U32 why=inspect_object(w,o,k,t,&how,&distance);
        if(why){
            if(distance<best || (reason==EMPTY_WORLD && why==NO_NEIGHBOUR)){
                best=distance;reason=why;
            }
            continue;
        }
        if(found!=UINT32_MAX){v->reason=AMBIGUOUS;return 0;}
        found=k;
        v->slot=k;v->type=number(o,0x124);v->geometry=how;
        for(int i=0;i<4;i++)v->key[i]=number(o,0xb8+4*i);
    }
    v->reason=found==UINT32_MAX?reason:0;
    return found!=UINT32_MAX;
}
