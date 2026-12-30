typedef unsigned char u8;
typedef unsigned int u32;
typedef struct {
  short x, y, u, v;
  u8 kind, front, back;
} Node;
#include "world.h"
#define DATA ((volatile u8 *)0x40000800)
#define PTR ((volatile u32 *)0x40000098)
#define INC ((volatile u32 *)0x40000124)
#define DS(n, y) DATA[64 + (n) * 100 + (y)]
#define MIN(a, b) ((a) < (b) ? (a) : (b))
#define MAX(a, b) ((a) > (b) ? (a) : (b))
typedef struct {
  int x, y, angle, time, mode, hp, armor, ammo, kills, gate, shot, hit, pressed;
  int orb, ox, oy, dx, dy, resultTicks, grin;
} Game;
#define g (*(Game *)0x40001800)
typedef struct {
  int x, y, c, s, remaining, heading;
  short depth[40];
  u8 material[40];
  u8 doorDepth[40], doorTop[40], doorEnd[40];
  // Each of the two portals can contribute a span in every column.
  int portalCount;
  struct { u8 x, top, end; } portals[2 * 40];
} View;
#define view (*(View *)0x40001900)
static const u8 plane[40] = {0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2,
                             2, 2, 2, 2, 2, 2, 7, 7, 7, 7, 8, 8, 8, 8,
                             8, 8, 8, 8, 9, 9, 9, 9, 9, 9, 9, 9};
static const u8 bits[40] = {
    16, 32, 64, 128, 128, 64, 32, 16, 8, 4, 2, 1, 1, 2, 4, 8, 16, 32, 64, 128,
    16, 32, 64, 128, 128, 64, 32, 16, 8, 4, 2, 1, 1, 2, 4, 8, 16, 32, 64, 128};
static void dot(int x, int y) {
  if ((unsigned)x < 40 && (unsigned)y < 96)
    DS(plane[x], y) |= bits[x];
}
__attribute__((noinline)) static void number(int x, int y, int value, int ink) {
  const u8 *glyph = digits + value * 5;
  for (int row = 0; row < 5; row++) {
    DS(3, y + row) = ink;
    for (int bit = 0; bit < 3; bit++)
      if (glyph[row] & (8 >> bit)) dot(x + bit, y + row);
  }
}
// Expand the prepacked screen rows directly into the six TIA streams.
__attribute__((noinline)) static void staticLine(int y, int offset, int rows, int scale, int ink) {
  const u8 *art = screenArt + offset;
  for (int row = 0; row < rows; row++, art += 6) {
    for (int i = 0; i < scale; i++, y++) {
      DS(0,y) = art[0]; DS(1,y) = art[1]; DS(2,y) = art[2];
      DS(7,y) = art[3]; DS(8,y) = art[4]; DS(9,y) = art[5];
      DS(3,y) = ink;
    }
  }
}

