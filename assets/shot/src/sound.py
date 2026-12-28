"""Inside the helmet — procedural stereo effects for the 30 s extended descent.

Run from any directory with Python, NumPy and SciPy. No sampled sound,
voices, score, or network access. The output is assets/cabin.wav, PCM24.

Overlap-add filtering and correlated gusts adapted from down-the-rabbit-hole
(src/sound/core.py, src/sound/air.py), and metering adapted from slow-light
(src/sound/dsp.py), both in https://github.com/millZach/agent-demos
at bde38da0702024ce5754df6b952f93ef31b79ea7, under MIT.
Copyright (c) 2026 Zach Miller (millZach). See ../refs/LICENSE.
"""
import wave
from pathlib import Path
import numpy as np
from scipy import signal as sig
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d, maximum_filter1d, uniform_filter1d

SR = 48_000
CUT = 29.625
N = 30 * SR
T = np.arange(N) / SR
PI = np.pi
R = np.random.default_rng(858141)
room = np.zeros((N, 2))
outside = np.zeros_like(room)


def db(x):
    return 10. ** (np.asarray(x) / 20)


def unit(x):
    return x / np.sqrt(np.mean(x * x) + 1.e-20)


def band(x, a, b, order=2):
    return sig.sosfilt(sig.butter(order, (a, b), 'bandpass', fs=SR, output='sos'), x, axis=0)


def noise(t, a, b, order=2):
    return unit(band(R.standard_normal(len(t)), a, b, order))


def dur(seconds):
    return np.arange(round(seconds * SR)) / SR


def arc(t, *points):
    x, y = np.asarray(points).T
    return PchipInterpolator(x, y)(np.clip(t, x[0], x[-1]))


def smooth(t, start, stop):
    q = np.clip((t - start) / (stop - start), 0, 1)
    return q * q * (3 - 2 * q)


def drift(t, tau):
    # Unit-scale, non-repeating control signals on several time scales.
    n = int(t[-1] * 1000 + 4)
    pad = int(4 * tau * 1000 + 1)
    g = gaussian_filter1d(R.normal(size=n + 2 * pad), max(.5, tau * 1000))[pad:pad + n]
    return np.interp(t * 1000, np.arange(n), (g - g.mean()) / (g.std() + 1.e-8))


def moving_filter(x, response, size=2048):
    # Square-root Hann overlap-add from the Down the Rabbit Hole sound kit.
    hop = size // 4
    w = np.sin(PI * np.arange(size) / size)
    padded = np.pad(x, (size, 2 * size))
    y = np.zeros_like(padded)
    n = (len(padded) - size) // hop
    f = np.fft.rfftfreq(size, 1 / SR)[None, :]
    for start in range(0, n, 128):
        j = np.arange(start, min(start + 128, n)) * hop
        spec = np.fft.rfft(padded[j[:, None] + np.arange(size)] * w, axis=1)
        spec *= response(f, (j[:, None] - size / 2) / SR)
        for i, v in zip(j, np.fft.irfft(spec, axis=1) * w):
            y[i:i+size] += v
    return y[size:size+len(x)] / 2


def place(bus, t0, sound, gain, pan=0.):
    # A tiny interaural delay with a darkened far ear for localised details.
    i = int(round(t0 * SR))
    x = sound * db(gain)
    for k, side in enumerate((-1, 1)):
        lag = round(max(0., -.00054 * side * pan) * SR)
        start = i + lag
        n = min(N - start, len(x))
        if n <= 0:
            continue
        a = x[:n]
        if lag:
            m = abs(pan) * .49
            a = (1-m) * a + m * sig.sosfilt(sig.butter(1, 2050, fs=SR, output='sos'), a)
        bus[start:start+n, k] += a * np.sqrt(1 + side * pan * .88)


def air_pump():
    t = T[:16*SR]
    # Quiet suit blower, motor vibration conducted through the head rest.
    freq = 77.6 + .42 * drift(t, .18) + 1.1 * drift(t, .43)
    phase = 2 * PI * np.cumsum(freq) / SR
    hum = np.sin(phase) + .23 * np.sin(2 * phase + .34) + .14 * np.sin(5 * phase)
    place(room, 0, hum * (1 + .10 * drift(t, .13)), -41, .15)
    vent = noise(t, 104, 390) + .35 * noise(t, 630, 1850) + .14 * noise(t, 2100, 5200)
    place(room, 0, vent * np.exp(.13 * drift(t, .27)), -47, -.26)
    place(room, 0, noise(t, 30, 85) + .26 * noise(t, 200, 235), -42, -.13)
    # Soft double pulse through the jaw, accelerating under load.
    at = .075
    while at < 14.7:
        k = min(at / 11, 1)
        for wait, f, g in ((.0, 61, -37), (.188 - .056*k, 86, -42)):
            h = dur(.28)
            v = np.sin(2*PI*(f*h + .77*(1-np.exp(-h/.027)))) + .55*noise(h, 39, 162)
            place(room, at + wait, v * (1-np.exp(-h * 131)) * np.exp(-h/.049), g + k*4)
        at += .86 - .41*k + R.uniform(-.035, .026)


