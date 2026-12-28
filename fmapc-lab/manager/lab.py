"""Configuration-only isolated Windows test lab. Does not launch a VM or EXE."""
import argparse
import json
import os
import platform
import shutil
import stat
from pathlib import Path, PureWindowsPath
from xml.etree import ElementTree as ET

def validated_root(value):
    p = PureWindowsPath(value)
    if (not p.is_absolute() or len(p.drive) != 2 or p.drive[1] != ":"
            or len(p.parts) < 2 or any(x in (".", "..") for x in p.parts[1:])
            or any(k in str(p) for k in ("%", "*", "?", '"', "<", ">", "|"))
            or any(x.endswith((" ", ".")) or ":" in x for x in p.parts[1:])):
        raise ValueError("Select a new dedicated absolute local-drive folder.")
    return p

def config(root, memory=4096):
    root = validated_root(root)
    if type(memory) is not int or not 2048 <= memory <= 8192:
        raise ValueError("Memory setting must be 2048–8192 MB.")
    tree = ET.Element("Configuration")
    for key, val in {
        "vGPU":"Disable","Networking":"Disable","AudioInput":"Disable",
        "VideoInput":"Disable","ProtectedClient":"Enable",
        "PrinterRedirection":"Disable","ClipboardRedirection":"Disable",
        "MemoryInMB":str(memory)
    }.items():
        ET.SubElement(tree,key).text = val
    mapped = ET.SubElement(tree,"MappedFolders")
    for name in ("input", "plugins"):
        node = ET.SubElement(mapped,"MappedFolder")
        ET.SubElement(node,"HostFolder").text = str(root/name)
        ET.SubElement(node,"SandboxFolder").text = str(PureWindowsPath("C:/FMAPC-Lab")/name)
        ET.SubElement(node,"ReadOnly").text = "true"
    ET.indent(tree)
    return ET.tostring(tree,encoding="utf-8",xml_declaration=True)

def prepare_windows(root, memory):
    if platform.system() != "Windows":
        raise RuntimeError("A Windows host is required to prepare a real .wsb workspace.")
    p = Path(str(validated_root(root)))
    if p.exists() or p.is_symlink() or p.is_junction():
        raise FileExistsError("Choose a new directory; existing directories are never reused.")
    parent = p.parent
    if not parent.is_dir():
        raise ValueError("The parent folder must already exist.")
    # Reject a parent path redirected through junctions or symlinks.
    for ancestor in (parent, *parent.parents):
        if ancestor.is_symlink() or ancestor.is_junction():
            raise ValueError("Parent path must not contain a symlink or junction.")
    data = config(str(p), memory)
    p.mkdir()
    (p/"input").mkdir()
    (p/"plugins").mkdir()
    with (p/"FMAPC-Lab.wsb").open("xb") as f:
        f.write(data)
    return p/"FMAPC-Lab.wsb"

def linux_preflight():
    if platform.system() != "Linux":
        return {"status":"not_linux"}
    path=Path("/dev/kvm")
    kvm_device=path.exists() and stat.S_ISCHR(path.stat().st_mode)
    access=kvm_device and os.access(path,os.R_OK|os.W_OK)
    tools={s: bool(shutil.which(s)) for s in ("qemu-system-x86_64","qemu-img")}
    memory=0
    with open("/proc/meminfo",encoding="ascii") as f:
        for line in f:
            if line.startswith("MemAvailable:"):
                memory=int(line.split()[1])*1024//(1024*1024)
                break
    reasons=[]
    if not access: reasons.append("KVM hardware acceleration device unavailable or inaccessible")
    if not all(tools.values()): reasons.append("QEMU tools missing")
    if memory < 6144: reasons.append("Less than 6 GiB reported available; insufficient headroom for 4 GiB guest")
    return {"status":"blocked" if reasons else "host_checks_only",
            "kvm_device":kvm_device,"kvm_access":access,"tools":tools,
            "available_memory_mib":memory,"reasons":reasons,
            "guest_image":"not checked; separately licensed Windows image required",
            "vm_started":False,"warning":"preflight only; does not prove virtualization or isolation"}

def main():
    ap=argparse.ArgumentParser()
    sub=ap.add_subparsers(dest="mode",required=True)
    sub.add_parser("linux-check")
    p=sub.add_parser("windows-prepare")
    p.add_argument("new_root");p.add_argument("--memory",type=int,default=4096)
    args=ap.parse_args()
    if args.mode=="linux-check":
        print(json.dumps(linux_preflight(),indent=2))
    else:
        print(prepare_windows(args.new_root,args.memory))
if __name__=="__main__":
    main()
