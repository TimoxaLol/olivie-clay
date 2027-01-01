"""Compose the «РЕФЕРЕНС | КОПИЯ» sheet: reference frame (left) vs our rendered clay copy (right).
Adds the golden heart-dot caption «НА НОВЫЙ ГОД» to the copy in the reference caption style.
Usage: python3 compose.py ref_frame.jpg copy.png out.jpg [--font Montserrat-Black.ttf]
"""
import sys, argparse
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

ap = argparse.ArgumentParser()
ap.add_argument('ref'); ap.add_argument('copy'); ap.add_argument('out')
ap.add_argument('--font', default='fonts/Montserrat-Black.ttf')
ap.add_argument('--no-caption', action='store_true')
ap.add_argument('--sat', type=float, default=1.0, help='saturation boost of the copy')
ap.add_argument('--contrast', type=float, default=1.0, help='contrast boost of the copy')
args = ap.parse_args()

PW, PH = 576, 1024
ref = Image.open(args.ref).convert('RGB').resize((PW, PH), Image.LANCZOS)
copy = Image.open(args.copy).convert('RGB')
S = copy.width / float(PW)          # 1.5 for 864-wide renders
if args.sat != 1.0:
    copy = ImageEnhance.Color(copy).enhance(args.sat)
if args.contrast != 1.0:
    copy = ImageEnhance.Contrast(copy).enhance(args.contrast)

# ---------------------------------------------------------------- caption on the copy
if not args.no_caption:
    FONT_PATH = args.font
    TEXT = 'НА НОВЫЙ ГОД'
    target_w = 412.0 * S
    sz = int(58 * S)
    for _ in range(40):
        f = ImageFont.truetype(FONT_PATH, sz)
        bb = f.getbbox(TEXT)
        w = bb[2] - bb[0]
        if abs(w - target_w) < 2: break
        sz = int(sz * target_w / w)
    f = ImageFont.truetype(FONT_PATH, sz)
    bb0 = f.getbbox('Н'); asc = -bb0[1]; cap_h = bb0[3] - bb0[1]
    # per-character advance (no kerning fuss: use getlength of prefixes)
    xs = [f.getlength(TEXT[:i]) for i in range(len(TEXT) + 1)]
    total = xs[-1]
    cx = 276.0 * S
    cy_top = 741.0 * S            # top of capital letters in the reference (py 741)
    arch = 2.0 * S                # edges drop by arch px (gentle arch, like in the video)
    def pos(i):
        x = cx - total / 2 + xs[i]
        mid = (xs[i] + (xs[i] + f.getlength(TEXT[i])) / 2) / total * 2 - 1
        y = cy_top + arch * (mid * mid)
        return x, y, mid
    W, H = copy.size
    # draw text on transparent masks
    def render_mask(stroke):
        m = Image.new('L', (W, H), 0); d = ImageDraw.Draw(m)
        for i, ch in enumerate(TEXT):
            if ch == ' ': continue
            x, y, mid = pos(i)
            glyph = 'И' if ch == 'Й' else ch      # the breve of Й is replaced by the heart dot
            cb = f.getbbox(glyph)
            d.text((x, y - cb[1]), glyph, font=f, fill=255, stroke_width=int(stroke), stroke_fill=255)
            # tiny tilt following the arch
        return m
    outl_w = max(2, int(round(7.5 * S)))
    m_out = render_mask(outl_w)
    # soft drop shadow
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    sh.paste(Image.new('RGBA', (W, H), (10, 6, 8, 150)), (0, 0), m_out)
    sh = sh.transform((W, H), Image.AFFINE, (1, 0, 0, 0, 1, -3 * S), resample=Image.BILINEAR)
    sh = sh.filter(ImageFilter.GaussianBlur(3 * S))
    copy_rgba = copy.convert('RGBA'); copy_rgba.alpha_composite(sh)
    # outline colour layer (near-black warm)
    ol = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    m_out2 = m_out.filter(ImageFilter.GaussianBlur(0.6 * S)).point(lambda v: 255 if v > 40 else 0)
    ol.paste(Image.new('RGBA', (W, H), (26, 19, 22, 255)), (0, 0), m_out2)
    copy_rgba.alpha_composite(ol)
    # fill: vertical gold gradient inside the glyph mask
    m_fill = render_mask(0)
    grad = Image.new('RGBA', (W, H))
    gd = ImageDraw.Draw(grad)
    y0, y1 = int(cy_top), int(cy_top + cap_h * 1.45 + arch)
    for yy in range(max(0, y0 - 2), min(H, y1 + 1)):
        t = (yy - y0) / max(1, (y1 - y0))
        c = (int(255 - 6 * t), int(236 - 44 * t), int(96 - 66 * t), 255)
        gd.line([(0, yy), (W, yy)], fill=c)
    fill_layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    fill_layer.paste(grad, (0, 0), m_fill)
    copy_rgba.alpha_composite(fill_layer)
    # heart-dot over the Й (the video's signature heart-shaped breve)
    idx = TEXT.index('Й')
    x, y, mid = pos(idx)
    ch_w = f.getlength('И')
    hcx = x + ch_w / 2.0
    hcy = y - 0.095 * cap_h
    hs = 0.20 * cap_h           # heart half-width
    hm = Image.new('L', (W, H), 0); hd = ImageDraw.Draw(hm)
    def heart(d, cx, cy, s, grow=0.0):
        r = s * 0.55 + grow
        d.ellipse([cx - s - grow, cy - s * 0.95 + s * 0.10 - grow, cx - s * 0.05 + grow, cy + s * 0.10 + grow], fill=255)
        d.ellipse([cx + s * 0.05 - grow, cy - s * 0.95 + s * 0.10 - grow, cx + s + grow, cy + s * 0.10 + grow], fill=255)
        d.polygon([(cx - s * 1.02 - grow, cy + s * 0.02), (cx + s * 1.02 + grow, cy + s * 0.02), (cx, cy + s * 1.20 + grow)], fill=255)
    heart(hd, hcx, hcy, hs)
    # outline of heart then fill
    hm_out = Image.new('L', (W, H), 0); hdo = ImageDraw.Draw(hm_out)
    heart(hdo, hcx, hcy, hs, grow=outl_w * 0.75)
    olh = Image.new('RGBA', (W, H), (0, 0, 0, 0)); olh.paste(Image.new('RGBA', (W, H), (26, 19, 22, 255)), (0, 0), hm_out)
    copy_rgba.alpha_composite(olh)
    fh = Image.new('RGBA', (W, H), (0, 0, 0, 0)); fh.paste(grad, (0, 0), hm)
    copy_rgba.alpha_composite(fh)
    copy = copy_rgba.convert('RGB')