def breathing(at, seconds, inhale, gain, tension, variant=0):
    # Air jet through the mouth with moving vocal-tract resonances. The breath
    # is unvoiced. Opening of the jaw, throat vibration and the regulator have
    # independent envelopes so inhalation and exhalation do not mirror each other.
    t = dur(seconds)
    s = t / seconds
    if inhale:
        flow = arc(s, (0,0),(.055,.22),(.18,.73),(.47,1),(.65,.84),(.84,.61),(.968,.05),(1,0))
        mouth = arc(s, (0,.02),(.19,.67),(.46,1),(.77,.79),(.98,.13))
        base = 1.0 + .085 * tension
    else:
        flow = arc(s, (0,0),(.05,.49),(.13,1),(.38,.81),(.63,.50),(.79,.34),(.97,.021),(1,0))
        mouth = arc(s,(0,.68),(.15,1),(.54,.78),(.95,.05))
        base = .82 + .15 * tension
    if variant:
        flow *= 1 - .46 * np.exp(-((s - .24) / .05) ** 2)
    # The first breath is nasal. Later inhales are open-mouth and catch
    # in different parts of the cycle as the fall accelerates.
    if inhale:
        pos = np.interp(at, [.15,2.83,5.69,7.49,9.04,10.27,11.93,13.44],
                        [.28,.63,.14,.59,.19,.33,.20,.67])
        flow *= .6 + .6*np.exp(-((s-pos)/.26)**2)
        mouth = np.clip((.8+.48*pos)*mouth + (pos-.27)*(.62-s), 0, 1.1)
        if at < 1.:
            mouth = .5*mouth+.095
        elif at > 13:
            mouth = .75*mouth+.25
        if at > 15.6:
            mouth *= 1. - .23*smooth(s,.57,1)
            flow *= .92 + .31 * np.exp(-((s-.24)/.28)**2)
    # The last attempted recovery is an interrupted intake through a
    # constricted throat. Air escaping the regulator is much less stable.
    if at > 22.:
        mouth *= .84
        flow *= 1 + .13*drift(t,.026)
        if inhale:
            flow *= arc(s,(0,1.3),(.15,1.15),(.27,.19),(.43,.95),(.57,.62),(.85,.53),(1,0))
        else:
            flow *= arc(s,(0,.46),(.2,.93),(.36,.49),(.64,1.06),(.92,.5),(1,0))
    mouth += .052 * drift(t, .023)
    # Pressure is far less stable at the beginning and end of a breath.
    flutter = .06 * drift(t, .003) + .09*drift(t,.021) + .1*drift(t,.05)
    flow *= np.exp(flutter * (.95 + .40*tension))
    opening = R.uniform(.875, 1.12)
    def throat(f, u):
        q = np.interp(u, t, mouth)
        def cavity(center, width):
            return 1 / (1 + ((f - center*base*opening) / width)**2)
        a = cavity(280 + 318*q, 72+69*q)
        b = cavity(940 + 370*q, 104+85*q)
        c = cavity(2340 + 440*q, 210)
        d = cavity(3820 - 390*q, 350)
        jets = cavity(4810 - 950*q, 1050)
        return (.025 + a + (.68 if inhale else .32)*b + (.31 if inhale else .22)*c
                + .095*d + (.125 if inhale else .13)*jets) / np.sqrt(1 + (f/6750)**8)
    pressure = R.standard_normal(len(t))
    rasp = noise(t, 69 + 19*tension, 111 + 27*tension, 3)
    agit = .13 if inhale else .19
    source = pressure * (1 + agit*rasp)
    air = unit(moving_filter(source, throat, 1024))
    chest = (noise(t, 160, 345) * .32 + rasp * .28) * (1.1-mouth*.45)
    leak = noise(t, 2460, 5700) * .054 * (1.2-mouth*.54)
    breath = (air + chest + leak) * flow
    place(room, at, breath, gain, -.015 + .036 * R.normal())
    valve = (noise(t, 797, 946) + .42 * noise(t, 2600, 6500)) * np.sqrt(flow)
    place(room, at + (.024 if inhale else .073), valve, gain - (21 if inhale else 14), .57)
    if inhale:
        for k in range(R.integers(1,4)):
            f = R.uniform(690, 2450)
            a = dur(.032)
            spit = (noise(a, 600, 5500)*.4 + np.sin(2*PI*(f*a + 17000*a*a)))
            place(room, at-.046 + k*.012, spit * np.exp(-a/.003), gain - R.uniform(9,17), -.09)


