static const u8 enemy[] = {0x42, 0x66, 0x7e, 0x5a, 0x7e, 0x3c, 0xdb, 0xff,
                           0xbd, 0xbd, 0x3c, 0x3c, 0x66, 0x66, 0xc3};
static const u8 plate[] = {255, 129, 153, 153, 129, 189, 189, 189, 129, 255};
static const u8 vest[] = {0x66, 0x66, 0xff, 0xff, 0x7e, 0x7e, 0x7e, 0x3c};
static const u8 gun[] = {24, 60,  36,  36,  36,  60,  60,  126, 126,
                         90, 126, 126, 255, 255, 255, 126, 126};
// Compact portrait on the double-width HUD sprite. Hair, brows, pupils,
// nose and jaw use separate rows. The gun above uses quadruple width.
static const u8 portraits[][10] = {
  {60,126,126,126, 90, 90,118,126,102, 60},
  {60,126,126,126, 54, 54,118,126,102, 60},
  {60,126,126,126,108,108,118,126,102, 60},
  {60,126,126,126, 66,126,118,126,102, 60},
  {60,126,126,102, 90, 90,118, 66,126, 60},
  {60,126,126, 90, 66,126,102,102, 66, 60},
  {60,126,126,126, 90, 90,118, 66, 90, 60},
};
static const u8 flash[] = {0x24, 0x5a, 0x3c, 0xff, 0x7e, 0x3c};
static void sprite(int pos, int top, const u8 *art, int height, int ink,
                   int scale) {
  DS(18, 0) = MAX(3, MIN(143, pos - 8));
  for (int i = 0; i < height; i++)
    for (int j = 0; j < scale; j++) {
      int y = top + i * scale + j;
      if ((unsigned)y < 84) {
        DS(5, y) = art[i];
        DS(10, y - 1) = ink;
      }
    }
}
static void weapon(int moving) {
  int shotgun = g.ammo > 0;
  int recoil = g.shot > 8 ? 5 : g.shot ? 1 : 0;
  int top = shotgun ? 65 : 70;
  top += moving ? ((g.time >> 2) & 1) : 0;
  top += g.shot > 4 && g.shot < 9 ? 4 : -recoil;
  for (int y = top; y < 84; y++) {
    int k = y - top;
    DS(6, y) = gun[MIN(k, 16)];
    DS(11, y - 1) = k < 7               ? (k == 2 ? 14 : 8)
                    : k < 12 && shotgun ? (k & 1 ? 0x26 : 0x28)
                                        : 0x38;
  }
  if (g.shot > 8)
    for (int i = 0; i < 6; i++) {
      DS(6, top + i - 6) = flash[i];
      DS(11, top + i - 7) = 0x2e;
    }
  static const u8 glance[] = {0,1,0,0,2,0,1,2};
  int mood = g.hit ? 5 : g.shot ? 4 : g.grin ? 6 :
             (g.time & 127) < 5 ? 3 : glance[(g.time >> 5) & 7];
  if (g.grin) g.grin--;
  static const u8 skin[] = {0x24,0x26,0x3a,0x38,0x3e,0x3c,0x38,0x3a,0x3a,0x3a};
  for (int i = 0; i < 10; i++) {
    DS(6, 85 + i) = portraits[mood][i] >> 1;
    DS(11, 84 + i) = g.hit ? 0x46 : g.hp <= 2 && (i==6 || i==7) ? 0x44 :
                      i==8 && mood==4 ? 14 : skin[i];
  }
  for (int y = 84; y < 96; y++)
    DS(4, y) = (y == 84 || y == 95) ? 8 : 2;
  number(2, 87, g.hp, 0x4a);
  number(9, 87, g.ammo, 0x4a);
  number(26, 87, g.armor, 0x4a);
  number(33, 87, g.kills, 0x4a);
}
static void damage(void) {
  if (!g.hit && g.hp) {
    g.hp--;
    g.hit = 24;
  }
}
// Compare against the solid wall first, then the nearer portal's lintel
// or post. The projected depth is in sixteenths of a world unit.
static int visible(int center, int depth, int y) {
  if ((unsigned)center >= 160 || depth <= 0) return 0;
  int x = center >> 2;
  if (view.depth[x] * depth > 65536) return 0;
  return !view.doorDepth[x] || view.doorDepth[x] >= depth ||
         y < view.doorTop[x] || y >= view.doorEnd[x];
}

// The TIA player is eight double-width pixels. Clip each pixel against
// its own column, using the same test as the shot at the actor's center.
static void clippedSprite(int center, int depth, int top, const u8 *art, int ink, int scale) {
  sprite(center, top, art, 15, ink, scale);
  int left = DS(18, 0);
  for (int i = 0; i < 8; i++) {
    int x = (left + i * 2 + 1) >> 2;
    int first = top, last = MIN(84, top + 15 * scale);
    if (view.depth[x] * depth <= 65536) {
      if (!view.doorDepth[x] || view.doorDepth[x] >= depth) continue;
      first = MAX(first, view.doorTop[x]);
      last = MIN(last, view.doorEnd[x]);
    }
    for (int y = first; y < last; y++) DS(5, y) &= ~(128 >> i);
  }
}

