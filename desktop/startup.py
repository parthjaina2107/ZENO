"""One-shot native island animation. All drawing stays local to the island."""
from __future__ import annotations

import math
import sys

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QImage, QLinearGradient, QPainter,
    QPainterPath, QPen, QRadialGradient, QTextLayout,
)
from PySide6.QtWidgets import QWidget

from .island_components import island_outline, paint_voice_orb

DURATION = 1800
W, H = 268, 88
FORMAT = QImage.Format.Format_RGBA64_Premultiplied
NO_PEN = Qt.PenStyle.NoPen
NO_BRUSH = Qt.BrushStyle.NoBrush


def system_reduces_motion():
    if sys.platform != "win32":
        return False
    import ctypes

    enabled = ctypes.c_int(1)
    # SPI_GETCLIENTAREAANIMATION reads the Windows Animation effects preference.
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0)
    return not enabled.value


def cl(x):
    return max(0.0, min(1.0, x))


def mix(a, b, f):
    return a + (b - a) * f


def progress(t, a, b):
    return cl((t - a) / (b - a))


def ease(t, a, b):
    x = progress(t, a, b)
    return x * x * (3 - 2 * x)


def settle(t, a, b):
    x = progress(t, a, b)
    return 1 - (1 - x) ** 3 * (1 + 2.6 * x)


def dimensions(t):
    unfurl = settle(t, 135, 690)
    dock = ease(t, 1150, 1660)
    return (mix(54 + 186 * unfurl, 194, dock),
            mix(50 * settle(t, 0, 310) + 28 * unfurl, 35, dock))


def color(rgb, alpha: float = 1):
    c = QColor(rgb)
    c.setAlphaF(cl(alpha))
    return c


def image(w, h, scale=1):
    frame = QImage(round(w * scale), round(h * scale), FORMAT)
    frame.setDevicePixelRatio(scale)
    frame.fill(0)
    return frame


def painter(frame):
    p = QPainter(frame)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing |
                     QPainter.RenderHint.SmoothPixmapTransform)
    return p


def glow(p, x, y, rx, ry, tint, gain):
    if gain < .0005:
        return
    p.save()
    p.translate(x, y)
    p.scale(rx, ry)
    g = QRadialGradient(QPointF(), 1)
    for r, a in ((0, 1), (.18, .82), (.42, .43), (.7, .12), (1, 0)):
        g.setColorAt(r, color(tint, gain * a))
    p.setPen(NO_PEN)
    p.setBrush(g)
    p.drawEllipse(QPointF(), 1, 1)
    p.restore()


def shell(p, bounds, radius):
    for spread, alpha in ((4, 12), (2, 24)):
        path = island_outline(bounds.adjusted(-spread, 0, spread, spread), radius)
        p.fillPath(path, QColor(0, 0, 0, alpha))
    shape = island_outline(bounds, radius)
    p.fillPath(shape, QColor("#050505"))
    return shape


