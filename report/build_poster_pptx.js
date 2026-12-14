// A1 portrait poster as an editable PowerPoint file, using the layout computed by export_poster_layout.py.
//   python report/export_poster_layout.py && node report/build_poster_pptx.js   -> report/Poster_A1.pptx
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const HERE = __dirname;
const L = JSON.parse(fs.readFileSync(path.join(HERE, "poster_layout.json"), "utf8"));
const IN = (pt) => pt / 72;
const W = IN(L.W), H = IN(L.H);
const NAVY = "2E3192", RED = "E8343A", YELLOW = "F7B500", LIGHT = "EEF0FA", FONT = "Arial";

const pres = new pptxgen();
pres.defineLayout({ name: "A1_PORTRAIT", width: W, height: H });
pres.layout = "A1_PORTRAIT";
pres.author = "Aakifah Minhaj";
pres.title = "Design Patterns for ML-Based Automated Software Testing";
const slide = pres.addSlide();

function unescape(s) {
  return s.replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">");
}

// "<b>bold</b> and <i>italic</i>" -> pptxgenjs text runs
function runs(markup, base) {
  const out = [];
  let bold = false, italic = false;
  for (const part of markup.split(/(<\/?[bi]>)/)) {
    if (part === "<b>") bold = true;
    else if (part === "</b>") bold = false;
    else if (part === "<i>") italic = true;
    else if (part === "</i>") italic = false;
    else if (part) out.push({ text: unescape(part), options: { ...base, bold: base.bold || bold, italic: base.italic || italic } });
  }
  return out;
}

// ---- header: coloured bands, institute, title (80 pt) and authors (50 pt)
slide.addShape(pres.shapes.RECTANGLE, { x: 0, y: 0, w: W, h: IN(22), fill: { color: YELLOW }, line: { color: YELLOW }, objectName: "Top band" });
slide.addShape(pres.shapes.RECTANGLE, { x: 0, y: H - IN(14), w: W, h: IN(14), fill: { color: YELLOW }, line: { color: YELLOW }, objectName: "Bottom band" });
slide.addShape(pres.shapes.RIGHT_TRIANGLE, { x: 0, y: 0, w: IN(260), h: IN(260), flipV: true, fill: { color: RED }, line: { color: RED }, objectName: "Corner top left" });
slide.addShape(pres.shapes.RIGHT_TRIANGLE, { x: W - IN(150), y: H - IN(150), w: IN(150), h: IN(150), flipH: true, fill: { color: RED }, line: { color: RED }, objectName: "Corner bottom right" });

slide.addText([
  { text: "BITS Pilani", options: { fontSize: 40, bold: true, breakLine: true } },
  { text: "Dubai Campus", options: { fontSize: 28 } },
], { x: IN(65), y: IN(255), w: IN(330), h: IN(100), fontFace: FONT, color: NAVY, margin: 0, valign: "top", isTextBox: true, objectName: "Institute" });

const cx = IN(L.W / 2 + 120), tw = IN(1300);
slide.addText("Design Patterns for ML-Based Automated Software Testing", {
  x: cx - tw / 2, y: IN(40), w: tw, h: IN(190), fontFace: FONT, fontSize: 80, bold: true, color: NAVY,
  align: "center", valign: "middle", margin: 0, lineSpacing: 90, isTextBox: true, objectName: "Title",
});
slide.addText([
  { text: "Aakifah Minhaj & Prof. Vijayakumar Balakrishnan", options: { breakLine: true } },
  { text: "Department of Computer Science" },
], { x: cx - tw / 2, y: IN(238), w: tw, h: IN(125), fontFace: FONT, fontSize: 50, color: NAVY, align: "center", valign: "top", margin: 0, lineSpacing: 60, isTextBox: true, objectName: "Authors" });

// ---- body blocks
const STYLE = {
  body: { fontSize: 28, line: 34, align: "justify" },
  bullet: { fontSize: 28, line: 34, align: "left" },
  sub: { fontSize: 28, line: 34, align: "left", bold: true },
  cap: { fontSize: 24, line: 28, align: "center", italic: true },
  ref: { fontSize: 20, line: 24, align: "left" },
};

let n = 0;
for (const b of L.blocks) {
  n += 1;
  const x = IN(b.x), y = IN(L.H - b.top), w = IN(b.w), h = IN(b.h);
  if (b.kind === "heading") {
    slide.addText(unescape(b.text), {
      x, y, w, h, shape: pres.shapes.RECTANGLE, fill: { color: NAVY }, color: "FFFFFF", fontFace: FONT,
      fontSize: 34, bold: true, align: "center", valign: "middle", margin: 0, objectName: `Heading ${b.text}`,
    });
  } else if (b.kind === "para") {
    const st = STYLE[b.style];
    const top = IN(b.space_before);
    const opts = {
      x, y: y + top, w, h: h - top, fontFace: FONT, color: "000000", fontSize: st.fontSize, align: st.align,
      valign: "top", margin: 0, lineSpacing: st.line, isTextBox: true, objectName: `${b.style} ${n}`,
    };
    const base = { bold: !!st.bold, italic: !!st.italic };
    if (b.bullet) {
      slide.addText(runs(b.text, base).map((r, i) => (i === 0 ? { ...r, options: { ...r.options, bullet: { indent: 34 } } } : r)), opts);
    } else if (b.style === "ref") {
      slide.addText(runs(b.text, base), { ...opts, indentLevel: 0, paraSpaceBefore: 0 });
    } else {
      slide.addText(runs(b.text, base), opts);
    }
  } else if (b.kind === "image") {
    slide.addImage({ path: path.join(HERE, "figures", b.file), x, y, w, h: IN(b.h), altText: b.file, objectName: b.file });
  } else if (b.kind === "table") {
    const rows = b.rows.map((r, ri) => r.map((c) => ({
      text: unescape(c),
      options: ri === 0 ? { bold: true, color: "FFFFFF", fill: { color: NAVY } } : { fill: { color: ri % 2 ? "FFFFFF" : LIGHT } },
    })));
    slide.addTable(rows, {
      x, y, w, colW: b.widths.map(IN), fontFace: FONT, fontSize: 24, color: "000000", valign: "middle",
      border: { type: "solid", pt: 0.8, color: "9AA0C8" }, margin: [0.07, 0.07, 0.07, 0.07], objectName: "Results table",
    });
  }
}

pres.writeFile({ fileName: path.join(HERE, "Poster_A1_Python.pptx") }).then((f) => console.log("wrote", f));
