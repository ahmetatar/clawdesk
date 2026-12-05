#pragma once
// MiniFleet — subagent visualization, shown together with ANIM_AGENTS.
//
// When Claude spawns a subagent, the big clawd shifts up and looks down while a
// crew of 4 minis appears along the bottom. Each mini wears its own job prop
// (hard hat, magnifier, propeller beanie, radio antenna) and patrols its lane:
// it walks with a 4-frame leg cycle, stops at the end of the lane for a moment,
// then turns around (the sprite is mirrored to face the way it walks). They all
// disappear when the work finishes. The count is always 4, regardless of how
// many subagents are really running.
//
// The row sits between the clipped ANIM_AGENTS band (y[24,123)) and the HUD
// (y[177,240)), so nothing overlaps. Motion is deterministic (no randomness).

#include <TFT_eSPI.h>
#include "config.h"
#include "anims/clawd_mini.h"

class MiniFleet {
 public:
  static const int MAXM = CLAWD_MINI_CHARS;   // one row, one mini per character

  void begin(TFT_eSPI *tft) {
    _tft = tft;
    _bg  = _tft->color565(BG_R, BG_G, BG_B);
    for (int i = 0; i < MAXM; i++) _m[i].active = false;
    _shown = false;
  }

  // Subagent started: show the whole crew (idempotent).
  void showAll() {
    if (_shown) return;
    for (int i = 0; i < MAXM; i++) _spawn(i);
    _shown = true;
  }

  // Work finished: erase the row with BG, leaving no residue.
  void clear() {
    for (int i = 0; i < MAXM; i++) {
      if (_m[i].active && _m[i].drawn) _fillRect(_m[i].px, ROW_Y, MW, MH);
      _m[i].active = false;
    }
    _shown = false;
  }

  bool any() const { return _shown; }

  // Call after a full-screen refresh so the "already drawn" state is forgotten.
  void markAllDirty() {
    for (int i = 0; i < MAXM; i++) _m[i].drawn = false;
  }

  // Called every loop; updates and draws at its own pace. Not called while asleep.
  void tick() {
    if (!_shown) return;
    uint32_t now = millis();
    if (now - _lastTick < TICK_MS) return;
    _lastTick = now;
    for (int i = 0; i < MAXM; i++) if (_m[i].active) _step(_m[i]);
  }

 private:
  struct Mini {
    bool     active;
    bool     drawn;      // drawn at least once, so px is valid for erasing
    bool     faceLeft;
    int8_t   ch;         // character / lane (0 = leftmost)
    int8_t   off;        // offset from the lane's home x, in [-ROAM, ROAM]
    uint8_t  frame;      // walk frame 0..3
    uint8_t  sub;        // ticks since the last pixel step
    uint8_t  dist;       // pixels walked since the last frame change
    uint8_t  pause;      // ticks left standing at the lane end
    int      px;         // last drawn x (for erasing)
    int8_t   dfr;        // last drawn frame / facing, to skip identical redraws
    bool     dleft;
  };

  static constexpr int MW = CLAWD_MINI_W, MH = CLAWD_MINI_H;   // 48x46

  static constexpr int ROW_Y = 129;                  // bottom edge 175 < HUD 177
  static constexpr int ROAM  = 12;                   // lane half-width (px)
  static const int     HOME_X[MAXM];                 // lane centre minus MW/2
  static const uint8_t SPEED[MAXM];                  // ticks per pixel step
  static const uint32_t TICK_MS   = 40;              // ~25 fps
  static const uint8_t  STRIDE    = 2;               // pixels per walk frame
  static const uint8_t  PAUSE_T   = 30;              // ~1.2 s rest at the lane end
  static const uint8_t  BLINK_T   = 6;               // rest-frame toggle (antenna blink)

  void _spawn(int ch) {
    Mini &m = _m[ch];
    m.active = true;
    m.drawn  = false;
    m.ch     = ch;
    m.faceLeft = (ch & 1);                           // neighbours start walking apart
    m.off    = (int8_t)((ch & 1) ? ROAM / 2 : -ROAM / 2);
    m.frame  = (uint8_t)(ch % 4);
    m.sub = m.dist = m.pause = 0;
  }

  void _step(Mini &m) {
    if (m.pause) {
      // Resting at the lane end: neutral legs, alternating frames 0/2 so the
      // propeller and the antenna bulb keep moving. Turn around when done.
      m.pause--;
      m.frame = ((m.pause / BLINK_T) & 1) ? 2 : 0;
      if (!m.pause) m.faceLeft = !m.faceLeft;
    } else if (++m.sub >= SPEED[m.ch]) {
      m.sub = 0;
      m.off += m.faceLeft ? -1 : 1;
      if (++m.dist >= STRIDE) { m.dist = 0; m.frame = (m.frame + 1) & 3; }
      if (m.off <= -ROAM || m.off >= ROAM) { m.pause = PAUSE_T; m.frame = 0; }
    }

    int nx = HOME_X[m.ch] + m.off;
    if (m.drawn && nx == m.px && m.frame == m.dfr && m.faceLeft == m.dleft) return;

    _drawSprite(nx, clawd_mini[m.ch][m.frame], m.faceLeft);
    if (m.drawn && nx != m.px) _eraseTrail(m.px, nx);
    m.px = nx; m.dfr = m.frame; m.dleft = m.faceLeft; m.drawn = true;
  }

  // Frames face right; mirror row by row when walking left.
  void _drawSprite(int x, const uint16_t *img, bool flip) {
    if (!flip) { _tft->pushImage(x, ROW_Y, MW, MH, img); return; }
    uint16_t row[MW];
    for (int ry = 0; ry < MH; ry++) {
      const uint16_t *src = &img[ry * MW];
      for (int rx = 0; rx < MW; rx++) row[rx] = src[MW - 1 - rx];
      _tft->pushImage(x, ROW_Y + ry, MW, 1, row);
    }
  }

  void _fillRect(int x, int y, int w, int h) { _tft->fillRect(x, y, w, h, _bg); }

  // Erase the sliver the sprite no longer covers after a horizontal move.
  void _eraseTrail(int ox, int nx) {
    if (nx > ox)      _fillRect(ox, ROW_Y, nx - ox, MH);        // moved right -> trail on the left
    else if (nx < ox) _fillRect(nx + MW, ROW_Y, ox - nx, MH);   // moved left -> trail on the right
  }

  TFT_eSPI *_tft = nullptr;
  uint16_t  _bg  = 0;
  Mini      _m[MAXM];
  bool      _shown = false;
  uint32_t  _lastTick = 0;
};

// Lane centres at x = 40, 120, 200, 280; with ROAM 12 the crew stays on screen
// (4..316) and neighbours keep an 8 px gap at their closest.
const int     MiniFleet::HOME_X[MiniFleet::MAXM] = { 16, 96, 176, 256 };
// Slightly different paces so the crew never walks in lockstep.
const uint8_t MiniFleet::SPEED[MiniFleet::MAXM]  = { 2, 3, 2, 3 };
