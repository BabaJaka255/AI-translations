/* Japanese SLPM-65008 adaptation of PAL effect 217. The stage loaders
 * supply the camera position and directional light. Coordinates below
 * are GS subpixels relative to 0x8000, not framebuffer addresses. */
typedef unsigned long long U64;
typedef unsigned int U32;
typedef unsigned char U8;
#define A16 __attribute__((aligned(16)))
#define stage (*(volatile unsigned *)0x494620)
#define camera ((volatile float *)0x4b8a90)
#define light ((volatile float *)0x4b8bc0)
#define load_all ((void (*)(void))0x2f1600)
#define texture ((int (*)(const char *))0x2f81f8)
#define view ((void (*)(void *))0x2f45a0)
#define project ((void (*)(int *,const float *))0x2f94b4)
#define blend ((void (*)(int))0x2f7848)
#define mode ((void (*)(int))0x2f7868)
#define test ((void (*)(int))0x2f6c90)
#define bind ((void (*)(int))0x2f7f78)
#define sprite ((void (*)(U64 *))0x2f6ee0)
#define zbuf ((void (*)(U64 *))0x38ab30)
#define transfer ((void (*)(void *,int,int,int,int,int,int,int))0x3bc7c8)
#define copy_z ((void (*)(void *,void *))0x3bc908)
#define flush ((void (*)(int))0x3dc3a0)
#define sync ((int (*)(int))0x3bc2c8)

static int handles[5], active, sample, visible;
static const struct { U8 id, size; short distance; } ghosts[] = {
    {0,16,0},{0,2,64},{0,3,82},{0,3,-68},{1,20,129},{1,3,-43},
    {2,6,107},{2,40,149},{3,4,108},{3,12,35},{3,4,31},{3,6,38},
    {3,6,-70},{4,4,52},{4,14,94},{4,8,91},{4,4,95},{4,8,-20}
};

void flare_load(void)
{
    static const char *const names[] = {"effect/data/lens4.rh2","effect/data/lens_a.rh2",
        "effect/data/lens_b.rh2","effect/data/lens_c.rh2","effect/data/lens_d.rh2"};
    active = sample = visible = 0;
    load_all();
    unsigned s = stage;
    if (s != 0 && s != 18 && s != 76 && s-34 > 2) return;
    for (int i=0;i<5;i++)
        if ((handles[i]=texture(names[i]))<0) return;
    active = s+1;
}

/* Only read a tile when the projected source lies within the JP viewport.
 * Keep the response for eight frames, as in PAL 0x2e0850. */
int flare_sync(int arg)
{
    int r=sync(arg);
    if (sample) {
        U64 z=0;
        U8 cmd[112] A16, raw[128];
        U8 *buf=(U8 *)(((U32)raw+63)&~63u);
        int x=sample&1023,y=sample>>10;
        sample=0;
        zbuf(&z);
        if (((z>>24)&15)!=1) return r;
        transfer(cmd,(z&511)*32,10,0x31,x&~3,y&~3,4,4);
        flush(0);
        copy_z(cmd,buf);
        U8 *p=buf+3*((x&3)+4*(y&3));
        if (!p[2] && p[1]<128) visible=8;
        else if (visible) --visible;
    }
    return r;
}

static const float zero[4] A16={0,0,0,1};
static U64 xyz(int x,int y,U32 z)
{
    return (U64)z<<32 | (U32)y<<16 | (U32)x;
}
void flare_draw(void)
{
    if (!active || stage+1!=active) return;
    float pos[4] A16;
    int v[4] A16;
    U64 packet[6] A16;
    for (int i=0;i<3;i++) pos[i]=camera[i]+500.0f*light[11+i];
    pos[3]=1;
    view(pos);
    project(v,zero);
    int x=v[0]-32768, y=v[1]-32768;
    if (v[3]<=0 || (unsigned)(x+5120)>=10240 || (unsigned)(y+3584)>=7168) {
        visible=0;
        return;
    }
    sample=((y>>4)+224)*1024+(x>>4)+320;
    blend(2);
    mode(0);
    test(0);
    packet[1]=0;
    packet[2]=0x08000800;
    for (int i=0;i<(visible?18:1);i++) {
        int id=ghosts[i].id;
        if (!i || id!=ghosts[i-1].id) bind(handles[id]);
        int d=ghosts[i].distance;
        int cx=v[0]-x*d/64, cy=v[1]-y*d/64;
        int h=ghosts[i].size*64;
        if (!i && active!=1 && active!=19) h/=2;
        U32 z=i?0xf00000:v[2];
        packet[0]=h<=192?0x60404040:0x60808080;
        packet[3]=xyz(cx-h,cy-h,z);
        packet[4]=xyz(cx+h,cy+h,z);
        sprite(packet);
    }
}