def occupant():
    air_pump()
    # On seeing the drop he catches a breath and holds it, then pants as the
    # first clouds hit. One sharp gasp is heard in the lull before the second flash.
    cues = [
       (.15,.92,1,-31,.13,0), (1.22,1.44,0,-31,.10,0),
       (2.83,.95,1,-29,.33,1), (4.34,1.02,0,-30,.33,0),
       (5.69,.68,1,-27,.45,0), (6.49,.83,0,-28,.53,1),
       (7.49,.78,1,-25,.68,0), (8.41,.55,0,-26,.74,1),
       (9.04,.46,1,-22,.86,1), (9.59,.52,0,-26,.84,0),
       (10.27,.63,1,-24,.90,0), (11.03,.78,0,-26,.94,0),
       (11.93,.44,1,-24,1,0), (12.85,.42,0,-24,.94,0),
       (13.36,.70,1,-23,.96,1), (14.33,.52,0,-25,1,0)]
    for cue in cues:
        breathing(*cue)


def flex(at, length, pan, gain):
    # Pressure suit fabric slides and a fastener takes up the load.
    t = dur(length)
    u = t/length
    grain = np.exp(.48*drift(t, .002) + .30*drift(t, .041))
    rub = (.61*noise(t, 190, 540) + .65*noise(t, 520, 1320)
          + .41*noise(t, 1400, 3960) + .31*noise(t, 4300, 7100)) * grain
    weight = arc(u,(0,0),(.13,.43),(.33,.91),(.56,.57),(.62,.76),(.91,.13),(1,0))
    place(room, at, rub*weight, gain, pan)
    for _ in range(3):
        z = dur(.16)
        f = R.uniform(277,486)
        tick = .42*noise(z,480,7100)*np.exp(-z/.006)
        for hz in [f,1.87*f, 3.45*f, 5.21*f, 8.38*f]:
            tick += np.sin(2*PI*hz*z)*np.exp(-z*(33+hz*.095))*(f/hz)
        place(room, at + R.uniform(.12,.91)*length, tick, gain + R.uniform(-7,2), pan)


def turbulence():
    # The low end is transmitted through the suit. Direct wind becomes audible
    # gradually, first as a rushing band and then as crosswinds on the visor.
    t = T[:16*SR]
    speed = arc(t, (2.8,0),(4.86,.055),(6,.17),(7.1,.38),(8.3,.66),(9.6,.81),
                (11.55,.87),(13.34,.79),(14.74,.93),(15.63,1))
    level = arc(t,(3.2,0),(5.55,.07),(6.53,.23),(7.57,.54),(8.55,.90),(8.96,.68),
                (9.70,.94),(10.31,.66),(11.08,1.03),(11.90,.72),(12.20,.51),
                (12.71,.75),(13.39,.52),(13.89,.42),(14.35,.67),(15.33,1.06),(16,.95))
    body = drift(t,.225)
    mod = np.exp(.12*body + .13*drift(t,.067) + .075*drift(t,.021))
    sub = noise(t, 27, 66, 3) + .54 * noise(t, 67, 129, 3)
    place(outside, 0, sub*mod*level, -23)
    wind = R.standard_normal(len(t))
    for k, p in enumerate((-1,1)):
        buff = drift(t,.025)
        a = speed * np.exp(.043*buff + .082*body + .071*drift(t,.14))
        def shell(f, u):
            v = np.interp(u, t, a)
            bluster = (1 + (f / (93 + 65*v))**3.6)**(-.5)
            roar = np.exp(-.5*(np.log2((f+1) / (155 + 240*v))/.78)**2)
            whine = np.exp(-.5*(np.log2((f+1) / (364 + 695*v))/.17)**2)
            gust = np.exp(-.5*(np.log2((f+1)/(1020 + 660*v))/.74)**2)
            return .75*bluster + .33*roar + .095*whine + .063*gust*v**1.7
        r = moving_filter(.64*wind + .77*R.standard_normal(len(t)),shell)
        outside[:len(t),k] += db(-23.6)*level*mod*(1+.14*buff)*unit(band(r,83,5100))
        outside[:len(t),k] += db(-35.4)*level*speed*noise(t,620,2190)*np.exp(.21*buff+.23*drift(t,.09))
    # Contact with turbulent sheets: noise moves across the ears, resonance
    # drops as the wavefront passes, then gives way to its low pressure wake.
    for center, width, p, gain in [(6.8,.40,-1,-33),(7.97,.45,1,-25),(8.50,.16,-1,-26),
                      (9.43,.31,-1,-23),(10.24,.19,1,-26),(10.99,.42,1,-23),
                      (11.61,.16,-1,-27),(13.23,.23,-1,-29),(14.23,.21,1,-26),(15.34,.23,-1,-22)]:
        t0 = center - 3*width
        z = dur(width*6)
        v = z/width - 3
        def front(f,u):
            q = np.tanh(u/width - 3)
            return np.exp(-.5*(np.log2((f+1)/(511-326*q))/.58)**2)
        ripple = unit(moving_filter(R.normal(size=len(z)),front,1024))
        slip = (ripple + .36*noise(z,995,3410))*np.exp(-1.42*v*v + .18*drift(z,.018))
        for side in (-1, 1):
            place(outside,t0,slip*smooth(v*side,-1,1),gain,p*side*.73)
        place(outside,t0,noise(z,48,107)*np.exp(-1.6*(v-.42)**2),gain-2)


