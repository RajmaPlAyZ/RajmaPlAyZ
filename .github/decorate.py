"""Decorate Platane/snk's SVG and grow its tail when each active day clears."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET


def decorate(svg, frame):
    root = ET.fromstring(svg)
    assert root.get("viewBox") == "-16 -32 880 192"
    assert frame.count("<!-- calendar -->") == 1
    css = root.findtext("{*}style")
    # Each occupied cell switches to the empty color once during the loop.
    meals = sorted(float(t) for t in re.findall(r"([\d.]+)%,100%\{fill:var\(--ce\)", css))
    assert len(meals) == svg.count('class="c c')
    if meals:
        duration = int(re.search(r"\.s\{[^}]*?([0-9]+)ms", css)[1])
        # The four original segments follow each other one tick apart.
        times = re.findall(r"([\d.]+)%", css.split("@keyframes s0{", 1)[1].split(".s.s3{", 1)[0])
        first_step = min(float(t) for t in times if float(t) > 0)
        step = round(duration * first_step / 100)
        assert step > 0 and ".s.s3{" in css
        tails = []
        for i, time in enumerate(meals, 1):
            # Replay the last segment one movement later for each extra link.
            tails.append(
                f'<g style="animation:grow{i} {duration}ms steps(1) infinite">'
                f'<rect class="s s3" x="3" y="3" width="10" height="10" rx="3" '
                f'style="animation-delay:{step*i}ms;fill:hsl({155+i*85//len(meals)},82%,74%)"/></g>'
            )
        growth = "".join(
            f"@keyframes grow{i}{{0%{{opacity:0}}{time}%{{opacity:1}}}}"
            for i, time in enumerate(meals, 1)
        )
        marker = '<rect class="s s0"'
        assert svg.count(marker) == 1
        svg = svg.replace(marker, f'<style>{growth}</style>' + "".join(reversed(tails)) + marker)
    inner = svg.split(">", 1)[1].rsplit("</svg>", 1)[0]
    result = frame.replace("<!-- calendar -->", inner)
    ET.fromstring(result)
    return result


if __name__ == "__main__":
    path = Path("dist/snake.svg")
    frame = Path(__file__).with_name("snake-frame.svg").read_text()
    path.write_text(decorate(path.read_text(), frame))
