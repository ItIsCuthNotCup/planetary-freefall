# Adapted from Down the Rabbit Hole colour transform by Zach Miller, MIT. See refs/LICENSE and pipeline.md.
import os, numpy as np
def planck_xy(T):
    t = 1e3 / T; x = (-0.2661239 * t ** 3 - 0.2343589 * t ** 2 + 0.8776956 * t + 0.179910) if T <= 4000 else (-3.0258469 * t ** 3 + 2.1070379 * t ** 2 + 0.2226347 * t + 0.240390)
    y = (-0.9549476 * x ** 3 - 1.37418593 * x ** 2 + 2.09137015 * x - 0.16748867) if T <= 4000 else (3.0817580 * x ** 3 - 5.87338670 * x ** 2 + 3.75112997 * x - 0.37001483)
    return x, y


def wb_matrix(T):
    M = np.array([[.4124564, .3575761, .1804375], [.2126729, .7151522, .0721750], [.0193339, .1191920, .9503041]]); B = np.array([[.8951, .2664, -.1614], [-.7502, 1.7135, .0367], [.0389, -.0685, 1.0296]])
    x, y = planck_xy(T); src = np.array([x / y, 1, (1 - x - y) / y]); x, y = planck_xy(6500); dst = np.array([x / y, 1, (1 - x - y) / y])
    return np.linalg.inv(M) @ np.linalg.inv(B) @ np.diag((B @ dst) / (B @ src)) @ B @ M


def agx(want=None):
    import PyOpenColorIO as ocio, importlib.util
    cfg = ocio.Config.CreateFromFile(os.path.join(os.path.join(os.path.dirname(importlib.util.find_spec('bpy').origin),'4.5','datafiles'), 'colormanagement', 'config.ocio'))
    lin = next(n for n in ('Linear Rec.709', 'Linear BT.709 I-D65', 'scene_linear') if cfg.getColorSpace(n)); disp = cfg.getDefaultDisplay(); views = list(cfg.getViews(disp)); looks = [l.getName() for l in cfg.getLooks()]
    v = next(x for x in views if x == 'AgX'); look = want or 'AgX - High Contrast'; assert look in looks
    t = ocio.LegacyViewingPipeline(); dv = ocio.DisplayViewTransform(src=lin, display=disp, view=v); t.setDisplayViewTransform(dv)
    if look: t.setLooksOverrideEnabled(True); t.setLooksOverride(look)
    cpu = t.getProcessor(cfg).getDefaultCPUProcessor(); print('AGX', lin, disp, v, look); return cpu



