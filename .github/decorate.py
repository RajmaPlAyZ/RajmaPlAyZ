"""Frame the generated contribution calendar without changing its animation."""
from pathlib import Path
import xml.etree.ElementTree as ET


def decorate(svg, frame):
    root = ET.fromstring(svg)
    assert root.get("viewBox") == "-16 -32 880 192"
    assert frame.count("<!-- calendar -->") == 1
    inner = svg.split(">", 1)[1].rsplit("</svg>", 1)[0]
    result = frame.replace("<!-- calendar -->", inner)
    ET.fromstring(result)
    return result


if __name__ == "__main__":
    path = Path("dist/snake.svg")
    frame = Path(__file__).with_name("snake-frame.svg").read_text()
    path.write_text(decorate(path.read_text(), frame))