static void play(int trigger, int moving) {
  if (g.shot)
    g.shot--;
  if (g.hit)
    g.hit--;
  if (g.x >= 51 && g.x < 84 && g.y < 49 && !g.armor) {
    g.armor = 1;
    g.grin = 40;
    g.hp = 5;
  }
  if (!g.armor && g.x > 47 && g.x < 88 && g.y >= 49 && g.angle > 161 &&
      g.angle < 222)
    sprite(80 + (192 - g.angle) * 2, 40, vest, 8, 0xca, 2);
  if (!g.gate && g.x >= 115 && (g.angle < 40 || g.angle > 216)) {
    for (int y = 17; y < 66; y++) {
      // Pack the two door leaves and rails directly into the TIA streams.
      // Interrupt the center seam only at the lintel and sill.
      int cap = y == 17 || y == 65;
      DS(1,y) |= 3;
      DS(2,y) = cap ? 255 : 127;
      DS(7,y) = cap ? 240 : 224;
      DS(8,y) |= 0xfc;
      DS(3,y) = cap ? 0x0c : y == 19 || y == 20 ? 0x2c :
                  (y & 7) == 0 ? 0x02 : (y & 7) == 1 ? 0x0a : 0x06;
    }
    sprite(80, 35, plate, 10, (g.time & 32) ? 0x2e : 0x28, 1);
    if (trigger) {
      g.gate = 1;
      g.shot = 6;
    }
  } else {
    int room = g.y >= 120 && g.x >= 216 ? 3 : g.x >= 170 ? 2 : 0;
    int id = room ? room : g.kills == 1 ? 1 : 0;
    int dx = (room == 3 ? 238 : room == 2 ? 230 : 172) - g.x;
    int dy = (room == 3 ? 144 : room == 2 ? 61 + 52 : 109) - g.y;
    int depth = (dx * view.c + dy * view.s) >> 8;
    int side = (dy * view.c - dx * view.s) >> 8;
    int center = 80 + ((side * 108 * (int)recip[MAX(16, depth * 16)]) >> 16);
    int scale = depth > 38 ? 1 : 2;
    int top = room == 2 ? 21 : 40 - 6 * scale;
    int actor = g.gate && g.kills == id && depth > 4 && (unsigned)center < 160;
    int active = actor && visible(center, depth, top + 7 * scale);
    if (g.x < 110 && !g.gate && !(g.angle > 161 && g.angle < 222)) {
      // A console fixed to the back wall. The same depth and portal
      // tests used for an imp hide it behind the pillars as we turn.
      static const u8 console[15] = {
          255, 129, 165, 165, 165, 165, 165, 129, 255, 0, 165, 0, 255, 129, 255};
      int rx = 126 - g.x, ry = 88 - g.y;
      int z = (rx * view.c + ry * view.s) >> 8;
      if (z > 16) {
        int offset = (ry * view.c - rx * view.s) >> 8;
        int px = 80 + ((offset * 108 * (int)recip[z * 16]) >> 16);
        if ((unsigned)px < 160) {
          clippedSprite(px, z, 33, console, 0x9c, 1);
          DS(10, 42) = g.time & 16 ? 0x2e : 0x04;
        }
      }
    }
    if (actor) {
      int cue = (g.time & 63) >= 50;
      clippedSprite(center, depth, top, enemy,
             cue    ? 0x2e
             : room ? 0x46
                    : 0x38,
             scale);
      if (active && !room && !(g.time & 127))
        damage();
      if (active && room && !(g.time & 63) && !g.orb) {
        g.orb = 1;
        g.ox = (dx + g.x) * 16;
        g.oy = (dy + g.y) * 16;
        g.dx = -dx;
        g.dy = -dy;
      }
    }
    if (room == 3 && g.kills == 4) {
      // Bolt the plate to the south wall. Project from the actual player pose.
      int sx = 243 - g.x, sy = 152 - g.y;
      int z = (sx * view.c + sy * view.s) >> 8;
      int offset = (sy * view.c - sx * view.s) >> 8;
      int px = 80 + ((offset * 108 * (int)recip[MAX(16, z * 16)]) >> 16);
      if (visible(px, z, 40)) {
        sprite(px, 34, plate, 10, 0x2e, z > 18 ? 1 : 2);
        if (trigger && sx*sx + sy*sy <= 18*18 && px >= 50 && px <= 110) {
          g.mode = 3;
          g.pressed = 1;
        }
      }
    } else if (trigger && !g.shot) {
      int spread = g.ammo ? 49 : 30;
      g.shot = g.ammo ? 14 : 10;
      if (g.ammo)
        g.ammo--;
      if (active && center >= 80 - spread && center <= 80 + spread) {
        g.kills++;
        if (g.kills == 2)
          g.ammo = 6;
      }
    }
  }
  if (g.orb) {
    g.ox += g.dx;
    g.oy += g.dy;
    int dx = (g.ox >> 4) - g.x, dy = (g.oy >> 4) - g.y;
    int z = (dx * view.c + dy * view.s) >> 8;
    if (z > 0) {
      int px =
          20 +
          ((((dy * view.c - dx * view.s) >> 8) * 27 * (int)recip[z * 16]) >>
           16);
      for (int y = 37; y < 41; y++) {
        dot(px, y);
        dot(px + 1, y);
        DS(3, y) = 0x38;
      }
    }
    if (dx * dx + dy * dy < 24) {
      damage();
      g.orb = 0;
    } else if (++g.orb > 21)
      g.orb = 0;
  }
  if (toxic(g.x, g.y) && !(g.time & 31))
    damage();
  if (g.hit)
    for (int y = 0; y < 4; y++)
      DS(4, y) = 0x46;
  weapon(moving);
  if (!g.hp) {
    g.mode = 4;
    g.pressed = 1;
  }
}
