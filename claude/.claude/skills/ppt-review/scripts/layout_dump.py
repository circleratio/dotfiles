# Dump every shape's position (inches) and text per slide, sorted top-to-bottom,
# left-to-right, so the reading order of a slide can be checked against the story.
# Connectors show their start -> end points and the shapes they are glued to.
# Usage: python layout_dump.py deck.pptx out.md
import sys
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
EMU = 914400


def fmt(v):
    return f"{v / EMU:.2f}" if v is not None else "-"


def describe(s, depth, out):
    indent = "  " * depth
    text = ""
    if s.has_text_frame and s.text_frame.text.strip():
        text = s.text_frame.text.replace("\n", " / ")[:120]
    extra = ""
    if s.__class__.__name__ == "Connector":
        try:
            extra = (f" conn ({fmt(s.begin_x)},{fmt(s.begin_y)})"
                     f"->({fmt(s.end_x)},{fmt(s.end_y)})")
        except Exception:
            pass
        st = s._element.find('.//' + A + 'stCxn')
        en = s._element.find('.//' + A + 'endCxn')
        if st is not None or en is not None:
            extra += (f" glued {st.get('id') if st is not None else '-'}"
                      f"->{en.get('id') if en is not None else '-'}")
    out.append(f"{indent}- [{s.shape_id}] {s.name} x={fmt(s.left)} y={fmt(s.top)} "
               f"w={fmt(s.width)} h={fmt(s.height)}{extra} | {text}")
    if s.shape_type == MSO_SHAPE_TYPE.GROUP:
        for c in s.shapes:
            describe(c, depth + 1, out)


def main():
    deck, dst = sys.argv[1], sys.argv[2]
    p = Presentation(deck)
    out = [f"# {deck}", f"slide size: {fmt(p.slide_width)} x {fmt(p.slide_height)} in", ""]
    for i, slide in enumerate(p.slides, 1):
        out.append(f"## Slide {i}")
        # Row bucket of 0.3 inch so items on roughly the same line sort left-to-right
        shapes = sorted(slide.shapes,
                        key=lambda s: (round((s.top or 0) / (0.3 * EMU)), s.left or 0))
        for s in shapes:
            describe(s, 0, out)
        out.append("")
    with open(dst, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(dst)


if __name__ == "__main__":
    main()
