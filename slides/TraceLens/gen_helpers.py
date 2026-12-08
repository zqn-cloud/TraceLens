"""Helpers that emit slidep JSX fragments with correct brace escaping."""
import json


def st(d: dict) -> str:
    def fmt(v):
        if isinstance(v, (int, float)):
            return str(v)
        return "'" + str(v).replace("'", "\\'") + "'"
    return "style={{" + ", ".join(f"{k}: {fmt(v)}" for k, v in d.items()) + "}}"


def text(s: str, size=20, color="#1A2230", weight=None, lh=1.45, extra=None) -> str:
    d = {"fontSize": size, "color": color, "lineHeight": lh}
    if weight:
        d["fontWeight"] = weight
    if extra:
        d.update(extra)
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f"<Text {st(d)}>{s}</Text>"


def card(title: str, body: str, accent="#0E3F8C", bg="#F7F9FC", title_size=23, body_size=17, extra=None) -> str:
    style = {"flex": 1, "padding": "16px 20px", "background": bg, "border": "1px solid #D6DCE5", "borderRadius": 8, "gap": 8}
    if extra:
        style.update(extra)
    inner = text(title, title_size, accent, "bold", 1.25) + "\n" + text(body, body_size)
    return f"<Box {st(style)}>\n{inner}\n</Box>"


def table(cells: list[list[dict]], text_size=17, height="100%") -> str:
    def js(o):
        if isinstance(o, dict):
            return "{ " + ", ".join(k + ": " + js(v) for k, v in o.items()) + " }"
        if isinstance(o, list):
            return "[" + ", ".join(js(v) for v in o) + "]"
        return "'" + str(o).replace("'", "\\'") + "'"
    head = {"text": "", "textStyle": {"bold": True, "color": "#FFFFFF"}, "cellStyle": {"background": {"color": "#0E3F8C"}}}

    def cell(v, bold=False, color="#1A2230", bg=None, align="left"):
        d = {"text": str(v), "textStyle": {"fontSize": text_size, "textAlign": align, "color": color}}
        if bold:
            d["textStyle"]["bold"] = True
        if bg:
            d["cellStyle"] = {"background": {"color": bg}}
        return d
    return ("<Table " + st({"width": "100%", "height": height}) +
            " defaultTextStyle=" + "{{ " + f"fontSize: {text_size}, textAlign: 'left', color: '#1A2230'" + " }}" +
            " defaultCellStyle=" + "{{ border: { left: { width: 1, color: '#D6DCE5' }, right: { width: 1, color: '#D6DCE5' }, top: { width: 1, color: '#D6DCE5' }, bottom: { width: 1, color: '#D6DCE5' } } }}" +
            " cells=" + "{ " + js(cells) + " }" + " />")


def header_cells(vals):
    out = []
    for v in vals:
        out.append({"text": v, "textStyle": {"bold": True, "color": "#FFFFFF", "fontSize": 17}, "cellStyle": {"background": {"color": "#0E3F8C"}}})
    return out


def data_row(vals, z=False, aligns=None, bold_first=True):
    bg = "#F0F5FC" if z else None
    out = []
    for i, v in enumerate(vals):
        al = (aligns or ["left"] * len(vals))[i]
        c = {"text": str(v), "textStyle": {"fontSize": 17, "textAlign": al}}
        if i == 0 and bold_first:
            c["textStyle"]["bold"] = True
            c["textStyle"]["color"] = "#1E4FA8"
        if bg:
            c["cellStyle"] = {"background": {"color": bg}}
        out.append(c)
    return out


def hl_row(vals, aligns=None):
    out = []
    for i, v in enumerate(vals):
        al = (aligns or ["left"] * len(vals))[i]
        out.append({"text": str(v), "textStyle": {"fontSize": 17, "textAlign": al, "bold": True, "color": "#0E3F8C"}, "cellStyle": {"background": {"color": "#E8EFF8"}}})
    return out


def chart(data: list[list], height=300, colors=("#9AA5B1", "#5B8DEF", "#E8552D"), labels=True) -> str:
    rows = ", ".join("[" + ", ".join(("'" + str(v).replace("'", "\\'") + "'") if isinstance(v, str) else str(v) for v in r) + "]" for r in data)
    cols = "[" + ", ".join("'" + c + "'" for c in colors) + "]"
    return ("<Chart " + st({"height": height}) + f" chartType='barChart' grouping='clustered' colors={cols} showLegend={str(labels).lower()} "
            f"showDataLabels={str(labels).lower()} axisColor='#8B97A8' legendColor='#4A5568' dataLabelColor='#1A2230' titleColor='#0E3F8C' "
            "data={[" + rows + "]} />")


def frame(title: str, n: int, body: str) -> str:
    head = ("<Slide " + st({"width": "1280px", "height": "720px", "padding": "0 40px", "background": "#FFFFFF", "fontFamily": "Segoe UI, Arial, sans-serif"}) + ">\n"
            "    <Box " + st({"position": "absolute", "top": 0, "left": 0, "width": "1280px", "height": "8px", "background": "#1E4FA8"}) + " />\n"
            "    <Box " + st({"height": "84px", "justifyContent": "flex-end", "paddingBottom": 8}) + ">\n        " + text(title, 34, "#0E3F8C", "bold", 1.2) + "\n    </Box>\n"
            "    <Box " + st({"height": "1px", "background": "#D6DCE5"}) + " />\n")
    foot = ("    <Box " + st({"height": "32px", "flexDirection": "row", "justifyContent": "space-between", "alignItems": "center"}) + ">\n"
            "        " + text("TraceLens · IERG 5050", 14, "#4A5568") + "\n        " + text(str(n), 14, "#1E4FA8") + "\n    </Box>\n</Slide>\n")
    return head + body + foot


def body(inner: str, pad_top=20, gap=20) -> str:
    return "    <Box " + st({"height": "576px", "paddingTop": pad_top, "paddingBottom": 16, "gap": gap}) + ">\n" + inner + "    </Box>\n"


def row(children: list[str], height=None, gap=20) -> str:
    d = {"flexDirection": "row", "gap": gap}
    if height:
        d["height"] = str(height) + "px"
    return "        <Box " + st(d) + ">\n" + "\n".join("            " + c.replace("\n", "\n            ") for c in children) + "\n        </Box>\n"


def col(children: list[str], width=None, gap=14, flex=True) -> str:
    d = {"gap": gap}
    d["flex"] = 1 if flex else None
    if width:
        d["width"] = width
    d = {k: v for k, v in d.items() if v is not None}
    return "        <Box " + st(d) + ">\n" + "\n".join("            " + c for c in children) + "\n        </Box>\n"


def bar(txt: str, bg="#0E3F8C", color="#FFFFFF", size=20) -> str:
    return "        <Box " + st({"padding": "0 24px", "background": bg, "borderRadius": 8, "flexDirection": "row", "alignItems": "center"}) + ">\n            " + text(txt, size, color, lh=1.4) + "\n        </Box>\n"


def bullets(items: list[str], size=19, color="#1A2230") -> list[str]:
    return [text("• " + i, size, color, lh=1.42) for i in items]
