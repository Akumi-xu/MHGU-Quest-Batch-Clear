#include <stdbool.h>
#include <stdint.h>

typedef uint32_t W;
typedef W (*Call)(W,W,W,W);
typedef W (*Call5)(W,W,W,W,W);
typedef struct { void *target, *detour, *original, *context; void **cell; bool context_hook; } Hook;
typedef struct { uint16_t major,minor,patch; char name[64]; } Init;
extern Hook forge_hook_create(void *,void *,void **);
extern W forge_mem_getMainTextAddr(void);
extern void forge_log(int,const char *,...);
extern int snprintf(char *,unsigned,const char *,...);
#define API __attribute__((visibility("default")))
#define PTR(p) ((W)(uintptr_t)(p))
#define AT(T,p,o) (*(T *)(uintptr_t)((p)+(o)))
#define U8(p,o) AT(uint8_t,p,o)
#define U16(p,o) AT(uint16_t,p,o)
#define U32(p,o) AT(W,p,o)
#define FUNC(off) ((Call)(uintptr_t)(base+(off)))
#define FN5(off) ((Call5)(uintptr_t)(base+(off)))
#define GLOBAL(off) U32(base,off)

enum { QUEST=0x188ad90, SELECTOR=0x188ae38, SAVE=0x1897f78, PROGRESS=0x18979f0,
       GUI=0x1899458, BOX=0x1858438, PAD=0x188c670, A=0x2000,B=0x4000,Y=0x8000,
       CLEAR_BITS=1068, SET_BITS=0xc70, SET_NEW_BITS=0xc80, SET_NOTICE_BITS=0xc90,
       CAPACITY=2048, PAGE_ROWS=8, NO_SET=255 };
typedef struct { W id; uint8_t sets[4], protection; } QuestProgress;
#include "progression.inc"
static W base,owner,queue[CAPACITY];
static unsigned count,done;
static bool ready;
enum Mode { PICK, CONFIRM, PAY, NOTICE };
static enum Mode mode;
static Call old_update,old_draw;
static char message[200],help[160];

static W widget(unsigned slot) {
    W screen=FUNC(0x55d2b4)(GLOBAL(GUI),0,0,0);
    return screen ? FUNC(0x65cb3c)(screen,slot,0,0) : 0;
}
static void sound(unsigned cue) { FUNC(0x54f260)(0,cue,0,0); }
static bool dialog(unsigned type) {
    if (!widget(8)) return false;
    return FN5(0x65f190)(type,PTR(message),type==1,0,0)!=0;
}
static int selected(W id) {
    for (unsigned i=0;i<count;i++) if (queue[i]==id) return (int)i;
    return -1;
}
static void remove_at(unsigned n) {
    for (unsigned i=n+1;i<count;i++) queue[i-1]=queue[i];
    --count;
}
static bool list(W ui) { return U8(ui,60)==5 || U8(ui,60)==11; }
static bool picking(W ui) {
    return list(ui) && U8(ui,61)==1 && !U8(ui,9272) && !U8(ui,165);
}
static W record(W id) {
    return FUNC(0x3b9fd4)(GLOBAL(SELECTOR),id,0,0);
}
static unsigned progress_index(W save,W id) {
    W index=id && save ? FUNC(0x526a38)(save+CLEAR_BITS,id,0,0) : 0;
    return index && index<sizeof(progression)/sizeof(*progression) && progression[index].id==id ? index : 0;
}

static bool get_bit(W save,unsigned offset,unsigned index) {
    return (U8(save,offset+index/8) & (1u<<(index%8)))!=0;
}
static void put_bit(W save,unsigned offset,unsigned index) {
    U8(save,offset+index/8)|=1u<<(index%8);
}
static bool unlock_set(unsigned set) { return set==48 || set==99; }
static bool set_complete(W save,unsigned set,unsigned candidate,bool include_queue) {
    for (unsigned i=1;i<sizeof(progression)/sizeof(*progression);i++) {
        const QuestProgress *member=&progression[i];
        if (!member->id || i==candidate || get_bit(save,CLEAR_BITS,i)) continue;
        for (unsigned j=0;j<sizeof(member->sets) && member->sets[j]!=NO_SET;j++)
            if (member->sets[j]==set && (!include_queue || selected(member->id)<0)) return false;
    }
    return true;
}
static const char *protection(W save,unsigned index,bool include_queue) {
    if (!index) return "任务进度资料不可用，请正常承接并结算";
    const QuestProgress *quest=&progression[index];
    switch (quest->protection) {
        case 1: return "剧情、关键或紧急任务，请正常承接并结算";
        case 2: return "村民委托任务，请正常承接并结算后交付委托";
        case 3: return "此任务涉及解锁或轮换，请正常承接并结算";
        case 4: return "特殊任务，请正常承接并结算";
    }
    if (!get_bit(save,CLEAR_BITS,index)) {
        for (unsigned j=0;j<sizeof(quest->sets) && quest->sets[j]!=NO_SET;j++) {
            unsigned set=quest->sets[j];
            if (unlock_set(set) && set_complete(save,set,index,include_queue))
                return "这是解锁隐藏任务所需的最后一项，请正常承接并结算";
        }
    }
    return 0;
}

