"""验证码封装:滑块(pi-captcha,渲染下发用)+ 图片验证码(登录用)。

内存存储,按单 worker 部署(gunicorn -w 1 --threads N)。
滑块流程:generate 出题 -> verify 校验滑动位置 -> 通过后签发一次性 token,
/render 提交时核销 token,提交即作废,下次提交必须重新滑。
图片验证码:4 位字符 + 噪点/干扰线/字符旋转,答案存内存,单次有效。
"""
import base64
import io
import random
import secrets
import string
import threading
import time
import uuid
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from pi_captcha import SlideBuilder
from pi_captcha.slide import validate as slide_validate
from pi_captcha.slide.block import GraphImage

CAPTCHA_TTL = 120   # 每道滑块题有效期(秒)
TOKEN_TTL = 180     # 验证通过后 token 有效期(秒)
MAX_ATTEMPTS = 3    # 每道滑块最多尝试次数
IMG_CAPTCHA_TTL = 120

_lock = threading.Lock()
_captchas: dict[str, dict] = {}   # 滑块: captcha_key -> {dx, dy, tries, expires}
_tokens: dict[str, float] = {}    # token -> expires
_images: dict[str, dict] = {}     # 图片: captcha_id -> {text, expires}

_ASSETS = Path(__file__).resolve().parent / "assets"


def _slide_builder() -> SlideBuilder:
    backgrounds = [
        Image.open(p / "image.jpg")
        for p in sorted((_ASSETS / "images").iterdir()) if p.is_dir()
    ]
    graphs: list[GraphImage] = []
    for p in sorted((_ASSETS / "tiles").iterdir()):
        if not p.is_dir():
            continue
        g = GraphImage()
        g.overlay_image = Image.open(p / "tile.png")
        g.shadow_image = Image.open(p / "tile-shadow.png")
        g.mask_image = Image.open(p / "tile-mask.png")
        graphs.append(g)
    builder = SlideBuilder()
    builder.set_resources(
        SlideBuilder.with_backgrounds(backgrounds),
        SlideBuilder.with_graph_images(graphs),
    )
    return builder


def _prune(now: float) -> None:
    for k in [k for k, v in _captchas.items() if v["expires"] < now]:
        _captchas.pop(k, None)
    for k in [k for k, exp in _tokens.items() if exp < now]:
        _tokens.pop(k, None)
    for k in [k for k, v in _images.items() if v["expires"] < now]:
        _images.pop(k, None)


def new_slide() -> dict:
    """生成一道滑块题,返回 captcha_key 与前端渲染字段。"""
    data = _slide_builder().make().generate()
    block = data.get_data()
    key = uuid.uuid4().hex
    now = time.time()
    with _lock:
        _prune(now)
        _captchas[key] = {
            "dx": block.dx,
            "dy": block.dy,
            "tries": 0,
            "expires": now + CAPTCHA_TTL,
        }
    return {
        "image_base64": data.get_master_image().to_base64(),
        "tile_base64": data.get_tile_image().to_base64(),
        "tile_x": block.tile_x,
        "tile_y": block.tile_y,
        "tile_width": block.width,
        "tile_height": block.height,
        "captcha_key": key,
    }


def verify_slide(key: str, x: int, y: int) -> str | None:
    """校验滑动位置。成功签发一次性 token,失败返回 None。"""
    now = time.time()
    with _lock:
        item = _captchas.get(key)
        if not item or item["expires"] < now:
            _captchas.pop(key, None)
            return None
        item["tries"] += 1
        ok = slide_validate(x, y, item["dx"], item["dy"], 5)
        if ok:
            _captchas.pop(key, None)
            token = secrets.token_urlsafe(24)
            _tokens[token] = now + TOKEN_TTL
            return token
        if item["tries"] >= MAX_ATTEMPTS:
            _captchas.pop(key, None)
        return None


def consume_token(token: str | None) -> bool:
    """核销一次性 token;无论后续 WAF/渲染结果如何,提交即作废。"""
    if not token:
        return False
    now = time.time()
    with _lock:
        exp = _tokens.pop(token, None)
        return exp is not None and exp >= now


# ---------- 图片验证码(登录用) ----------

# 去掉易混淆的 0O1I
_IMG_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_FONT_FILE = _ASSETS / "fonts" / "DejaVuSans-Bold.ttf"


def _rnd_color(start: int = 30, end: int = 180) -> tuple:
    return tuple(random.randint(start, end) for _ in range(3))


def new_image() -> dict:
    """生成 4 位图片验证码:字符随机旋转/偏移 + 干扰线 + 噪点 + 轻微模糊。"""
    text = "".join(random.choices(_IMG_CHARS, k=4))
    width, height = 136, 48
    img = Image.new("RGB", (width, height), tuple(random.randint(215, 245) for _ in range(3)))
    font = ImageFont.truetype(str(_FONT_FILE), 30)

    x = 12
    for ch in text:
        ch_img = Image.new("RGBA", (40, 44), (0, 0, 0, 0))
        ImageDraw.Draw(ch_img).text((5, random.randint(0, 6)), ch, font=font, fill=_rnd_color(15, 120))
        ch_img = ch_img.rotate(random.uniform(-28, 28), resample=Image.BICUBIC)
        img.paste(ch_img, (x, random.randint(0, 4)), ch_img)
        x += 29

    draw = ImageDraw.Draw(img)
    for _ in range(5):  # 干扰线
        draw.line(
            [(random.randint(0, width), random.randint(0, height)),
             (random.randint(0, width), random.randint(0, height))],
            fill=_rnd_color(60, 200), width=1,
        )
    for _ in range(450):  # 噪点
        draw.point((random.randint(0, width - 1), random.randint(0, height - 1)), fill=_rnd_color())
    img = img.filter(ImageFilter.GaussianBlur(0.6))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    key = uuid.uuid4().hex
    now = time.time()
    with _lock:
        _prune(now)
        _images[key] = {"text": text, "expires": now + IMG_CAPTCHA_TTL}
    return {
        "captcha_id": key,
        "image_base64": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(),
    }


def verify_image(key: str, text: str) -> bool:
    """校验图片验证码(忽略大小写,单次有效)。"""
    now = time.time()
    with _lock:
        item = _images.pop(key, None)
        if not item or item["expires"] < now:
            return False
        return item["text"].strip().upper() == (text or "").strip().upper()