copy_small = copy.resize((PW, PH), Image.LANCZOS)

# ---------------------------------------------------------------- side-by-side sheet
MARG, GAP, HEAD, BOT = 18, 26, 88, 18
CW = MARG * 2 + PW * 2 + GAP
CH = HEAD + PH + BOT
sheet = Image.new('RGB', (CW, CH), (18, 18, 24))
sd = ImageDraw.Draw(sheet)
def rounded_paste(img, x, y, r=16):
    mask = Image.new('L', img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, img.width - 1, img.height - 1], r, fill=255)
    sheet.paste(img, (x, y), mask)
rounded_paste(ref, MARG, HEAD)
rounded_paste(copy_small, MARG + PW + GAP, HEAD)
try:
    hf = ImageFont.truetype(args.font, 36)
except Exception:
    hf = ImageFont.load_default()
for label, cx, col in (('РЕФЕРЕНС', MARG + PW // 2, (255, 201, 63)), ('КОПИЯ', MARG + PW + GAP + PW // 2, (104, 226, 162))):
    bb = hf.getbbox(label)
    sd.text((cx - (bb[2] - bb[0]) / 2, (HEAD - 10) / 2 - (bb[3] - bb[1]) / 2 - bb[1]), label, font=hf, fill=col)
    # thin accent underline
    sd.rounded_rectangle([cx - 26, HEAD - 16, cx + 26, HEAD - 11], 3, fill=col)
sheet.save(args.out, quality=93, subsampling=0)
print('saved', args.out, sheet.size)