static void register_sets(W save,unsigned index) {
    const QuestProgress *quest=&progression[index];
    for (unsigned j=0;j<sizeof(quest->sets) && quest->sets[j]!=NO_SET;j++) {
        unsigned set=quest->sets[j];
        if (unlock_set(set) || get_bit(save,SET_BITS,set) || !set_complete(save,set,0,false)) continue;
        put_bit(save,SET_BITS,set);
        put_bit(save,SET_NEW_BITS,set);
        put_bit(save,SET_NOTICE_BITS,set);
        forge_log(1,"[quest-batch] quest set %u registered (quest %u)",set,quest->id);
    }
}

typedef struct { uint16_t id,qty; } Item;
typedef struct { Item items[24]; unsigned slots; } Rewards;
static W random_word(void) { return FUNC(0x3f8344)(GLOBAL(0x188ca48),0,0,0); }

/* Stock sResult gives each main row at most eight draws. In town the quest
   has no captured monster, broken part or subquest result. */
static unsigned row_size(W data,unsigned row) {
    W hunter=FUNC(0x275a30)(GLOBAL(0x1885b58),0,0,0);
    int n=(row ? 2 : 4)+AT(int8_t,data,84+row);
    if (hunter && (FUNC(0x26fe10)(hunter,16,0,0) ||
        (FUNC(0x26fe10)(hunter,17,0,0) && (random_word()&1)))) ++n;
    unsigned chance=hunter ? FUNC(0x3822bc)(0,0,0,0) : 22;
    while (n<8 && (random_word()&31)<chance) ++n;
    return n<1 ? 1 : n>8 ? 8 : (unsigned)n;
}

static bool roll_table(Rewards *out,W resource,W data,unsigned row,unsigned *extra) {
    if (!resource || U32(resource,100)==0) return false;
    W table=FUNC(0x39cadc)(resource,0,0,0);
    if (!table) return false;
    unsigned start=0;
    for (unsigned g=0;g<8;g++) {
        unsigned flag=U8(table,4+g), entries=U8(table,12+g);
        if (!flag) break;
        if (start+entries>=40) return false;
        W choices=table+20+start*4;
        start+=entries+1;
        if (!entries) continue;
        if (U8(choices,entries*4)!=255) return false;
        unsigned n;
        if (row<2) {
            if (!row && flag==4) continue;
            n=row_size(data,row);
        } else {
            /* Unconditional and main-objective success groups in sResult. */
            n=flag==3 ? 1 : flag==5 ? 3 : flag==48 ? 2 : 0;
            if (n>8-*extra) n=8-*extra;
            *extra+=n;
        }
        if (n) {
            W target=PTR(out->items);
            if (out->slots+n>24) return false;
            unsigned rolled=FN5(0x38211c)(PTR(&target),out->slots,choices,n,row<2 && flag==1);
            if (rolled!=n) return false;
            out->slots+=n;
        }
        if (row<2) break;
    }
    return true;
}
enum RollState { LOADING, FAILED, ROLLED };
static W arc;
static unsigned waited;
static void release_archive(void) {
    if (arc) FUNC(0x887660)(arc,0,0,0);
    arc=0;
    waited=0;
}
static enum RollState roll(W id,W data,Rewards *out) {
    char path[64];
    W mgr=GLOBAL(0x2126a64);
    Call load=(Call)(uintptr_t)U32(U32(mgr,0),48);
    snprintf(path,sizeof(path),"loc/arc/quest/q%07u",id);
    if (!arc) arc=load(mgr,base+0x2124df0,PTR(path),1);
    if (!arc) return FAILED;
    unsigned flags=U32(arc,80);
    if ((flags&0x50) || ++waited>900) {
        forge_log(3,"[quest-batch] archive %s flags %x",path,flags);
        release_archive();
        return FAILED;
    }
    if (!(flags&1)) return LOADING;
    W res=0,children=U32(arc,100),num=U32(arc,104);
    for (unsigned i=0;children && i<num;i++) {
        W child=U32(children,4*i);
        if (child && U32(child,0)==base+0x17538a0) { res=child; break; }
    }
    W link=res ? FUNC(0x39c190)(res,0,0,0) : 0;
    if (!link) forge_log(3,"[quest-batch] %s flags %x children %u link %x",path,U32(arc,80),num,res);
    bool ok=link!=0;
    unsigned extra=0;
    for (unsigned r=0;ok && r<4;r++) {
        ok=roll_table(out,U32(link,36+4*r),data,r,&extra);
        if (!ok) forge_log(3,"[quest-batch] quest %u invalid reward row %u resource %x",id,r,U32(link,36+4*r));
    }
    release_archive();
    return ok ? ROLLED : FAILED;
}

