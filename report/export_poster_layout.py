"""Lays the poster out with reportlab (as build_poster.py does) and writes every block's position to
poster_layout.json, so build_poster_pptx.js can place the same content in PowerPoint."""
from __future__ import annotations

import json
from pathlib import Path

from reportlab.pdfgen import canvas
from reportlab.platypus import Frame, Image, Paragraph, Spacer, Table

import build_poster as B

HERE = Path(__file__).resolve().parent


def blocks() -> list[dict]:
    c = canvas.Canvas(str(HERE / "_layout_tmp.pdf"), pagesize=(B.W, B.H))
    items = []
    for x, flow in ((B.MARGIN, B.LEFT), (B.MARGIN + B.COL_W + B.GAP, B.RIGHT)):
        f = Frame(x, B.BOTTOM, B.COL_W, B.TOP - B.BOTTOM, leftPadding=0, rightPadding=0, topPadding=0,
                  bottomPadding=0)
        for fl in flow:
            before = f._y
            f.add(fl, c)
            top, bottom = before, f._y
            if isinstance(fl, Spacer):
                continue
            w = fl.width if hasattr(fl, "width") and not isinstance(fl, Paragraph) else B.COL_W
            item = {"x": x, "top": top, "h": top - bottom, "w": B.COL_W}
            if isinstance(fl, Paragraph):
                item.update(kind="para", style=fl.style.name, text=fl.text, bullet=bool(fl.bulletText),
                            space_before=fl.style.spaceBefore, space_after=fl.style.spaceAfter)
            elif isinstance(fl, Image):
                item.update(kind="image", file=Path(fl.filename).name, w=fl.drawWidth, h=fl.drawHeight,
                            x=x + (B.COL_W - fl.drawWidth) / 2, top=top - fl.getSpaceBefore())
            elif isinstance(fl, Table) and len(fl._cellvalues) == 1:
                item.update(kind="heading", text=(lambda p: (p[0] if isinstance(p, (list, tuple)) else p).text)(fl._cellvalues[0][0]), w=fl._colWidths[0],
                            x=x + (B.COL_W - fl._colWidths[0]) / 2)
            elif isinstance(fl, Table):
                item.update(kind="table", rows=[[(p[0] if isinstance(p, (list, tuple)) else p).text for p in r] for r in fl._cellvalues],
                            widths=list(fl._colWidths))
            items.append(item)
    c.save()
    (HERE / "_layout_tmp.pdf").unlink()
    return items


if __name__ == "__main__":
    data = {"W": B.W, "H": B.H, "blocks": blocks()}
    (HERE / "poster_layout.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    print(len(data["blocks"]), "blocks")