def sweep(p, t, bounds, gain):
    """A single folded wash of light below the lettering. All light is clipped."""
    if gain <= .001:
        return
    travel = ease(t, 175, 1510)
    x = mix(-115, 155, travel)
    bottom = bounds.bottom()
    glow(p, x, bottom - 5, 124, 51, "#7477ff", .23 * gain)
    glow(p, x - 30, bottom, 89, 26, "#b376ff", .17 * gain)
    glow(p, x + 27, bottom - 9, 78, 43, "#489ff9", .17 * gain)
    p.save()
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
    p.translate(0, bottom)
    p.setBrush(NO_BRUSH)
    # The inner and outer edges move at different rates, so the fold opens
    # and closes as it passes the word. A broad pen underneath diffuses light.
    def contour(k, second=False):
        path = QPainterPath()
        if not second:
            path.moveTo(-145, -28 + k * 15)
            path.cubicTo(-88, -48 + 13 * travel + 12 * k,
                         -57, 1 - 9 * travel + 16 * k, -5, -7 + 9 * k)
            path.cubicTo(51, -14 + 9 * travel - 7 * k,
                         80 + 32 * travel, -66 + 42 * travel + 12 * k,
                         153, -43 + 25 * travel + 33 * k)
        else:
            path.moveTo(-146, -5 - k * 22)
            path.cubicTo(-60, -27 + k * 8, -29, -23 + 7 * travel + 6 * k, 19, -10 + 8 * k)
            path.cubicTo(73, 5 - 16 * travel + 17 * k, 102, -39 + 20 * travel - 13 * k,
                         151, -64 + 28 * travel - 22 * k)
        return path

    for secondary in (False, True):
        strength = gain * (.50 if secondary else 1)
        tint = QLinearGradient(x - 142, 0, x + 142, 0)
        for f, rgb, alpha in ((0, "#9552ed", 0), (.19, "#9c62ef", .24),
                              (.36, "#b18bff", .63), (.5, "#d9d1ff", .95),
                              (.61, "#83d9ff", .96), (.79, "#4b84fc", .40),
                              (1, "#576aff", 0)):
            tint.setColorAt(f, color(rgb, alpha))
        main = contour(0, secondary)
        for i in range(1, 53):
            width = .48 + 37 * (i / 52) ** 2
            alpha = .026 * math.exp(-width / 14)
            p.setOpacity(strength * alpha)
            p.setPen(QPen(tint, width))
            p.drawPath(main)
        p.setOpacity(strength * .38)
        p.setPen(QPen(tint, .68))
        p.drawPath(main)
        for i in range(1, 22):
            k = i / 22
            p.setOpacity(strength * .11 * (1 - k) ** 1.5)
            p.setPen(QPen(tint, .85))
            p.drawPath(contour(k ** 1.45, secondary))
    p.restore()


def illuminated_orb(p, center, radius, t, brightness):
    """The same mark and internal wave remain visible throughout the handoff."""
    glow(p, center.x(), center.y(), radius * 2.8, radius * 2.6, "#9472ff", .26 * brightness)
    phase = -1.55 * (1 - ease(t, 55, 1600))
    paint_voice_orb(p, center, radius, phase=phase, intensity=.65 * brightness, hue=266)
    if brightness < .001:
        return
    p.save()
    p.translate(center)
    p.scale(radius, radius)
    disc = QPainterPath()
    disc.addEllipse(QPointF(), 1, 1)
    p.setClipPath(disc, Qt.ClipOperation.IntersectClip)
    v = ease(t, 30, 1350)
    glow(p, -.37 + .13 * v, -.58, 1.42, 1.34, "#ffb0c7", .89 * brightness)
    glow(p, .48, .52 - .37 * v, 1.55, 1.27, "#58c7ff", .98 * brightness)
    glow(p, -.8, .69, 1.27, .98, "#6956f5", .74 * brightness)
    glow(p, -.56, -.49, .62, .47, "#ffe6fa", .36 * brightness)
    p.setBrush(NO_BRUSH)
    edge = QLinearGradient(-.6, -.8, .55, .85)
    for at, c, a in ((0, "#fff5ff", .86), (.34, "#dab8ff", .09), (.82, "#b9e0ff", .27), (1, "#c6f6ff", .86)):
        edge.setColorAt(at, color(c, a * brightness))
    p.setPen(QPen(edge, .06))
    p.drawEllipse(QPointF(), .975, .975)
    wave = QPainterPath()
    wave.moveTo(-1, .44)
    bend = math.sin(phase) * .25
    wave.cubicTo(-.1, -1 + bend, .1, 1 - bend, 1, -.44)
    for width, opacity in ((.28, .08), (.14, .17), (.055, .76)):
        p.setPen(QPen(color("#fffaff", brightness * opacity), width))
        p.drawPath(wave)
    p.restore()


def widget_image(widget):
    density = widget.devicePixelRatioF()
    out = image(widget.width(), widget.height(), density)
    p = painter(out)
    widget.render(p, QPoint(), renderFlags=QWidget.RenderFlag.DrawChildren)
    p.end()
    return out