/* Reserve capacity for the entire quest before touching inventory. */
static bool fits(Rewards *drops,W save,W box) {
    unsigned flags=U32(save,2392);
    unsigned size=1000+200*(((flags>>21)&1)+((flags>>22)&1))+300*FUNC(0x525878)(save,0,0,0);
    unsigned empty=0,need=0;
    for (unsigned j=0;j<size;j++) if (!U16(box,26+j*4)) ++empty;
    for (unsigned i=0;i<drops->slots;i++) {
        Item *it=&drops->items[i];
        if (!it->id) continue;
        W detail=FUNC(0x194228)(GLOBAL(0x18583a8),it->id,0,0);
        if (!detail) return false;
        if (U8(detail,22)) { it->id=0; continue; } /* appraisal object, not a box material */
        for (unsigned j=i+1;j<drops->slots;j++) {
            Item *other=&drops->items[j];
            if (other->id==it->id) { it->qty+=other->qty; other->id=0; }
        }
        unsigned room=0;
        for (unsigned j=0;j<size;j++) if (U16(box,26+j*4)==it->id)
            room+=99-U16(box,28+j*4);
        if (it->qty>room) need+=(it->qty-room+98)/99;
    }
    return need<=empty;
}

static const char *settle(W ui,W id,bool *waiting) {
    W save=GLOBAL(SAVE),box=GLOBAL(BOX),data=record(id);
    unsigned index=progress_index(save,id);
    const char *reason=protection(save,index,false);
    if (reason) return reason;
    if (!box || !data) return "任务资料不可用";
    Rewards drops={0};
    enum RollState state=roll(id,data,&drops);
    if (state==LOADING) { *waiting=true; return 0; }
    if (state==FAILED) return "无法读取此任务的报酬表";
    if (!fits(&drops,save,box)) return "道具箱空间不足或素材不可入箱";
    unsigned total=0;
    for (unsigned i=0;i<drops.slots;i++) {
        Item it=drops.items[i];
        if (!it.id) continue;
        while (it.qty) {
            unsigned n=it.qty>99 ? 99 : it.qty;
            FUNC(0x1990dc)(box,it.id,n,0);
            total+=n;
            it.qty-=n;
        }
    }
    FUNC(0x523f30)(save+CLEAR_BITS,id,1,0);
    FUNC(0x523e44)(save+CLEAR_BITS,id,1,0);
    register_sets(save,index);
    for (unsigned i=0;i<PAGE_ROWS;i++) {
        W visible=U32(ui,72+i*4);
        if (visible) U8(ui,4496+i)=FUNC(0x523da4)(save+CLEAR_BITS,visible,0,0)!=0;
    }
    forge_log(1,"[quest-batch] quest %u complete, %u material units",id,total);
    return 0;
}

