# Adapted from Slow Light lens and grade by Zach Miller, MIT. See refs/LICENSE and pipeline.md.
import cv2, numpy as np
def grade(c, sat=1.22, con=1.18, piv=.18, cool=.7, warm=0.0):
    """A little more contrast and colour, with the shade leaning blue the way skylit shade does, and sunlit places a touch warmer."""
    y = np.array([.2126, .7152, .0722], "f4"); l = (c * y).sum(-1, keepdims=True); c = np.maximum(l + (c - l) * sat, 0) * (np.maximum(l, 1e-6) / piv) ** (con - 1); c = c * (1 + np.clip(1 - l / .25, 0, 1) * cool * np.array([-.10, .0, .14], "f4"))
    if warm: l = (c * y).sum(-1, keepdims=True); c = c * (1 + np.clip((l - .12) / .5, 0, 1) * warm * np.array([.06, .0, -.10], "f4"))
    return c
def veil(c, amount=.035):
    """Light scatters a little inside every eye: a small part of each point spreads over its neighbours, near and far. No flare, no streaks."""
    h, w = c.shape[:2]; s = cv2.resize(np.minimum(c, 6), (w // 4, h // 4), interpolation=cv2.INTER_AREA); a = cv2.GaussianBlur(s, (0, 0), w / 4 * .0035); b = cv2.GaussianBlur(cv2.resize(s, (w // 16, h // 16), interpolation=cv2.INTER_AREA), (0, 0), w / 16 * .035); return c * (1 - amount) + amount * (.6 * cv2.resize(a, (w, h), interpolation=cv2.INTER_LINEAR) + .4 * cv2.resize(b, (w, h), interpolation=cv2.INTER_LINEAR))
def edge(h, w, dark=.30):
    """Sight falls off towards the edge of the eye."""
    y, x = np.mgrid[0:h, 0:w].astype("f4"); r = np.hypot((x + .5) / w - .5, ((y + .5) / h - .5) * .80) / .64; t = np.clip((r - .45) / .60, 0, 1); return (1 - dark * t * t * (3 - 2 * t))[..., None].astype("f4")
def down(o, w):
    """Display picture (0..1) down to width w, averaged as light, not as numbers."""
    h = o.shape[0] * w // o.shape[1]; l = np.where(o <= .04045, o / 12.92, ((np.maximum(o, .04045) + .055) / 1.055) ** 2.4).astype("f4"); l = np.maximum(cv2.resize(l, (w, h), interpolation=cv2.INTER_AREA), 0); return np.where(l <= .0031308, l * 12.92, 1.055 * np.maximum(l, .0031308) ** (1 / 2.4) - .055)

