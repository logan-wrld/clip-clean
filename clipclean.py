#!/usr/bin/env python3
"""clipclean: strip text and background colors from the rich (HTML) clipboard.

Keeps bold, italics, headings, lists, tables and links; removes only colors.
Copy something, run `clipclean`, then paste with a normal Ctrl+V.

Needs xclip (X11) or wl-clipboard (Wayland):
    sudo apt install xclip        # or: sudo apt install wl-clipboard
"""
import os
import re
import shutil
import subprocess
import sys

# CSS properties that carry color/theme information
COLOR_PROPS = re.compile(
    r"(?<![\w-])(color|background|background-color|background-image|"
    r"text-shadow|caret-color|-webkit-text-fill-color)\s*:\s*[^;\"']*;?",
    re.I,
)
# Old-style HTML color attributes: color="..." bgcolor="..." text="..."
COLOR_ATTRS = re.compile(r"\s(bgcolor|color|text)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", re.I)
# Embedded <style> blocks often set dark themes for the whole page
STYLE_BLOCKS = re.compile(r"<style\b[^>]*>.*?</style>", re.I | re.S)
# Clean up style="" left empty
EMPTY_STYLE = re.compile(r"\sstyle\s*=\s*(\"\s*\"|'\s*')", re.I)


def clean(html: str) -> str:
    html = STYLE_BLOCKS.sub("", html)
    html = re.sub(
        r"(\sstyle\s*=\s*)(\"[^\"]*\"|'[^']*')",
        lambda m: m.group(1) + COLOR_PROPS.sub("", m.group(2)),
        html,
        flags=re.I,
    )
    html = COLOR_ATTRS.sub("", html)
    return EMPTY_STYLE.sub("", html)


def run(cmd, data=None):
    return subprocess.run(cmd, input=data, capture_output=True, check=False)


def main():
    wayland = bool(os.environ.get("WAYLAND_DISPLAY")) and shutil.which("wl-paste")
    if wayland:
        get = ["wl-paste", "--no-newline", "--type", "text/html"]
        put = ["wl-copy", "--type", "text/html"]
    elif shutil.which("xclip"):
        get = ["xclip", "-selection", "clipboard", "-o", "-t", "text/html"]
        put = ["xclip", "-selection", "clipboard", "-i", "-t", "text/html"]
    else:
        sys.exit("clipclean: install xclip (X11) or wl-clipboard (Wayland) first.")

    got = run(get)
    if got.returncode != 0 or not got.stdout.strip():
        tool = get[0]
        types_cmd = (["wl-paste", "--list-types"] if tool == "wl-paste"
                     else ["xclip", "-selection", "clipboard", "-o", "-t", "TARGETS"])
        types = run(types_cmd)
        msg = [f"clipclean: no formatted (HTML) text on the clipboard (using {tool})."]
        err = got.stderr.decode(errors="replace").strip()
        if err:
            msg.append(f"  {tool} said: {err}")
        listed = types.stdout.decode(errors="replace").split()
        if listed:
            msg.append("  Clipboard holds: " + ", ".join(listed))
            msg.append("  Only plain text was copied, so there are no colors to strip.")
        else:
            msg.append("  Could not read the clipboard at all.")
            if os.environ.get("XDG_SESSION_TYPE") == "wayland" and tool != "wl-paste":
                msg.append("  You're on Wayland: run  sudo apt install wl-clipboard  and try again.")
        sys.exit("\n".join(msg))

    html = got.stdout.decode("utf-8", errors="replace")
    # xclip / wl-copy stay running in the background to serve the clipboard,
    # so don't capture their output (that would wait for them forever).
    subprocess.run(put, input=clean(html).encode("utf-8"),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    print("clipclean: colors removed. Paste with Ctrl+V.")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        sys.stdout.write(clean(sys.stdin.read()))
    else:
        main()