def strike(at, pan, strength):
    # Fast clap and multiple spatially staggered discharge fronts. Nearby
    # high-frequency crackle is damped by the suit. Low distant rolls linger.
    for dt, level in ((.026,0.),(.196,-6.3)):
        t = dur(1.05)
        shock = (noise(t, 156, 1200) * np.exp(-t/.134)
                 + .49*noise(t,1200,4900) * np.exp(-t/.046)
                 + .28*noise(t,4050,7200) * np.exp(-t/.008))
        shock *= smooth(t, 0, .002) * np.exp(.31*drift(t,.004))
        place(outside, at+dt,shock,strength + level - 14,pan)
        air = noise(t, 45, 199) * np.exp(-t/.24)
        jump = np.sin(2*PI*(36*t+2.52*(1-np.exp(-t/.023))))*np.exp(-t/.265)
        place(outside,at+dt+.019,(air + jump)*smooth(t,0,.012),strength+level-13,pan*.23)
    for i in range(48):
        delay = .04 + 1.4*R.uniform()**2.1
        t = dur(.83)
        a = R.uniform(41,117)
        v = noise(t,a,a*R.uniform(1.45,4.1),3) + .28*noise(t,335,1150)
        v *= smooth(t,0,.005+delay*.036)*np.exp(-t/(.09+delay*.13))
        place(outside, at+delay, v, strength - 27 - delay*5, np.clip(pan*.43 + R.uniform(-.70,.70),-.85,.85))


def buffet():
    # Increasing pressure excites the helmet seals. A loose edge catches and
    # releases as it vibrates against the shell, almost inaudible at first.
    t = T[:16*SR]
    rng = np.random.default_rng(12255)
    px = arc(t, (6.5,0), (7.38,.17), (7.91,.62), (8.37,.39), (9.5,.69),
             (10.1,.05), (11.2,.38), (11.93,.1), (12.98,.37), (13.57,.15),
             (14.62,.56), (15.65,1.1))
    phi = 2*PI*np.cumsum(34 + px*32 + drift(t,.041)*4 + drift(t,.012)*3)/SR
    hits = np.maximum(0., np.sin(phi))**5
    flap = hits*(noise(t,136,506) + .34*noise(t,1100,3600))*np.exp(.31*drift(t,.012))
    place(outside,0,flap*px,-22,-.67)
    # Sporadic ice impacts, kept to the edges of the stereo image.
    for i in range(43):
        at = rng.choice([8.64,10.20,11.54,13.19,14.84,15.31]) + rng.normal()*.108
        z = dur(.081)
        f = rng.uniform(690,3200)
        tick = noise(z,380,6900)*np.exp(-z/.004)
        tick += 1.15*np.sin(2*PI*f*z)*np.exp(-z/.009)
        place(room, at,tick, rng.uniform(-40,-29),rng.choice([-.71,.69]))