class IslandIntro:
    def __init__(self, island):
        # Capture the real idle controls before hiding them, including font metrics
        # and display scaling. The final frame blends back into those controls.
        density = self.density = island.devicePixelRatioF()
        self.native = image(W, H, density)
        p = painter(self.native)
        island.render(p, QPoint((W - island.width()) // 2, 0))
        p.end()
        self.status = widget_image(island.status)
        self.mic = widget_image(island.quick_mic)
        layout = QTextLayout(island.title.text(), island.title.font())
        layout.beginLayout()
        layout.createLine()
        layout.endLayout()
        self.glyphs = [(run.rawFont().pathForGlyph(g), pos.x())
                       for run in layout.glyphRuns()
                       for g, pos in zip(run.glyphIndexes(), run.positions(), strict=True)]
        self.label_x = island.title.mapTo(island, QPoint()).x() - island.width() / 2
        self.status_x = island.status.mapTo(island, QPoint()).x() - island.width() / 2

    def word(self, p, t, dock, y, ox):
        s = mix(2.25, 1, dock)
        x = ox + mix(29, 77 + self.label_x, dock)
        tracking = 1.35 * (1 - dock)
        for j, (glyph, start) in enumerate(self.glyphs):
            a = settle(t, 290 + 53 * j, 670 + 53 * j)
            if a <= .001:
                continue
            dx = x + start * s + tracking * j
            dy = y + mix(4.1, 6.5, dock) * s + 9 * (1 - a)
            p.save()
            p.setOpacity(a)
            p.translate(dx, dy)
            p.scale(s, s)
            beam = math.exp(-((t - 555 - j * 83) / 145) ** 2) * (1 - dock)
            tone = QColor(round(242 + 13 * beam), round(242 + 13 * beam), round(244 + 11 * beam))
            p.fillPath(glyph, tone)
            p.restore()
        return x + 33 * s + 3 * tracking

    def draw(self, t):
        if t >= DURATION:
            return self.native
        frame = image(W, H, self.density)
        if t <= 0:
            return frame
        p = painter(frame)
        p.translate(W / 2, 0)
        opening = settle(t, 0, 310)
        unfurl = settle(t, 135, 690)
        dock = ease(t, 1150, 1660)
        light = ease(t, 55, 350) * (1 - ease(t, 1160, 1590))
        width, height = dimensions(t)
        bounds = QRectF(-width / 2, -2, width, height + 2)
        radius = mix(28, 29, dock)
        p.setOpacity(ease(t, 0, 85))
        shape = shell(p, bounds, radius)
        p.save()
        p.setClipPath(shape)
        glow(p, -39, 21, 135, 94, "#313147", .30 * light)
        sweep(p, t, bounds, light)
        p.restore()
        p.setBrush(NO_BRUSH)
        p.setPen(QPen(QColor(255, 255, 255, 42), .65))
        p.drawPath(shape)
        if light > .001:
            sheen = QRadialGradient(QPointF(mix(-130, 145, ease(t, 200, 1430)), height), 94)
            for pos, rgb, a in ((0, "#ddf6ff", .85), (.29, "#8fb7ff", .56), (.63, "#aa85ff", .33), (1, "#977cff", 0)):
                sheen.setColorAt(pos, color(rgb, a * light))
            p.setPen(QPen(sheen, 1.0))
            p.drawPath(shape)
        reveal = settle(t, 50, 320)
        y = mix(23 * opening + 11 * unfurl, 20, dock)
        ox = mix(-48 * settle(t, 135, 520), -77, dock)
        r = mix((12.2 + 4.4 * unfurl) * reveal, 9, dock)
        if r > .15:
            illuminated_orb(p, QPointF(ox, y), r, t, light)
        word_end = self.word(p, t, dock, y, ox)
        status_x = word_end + self.status_x - self.label_x - 33
        for item, x, top, start in ((self.status, status_x, 2, 1475), (self.mic, 58, 6, 1490)):
            show = settle(t, start, 1800)
            if show > 0:
                p.setOpacity(show)
                p.drawImage(QPointF(x, top + (1 - show) * 3), item)
        if t > 1660:
            # Blend into the actual Qt lettering once the geometry is stationary.
            # This hides subpixel differences between the outlines and hinted type.
            p.setClipPath(island_outline(bounds.adjusted(1, 0, -1, -1), radius))
            p.setOpacity(ease(t, 1660, 1790))
            p.drawImage(QPointF(-W / 2, 0), self.native)
        p.end()
        return frame
