/* SLPM-65008. DrawOmake checks Yuri and aim bit 0x80 before tail-calling
 * this function. Keep the JP center (320,232) and polygon pipeline. PAL
 * effect 224 uses two textures. Use geometry here so stage archives, VRAM
 * and the 217-entry JP effect tables stay untouched. */
typedef unsigned int u32;
typedef struct { float x, y; } Point;
#define get_packet ((void *(*)(void))0x38a878)
#define put_packet ((void (*)(void *))0x38a888)
#define polygon ((void *(*)(void *, const Point *, const u32 *, const Point *, int, int, int))0x3994d0)

#define P(x,y) {320.0f + (x), 232.0f + (y)}
/* Interleave the inner and outer edges of a 24-sided triangle strip. */
#define EDGE(x,y) P(19*(x),19*(y)), P(21*(x),21*(y))
#define ARC(a,b,c,d) EDGE(a,b), EDGE(c,d)
#define QUARTER(x,y) \
    ARC(x,0,.965926f*(x),.258819f*(y)), \
    ARC(.866025f*(x),.5f*(y),.707107f*(x),.707107f*(y)), \
    ARC(.5f*(x),.866025f*(y),.258819f*(x),.965926f*(y))
static const Point ring[] = {
    QUARTER(1,1), EDGE(0,1),
    EDGE(-.258819f,.965926f), EDGE(-.5f,.866025f), EDGE(-.707107f,.707107f),
    EDGE(-.866025f,.5f), EDGE(-.965926f,.258819f),
    QUARTER(-1,-1), EDGE(0,-1),
    EDGE(.258819f,-.965926f), EDGE(.5f,-.866025f), EDGE(.707107f,-.707107f),
    EDGE(.866025f,-.5f), EDGE(.965926f,-.258819f), EDGE(1,0)
};
#define RECT(a,b,c,d) {P(a,b), P(c,b), P(c,d), P(a,d)}
static const Point ticks[4][4] = {
    RECT(-33,-1,-12,1), RECT(12,-1,33,1),
    RECT(-1,-33,1,-12), RECT(-1,12,1,33)
};
static const Point dot[] = {
    P(-2,-4), P(2,-4), P(4,-2), P(4,2), P(2,4), P(-2,4), P(-4,2), P(-4,-2)
};
enum { N = sizeof ring / sizeof ring[0] };

void yuri_sight(void)
{
    static unsigned phase;
    u32 color[N];
    Point uv[N];
    void *p = get_packet();
    int i;
    /* The game's untextured helper still reads UVs. It converts AARRGGBB
     * to GS byte order. Flags 0x40 and 0x41 select blended strip and fan. */
    for (i = 0; i < N; ++i) {
        uv[i].x = uv[i].y = 0;
        color[i] = 0x6000ff00;
    }
    p = polygon(p, ring, color, uv, N, 0xfffffe, 0x40);
    for (i = 0; i < 4; ++i)
        p = polygon(p, ticks[i], color, uv, 4, 0xfffffe, 0x41);
    /* PAL's dot varies from 97 to 128 alpha. Avoid consuming game RNG. */
    unsigned t = phase++ & 63;
    unsigned alpha = 128 - (t < 32 ? t : 63 - t);
    for (i = 0; i < 8; ++i) color[i] = (alpha << 24) | 0xc02020;
    put_packet(polygon(p, dot, color, uv, 8, 0xfffffe, 0x41));
}
