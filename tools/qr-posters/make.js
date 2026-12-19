// QR + קובץ Word (A4, עמוד אחד) לכל מתחם של "דגשים למסדר".
// סורקים את הקוד ← נפתח העמוד של המתחם באפליקציה (/important/<key>).
//
//   npm install
//   node make.js --base https://misdar.onrender.com      # הכתובת האמיתית של האתר ב-Render
//
// המתחמים נקראים מ-backend/app/seed_data.py (IMPORTANT_AREAS), כך שאין רשימה כפולה.
// הקבצים נכתבים ל-out/ (לא נכנס ל-git).

const fs = require("fs");
const path = require("path");
const QRCode = require("qrcode");
const {
  AlignmentType, BorderStyle, Document, ImageRun, Packer, PageBreak, Paragraph, TextRun,
} = require("docx");

const args = process.argv.slice(2);
const opt = (name, def) => {
  const i = args.indexOf(name);
  return i >= 0 && args[i + 1] ? args[i + 1] : def;
};
const BASE = opt("--base", process.env.MISDAR_URL || "https://misdar.onrender.com").replace(/\/+$/, "");
const OUT = path.resolve(opt("--out", path.join(__dirname, "out")));
if (!/^https:\/\//.test(BASE)) {
  console.error("--base חייב להתחיל ב-https://");
  process.exit(1);
}

function readAreas() {
  const src = fs.readFileSync(path.join(__dirname, "../../backend/app/seed_data.py"), "utf8");
  const block = src.match(/IMPORTANT_AREAS\s*=\s*\[([\s\S]*?)\n\]/);
  if (!block) throw new Error("IMPORTANT_AREAS לא נמצא ב-seed_data.py");
  const areas = [...block[1].matchAll(/\(\s*"([^"]+)",\s*"([^"]+)",\s*"[^"]*",\s*"(#[0-9a-fA-F]{6})"\s*\)/g)]
    .map(([, key, name, color]) => ({ key, name, color: color.slice(1) }));
  if (!areas.length) throw new Error("לא נמצאו מתחמים");
  return areas;
}

const FONT = { ascii: "Arial", hAnsi: "Arial", cs: "Arial" };
const he = (text, o = {}) => new TextRun({ text, font: FONT, rightToLeft: true, ...o });
const para = (children, o = {}) => new Paragraph({ alignment: AlignmentType.CENTER, bidirectional: true, children, ...o });

async function poster(area, last) {
  const url = `${BASE}/important/${area.key}`;
  const png = await QRCode.toBuffer(url, { errorCorrectionLevel: "M", margin: 2, width: 1200, color: { dark: "#000000", light: "#ffffff" } });
  return {
    url,
    png,
    children: [
      para([he("דגשים למסדר", { size: 40, color: "555555" })], { spacing: { before: 0, after: 120 } }),
      para([he(area.name, { size: 100, bold: true, color: area.color })], {
        spacing: { before: 0, after: 360 },
        border: { bottom: { style: BorderStyle.SINGLE, size: 36, color: area.color, space: 12 } },
      }),
      para([new ImageRun({ type: "png", data: png, transformation: { width: 540, height: 540 }, altText: { title: `QR ${area.name}`, description: url, name: `qr-${area.key}` } })],
        { spacing: { before: 360, after: 240 } }),
      para([he("סרקו את הקוד עם המצלמה", { size: 44, bold: true })], { spacing: { before: 120, after: 80 } }),
      para([he(`כדי לראות את הדגשים ל${area.name}`, { size: 32, color: "333333" })], { spacing: { before: 0, after: 360 } }),
      para([new TextRun({ text: url, font: FONT, size: 20, color: "777777" })], { bidirectional: false, spacing: { before: 0, after: 0 } }),
      ...(last ? [] : [new Paragraph({ children: [new PageBreak()] })]),
    ],
  };
}

const doc = (children) => new Document({
  creator: "מסדר",
  title: "דגשים למסדר",
  styles: { default: { document: { run: { font: FONT, size: 24 } } } },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1134, bottom: 1134, left: 1134, right: 1134 } } },
    children,
  }],
});

(async () => {
  const areas = readAreas();
  fs.mkdirSync(OUT, { recursive: true });
  const all = [];
  for (const [i, area] of areas.entries()) {
    const single = await poster(area, true);
    const file = `${i + 1} - ${area.name}`;
    fs.writeFileSync(path.join(OUT, `${file}.docx`), await Packer.toBuffer(doc(single.children)));
    fs.writeFileSync(path.join(OUT, `${file} - QR.png`), single.png);
    all.push(...(await poster(area, i === areas.length - 1)).children);
    console.log(`${area.name}: ${single.url}`);
  }
  fs.writeFileSync(path.join(OUT, "0 - כל המתחמים.docx"), await Packer.toBuffer(doc(all)));
  console.log(`\n${areas.length} מתחמים → ${OUT}`);
})().catch((e) => { console.error(e.message); process.exit(1); });