// Front-to-back BSP traversal. Clip near-plane crossings before projecting.
// Perspective-correct reciprocal depth is linear across a screen span.
static void visit(int n) {
  if (n == 255 || !view.remaining)
    return;
  const Node *w = tree + n;
  int x = w->x - view.x, y = w->y - view.y, u = w->u - view.x,
      v = w->v - view.y;
  int positive = x * v - y * u >= 0;
  visit(positive ? w->front : w->back);
  if (!view.remaining)
    return;
  int c = view.c, s = view.s;
  int a = (x * c + y * s) >> 8, b = (u * c + v * s) >> 8;
  int l = (y * c - x * s) >> 8, r = (v * c - u * s) >> 8;
  if (a > b) {
    int t = a;
    a = b;
    b = t;
    t = l;
    l = r;
    r = t;
  }
  if (b > 24) {
    if (a < 24) {
      int fraction = ((24 - a) * recip[b - a]) >> 8;
      l += ((r - l) * fraction) >> 12;
      a = 24;
    }
    int ia = recip[a], ib = recip[b];
    int left = 20 + ((l * ((ia * 27) >> 5) + 16384) >> 15);
    int right = 20 + ((r * ((ib * 27) >> 5) + 16384) >> 15);
    if (right < left) {
      int t = left;
      left = right;
      right = t;
      t = ia;
      ia = ib;
      ib = t;
    }
    if (right > 0 && left < 40 && right > left) {
      int span = right - left;
      int step = (ib - ia) * (int)recip[MIN(5129, span)] >> 12;

      if (span < 16)
        step = ((ib - ia) * (int)recip[span * 16]) >> 8;
      int start = MAX(0, left);
      int d = (ia << 8) + (start - left) * step;
      for (int j = start; j < MIN(40, right); j++, d += step) {
        if (view.depth[j])
          continue;
        view.depth[j] = MIN(32000, MAX(1, d >> 8));
        view.material[j] = w->kind | (w->y == w->v ? 8 : 0);
        view.remaining--;
      }
    }
  }
  visit(positive ? w->back : w->front);
}
static int open(int x, int y) {
  if ((unsigned)x >= 256 || (unsigned)y >= 192 ||
      !(cells[y >> 3] & (1u << (x >> 3))))
    return 0;
  for (int i = 0; i < 16; i += 4)
    if (x >= boxes[i] && x < boxes[i + 2] && y >= boxes[i + 1] &&
        y < boxes[i + 3])
      return 0;
  return 1;
}
static int toxic(int x, int y) {
  if (x < 184 || x >= 228 || y > 120)
    return 0;
  return (unsigned)(y - paths[(x - 184) >> 3]) >= 15;
}
// The 100-byte streams are word aligned. Fill four rows per read/modify/write
// in the interior and keep the two partial ends byte-exact.
static void span(volatile u8 *col, int bit, int y, int end, int striped) {
  unsigned mask = striped ? bit * 0x00010001u : bit * 0x01010101u;
  if (striped && (y & 1)) mask <<= 8;
  for (; y < end && (y & 3); y++)
    if (mask & (255u << ((y & 3) * 8))) col[y] |= bit;
  for (; y + 4 <= end; y += 4)
    *(volatile u32 *)(col + y) |= mask;
  if (striped && (mask & 255) == 0) y++;
  for (; y < end; y += striped ? 2 : 1) col[y] |= bit;
}
// A doorway is an overhead span, leaving the already projected room visible
// below.
static void portal(int planeX, int lo, int hi) {
  for (int x = 0; x < 40; x++) {
    int dx = view.c + ((view.s * (19 - x) * 38) >> 10);
    if (dx < 48)
      continue;
    int d = ((planeX - g.x) * recip[dx]) >> 12;
    if (d < 9 || d > 74 || view.depth[x] * d > 65536)
      continue;
    int dy = view.s + ((view.c * (x - 19) * 38) >> 10);
    int across = g.y + ((dy * d) >> 8);
    if (across < lo || across > hi)
      continue;
    int h = recip[d * 16] >> 7;
    int nearPost = across < lo + 3 || across > hi - 3;
    int stop = nearPost ? MIN(81, 40 + h) : 40 - h;
    int top = MAX(0, 40 - 2 * h);
    span(&DS(plane[x], 0), bits[x], top, stop, nearPost);
    if (!nearPost && stop > top) {
      DS(3, stop - 1) = 0x2c;
      if (stop > top + 1) DS(3, stop - 2) = 0x0c;
    }
    // Replay both layers, even when the nearer one hides an actor.
    // Close lintels may end above the screen. Never wrap a negative
    // end into the unsigned replay buffer. Preserve actor clipping below.
    if (stop > top) {
      int i = view.portalCount++;
      view.portals[i].x = x | (nearPost ? 64 : 0);
      view.portals[i].top = top;
      view.portals[i].end = stop;
    }
    if (!view.doorDepth[x] || d < view.doorDepth[x]) {
      view.doorDepth[x] = d;
      view.doorTop[x] = top;
      view.doorEnd[x] = stop;
    }
  }
}
__attribute__((noinline)) static void floorColumn(volatile u8 *col, int bit, int x,
                                                  int start, int carpet) {
  int dx = view.c + ((view.s * (19 - x) * 38) >> 10);
  int dy = view.s + ((view.c * (x - 19) * 38) >> 10);
  if (carpet) {
    // The carpet is a rectangle. Both coordinates vary monotonically
    // along the ray. Reject whole columns before sampling the boundary.
    int near = recip[(82 + (start & 1) - 40) * 8], far = recip[(start - 40) * 8];
    int ax = g.x + ((dx * near) >> 16), bx = g.x + ((dx * far) >> 16);
    int ay = g.y + ((dy * near) >> 16), by = g.y + ((dy * far) >> 16);
    if (MAX(ax, bx) < 69 || MIN(ax, bx) >= 124 ||
        MAX(ay, by) < 76 || MIN(ay, by) >= 109) {
      span(col, bit, start, 84, 0);
      return;
    }
    if (MIN(ax, bx) >= 69 && MAX(ax, bx) < 124 &&
        MIN(ay, by) >= 76 && MAX(ay, by) < 109) return;
    for (int y = start; y < 84; y += 2) {
      int range = recip[(y - 40) * 8];
      int wx = g.x + ((dx * range) >> 16), wy = g.y + ((dy * range) >> 16);
      if ((unsigned)(wx - 69) >= 55 || (unsigned)(wy - 76) >= 33) {
        col[y] |= bit;
        if (y < 83) col[y + 1] |= bit;
      }
    }
  } else {
    for (int y = start; y < 84; y += 2) {
      int range = recip[(y - 40) * 8];
      int wx = g.x + ((dx * range) >> 16), wy = g.y + ((dy * range) >> 16);
      if (!toxic(wx, wy)) {
        col[y] |= bit;
        if (y < 83) col[y + 1] |= bit;
      }
    }
  }
}
static void draw(int first, int last) {
  if (!first) {
    // The BSP is static. Reuse its depth and material columns while
    // stationary, but always redraw lights, floor, portals and actors.
    if (view.x != g.x * 16 || view.y != g.y * 16 || view.heading != g.angle) {
      view.x = g.x * 16;
      view.y = g.y * 16;
      view.heading = g.angle;
      view.c = sine[g.angle + 64];
      view.s = sine[g.angle];
      view.remaining = 40;
      for (int i = 0; i < 40; i++) view.depth[i] = 0;
      visit(0);
      view.portalCount = -1; // Rebuild in the second call, after wall drawing.
    }
  }
  int stairs = g.y < 73, dark = g.y >= 120 && g.x > 210,
      pool = g.x >= 166 && !dark;
  int base = dark ? 2 : pool ? 6 : stairs ? 8 : g.x > 104 ? 6 : 0xf4;
  int sky = g.x < 70 && g.angle > 22 && g.angle < 92;
  int carpet = g.x < 100 && !stairs;
  int lookingUp = g.angle >= 164 && g.angle <= 220 && g.x >= 44 && g.x < 90;
  if (!first)
    for (int y = 0; y < 84; y++) {
      int light = base + (y < 28 ? 2 : 0);
      if ((y & 15) == 0)
        light = base & 0xf0;
      if (dark && ((g.time >> 3) & 5) == 0)
        light = 8;
      DS(3, y) = y >= 55 ? (pool     ? ((y & 7) == 0 ? 0x2e : 0x28)
                            : stairs ? ((y & 7) < 2 ? 12 : 6)
                                     : 4)
                         : light;
      DS(4, y) = y < 42   ? (sky && y > 18 ? 0x9c : 2)
                 : pool   ? (0xc2 + (((y + (g.time >> 3)) & 7) < 2 ? 4 : 0))
                 : carpet ? 0x82
                          : 2;
    }
  int drawnThrough = first;
  for (int x = first; x < last; x++) {
    int h = MIN(48, (view.depth[x] * 32) >> 12);
    int m = view.depth[x] ? view.material[x] : 0;
    int top = MAX(0, 40 - h - (m % 8 == 2 ? (h * 3 >> 3) : 0)),
        bottom = MIN(84, 41 + h);
    if ((m & 7) == 3)
      top = 39;
    volatile u8 *col = &DS(plane[x], 0);
    int bit = bits[x];
    // Adjacent columns in one TIA register can share the same writes
    // when their projected height and material agree exactly.
    if (x >= drawnThrough) {
      int mask = bit;
      drawnThrough = x + 1;
      while (drawnThrough < last && plane[drawnThrough] == plane[x] &&
             view.depth[drawnThrough] && view.material[drawnThrough] == m &&
             MIN(48, view.depth[drawnThrough] >> 7) == h) {
        mask |= bits[drawnThrough++];
      }
      span(col, mask, top, bottom, m & 8);
      if ((m & 7) == 3) span(col, mask, 0, 16, 0);
    }
    if (lookingUp) {
      for (int y = MAX(bottom, 46); y < 82; y++) {
        int limit = 6 + ((y - 46) >> 2);
        if (x >= 20 - limit && x <= 20 + limit && ((y + g.y) & 7) > 1)
          col[y] |= bit;
      }
      continue;
    }
    if ((pool || carpet) && bottom < 84)
      floorColumn(col, bit, x, MAX(55, bottom), carpet);
  }
}
#include "game.h"
static void sound(void) {
  int t = g.time;
  unsigned note = notes[(t >> 2) & 511];
  unsigned beat = kit[rhythm[(t >> 3) & 255] + (t & 7)];
  DS(13, 0) = note >> 8;
  DS(15, 0) = (note >> 3) & 31;
  DS(17, 0) = envelope[(note & 7) * 4 + (t & 3)];
  DS(12, 0) = 8;
  DS(14, 0) = g.shot ? g.shot + 4 : beat >> 3;
  DS(16, 0) = g.shot ? 12 : beat & 7;
}
static void start(int mode) {
  for (int i = 0; i < sizeof(Game) / 4; i++)
    ((volatile int *)&g)[i] = 0;
  view.x = -1; // Invalidate the cached projection on reset.
  g.x = 40;
  g.y = 84;
  g.hp = 5;
  g.mode = mode;
}
// BX returns to the driver's ARM state on an ARM7TDMI.
__attribute__((section(".entry"), naked)) void frame(void) {
  __asm__ volatile("push {r4,lr}\nbl tick\npop {r4}\npop {r0}\nbx r0");
}
void tick(void) {
  if (DATA[0] == 2) {
    if (!DATA[5])
      return;
    draw(13, 40);
    if (view.portalCount < 0) {
      view.portalCount = 0;
      for (int x = 0; x < 40; x++) view.doorDepth[x] = 0;
      if (g.x > 63 && g.x < 135)
        portal(135, 70, 114);
      if (g.x > 107 && g.x < 178)
        portal(178, 89, 120);
    } else {
      for (int i = 0; i < view.portalCount; i++) {
        int x = view.portals[i].x & 63;
        int end = view.portals[i].end;
        if (!(view.portals[i].x & 64)) {
          DS(3, end - 1) = 0x2c;
          if (end > view.portals[i].top + 1) DS(3, end - 2) = 0x0c;
        }
        span(&DS(plane[x], 0), bits[x], view.portals[i].top, view.portals[i].end,
             view.portals[i].x & 64);
      }
    }
    play(DATA[6], DATA[7]);
    sound();
    DS(22, 0) = g.kills;
    DS(23, 0) = g.hp;
    DS(24, 0) = g.mode;
    DS(25, 0) = g.gate;
    DS(19, 0) = g.x;
    DS(20, 0) = g.y;
    DS(21, 0) = g.angle;
    g.time++;
    return;
  }
  DATA[5] = 0;
  for (int i = 0; i < 29; i++) {
    PTR[i] = (64 + i * 100) << 16;
    INC[i] = 128;
  }
  for (int i = 0; i < 12; i++)
    for (int j = 0; j < 96; j += 4)
      *(volatile unsigned *)&DS(i, j) = 0;
  for (int i = 12; i < 18; i++)
    DS(i, 0) = 0;
  DS(18, 0) = 68;
  if (DATA[0] || !(DATA[3] & 1))
    start(0);
  int key = DATA[1] & 240, fire = !(DATA[2] & 128);
  if (g.mode == 0) {
    staticLine(5, ART_HANGAR, 5, 3, 0x38);
    staticLine(22, ART_2600_FX, 5, 3, 0x2e);
    // Sprite starts three color clocks in. Leave air before the p.
    static const u8 initial[] = {128,128,180,170,170,170,170,0,0};
    DS(18,0) = 3;
    staticLine(42, ART_CREDIT, 9, 2, 0x9c);
    for (int i=0; i<18; ++i) {
      DS(5,42+i) = initial[i>>1];
      DS(10,41+i) = 0x9c;
    }
    staticLine(61, ART_NEET, 5, 2, 0x9c);
    for (int x = 4; x < 36; x++) {
      dot(x, 2);
      dot(x, 39);
    }
    DS(3, 2) = DS(3, 39) = 0x44;
    if (!(g.time & 32))
      staticLine(74, ART_PRESS_FIRE, 5, 2, 0x2c);
    if (fire)
      start(1);
    else if (g.time > 200)
      start(2);
  } else if (g.mode <= 2) {
    if (g.mode == 2) {
      if (fire || key != 240 || g.time >= 3328) {
        start(0);
        return;
      }
      key = tour[g.time];
      fire = !(key & 1);
    }
    g.angle = (g.angle + (!(key & 128) ? 2 : 0) - (!(key & 64) ? 2 : 0)) & 255;
    int dir = !(key & 16) ? 1 : !(key & 32) ? -1 : 0;
    int nx = g.x + dir * ((sine[g.angle + 64] + 64) >> 7);
    int ny = g.y + dir * ((sine[g.angle] + 64) >> 7);
    if (open(nx, g.y) && (nx < 144 || g.gate))
      g.x = nx;
    if (open(g.x, ny))
      g.y = ny;
    int trigger = fire && !g.pressed;
    g.pressed = fire;
    DATA[5] = 1;
    DATA[6] = trigger;
    DATA[7] = dir != 0;
    draw(0, 13);
    return;
  } else {
    int won = g.mode == 3;
    staticLine(5, won ? ART_HANGAR : ART_GAME, 5, 1, won ? 0x28 : 0x48);
    staticLine(13, won ? ART_FINISHED : ART_OVER, 5, 1, 0x48);
    // Use repeated subtraction to avoid pulling division helpers into the cart.
    volatile int ticks = MIN(59999, g.time);
    char clock[] = "000";
    while (ticks >= 6000) { ticks -= 6000; clock[0]++; }
    while (ticks >= 600) { ticks -= 600; clock[1]++; }
    while (ticks >= 60) { ticks -= 60; clock[2]++; }
    staticLine(25, ART_TIME, 5, 1, 8);
    for (int i = clock[0] == '0'; i < 3; i++)
      number(28 + 4*i, 25, clock[i] - '0', 8);
    staticLine(34, ART_KILLS, 5, 1, 8);
    number(36, 34, g.kills, 8);
    staticLine(43, ART_ARMOR, 5, 1, 8);
    number(36, 43, g.armor, 8);
    if (won) {
      staticLine(55, ART_ENTERING, 5, 1, 8);
      staticLine(63, ART_NUCLEAR, 5, 1, 0x28);
      staticLine(70, ART_PLANT, 5, 1, 0x28);
    }
    if (!(g.resultTicks++ & 32)) staticLine(84, ART_PRESS_FIRE, 5, 1, 0x86);
    if (fire && !g.pressed)
      start(0);
    g.pressed = fire;
    return;
  }
  g.time++;
}
