"""Simple 'total sites per province' bar chart drawn with Pillow (no matplotlib needed)."""
import io

from PIL import Image, ImageDraw, ImageFont


def _font(size, bold=False):
    names = (["timesbd.ttf", "Times New Roman Bold.ttf", "DejaVuSerif-Bold.ttf"] if bold
             else ["times.ttf", "Times New Roman.ttf", "DejaVuSerif.ttf"])
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def province_chart_png(counts, title="Total Sites per Province") -> bytes:
    """counts: list of (label, number). Returns PNG bytes."""
    w, h, left, bottom, top = 900, 480, 70, 70, 70
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    d.text((w // 2, 28), title, font=_font(26, True), fill="black", anchor="mm")
    peak = max([n for _, n in counts] + [1])
    step = 1 if peak <= 10 else (5 if peak <= 50 else (10 if peak <= 100 else 50))
    top_val = ((peak + step - 1) // step) * step
    plot_h, plot_w = h - top - bottom, w - left - 30
    for v in range(0, top_val + 1, step):                      # gridlines + y labels
        y = h - bottom - plot_h * v / top_val
        d.line([(left, y), (w - 30, y)], fill="#d0d0d0", width=1)
        d.text((left - 10, y), str(v), font=_font(18), fill="black", anchor="rm")
    d.line([(left, top), (left, h - bottom)], fill="black", width=2)
    d.line([(left, h - bottom), (w - 30, h - bottom)], fill="black", width=2)
    slot = plot_w / max(len(counts), 1)
    for i, (label, n) in enumerate(counts):
        x0 = left + i * slot + slot * 0.2
        x1 = left + (i + 1) * slot - slot * 0.2
        y1 = h - bottom
        y0 = y1 - plot_h * n / top_val
        d.rectangle([x0, y0, x1, y1], fill="#1F4E79")
        d.text(((x0 + x1) / 2, y0 - 12), str(n), font=_font(20, True), fill="black", anchor="mm")
        d.text(((x0 + x1) / 2, y1 + 24), label, font=_font(19), fill="black", anchor="mm")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