def hull(at, length, side, force):
    # A panel creeps in its mounting under compression. Individual bends
    # travel along it in short runs and excite a few inharmonic modes.
    t = dur(length)
    step = drift(t,.014)
    weight = np.exp(.35*step + .58*drift(t,.006))*np.sin(PI*t/length)**.72
    f = 102 + 35*t/length + 12*drift(t,.049)
    drive = (.18 + np.maximum(0., np.sin(2*PI*np.cumsum(f*.37)/SR))**4)*weight
    scrape = (.54*noise(t, 211, 614) + .29*noise(t,790,1985) + noise(t,55,138))*drive
    place(outside,at,scrape,force,side)
    for frac in R.uniform(.05,.9,round(length*31)):
        z = dur(.265)
        pulse = np.zeros(len(z))
        for j, mode in enumerate((104, 176, 392, 613, 1396)):
            v = mode * (1.0 + .055*frac + R.uniform(-.027,.027))
            pulse += np.sin(2*PI*v*z)*np.exp(-z*(12+mode*.034))/(1.+.7*j)
        pulse *= smooth(z,0,.00035)*smooth(z,.26,.19)
        place(outside,at+frac*length,pulse,force+R.uniform(-8,-2),side*(1.2-frac))


def compression():
    # A dense layer attenuates high frequencies as the pressure climbs.
    # The trapped volume resonates, with different arrival times at each ear.
    z = dur(7.29)
    t = 15.25 + z
    load = arc(t,(15.25,.88),(15.78,1.0),(16.28,.69),(16.85,.85),(17.41,.39),
               (17.77,.23),(18.03,.64),(18.86,.79),(19.42,.57),(20.11,.80),
               (20.85,.91),(21.43,1.15),(21.69,1.28),(21.87,.24),(22.02,0))
    deep = smooth(t,15.83,21.66)
    pressure = load*np.exp(.105*drift(z,.131)+.09*drift(z,.026))
    rumble = noise(z,29,66,4) + .71*noise(z,74,143,3)
    place(outside,15.25,rumble*pressure,-22)
    common = R.normal(size=len(t))
    for side in (-1,1):
        slip = .085*drift(z,.127) + .047*drift(z,.029)
        def falloff(hz,u):
            a = 1. + np.interp(u,z,slip)
            b = np.interp(u,z,deep)
            center = a*(365 - 212*b)
            cavity = .76 / (1.+((hz-center)/(center*.52))**2)
            air = .145 / (1.+((hz-(1110-596*b)*a)/411)**2)
            return cavity + air + .42 / np.sqrt(1.+(hz/197)**4)
        roar = moving_filter(.64*common + .77*R.normal(size=len(t)), falloff)
        place(outside,15.25,unit(band(roar,88,3600))*pressure*(1+slip),-26.7,.88*side)
        fabric = noise(z,915,2470)*(1.3-deep)*np.exp(.29*drift(z,.011))
        place(outside,15.25,fabric*pressure,-36.8,.79*side)
    # Pressure leaks through a contracting seam in short, changing bursts.
    for at,len_s,side,amp in [(15.64,.88,-.71,-32),(16.54,.93,.56,-29),
                              (19.04,1.26,-.64,-31),(20.18,1.65,.79,-26)]:
        z = dur(len_s)
        source = R.normal(size=len(z))
        flow = np.exp(.11*drift(z,.036)+.045*drift(z,.009))
        def slit(f,u):
            center = (654+633*u/len_s)*np.interp(u,z,flow)
            return 1/(1+((f-center)/(center*.136))**2) + .097/(1+(f/2600)**2)
        leak = unit(moving_filter(source,slit,1024))
        place(outside,at,leak*flow*np.sin(PI*z/len_s)**1.2,amp,side)
    for cue in [(15.64,.53,-.56,-26),(16.48,.76,.56,-25),(17.32,.44,-.42,-28),
                (18.56,.52,.71,-24),(19.37,.78,-.73,-24),(20.35,.71,.35,-22),
                (21.11,.55,-.77,-22),(21.48,.4,.71,-21)]:
        hull(*cue)


