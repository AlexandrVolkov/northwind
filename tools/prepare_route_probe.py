"""Prepare a tiny diagnostic assembly referencing an unchanged frozen game DLL."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

from native_run import data_fingerprint
from save_compat_project import validate_destination

ROOT = Path(__file__).resolve().parents[1]


def prepare(binary, project):
    project = validate_destination(ROOT, project)
    binary = binary.resolve(strict=True)
    project.mkdir(parents=True, exist_ok=True)
    (project / "frozen").mkdir()
    shutil.copyfile(binary, project / "frozen/Northwind.dll")
    driver = (ROOT / "tools/route_failure_probe.cs.txt").read_bytes()
    (project / "RouteProbe.cs").write_bytes(driver)
    for name in ("data", "assets"):
        (project / name).symlink_to(ROOT / name, target_is_directory=True)
    shutil.copyfile(ROOT / "global.json", project / "global.json")
    shutil.copyfile(ROOT / ".godot-version", project / ".godot-version")
    tree = ET.Element("Project", Sdk="Godot.NET.Sdk/4.7.2")
    props = ET.SubElement(tree, "PropertyGroup")
    for name, value in dict(
        TargetFramework="net10.0", EnableDynamicLoading="true", Nullable="enable", ImplicitUsings="enable"
    ).items():
        ET.SubElement(props, name).text = value
    reference = ET.SubElement(ET.SubElement(tree, "ItemGroup"), "Reference", Include="Northwind")
    ET.SubElement(reference, "HintPath").text = "frozen/Northwind.dll"
    ET.SubElement(reference, "Private").text = "true"
    ET.ElementTree(tree).write(project / "RouteProbe.csproj", encoding="unicode")
    (project / "project.godot").write_text("""config_version=5
[application]
config/name="Northwind route diagnostics"
config/features=PackedStringArray("4.7", "C#", "GL Compatibility")
[dotnet]
project/assembly_name="RouteProbe"
[rendering]
renderer/rendering_method="gl_compatibility"
""")
    (project / "probe.tscn").write_text("""[gd_scene load_steps=2 format=3]
[ext_resource type="Script" path="res://RouteProbe.cs" id="1"]
[node name="RouteProbe" type="Node"]
script = ExtResource("1")
""")
    provenance = dict(
        game_binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
        driver_sha256=hashlib.sha256(driver).hexdigest(),
        data_sha256=data_fingerprint(project),
    )
    (project / "probe-inputs.json").write_text(json.dumps(provenance, indent=2) + "\n")
    return provenance


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--project", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(prepare(args.binary, args.project), indent=2))
