"""make_video.py: 8 s story videos. The background zooms slowly (1.00 to 1.04, eased; for a picture-over-panel story
only the picture zooms), the words fade in from 0.4 s over 0.9 s, fine moving grain, silent stereo AAC (Instagram's
API expects a track). H.264 30 fps, 4 Mb/s, like the December stories."""
import json, subprocess, sys
import numpy as np
from PIL import Image

G = '/home/user/work/gap'
W, H, FPS, DUR = 1080, 1920, 30, 8.0

def ease(k):
    return k * k * (3 - 2 * k)

def zoomed(img, s, box=None):
    """Scale img by s about the centre of box (x0, y0, x1, y1), sub-pixel, only inside box."""
    x0, y0, x1, y1 = box or (0, 0, img.width, img.height)
    part = img.crop((x0, y0, x1, y1))
    cx, cy = part.width / 2, part.height / 2
    z = part.transform(part.size, Image.AFFINE, (1 / s, 0, cx - cx / s, 0, 1 / s, cy - cy / s), resample=Image.BICUBIC)
    if box is None:
        return z
    out = img.copy(); out.paste(z, (x0, y0)); return out

def overlay_rows(kind):
    """Static darkening per row: returns (mult, add) arrays of shape (H,1,1)."""
    y = np.arange(H, dtype=np.float32)
    if kind == 'bottom-soft':      # even 0.92 plus a soft gradient from the foot, gone by 950 px
        a = 0.55 * np.clip((y - 950) / (H - 950), 0, 1) ** 1.2
        mult = 0.92 * (1 - a); add = 0.92 * a[:, None] * np.array([20, 18, 16], np.float32)[None, :]
        return mult[:, None, None], add[:, None, :]
    return None

def render(out, bg, words, box=None, overlay=None):
    bgi = Image.open(bg).convert('RGB')
    wi = np.asarray(Image.open(words).convert('RGBA'), dtype=np.float32)
    rows = np.where(wi[..., 3].max(1) > 0)[0]
    r0, r1 = (int(rows.min()), int(rows.max()) + 1) if len(rows) else (0, 0)
    wrgb, wa = wi[r0:r1, :, :3], wi[r0:r1, :, 3:] / 255.0
    ov = overlay_rows(overlay) if overlay else None
    cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-f', 'lavfi', '-t', str(DUR), '-i', 'anullsrc=r=48000:cl=stereo',
           '-vf', 'format=yuv420p,noise=c0s=5:c0f=t', '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'medium',
           '-b:v', '4M', '-maxrate', '6M', '-bufsize', '8M', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-ar', '48000',
           '-t', str(DUR), '-movflags', '+faststart', out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(DUR * FPS)
    for f in range(n):
        t = f / FPS
        s = 1 + 0.04 * ease(t / DUR)
        fr = np.asarray(zoomed(bgi, s, box)).copy()
        if ov is not None:
            fr = np.clip(fr * ov[0] + ov[1] + 0.5, 0, 255).astype(np.uint8)
        a = ease(min(max((t - 0.4) / 0.9, 0), 1))
        if a > 0 and r1 > r0:
            k = wa * a
            band = fr[r0:r1].astype(np.float32)
            fr[r0:r1] = np.clip(band * (1 - k) + wrgb * k + 0.5, 0, 255).astype(np.uint8)
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    if ff.returncode:
        sys.exit(f'ffmpeg failed for {out}')
    print('made', out)

if __name__ == '__main__':
    jobs = json.load(open(sys.argv[1]))
    only = sys.argv[2].split(',') if len(sys.argv) > 2 else None
    for j in jobs:
        if only and j['media'] not in only:
            continue
        render(f"{G}/out/{j['media']}.mp4", j['bg'], j['words'], tuple(j['box']) if j.get('box') else None, j.get('overlay'))