def roll(at, pan, strength, distant=False):
    # An extended lightning channel: the nearer branches are short and clear,
    # the rest of the channel arrives later and darker across the field.
    d0 = .385 if distant else .052
    for k in range(64):
        d = R.uniform()**2.25
        tau = .066 + d*.24 + (.121 if distant else 0)
        far = d*.72 + (.7 if distant else .0)
        z = dur(tau*5)
        env = smooth(z,0,.0014+.028*far)*np.exp(-z/tau)*smooth(z,5*tau,4*tau)
        bearing = np.clip(pan*(1. - 1.34*d)+R.uniform(-.56,.56),-.95,.95)
        pulse = noise(z,43,174/(1+.31*far)) + .71*noise(z,164,449/(1+.39*far))
        pulse += .59*np.exp(-2.7*far)*noise(z,497,2160)
        place(outside,at+d0+d*1.63,pulse*env,strength-26.2-5.8*d,bearing)
    # Wave front couples directly to the shell, then rolls off below hearing.
    t = dur(1.24)
    wave = np.sin(2*PI*(27*t+6.91*(1-np.exp(-t/.115))))
    wave += .73*noise(t,30,72) + .51*noise(t,82,172)
    env = smooth(t,0,.11 if distant else .013)*np.exp(-t/.37)*smooth(t,1.22,.94)
    place(outside,at+d0+.013,wave*env,strength-13,pan*.17)
    if not distant:
        for dt in (0.,.016,.041,.083,.092,.158):
            t = dur(.33)
            front = noise(t,209,1174)+.56*noise(t,1100,4102)+.22*noise(t,4200,7991)
            env = smooth(t,0,.0009)*np.exp(-t/.058)
            place(outside,at+d0+dt,front*env,strength-16-dt*21,pan*(.92-5*dt))


def pressure_strike():
    # Very short fracture stack, ending on an abrupt loss of external sound.
    # Keep the low end in phase at the ears, even as the cracks cross them.
    at = 21.9
    for offset in (0,.004,.009,.012,.014,.018,.029,.036,.045,.058):
        t = dur(.16)
        strike = noise(t,128,672)+.67*noise(t,609,2460)+.33*noise(t,2537,8340)
        strike *= smooth(t,0,.00033)*np.exp(-t/.023)
        place(outside,at+offset,strike,-11-offset*118,R.uniform(-.93,.93))
    t = dur(.42)
    wave = np.sin(2*PI*(32*t+2.67*(1-np.exp(-t/.015))))
    body = (wave + .55*noise(t,37,149))*np.exp(-t/.098)*smooth(t,0,.0024)
    place(outside,at+.003,body,-7.3)
    # Momentary ringing heard through the head, without a sustained pitch.
    t = dur(2.38)
    for side in (-.37,.46):
        ringing = noise(t,2610,2648,3)+.47*noise(t,3760,3841,3)
        ringing *= smooth(t,.039,.163)*np.exp(-t/.57)*smooth(t,2.31,1.85)
        place(room,at,ringing,-42.8,side)


def lamp():
    # Switch contacts close before the driver starts, stutter twice, then
    # arc and open. Failure of the lamp cuts all power to the pressure suit.
    for at in (22.46,28.32,28.46,28.94,29.19,29.606):
        z=dur(.129)
        tick = noise(z,393,1718) + .61*noise(z,2101,8031)
        click = tick*np.exp(-z/.004) + .81*np.sin(2*PI*414*z)*np.exp(-z/.018)
        place(room,at,click,-30.4 if at==22.46 else -35,-.49)
        place(room,at+.018,click,-38.5,-.58)
        if at>28:
            for _ in range(9):
                delay = R.uniform(-.018,.03)
                spark = noise(z,1408,7801)*np.exp(-z/R.uniform(.001,.005))
                place(room,at+delay,spark,R.uniform(-39,-33),R.uniform(-.71,-.25))
    t=dur(7.44)
    u=t+22.43
    power = arc(u,(22.40,0),(22.46,.49),(22.51,.11),(22.63,.14),(22.72,1),
                (23.02,.75),(24.65,.72),(25.63,.64),(26.75,.44),(28.26,.56),
                (28.32,.016),(28.41,.012),(28.46,.67),(28.88,.51),(28.94,.02),
                (29.08,.012),(29.12,.116),(29.145,.034),(29.19,.48),
                (29.55,.27),(29.60,.21),(29.625,0))
    f = 225.3 + np.exp(-t/.21)*151. + drift(t,.17)*2.6
    ph = 2*PI*np.cumsum(f)/SR
    coil = np.sin(ph)*.48 + .18*np.sin(3*ph) + .082*np.sin(7*ph)
    coil += .17*noise(t,177,253)+.075*noise(t,1810,2720)
    place(room,22.43,coil*power,-46.9,-.45)


