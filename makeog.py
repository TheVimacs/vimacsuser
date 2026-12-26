# Makes the link preview pictures (1200x630) that show up when someone shares my site or a post. - VintellX
#
# I run this by hand whenever I add a post, it is not part of the site, so the server never needs any of this:
#     pip install pillow fonttools brotli
#     python makeog.py
# it writes static/assets/og/default.png, one picture for each main page (blog, projects, pubkey, spotify)
# and one <post id>.png for every post in blogs.json.
# same notebook look as the site: dots, one blue pen, hard shadow, and the loss curve

import json
import math
import os
import tempfile
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image, ImageDraw, ImageFont

BASEDIR = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(BASEDIR, 'static/assets/og')
FONTWOFF = os.path.join(BASEDIR, 'static/fonts/bricolage-grotesque.woff2')

PAPER, INK, PEN, MUTED = '#f6f7fb', '#101322', '#2f3bff', '#5d6071'
W, H, K = 1200, 630, 2        # K = draw at 2x and shrink after, so the edges are not crunchy

# pillow can't read woff2 or variable fonts, so I bake the weight I need into a plain ttf first
tmp = tempfile.mkdtemp()
def font(weight, size):
    path = os.path.join(tmp, f'b{weight}.ttf')
    if not os.path.exists(path):
        f = TTFont(FONTWOFF)
        instancer.instantiateVariableFont(f, {'wght': weight}, inplace=True)
        f.flavor = None
        f.save(path)
    return ImageFont.truetype(path, size * K)

def paper():
    img = Image.new('RGB', (W * K, H * K), PAPER)
    d = ImageDraw.Draw(img)
    for x in range(0, W, 30):
        for y in range(0, H, 30):
            r = 1.6 * K
            d.ellipse([x * K - r, y * K - r, x * K + r, y * K + r], fill='#dcdfea')
    return img, d

def curve(d, top):
    # same y = 60 - 52 * e^(-x/170) as the one on my home page
    pts = [(60 + x * (W - 120) / 1100, top + (60 - 52 * math.exp(-x / 170)) * 0.9) for x in range(0, 1101, 10)]
    d.line([(x * K, y * K) for x, y in pts], fill=PEN, width=6 * K, joint='curve')
    for x, r in [(24, 12), (110, 10), (215, 9), (340, 8), (500, 7), (700, 7), (960, 7)]:
        px = 60 + x * (W - 120) / 1100
        py = top + (60 - 52 * math.exp(-x / 170)) * 0.9
        d.ellipse([(px - r) * K, (py - r) * K, (px + r) * K, (py + r) * K], fill=PAPER, outline=PEN, width=4 * K)

def vincard(d, x, y, size):
    # the little "Vin" sticker, hard shadow in pen colour
    off = size // 12
    d.rectangle([(x + off) * K, (y + off) * K, (x + size + off) * K, (y + size + off) * K], fill=PEN)
    d.rectangle([x * K, y * K, (x + size) * K, (y + size) * K], fill='white', outline=INK, width=4 * K)
    f = font(800, int(size * 0.5))
    d.text(((x + size / 2) * K, (y + size / 2) * K), 'Vin', font=f, fill=INK, anchor='mm')

def wrap(d, text, f, maxw):
    lines, cur = [], ''
    for word in text.split():
        t = (cur + ' ' + word).strip()
        if d.textlength(t, font=f) <= maxw * K:
            cur = t
        else:
            lines.append(cur); cur = word
    return lines + [cur]

def home():
    img, d = paper()
    d.text((70 * K, 70 * K), 'Vinayak\nPandey', font=font(800, 150), fill=INK, spacing=12 * K)
    d.text((72 * K, 395 * K), 'VintellX', font=font(700, 44), fill=PEN)
    d.text((72 * K, 455 * K), 'Machine learning, math and systems', font=font(600, 32), fill=MUTED)
    vincard(d, 830, 70, 260)
    curve(d, 520)
    return img

def post(blog):
    img, d = paper()
    d.text((70 * K, 60 * K), 'VintellX', font=font(700, 36), fill=PEN)
    # shrink the title until it fits in 4 lines, long titles exist
    for size in range(82, 44, -4):
        f = font(800, size)
        lines = wrap(d, blog['title'], f, 1060)
        if len(lines) <= 4:
            break
    d.multiline_text((70 * K, 130 * K), '\n'.join(lines), font=f, fill=INK, spacing=int(size * 0.12) * K)
    info = f"{blog['info']['date']}  -  {blog['info']['readtime']}"
    d.text((70 * K, 470 * K), info, font=font(600, 30), fill=MUTED)
    curve(d, 520)
    return img

# the main pages (blog, projects, pubkey, spotify) get the same look as the home picture, so every shared
# link from the site looks like it belongs together. "GPG Public Key" is too long to sit next to the sticker at this size, so it is "GPG Pub Key"
PAGES = {
    'blog': ('Personal\nBlog', 'Machine learning, math and systems'),
    'projects': ('My\nProjects', 'ML from scratch, CLI tools and a published paper'),
    'pubkey': ('GPG\nPub Key', 'Verify my signed commits and emails'),
    'spotify': ('Spotify\nPlaying', 'What HOT SINGLE am I listening to?'),
}

def page(title, sub, size=150):
    # same layout as the home picture: two line title, VintellX in pen colour, a line, the sticker
    img, d = paper()
    d.text((70 * K, 70 * K), title, font=font(800, size), fill=INK, spacing=12 * K)   # a bit of air, the y of Spotify was touching the l of Playing
    d.text((72 * K, 395 * K), 'VintellX', font=font(700, 44), fill=PEN)
    d.text((72 * K, 455 * K), sub, font=font(600, 32), fill=MUTED)
    vincard(d, 830, 70, 260)
    curve(d, 520)
    return img

def save(img, name):
    os.makedirs(OUTDIR, exist_ok=True)
    img.resize((W, H), Image.LANCZOS).save(os.path.join(OUTDIR, name), optimize=True)
    print('made', name)

if __name__ == '__main__':
    save(home(), 'default.png')
    for name, args in PAGES.items():
        save(page(*args), name + '.png')
    with open(os.path.join(BASEDIR, 'static/assets/blogs/blogs.json')) as f:
        for blog in json.load(f):
            save(post(blog), blog['id'] + '.png')