static W update(W ui,W b,W c,W d) {
    if (!ready) return old_update(ui,b,c,d);
    if (owner!=ui || !list(ui)) {
        release_archive();
        owner=ui; count=0; done=0; mode=PICK;
        return old_update(ui,b,c,d);
    }
    if (mode==CONFIRM || mode==NOTICE) {
        W choice=FUNC(0x65f270)(0,0,0,0);
        if (choice!=1 && choice!=2) return 0;
        FUNC(0x65f118)(0,0,0,0);
        mode=mode==CONFIRM && choice==1 ? PAY : PICK;
        return 0;
    }
    if (mode==PAY) {
        bool waiting=false;
        const char *error=settle(ui,queue[0],&waiting);
        if (waiting) return 0;
        release_archive();
        if (!error) { ++done; remove_at(0); }
        if (error || !count) {
            if (done && GLOBAL(PROGRESS)) FUNC(0x50cbd0)(GLOBAL(PROGRESS),GLOBAL(SAVE),0,0);
            if (error) snprintf(message,sizeof(message),"已完成 %u 项。任务 %u：%s。",done,queue[0],error);
            else snprintf(message,sizeof(message),"已完成 %u 项任务，素材已结算。",done);
            mode=dialog(3) ? NOTICE : PICK;
        }
        return 0;
    }
    if (picking(ui)) {
        W pad=GLOBAL(PAD), pressed=U32(pad,27644);
        if (pressed&B && count) { count=0; sound(2); return 0; }
        if (pressed&Y) {
            unsigned row=U16(ui,68);
            if (row>=PAGE_ROWS || row>=U16(ui,70) || !U8(ui,4488+row)) { sound(3); return 0; }
            W id=U32(ui,72+row*4);
            int index=selected(id);
            if (index>=0) remove_at((unsigned)index);
            else {
                W save=GLOBAL(SAVE);
                const char *reason=protection(save,progress_index(save,id),true);
                if (reason) {
                    snprintf(message,sizeof(message),"%s。",reason);
                    forge_log(1,"[quest-batch] quest %u blocked: %s",id,reason);
                    sound(3);
                    if (dialog(3)) mode=NOTICE;
                    return 0;
                }
                if (count==CAPACITY) { sound(3); return 0; }
                queue[count++]=id;
            }
            sound(1);
            return 0;
        }
        if ((pressed&A) && count) {
            snprintf(message,sizeof(message),"直接完成所选的 %u 项任务，并将素材送入道具箱？",count);
            done=0;
            if (dialog(1)) mode=CONFIRM;
            return 0;
        }
    }
    return old_update(ui,b,c,d);
}

static W draw(W ui,W b,W c,W d) {
    W result=old_draw(ui,b,c,d);
    if (!ready || !picking(ui) || owner!=ui) return result;
    W panel=U32(ui,5168);
    for (unsigned i=0;panel && count && i<PAGE_ROWS;i++) {
        W id=U32(ui,72+4*i);
        if (id && selected(id)>=0) {
            W data=record(id);
            if (!data) continue;
            const char *name=(const char *)(uintptr_t)FUNC(0x3b57d0)(data,0,0,0);
            char label[256];
            snprintf(label,sizeof(label),"[+] %s",name ? name : "");
            FUNC(0x56ea08)(panel,16+i,4,PTR(label));
        }
    }
    if (mode!=PICK) return result;
    W hint=widget(4);
    if (hint) {
        if (count) snprintf(help,sizeof(help),"已选 %u 项　Y 勾选/取消　A 结算素材　B 清空",count);
        else snprintf(help,sizeof(help),"A 承接任务　Y 勾选直接完成");
        ((Call)(uintptr_t)U32(U32(hint,0),100))(hint,PTR(help),0,0);
        U16(hint,90)=0xfffe; /* Let the stock help replace this on navigation. */
    }
    return result;
}
API void forge_onLoad(Init *p) {
    p->major=2; p->minor=0; p->patch=0;
    const char name[]="GU Quest Batch Clear";
    for (unsigned i=0;i<sizeof(name);i++) p->name[i]=name[i];
}
API void forge_onInit(void) {
    base=forge_mem_getMainTextAddr();
    if (GLOBAL(0x781e60)!=0xe92d48f0 || GLOBAL(0x781e64)!=0xe24dd008 ||
        GLOBAL(0x782af8)!=0xe92d47f0 || GLOBAL(0x782afc)!=0xe24dd018) return;
    forge_hook_create((void *)(base+0x782af8),draw,(void **)&old_draw);
    if (old_draw) forge_hook_create((void *)(base+0x781e60),update,(void **)&old_update);
    ready=old_update && old_draw;
    forge_log(ready?1:3,"[quest-batch] hooks %s",ready?"ready":"unavailable");
}