def last_breath():
    # An attempted inhale, the hand brushing the faceplate, one last
    # unsteady breath that never completes. No artificial hall or speech.
    for cue in [(15.73,.47,1,-23,1.,0),(16.31,.36,0,-24,1.,1),
                (16.86,.71,1,-23,.93,1),(18.49,.68,0,-25,1.,0),
                (19.39,.43,1,-23,1.,0),(19.88,.61,0,-22,1.,1),
                (20.74,.61,1,-21,1.,1),(21.49,.412,0,-22,1.,1),
                (22.86,.92,1,-32.8,.63,1),(23.99,1.26,0,-33,.58,1),
                (25.76,.69,1,-32,.53,0),(27.31,1.35,0,-37,.32,1),
                (29.26,.94,1,-34,.36,0)]:
        breathing(*cue)
    for cue in [(16.05,.68,-.59,-30),(17.13,.47,.43,-33),(18.77,.37,-.57,-28),
                (20.71,.61,.68,-32),(23.14,.93,-.54,-44),(24.07,.43,-.43,-42),
                (25.6,.66,-.39,-43),(28.78,.4,.35,-44)]:
        flex(*cue)
    for at,force in [(24.438,-35),(24.59,-39),(24.72,-42),(25.671,-40)]:
        t=dur(.155)
        tap = (noise(t,130,370)+.51*noise(t,570,2840))*np.exp(-t/.009)
        tap += .66*np.sin(2*PI*206*t)*np.exp(-t/.023)
        place(room,at,tap,force,-.23)
    z = dur(1.29)
    drag = (noise(z,271,683)+.42*noise(z,1070,3310))*np.exp(.49*drift(z,.004))
    shape = arc(z,(0,0),(.1,.53),(.43,.22),(.97,.67),(1.26,0))
    place(room,24.49,drag*shape,-44,-.19)
    # Conducted heart sounds: after losing the outside world the pulse is
    # unusually close. Irregular intervals lengthen as the last light fails.
    for at in [22.16,22.63,23.08,23.59,24.12,24.71,25.36,26.13,27.06,28.25,29.46]:
        for delay,base,level in [(0.,58,-30),(.167,86,-37)]:
            z=dur(.26)
            pulse = np.sin(2*PI*(base*z+.99*(1-np.exp(-z/.026))))
            pulse += .73*noise(z,41,134) + .14*noise(z,148,437)
            pulse *= smooth(z,0,.014)*np.exp(-z/.054)*smooth(z,.25,.208)
            place(room,at+delay,pulse,level+R.uniform(-1.4,1.4),-.097)
    z=dur(7.71)
    shells = noise(z,36,80)+.38*noise(z,103,276)+.11*noise(z,620,1370)
    place(room,21.95,shells*smooth(z,.073,.39)*np.exp(.18*drift(z,.177)),-45.6)


def lower_deck():
    compression()
    for cue in [(17.79,-.75,1.,False),(18.08,-.37,-6.9,False),
                (18.58,.85,-6.2,False),(20.30,-.24,-9.7,True)]:
        roll(*cue)
    pressure_strike()
    # Sudden subjective deafness. A distant, low-passed roll comes back
    # after the hand lets go. No recurrence of the upper storm's wind.
    outside[:] *= smooth(T,22.076,21.989)[:,None]
    roll(26.58,.51,-10.54,True)
    t = dur(2.83)
    sub = noise(t,26,83) + .4*noise(t,130,326)
    shape = arc(t,(0,0),(.58,.19),(1.01,.21),(1.88,.50),(2.69,1.12))
    place(outside,26.95,sub*shape,-25)
    last_breath()
    lamp()
    # Low, delayed returns spread the wall of thunder across the two ears.
    # A band of pressure brushes past the helmet, then loses its treble
    # in the wake of the last flash. The head is rotating right at the cut.
    z = dur(3.75)
    common = noise(z,94,377,3)
    for side in (-1,1):
        env = arc(z,(0,0),(.06,.18),(.28,1),(.41,.79),(.87,.92),(1.48,.57),
                  (2.07,.66),(2.48,.29),(3.6,0))
        shell = .74*noise(z,237,782) + .45*common + .26*noise(z,615,1206)
        body = .83*noise(z,43,171) + shell*np.maximum(env,0)**.58
        place(outside,17.78 + .083*side,body*env*np.exp(.24*drift(z,.068)),-23.7,.87*side)
    # The storm is now distant but pressure and the shell still move.
    for at,pan,level in ((26.85,.35,-15.8),(27.39,-.39,-18.6)):
        roll(at,pan,level,True)
    z=dur(3.0)
    skin = noise(z,115,307)+.58*noise(z,337,658)
    for p in (1,-1):
        az = .22 + .78*smooth(z*p,2.8*p,.42*p)
        rush = noise(z,173,484) + .64*skin
        place(outside,26.79,rush*az*smooth(z,.41,2.99),-33,.71*p)
    hull(28.94,.8,-.29,-32)
    return visor(room) + .49*np.tanh(outside/.49)


