#!/usr/bin/env python3
"""Local deterministic biomedical figure engine. No network or AI calls."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw
from audit_panel_alignment import require_matplotlib_panel_alignment

HERE = Path(__file__).resolve().parent
mpl.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 7, "axes.labelsize": 7, "axes.titlesize": 7,
    "xtick.labelsize": 6, "ytick.labelsize": 6, "legend.fontsize": 6,
    "svg.fonttype": "none", "pdf.fonttype": 42,
    "axes.spines.right": False, "axes.spines.top": False,
    "axes.linewidth": 0.7, "legend.frameon": False,
})
PALETTE = ["#4477AA", "#EE6677", "#228833", "#CCBB44", "#66CCEE", "#AA3377"]
IMAGE_TYPES = {"image", "histology", "fluorescence", "blot", "clinical", "medical_ai"}
CHART_TYPES = {"bar", "line", "scatter", "heatmap"}
DEFAULT_DPI = 600

def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def positive(value, name):
    v = float(value)
    if not math.isfinite(v) or v <= 0:
        raise ValueError(f"{name} must be finite and positive")
    return v

def integer(value, name, minimum=0):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value

def source(root, name):
    p = (root / name).resolve()
    if not p.is_file():
        raise ValueError(f"Missing input: {p}")
    return p

def read_spec(path):
    s = json.loads(path.read_text(encoding="utf-8"))
    for name in ("claim", "journal"):
        if not isinstance(s.get(name), str) or not s[name].strip():
            raise ValueError(f"Missing {name}")
    rows = integer(s["rows"], "rows", 1)
    cols = integer(s["cols"], "cols", 1)
    width = positive(s["width_mm"], "width_mm")
    height = positive(s["height_mm"], "height_mm")
    dpi = integer(s.get("dpi", DEFAULT_DPI), "dpi", 300)
    if width / 25.4 * dpi * height / 25.4 * dpi > 100_000_000:
        raise ValueError("Raster exceeds 100 million pixels; choose valid physical dimensions.")
    if not s.get("panels"):
        raise ValueError("At least one panel is required")
    occupied, ids = set(), set()
    for p in s["panels"]:
        ident = p["id"]
        if not isinstance(ident, str) or len(ident) != 1 or ident not in "abcdefghijklmnopqrstuvwxyz" or ident in ids:
            raise ValueError("Unique single lowercase panel IDs required")
        ids.add(ident)
        if not p.get("role") or p["type"] not in IMAGE_TYPES | CHART_TYPES:
            raise ValueError(f"{ident}: invalid evidence role or type")
        r, c = integer(p["row"], "row"), integer(p["col"], "col")
        rs, cs = integer(p.get("rowspan", 1), "rowspan", 1), integer(p.get("colspan", 1), "colspan", 1)
        cells = {(i,j) for i in range(r,r+rs) for j in range(c,c+cs)}
        if r+rs > rows or c+cs > cols or cells & occupied:
            raise ValueError(f"{ident}: overlapping or out-of-grid placement")
        occupied |= cells
        if p["type"] in IMAGE_TYPES and not p.get("images"):
            raise ValueError(f"{ident}: empty image plate")
    return s

def image_info(root, entry):
    path = source(root, entry["path"])
    with Image.open(path) as im:
        if getattr(im, "n_frames", 1) != 1 or im.mode not in ("RGB", "RGBA", "L"):
            raise ValueError(f"{path}: use a documented display derivative; unsupported mode or multiple frames")
        if im.mode == "RGBA" and im.getchannel("A").getextrema() != (255,255):
            raise ValueError(f"{path}: transparent scientific image requires approved derivative")
        w, h = im.size
        crop = entry.get("crop", [0,0,w,h])
        if len(crop) != 4 or any(type(v) is not int for v in crop):
            raise ValueError(f"{path}: crop must have four integer coordinates")
        l,t,r,b = crop
        if not (0 <= l < r <= w and 0 <= t < b <= h):
            raise ValueError(f"{path}: invalid crop")
        # dHash is a screening heuristic only, not a forensic determination.
        small = np.asarray(im.convert("L").resize((9,8), Image.Resampling.LANCZOS))
        dhash = int("".join("1" if v else "0" for v in (small[:,1:] > small[:,:-1]).ravel()), 2)
        mode = im.mode
    raw = source(root, entry["raw_path"]) if entry.get("raw_path") else path
    if raw != path and not entry.get("processing"):
        raise ValueError(f"{path}: describe the display derivative processing")
    scale = entry.get("scale")
    if scale:
        length_px = positive(scale["length_um"], "length_um") / positive(scale["um_per_px"], "um_per_px")
        if length_px > (r-l)*0.8:
            raise ValueError(f"{path}: scale bar too long for crop")
    return {"path":str(path), "sha256":digest(path), "raw_path":str(raw),
            "raw_sha256":digest(raw), "size_px":[w,h], "mode":mode, "crop":crop,
            "dhash":f"{dhash:016x}", "label":entry.get("label",""), "scale":scale,
            "processing":entry.get("processing","none"), "reuse_reason":entry.get("reuse_reason"),
            "quantification":entry.get("quantification"), "stitching":entry.get("stitching","none declared")}

def inventory(s, root, run, cache):
    entries, warnings = [], []
    for p in s["panels"]:
        if p["type"] not in IMAGE_TYPES:
            continue
        for e in p["images"]:
            info = image_info(root,e)
            info["panel"] = p["id"]
            if (p.get("scale_required") or p["type"] in {"histology","fluorescence"}) and not info["scale"]:
                raise ValueError(f"{p['id']}: calibrated scale required")
            entries.append(info)
    for i, a in enumerate(entries):
        for b in entries[:i]:
            dist = (int(a["dhash"],16) ^ int(b["dhash"],16)).bit_count()
            if a["sha256"] == b["sha256"] or dist <= 5:
                warnings.append({"kind":"possible_duplicate", "a":a["path"], "b":b["path"],
                                 "distance":dist, "declared_reuse":[a["reuse_reason"],b["reuse_reason"]]})
    cache.mkdir(parents=True,exist_ok=True)
    # Bound contact sheet size; no clinical image content is sent externally.
    for start in range(0,len(entries),24):
        batch = entries[start:start+24]
        sheet = Image.new("RGB",(800, 140*math.ceil(len(batch)/4)),"white")
        draw = ImageDraw.Draw(sheet)
        for k, info in enumerate(batch):
            thumb = cache / (info["sha256"] + "-thumb-v1.png")
            if not thumb.is_file():
                with Image.open(info["path"]) as im:
                    pic = im.convert("RGB")
                    pic.thumbnail((190,110),Image.Resampling.LANCZOS)
                    pic.save(thumb)
            with Image.open(thumb) as pic:
                x,y = (k%4)*200,(k//4)*140
                sheet.paste(pic,(x+(200-pic.width)//2,y))
            draw.text((x+4,y+112),f"{info['panel']}:{start+k+1} {info['size_px'][0]}x{info['size_px'][1]}",fill="black")
        sheet.save(run/f"contact-{start//24+1}.png")
    write_json(run/"inventory.json",{"images":entries,"warnings":warnings})
    return entries,warnings

def image_plate(ax, p, infos, warnings):
    cols = integer(p.get("image_cols",len(infos)), "image_cols", 1)
    rows = math.ceil(len(infos)/cols)
    ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_axis_off()
    pos = ax.get_position()
    fw,fh = ax.figure.get_size_inches()
    pw,ph = pos.width*fw,pos.height*fh
    gap_x, gap_y = 0.025, 0.035
    cw,ch = (1-gap_x*(cols-1))/cols,(1-gap_y*(rows-1))/rows
    label_h = 10/72/ph
    if ch <= label_h + .04:
        raise ValueError(f"{p['id']}: image plate too dense for readable labels")
    for k, info in enumerate(infos):
        col,row=k%cols,k//cols
        x=col*(cw+gap_x); y=1-row*(ch+gap_y)-ch
        with Image.open(info["path"]) as im:
            pixels=np.asarray(im.crop(tuple(info["crop"])).convert("RGB"))
        h,w=pixels.shape[:2]
        max_h=ch-label_h
        # Physical aspect ratio preserved inside fixed, aligned plot rectangles.
        draw_w=min(cw,max_h*ph/pw*w/h)
        draw_h=draw_w*pw/ph*h/w
        left=x+(cw-draw_w)/2; bottom=y+(max_h-draw_h)/2
        ax.imshow(pixels,extent=(left,left+draw_w,bottom,bottom+draw_h),
                  aspect="auto",interpolation="none",resample=False)
        effective_dpi=min(w/(draw_w*pw),h/(draw_h*ph))
        info["effective_dpi"]=round(effective_dpi,1)
        if effective_dpi < 300:
            warnings.append({"kind":"low_native_resolution","path":info["path"],"dpi":info["effective_dpi"]})
        if info["label"]:
            ax.text(x+cw/2,y+ch-label_h/2,info["label"],ha="center",va="center",fontsize=6)
        if info["scale"]:
            scale=info["scale"]
            length=float(scale["length_um"])/float(scale["um_per_px"])/w*draw_w
            sx=left+draw_w*.08; sy=bottom+draw_h*.09
            ax.plot([sx,sx+length],[sy,sy],color="black",linewidth=3,solid_capstyle="butt")
            ax.plot([sx,sx+length],[sy,sy],color="white",linewidth=1.5,solid_capstyle="butt")
            ax.text(sx+length/2,sy+draw_h*.04,f"{float(scale['length_um']):g} µm",
                    color="white",fontsize=6,ha="center",va="bottom",
                    bbox={"facecolor":"black","edgecolor":"none","pad":0.6})
    ax.set_xlim(0,1); ax.set_ylim(0,1)

def csv_rows(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.reader(f))
    if len(rows)<2 or len(set(rows[0])) != len(rows[0]) or any(len(r)!=len(rows[0]) for r in rows):
        raise ValueError(f"Malformed or empty CSV: {path}")
    return rows

def chart(ax,p,root,warnings):
    path=source(root,p["path"])
    table=csv_rows(path)
    stats=p.get("statistics",{})
    required=("n","replicates","center","spread","test","correction","comparison")
    missing=[key for key in required if not stats.get(key) or stats.get(key)=="REPLACE"]
    if missing:
        warnings.append({"kind":"statistics_metadata_missing","panel":p["id"],"fields":missing})
    if p["type"]=="heatmap":
        arr=np.array([[float(v) for v in row[1:]] for row in table[1:]])
        if not np.isfinite(arr).all() or arr.shape[1]==0:
            raise ValueError("Heatmap requires finite numeric data")
        im=ax.imshow(arr,aspect="auto",cmap="viridis",vmin=p.get("vmin"),vmax=p.get("vmax"))
        ax.set_xticks(range(len(table[0])-1),table[0][1:],rotation=45,ha="right")
        ax.set_yticks(range(len(table)-1),[r[0] for r in table[1:]])
        # Inset colorbar outside plot area; audit still checks final PDF text.
        cbax=ax.inset_axes([1.04,0.12,0.04,0.76])
        ax.figure.colorbar(im,cax=cbax,label=p.get("colorbar_label","Value"))
    else:
        data=[dict(zip(table[0],r)) for r in table[1:]]
        y=np.array([float(r[p["y"]]) for r in data])
        if not np.isfinite(y).all():
            raise ValueError("Non-finite y values")
        xraw=[r[p["x"]] for r in data]
        if p["type"]=="bar":
            x=np.arange(len(y))
            ax.bar(x,y,color=[PALETTE[i%len(PALETTE)] for i in x],width=.65)
            ax.set_xticks(x,xraw,rotation=p.get("label_rotation",0),ha="center")
        else:
            x=np.array([float(v) for v in xraw])
            if not np.isfinite(x).all():
                raise ValueError("Non-finite x values")
            if p["type"]=="line":
                ax.plot(x,y,marker="o",markersize=3,color=PALETTE[0],linewidth=1)
            else:
                ax.scatter(x,y,s=12,color=PALETTE[0])
        if p.get("error"):
            err=np.array([float(r[p["error"]]) for r in data])
            if not np.isfinite(err).all() or (err<0).any():
                raise ValueError("Invalid uncertainty")
            ax.errorbar(x,y,yerr=err,fmt="none",color="#333333",linewidth=.7,capsize=2)
        ax.set_xlabel(p.get("xlabel",""))
        ax.set_ylabel(p.get("ylabel",p["y"]))
    return {"panel":p["id"],"path":str(path),"sha256":digest(path),"statistics":stats}

def audit(script,args,run,name):
    cmd=[sys.executable,str(HERE/script),*map(str,args)]
    result=subprocess.run(cmd,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=120)
    (run/f"{name}.log").write_text(result.stdout+"\n"+result.stderr,encoding="utf-8")
    return {"check":name,"exit_code":result.returncode,"log":f"{name}.log"}

def render(s,root,run,entries,warnings):
    checks=[audit("validate_figure.py",[__file__,"--json"],run,"source")]
    if checks[0]["exit_code"]:
        raise RuntimeError("Source preflight failed; see source.log")
    fig=plt.figure(figsize=(s["width_mm"]/25.4,s["height_mm"]/25.4))
    axes=[]; sources=[]
    try:
        # Fixed physical margins; never crop final canvas with bbox_inches='tight'.
        grid=fig.add_gridspec(s["rows"],s["cols"],left=.10,right=.91,bottom=.15,top=.88,
                            wspace=.55,hspace=.65)
        for p in s["panels"]:
            r,c=p["row"],p["col"]
            ax=fig.add_subplot(grid[r:r+p.get("rowspan",1),c:c+p.get("colspan",1)])
            ax.set_gid(p["id"]); axes.append(ax)
            if p["type"] in IMAGE_TYPES:
                image_plate(ax,p,[i for i in entries if i["panel"]==p["id"]],warnings)
            else:
                sources.append(chart(ax,p,root,warnings))
            if p.get("title"):
                ax.set_title(p["title"],pad=5)
            ax.text(0,1.04,p["id"],transform=ax.transAxes,fontsize=8,fontweight="bold",ha="left",va="bottom")
        fig.canvas.draw()
        require_matplotlib_panel_alignment(fig,axes=axes,panel_ids=[p["id"] for p in s["panels"]],
            json_out=run/"alignment.json",overlay_svg=run/"alignment.svg",
            tolerance_pt=1.5,gutter_tolerance_pt=1.5,strict=True)
        checks.append({"check":"alignment","exit_code":0,"log":"alignment.json"})
        dpi=s.get("dpi",DEFAULT_DPI)
        fig.savefig(run/"figure.pdf",dpi=dpi)
        fig.savefig(run/"figure.svg",dpi=dpi)
        fig.savefig(run/"figure.png",dpi=dpi)
        fig.savefig(run/"figure.tiff",dpi=dpi)
    finally:
        plt.close(fig)
    checks.append(audit("audit_pdf_text.py",[run/"figure.pdf","--json"],run,"font"))
    checks.append(audit("audit_figure_collisions.py",[run/"figure.pdf","--json",
                   "--json-out",run/"collision.json","--overlay-pdf",run/"collision-overlay.pdf"],run,"collision"))
    with Image.open(run/"figure.png") as im:
        im.thumbnail((1400,1400),Image.Resampling.LANCZOS)
        im.save(run/"preview.png")
    write_json(run/"provenance.json",{"claim":s["claim"],"images":entries,"quantitative":sources,
               "warnings":warnings,"engine_sha256":digest(Path(__file__))})
    return checks

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["inventory","render"])
    parser.add_argument("spec",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    spec=args.spec.resolve(); out=args.out.resolve()
    # Unique run avoids stale QA or overwriting source/previous output.
    out.mkdir(parents=True,exist_ok=True)
    run=Path(tempfile.mkdtemp(prefix="run-",dir=out))
    status={"state":"BLOCKED","run":str(run),"source_spec":str(spec),"human_review_required":True}
    try:
        s=read_spec(spec)
        saved=json.loads(json.dumps(s))
        for p in saved["panels"]:
            if p["type"] in IMAGE_TYPES:
                for e in p["images"]:
                    for key in ("path","raw_path"):
                        if e.get(key):
                            e[key]=str(source(spec.parent,e[key]))
            else:
                p["path"]=str(source(spec.parent,p["path"]))
        write_json(run/"spec.json",saved)
        entries,warnings=inventory(s,spec.parent,run,out/".thumb-cache")
        if args.command=="inventory":
            status.update(state="INVENTORY_ONLY",images=len(entries),warning_count=len(warnings))
        else:
            checks=render(s,spec.parent,run,entries,warnings)
            blocked=any(c["exit_code"] for c in checks)
            status.update(state="BLOCKED" if blocked else "REVIEW_REQUIRED",checks=checks,
                          warning_count=len(warnings),images=len(entries),spec_sha256=digest(spec))
    except Exception as exc:
        status["error"]=str(exc)
    write_json(run/"status.json",status)
    write_json(out/"status.json",status)
    print(json.dumps(status,ensure_ascii=False))
    return 1 if status["state"]=="BLOCKED" else 0

if __name__=="__main__":
    raise SystemExit(main())
