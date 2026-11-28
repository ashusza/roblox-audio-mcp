"""Build an installable .rbxmx plugin using Python's standard library."""
from pathlib import Path
import xml.etree.ElementTree as ET


def build():
    directory = Path(__file__).resolve().parent
    root = ET.Element("roblox", {"version": "4"})
    script = ET.SubElement(root, "Item", {"class": "Script", "referent": "RBX0"})
    props = ET.SubElement(script, "Properties")
    ET.SubElement(props, "string", {"name": "Name"}).text = "RobloxAudioMCP"
    ET.SubElement(props, "ProtectedString", {"name": "Source"}).text = (directory / "Plugin.server.luau").read_text(encoding="utf-8")
    module = ET.SubElement(script, "Item", {"class": "ModuleScript", "referent": "RBX1"})
    props = ET.SubElement(module, "Properties")
    ET.SubElement(props, "string", {"name": "Name"}).text = "Core"
    ET.SubElement(props, "ProtectedString", {"name": "Source"}).text = (directory / "Core.luau").read_text(encoding="utf-8")
    destination = directory / "RobloxAudioMCP.rbxmx"
    ET.ElementTree(root).write(destination, encoding="utf-8", xml_declaration=True)
    print(destination)


if __name__ == "__main__":
    build()