def visor(x):
    # Pressure-shell reflections. Distances are short enough to fuse perceptually.
    out = x.copy()
    for k in range(2):
        t = dur(.081)
        ir = noise(t, 300, 6890,3)*np.exp(-t/.008)*smooth(t,.001,.003)
        ir *= .29 / np.linalg.norm(ir)
        for j, a in [(31,.23),(52,-.18),(79,.14),(119,.075),(167,-.048)]:
            ir[j+R.integers(-6,7)] += a
        out[:,k] += sig.fftconvolve(.81*x[:,k]+.19*x[:,1-k],ir)[:N]
    return out


def meter(x):
    # ITU K weighting with a 400 ms window and gated loudness from Slow Light.
    y = sig.lfilter([1.53512485958697,-2.69169618940638,1.19839281085285],
                    [1,-1.69065929318241,.73248077421585],x,axis=0)
    y = sig.lfilter([1,-2,1],[1,-1.99004745483398,.99007225036621],y,axis=0)
    energy = np.r_[0,np.cumsum(np.sum(y*y,axis=1))]
    n = round(SR*.4)
    idx = np.arange(0,len(x)-n+1,round(SR*.1))
    vol = (energy[idx+n] - energy[idx]) / n
    def loud(p):
        return -.691 + 10*np.log10(p + 1.e-20)
    passed = vol[loud(vol) > -70]
    integrated = loud(np.mean(passed[loud(passed) > loud(passed.mean()) - 10]))
    return integrated, loud(vol)


def master():
    occupant()
    for cue in [(.071,.42,-.48,-43), (1.48,.56,-.59,-42), (2.98,.65,.70,-38),
                (3.79,.47,-.56,-38), (5.29,.57,.52,-39),(6.33,.51,-.50,-35),
                (7.97,.71,.67,-33),(9.61,.48,.71,-31),(11.83,.45,-.64,-31),
                (13.35,.52,.46,-34),(14.88,.67,.71,-29)]:
        flex(*cue)
    turbulence()
    strike(12.25,-.60,-1.7)
    strike(14.40,.48,0.)
    buffet()
    # Light nonlinear conduction in the shell creates audible harmonics on a
    # small speaker. Preserve breathing in the centre when wind is loud.
    x = visor(room) + .46*np.tanh(outside / .46)
    # Reuse the original random stream through cloud entry. Equal-power
    # crossover in the four tenths of a second that used to be black.
    room.fill(0)
    outside.fill(0)
    second = lower_deck()
    blend = smooth(T,15.60,15.98)[:,None] * PI/2
    x *= np.cos(blend)
    x += second*np.sin(blend)
    x = band(x, 25, 14200, 3)
    x *= (smooth(T,0,.068)*smooth(T,CUT,CUT-.005))[:,None]
    # Stereo-linked lookahead limiting, measured after each pass.
    for i in range(4):
        x *= db(-16.15-meter(x)[0])
        peak = maximum_filter1d(abs(x).max(axis=1),round(.022*SR))
        gain = np.minimum(1.,db(-1.78) / np.maximum(peak,1.e-8))
        x *= uniform_filter1d(gain,round(.018*SR))[:,None]
    lu, blocks = meter(x)
    tp = 20*np.log10(abs(sig.resample_poly(x,4,1,axis=0)).max())
    print(f'{lu:.2f} LUFS integrated, {tp:.2f} dBTP, stereo correlation {np.corrcoef(x.T)[0,1]:.2f}')
    print('400 ms windows, by half second',blocks[::5].round(1))
    assert tp < -1 and abs(lu+16)<.6
    y = np.rint(x * 8388607 + R.uniform(-.5,.5,x.shape) + R.uniform(-.5,.5,x.shape)).astype('<i4')
    y[round(CUT*SR):] = 0
    filename = Path(__file__).resolve().parents[1] / 'assets' / 'cabin.wav'
    with wave.open(str(filename),'wb') as f:
        f.setparams((2,3,SR,N,'NONE','not compressed'))
        f.writeframes(np.ascontiguousarray(y).view('u1').reshape(-1,4)[:,:3].tobytes())
    print(filename)


if __name__ == '__main__':
    master()
