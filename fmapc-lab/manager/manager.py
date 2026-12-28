"""Offline test-artifact and evidence manager. No guest launch or EXE execution."""
import argparse, hashlib, json, os, re, stat, uuid
from pathlib import Path

MAX_FILE=64*1024*1024
MAX_TOTAL=128*1024*1024
MAX_COUNT=32
MAX_REPORT=8192
NAME=re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,119}\Z")
RESERVED={"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))}

def safe_name(name):
    if not NAME.fullmatch(name) or name.endswith(".") or name.split(".")[0].upper() in RESERVED:
        raise ValueError("Use a portable Windows-safe artifact file name.")
    return name

def safe_existing(p, expected):
    p=Path(p).absolute()
    # Only explicit local files/directories, never a linked ancestor or special file.
    for x in (p,*p.parents):
        if x.is_symlink() or getattr(x,"is_junction",lambda:False)():
            raise ValueError("Linked paths are not supported.")
    s=p.stat()
    if not (stat.S_ISREG(s.st_mode) if expected=="file" else stat.S_ISDIR(s.st_mode)):
        raise ValueError("Expected an ordinary "+expected)
    return p,s

def encode(d):
    return json.dumps(d,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")+b"\n"

def digest(data):return hashlib.sha256(data).hexdigest()
def read_limited(p,max_bytes):
    p,s=safe_existing(p,"file")
    if s.st_size>max_bytes:raise ValueError("Artifact exceeds size limit.")
    with p.open("rb") as f:
        data=f.read(max_bytes+1)
    if len(data)>max_bytes:raise ValueError("Artifact exceeds size limit.")
    after=p.stat()
    if (s.st_size,s.st_mtime_ns,s.st_ino,s.st_dev)!=(after.st_size,after.st_mtime_ns,after.st_ino,after.st_dev):
        raise ValueError("Artifact changed while reading.")
    return data

def write_new(p,b):
    with p.open("xb") as f:f.write(b)

def prepare(base, exe, plugins=(), files=()):
    root,_=safe_existing(base,"directory")
    paths=[("exe",exe)]+[("plugin",p) for p in plugins]+[("file",p) for p in files]
    if len(paths)>MAX_COUNT:raise ValueError("Too many artifact files.")
    if Path(exe).suffix.lower()!=".exe":raise ValueError("Provide an explicitly selected EXE.")
    # Validate and read before creating a directory. Never run the files.
    payload=[]; total=0; seen=set()
    for kind,raw in paths:
        name=safe_name(Path(raw).name)
        key=(kind,name.casefold())
        if key in seen:raise ValueError("Artifact name collision.")
        seen.add(key)
        data=read_limited(raw, min(MAX_FILE, MAX_TOTAL-total))
        total+=len(data)
        payload.append((kind,name,data))
    run_id=uuid.uuid4().hex
    run=root/run_id
    run.mkdir(mode=0o700)
    for kind in ("exe","plugin","file"):(run/kind).mkdir()
    items=[]
    for kind,name,data in payload:
        rel=f"{kind}/{name}"
        write_new(run/kind/name,data)
        items.append({"path":rel,"kind":kind,"bytes":len(data),"sha256":digest(data)})
    manifest={"schema":1,"run_id":run_id,"artifacts":items,
              "environment":{"guest":"Windows","memory_mib":4096,"vcpus":2,
                "input_policy":"dedicated read-only staging","network":"disabled",
                "write_layer":"disposable","backend_reference":"dockur/windows@v6.06"},
              "state":"prepared_only"}
    write_new(run/"manifest.json",encode(manifest))
    return run

def get_manifest(run):
    run,_=safe_existing(run,"directory")
    raw=read_limited(run/"manifest.json",65536)
    m=json.loads(raw)
    if m.get("schema")!=1 or m.get("run_id")!=run.name or m.get("state")!="prepared_only":
        raise ValueError("Unexpected manifest identity or state.")
    items=m.get("artifacts")
    if not isinstance(items,list) or not 1<=len(items)<=MAX_COUNT:raise ValueError("Invalid manifest.")
    seen=set();exe_count=0;total=0
    for item in items:
        if set(item)!={"path","kind","bytes","sha256"}:raise ValueError("Invalid artifact reference.")
        k=item["kind"]
        if k not in {"exe","plugin","file"}:raise ValueError("Invalid artifact type.")
        parts=item["path"].split("/")
        if len(parts)!=2 or parts[0]!=k:raise ValueError("Invalid artifact path.")
        safe_name(parts[1])
        key=item["path"].casefold()
        if key in seen:raise ValueError("Duplicate artifact reference.")
        seen.add(key)
        if type(item["bytes"]) is not int or not 0<=item["bytes"]<=MAX_FILE:raise ValueError("Invalid byte count.")
        total+=item["bytes"];exe_count+=k=="exe"
        if not re.fullmatch(r"[0-9a-f]{64}",item["sha256"]):raise ValueError("Invalid digest.")
    if exe_count!=1 or total>MAX_TOTAL:raise ValueError("Invalid artifact set.")
    return run,m,digest(raw)

def verify(run):
    run,m,sha=get_manifest(run)
    expected={x["path"] for x in m["artifacts"]}
    observed=set()
    for kind in ("exe","plugin","file"):
        parent,_=safe_existing(run/kind,"directory")
        for p in parent.iterdir():
            safe_existing(p,"file");observed.add(f"{kind}/{p.name}")
    if observed!=expected:raise ValueError("Unexpected or missing staged artifacts.")
    for item in m["artifacts"]:
        data=read_limited(run/item["path"],MAX_FILE)
        if len(data)!=item["bytes"] or digest(data)!=item["sha256"]:
            raise ValueError("Staged artifact changed.")
    return {"run_id":m["run_id"],"manifest_sha256":sha,"artifact_count":len(expected),
            "status":"input_integrity_ok","guest_started":False,"acceptance":"not_tested"}

def receive_report(run, raw):
    run,m,sha=get_manifest(run)
    verify(run)
    if len(raw)>MAX_REPORT:raise ValueError("Report too large.")
    def no_dupes(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError("Duplicate report field.")
            d[k]=v
        return d
    r=json.loads(raw,object_pairs_hook=no_dupes)
    if not isinstance(r,dict) or set(r)!={"schema","run_id","manifest_sha256","exe_exit_code","plugin_loaded","reset_verified"}:
        raise ValueError("Invalid report schema.")
    if type(r["schema"]) is not int or r["schema"]!=1 or r["run_id"]!=m["run_id"] or r["manifest_sha256"]!=sha:
        raise ValueError("Report does not match staged inputs.")
    if type(r["exe_exit_code"]) is not int or not -2147483648<=r["exe_exit_code"]<=4294967295:
        raise ValueError("Invalid exit code.")
    if any(type(r[k]) is not bool for k in ("plugin_loaded","reset_verified")):
        raise ValueError("Invalid result flag.")
    # Report is a claim, not attestation; never mark a task as passed automatically.
    receipt={"schema":1,"claim":r,"claim_sha256":digest(raw),
             "acceptance":"review_required_unverified","guest_execution_verified":False}
    write_new(run/"received-report.json",encode(receipt))
    return receipt

def main():
    ap=argparse.ArgumentParser()
    s=ap.add_subparsers(dest="mode",required=True)
    p=s.add_parser("prepare");p.add_argument("base");p.add_argument("--exe",required=True)
    p.add_argument("--plugin",action="append",default=[]);p.add_argument("--file",action="append",default=[])
    v=s.add_parser("verify");v.add_argument("run")
    rr=s.add_parser("receive-report");rr.add_argument("run");rr.add_argument("report")
    a=ap.parse_args()
    if a.mode=="prepare":print(prepare(a.base,a.exe,a.plugin,a.file))
    elif a.mode=="verify":print(json.dumps(verify(a.run),indent=2))
    else:print(json.dumps(receive_report(a.run,read_limited(a.report,MAX_REPORT)),indent=2))
if __name__=="__main__":main()
