"""Render two sea panoramas at double resolution on the PC."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import map_coordinates, gaussian_filter


OUT = Path(__file__).resolve().parents[1] / "board"
S = 2
W, H = 800 * S, 480 * S
HORIZON = 253
LIGHT_X, LIGHT_Y = 725, 188


def ramp(value, stops):
    keys, colors = zip(*stops)
    rgb = [bytes.fromhex(color) for color in colors]
    return np.stack([np.interp(value, keys, channel) for channel in zip(*rgb)], axis=-1)


def mix(a, b, weight):
    return a + (np.asarray(b) - a) * np.clip(weight, 0, 1)[..., None]


def image(rgb):
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))


def noise(rng, x, y, width, height, layers=4):
    """Layered, tileable waves of smooth noise, sampled in scene space."""
    result = 0
    for index in range(layers):
        grid = rng.standard_normal((180, 190)).astype(np.float32)
        scale = 2 ** index
        result += map_coordinates(grid, [y * (scale / height), x * (scale / width)],
                                  order=3, mode='grid-wrap') / scale
    return result


def cloud_bank(rgb, x, y, rng, banks, sky_light, shadow, edge):
    # Cluster ellipsoids along each cloud shelf, then displace their outlines.
    depth = np.full_like(x, -100)
    displacement = noise(rng, x, y, 14, 9, 5)
    for cx, cy, rx, ry in banks:
        for _ in range(18):
            dx = rng.uniform(-.93, .93)
            size = rng.uniform(.16, .6) * (1 - .48 * abs(dx))
            sx = cx + dx * rx
            sy = cy - size * ry * rng.uniform(.2, 1.3)
            rad = size * ry
            left, right = max(0, int((sx - size * rx - 16) * S)), int((sx + size * rx + 16) * S)
            if right <= left:
                continue
            region = np.s_[:, left:right]
            d = rad - np.hypot((x[region] - sx) * ry / rx, (y[region] - sy))
            depth[region] = np.maximum(depth[region], d)
        d = ry * .17 - np.hypot((x - cx) * ry * .15 / rx, y - cy)
        depth = np.maximum(depth, d)
    depth += 1.6 * displacement
    # Soft shaded shelves and a thin lit rim facing the sun.
    shade = (.18 + (depth / 28) + .12 * displacement)
    body = mix(np.array(sky_light), shadow, shade)
    rim = np.clip((3 - depth) * .32, 0, 1)
    body = mix(body, edge, rim * .83)
    return mix(rgb, body, .85 * np.clip(depth, 0, 1))


def sky(dark, rng):
    y, x = np.mgrid[:HORIZON*S, :W].astype(np.float32) / S
    stops = ([(0, "070e33"), (87, "1c2966"), (173, "434791"), (220, "815eb3"),
              (253, "f19fbd")] if dark else
             [(0, "3389d6"), (80, "71c9ee"), (152, "b6e7f7"), (196, "ffe1c9"),
              (228, "ffbbae"), (253, "ff9490")])
    rgb = ramp(y, stops)
    mist = noise(rng, x, y + .05*x, 130, 13, 4)
    rgb = mix(rgb, (214, 180, 252) if dark else (255, 253, 231), .07 * mist)
    dx, dy = x - LIGHT_X, y - LIGHT_Y
    radius = np.hypot(dx, dy)
    if dark:
        # Oblique milky belt with a faint dust lane and a denser star field.
        dust = noise(rng, x, y, 55, 32, 6)
        path = y + .33*x - 185 + 8*dust
        belt = np.exp(-(path/48)**2)
        base = np.exp(-((path-6)/13)**2)
        rgb = mix(rgb, (155, 193, 255), belt * (.19 + .105*dust - .13*base))
        stars = np.zeros_like(mist)
        for i in range(2300):
            sx, sy = rng.integers(0, W), rng.integers(0, 236*S)
            if i < 1300 and belt[sy, sx] < .4:
                continue
            brightness = rng.uniform(.2, 1)**2 * (1 - sy/(295*S))
            stars[sy, sx] = brightness * 430
        rgb += (stars + 2.5*gaussian_filter(stars, 1.1) +
                10*gaussian_filter(stars, 5.1))[..., None] * (1, 1.15, 1.5)
    else:
        # Broken shafts of sunlight radiate through the high cloud layer.
        angle = np.arctan2(-dy, dx)
        light = (.5 + .24*np.cos(27*angle) + .26*np.cos(48*angle))
        rgb = mix(rgb, (255, 248, 203), .18 * light * np.exp(-(radius/330)**2))
    rgb = mix(rgb, (153, 204, 255) if dark else (255, 227, 148),
              (.38 if dark else .85) * np.exp(-(np.hypot(dx*.63, dy)/121)**2))
    rgb = mix(rgb, (168, 221, 255) if dark else (255, 251, 209),
              .86 * np.exp(-(radius/48)**2))
    disk = np.clip(25 - radius, 0, 1)
    if dark:
        disk *= np.clip(np.hypot(dx - 10, dy + 8) - 23, 0, 1)
        rgb = mix(rgb, (102, 138, 201), .34*np.clip(25-radius, 0, 1))
    rgb = mix(rgb, (244, 255, 255) if dark else (255, 255, 246), disk)

    banks = [(1, 169, 124, 83), (90, 182, 98, 47), (187, 195, 80, 31),
             (335, 212, 147, 39), (523, 207, 111, 20), (816, 126, 85, 39),
             (659, 224, 122, 15), (830, 203, 81, 47)]
    if dark:
        rgb = cloud_bank(rgb, x, y, rng, banks, (99, 78, 160), (36, 41, 108), (167, 140, 217))
    else:
        rgb = cloud_bank(rgb, x, y, rng, banks, (255, 226, 218), (158, 171, 224), (255, 253, 211))
    rgb = mix(rgb, (211, 175, 240) if dark else (255, 233, 170),
              .36 * np.exp(-((dx/142)**2 + (dy/74)**2)))
    canvas = image(rgb)
    d = ImageDraw.Draw(canvas, "RGBA")
    for _ in range(95):
        px, py = rng.integers(0, W), rng.integers(197*S, 249*S)
        w = int(rng.uniform(16, 91)*S)
        d.ellipse((px-w, py, px+w, py+rng.integers(1, 5)),
                  (255, 237, 210, rng.integers(8, 58)))
    # Successive islands disappear into the haze at the horizon.
    colors = ["#725aa4", "#4e478d", "#302f69"] if dark else ["#c395b4", "#908eba", "#537aa6"]
    for i, color in enumerate(colors):
        edges = [([0, 56, 127, 181, 251, 322], [36, 54, 45, 17, 24, -2]),
                 ([0, 38, 119, 151, 260], [34, 27, 33, 21, -3]),
                 ([0, 34, 69, 129, 172], [28, 18, 21, 6, -2])]
        xs, ys = edges[i]
        for side in (-1, 1):
            scale = 1 if side == -1 else .34
            t = np.arange(int(xs[-1]*S*scale))
            h = np.interp(t / (S*scale), xs, ys)
            for interval in (18, 8, 4, 2, 1):
                n = int(len(t) / (S*interval)) + 2
                h += np.interp(t, np.arange(n)*S*interval, rng.normal(0, .17*interval**.8, n))
            px = t if side == -1 else W-t
            py = np.rint((HORIZON - h * scale)*S).astype(int)
            d.polygon(list(zip(px, py)) + [(px[-1], HORIZON*S), (px[0], HORIZON*S)], fill=color)
    return np.asarray(canvas)


def water(sky_rgb, dark, rng):
    y, x = np.mgrid[:H-HORIZON*S, :W].astype(np.float32) / S
    # Compress distant waves in perspective. A broad swell bends finer capillary ripples.
    z = 230 / (y + 40)
    a = 230 * np.log1p(y/40)
    b = (x-400) * z**.52
    swell = noise(rng, b, a, 103, 24)
    ripple = noise(rng, b + 4*swell, a + 5*swell, 34, 5.5)
    roughness = noise(rng, b, a + 3*ripple, 14, 2.2, 2)
    slope = .72*swell + .65*ripple + .22*roughness
    base = ramp(y, [(0, "8063a8"), (22, "364894"), (88, "1c347a"), (180, "0c2153"),
                    (230, "07163e")] if dark else
                   [(0, "fcbda2"), (20, "85aed2"), (66, "2986b9"), (110, "067eab"),
                    (174, "097ba2"), (230, "17548b")])
    # Sample the entire reflected sky, including the silhouette of the headlands.
    sx = np.clip((x + 23*ripple + y*.16*roughness)*S, 0, W-1).astype(int)
    sy = np.clip((HORIZON - y*.76 + (16 + y*.21)*slope)*S, 0, HORIZON*S-1).astype(int)
    reflection = sky_rgb[sy, sx]
    rgb = mix(base, reflection, .30*np.exp(-y/106) + .31*slope + .04)
    deep = (3, 19, 62) if dark else (4, 64, 120)
    rgb = mix(rgb, deep, -.4*slope)
    crest = np.clip((slope-1.05)*1.15, 0, 1)
    rgb = mix(rgb, (70, 136, 212) if dark else (145, 248, 249), .50*crest)
    rgb = mix(rgb, (18, 146, 194) if dark else (20, 225, 216),
              np.exp(-((y-164)/83)**2) * (.31 + .18*swell - .09*ripple))
    # Glitter broadens and breaks apart as the waves approach the viewer.
    beam = np.exp(-((x-LIGHT_X + roughness*15) / (38 + y*.30))**2)
    gleam = (194, 226, 255) if dark else (255, 209, 146)
    rgb = mix(rgb, gleam, beam * np.exp(-y/149) * (.98 + .65*ripple))
    bright = np.clip((1.3*ripple + .7*roughness + beam*1.9 - 2.6)*3.6, 0, 1)
    rgb = mix(rgb, (229, 255, 255) if dark else (255, 251, 204), bright*(.46+.54*beam))
    glow = gaussian_filter(bright*beam, 11)
    rgb += glow[..., None] * ((70, 126, 161) if dark else (130, 83, 44))
    return rgb


def build(dark):
    rng = np.random.default_rng(480)
    upper = sky(dark, rng)
    sea = water(upper, dark, rng)
    canvas = image(np.vstack((upper, sea))).resize((800, 480), Image.Resampling.LANCZOS)
    name = "night" if dark else "dawn"
    canvas.save(OUT / (name + "_sea.jpg"), quality=96, subsampling=0)


if __name__ == "__main__":
    for night in (False, True):
        build(night)
