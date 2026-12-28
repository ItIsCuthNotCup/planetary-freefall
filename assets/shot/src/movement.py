# Adapted from Slow Light camera curves by Zach Miller, MIT. See refs/LICENSE and pipeline.md.
import math, numpy as np
rad, deg = math.radians, math.degrees
def smooth(x): x = np.clip(x, 0, 1); return x * x * x * (x * (6 * x - 15) + 10)                 # starts and stops without a jerk
def ramp(t, a, b): return smooth((np.asarray(t, float) - a) / (b - a))
def lerp(a, b, k): return a + (b - a) * k
def knots(K, t):
    """Smooth curve through rows (time, value[, speed]); without a speed the curve picks one that never overshoots."""
    K = [tuple(k) for k in K]; T = np.array([k[0] for k in K], float); Y = np.array([k[1] for k in K], float); n = len(T); d = np.diff(Y) / np.diff(T); V = np.zeros(n)
    for i in range(1, n - 1): V[i] = 0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i])
    for i, k in enumerate(K): V[i] = k[2] if len(k) > 2 else V[i]
    t = np.asarray(t, float); i = np.clip(np.searchsorted(T, t, side="right") - 1, 0, n - 2); h = T[i + 1] - T[i]; x = np.clip((t - T[i]) / h, 0, 1); a, b, u, w = Y[i], Y[i + 1], V[i] * h, V[i + 1] * h; D = b - a
    return a + u * x + (10 * D - 6 * u - 4 * w) * x ** 3 + (-15 * D + 8 * u + 7 * w) * x ** 4 + (6 * D - 3 * u - 3 * w) * x ** 5
def spline(K, t):
    """The evenest curve through rows (time, value): speed and bend run on through every row. The first and the last row also carry their speed."""
    x, y = np.array([k[:2] for k in K], float).T; h = np.diff(x); n = len(x); A = np.eye(n); b = np.zeros(n); b[0], b[-1] = K[0][2], K[-1][2]
    for i in range(1, n - 1): A[i, i - 1:i + 2] = h[i], 2 * (h[i - 1] + h[i]), h[i - 1]; b[i] = 3 * (h[i] / h[i - 1] * (y[i] - y[i - 1]) + h[i - 1] / h[i] * (y[i + 1] - y[i]))
    v = np.linalg.solve(A, b); t = np.asarray(t, float); i = np.clip(np.searchsorted(x, t, side="right") - 1, 0, n - 2); u = np.clip((t - x[i]) / h[i], 0, 1); return y[i] * (1 + 2 * u) * (1 - u) ** 2 + h[i] * v[i] * u * (1 - u) ** 2 + y[i + 1] * u * u * (3 - 2 * u) + h[i] * v[i + 1] * u * u * (u - 1)

def matrix(t):
    e, y, a, r = eye(t); y, a, r = rad(y), rad(a), rad(r); f = np.array([math.sin(y) * math.cos(a), math.cos(y) * math.cos(a), -math.sin(a)]); s = np.array([math.cos(y), -math.sin(y), 0]); u = np.cross(s, f); s, u = s * math.cos(r) - u * math.sin(r), u * math.cos(r) + s * math.sin(r); M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = s, u, -f, e; return M

