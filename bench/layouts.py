"""Tiny synthetic PDF fixtures. No font or network downloads."""

import textwrap


def pdf(text, layout=0, hidden=""):
    stream = []
    y = 765
    for line in text.splitlines():
        line = (
            line.replace("•", "-").replace("—", "-").replace("–", "-").replace("’", "'")
        )
        if layout == 2 and line.upper() == "PROJECTS":
            y = 765
        x = 315 if layout == 2 and any("PROJECTS" in s.upper() for s in stream) else 30
        if layout == 2 and line.upper() == "PROJECTS":
            x = 315
        for s in textwrap.wrap(line, 52 if layout == 2 else 88) or [""]:
            size = 8 if layout == 2 else 10
            face = "F2" if layout == 1 and line.isupper() else "F1"
            escaped = s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            stream.append(f"BT /{face} {size} Tf {x} {y} Td ({escaped}) Tj ET")
            y -= size + 3
    if hidden:
        stream.append(f"1 1 1 rg BT /F1 11 Tf 20 20 Td ({hidden}) Tj ET")
    body = "\n".join(stream).encode("latin1", "replace")
    records = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold >>",
        f"<< /Length {len(body)} >>\nstream\n".encode() + body + b"\nendstream",
    ]
    buf = b"%PDF-1.4\n"
    offsets = []
    for i, obj in enumerate(records, 1):
        offsets.append(len(buf))
        buf += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(buf)
    return (
        buf
        + b"xref\n0 7\n0000000000 65535 f \n"
        + b"".join(f"{x:010} 00000 n \n".encode() for x in offsets)
        + f"trailer\n<< /Size 7 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    )
