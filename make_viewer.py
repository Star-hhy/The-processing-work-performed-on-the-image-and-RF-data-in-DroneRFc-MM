"""Generate an offline full-frame bounding-box reviewer beside annotations.csv.

Python 3.10+ standard library only. Annotations use absolute xyxy pixels and
exclusive right/bottom edges. The browser only exports a new CSV on request.
"""
import argparse
import csv
import json
import math
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
BOX = ("x1", "y1", "x2", "y2")


def load_table(path: Path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames or []
        required = {"sample_id", "target", "rgb_image", "match_type", "status", *BOX}
        if required.difference(fields):
            raise ValueError(f"Missing columns: {sorted(required.difference(fields))}")
        rows = list(reader)
    if not rows:
        raise ValueError("No frames to display")
    seen = set()
    for row in rows:
        key = row["sample_id"]
        if not key or key in seen:
            raise ValueError(f"Empty or duplicate sample_id: {key}")
        seen.add(key)
        for column in ("rgb_image", "rf_image"):
            image = (row.get(column) or "").replace("\\", "/")
            if column == "rf_image" and not image:
                continue
            path_parts = PurePosixPath(image)
            if (not image or path_parts.is_absolute() or ".." in path_parts.parts
                    or ":" in image or path_parts.suffix.lower() not in {".jpg", ".jpeg", ".png"}):
                raise ValueError(f"Invalid local {column} path for {key}")
        coords = [row[k] for k in BOX]
        if any(coords):
            x, y, r, b = map(float, coords)
            if not (all(map(math.isfinite, (x, y, r, b))) and 0 <= x < r <= 2048 and 0 <= y < b <= 1536):
                raise ValueError(f"Invalid box for {key}: {coords}")
    return fields, rows


def generate(path: Path, output: Path):
    fields, rows = load_table(path)
    # Compact encoding keeps the file small. Escape '<' to avoid script injection.
    payload = json.dumps(
        [fields, [[row[f] or "" for f in fields] for row in rows]],
        ensure_ascii=False, separators=(",", ":")
    ).replace("<", r"\u003c")
    html = TEMPLATE.replace("__DATA__", payload)
    tmp = output.with_suffix(".html.tmp")
    tmp.write_text(html, encoding="utf-8")
    tmp.replace(output)
    print(f"{len(rows)} frames -> {output}")


TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>DroneRFc-MM · 全帧标注复核</title>
<style>
*{box-sizing:border-box}
:root{color-scheme:dark;--bg:#10151c;--line:#2c3541;--text:#ecf0f6;--sub:#a5b4c6;--a:#7ce3cc}
body{margin:0;background:var(--bg);color:var(--text);font:14px/1.55 "Segoe UI","Microsoft YaHei",system-ui,sans-serif}
main{max-width:1850px;margin:auto;padding:0 2.3vw 16px}
header,.filters,.tools,.row,.nav{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header{padding:18px 0;justify-content:space-between}
h1,h2,p{margin:0}h1{font-size:19px;font-weight:600}h1 span{color:var(--a);font-weight:650;margin-right:13px}
h2{font:600 20px/1.3 Consolas,monospace}
button,select,input{color:var(--text);background:#1b222c;border:1px solid #374150;border-radius:6px;font:inherit;line-height:1.2;padding:0 12px;min-height:35px;min-width:0}
button,select{cursor:pointer}
button:hover:not(:disabled),button:focus-visible,input:focus,select:focus{outline:0;border-color:var(--a)}
button:disabled{opacity:.4;cursor:default}
button[aria-pressed=true]{background:#1b3e3a;color:#a0f4dd;border-color:#368676}
button.primary{background:var(--a);color:#062c23;border-color:transparent;font-weight:600}
button.primary:hover{background:#a2f5dc}
.filters{padding-bottom:14px;gap:8px}
.filters input{width:230px;flex-grow:.5}
.space{flex:1}
.content{display:grid;grid-template-columns:minmax(0,1fr) 312px;gap:16px}
section,aside{min-width:0}
.view{position:relative;overflow:hidden;min-height:280px;height:calc(100dvh - 267px);background:#06090c;border:1px solid var(--line);border-radius:8px}
canvas{width:100%;height:100%;display:block;touch-action:none;cursor:grab}
canvas.draw{cursor:crosshair}
#notice{position:absolute;inset:47% 0 auto;text-align:center;pointer-events:none;color:var(--sub)}
#scale{position:absolute;bottom:10px;right:10px;font:12px Consolas,monospace;background:#12191fde;padding:5px 8px;border-radius:4px;pointer-events:none}
.tools{gap:7px;margin-bottom:10px}
.tools button{min-height:31px;font-size:13px}
.nav{margin:12px 0;gap:9px}
.nav input{min-width:60px;flex:1;padding:0;accent-color:var(--a)}
#pos{min-width:88px;text-align:center;font-variant-numeric:tabular-nums}
aside{align-self:start;border:1px solid var(--line);border-radius:8px;padding:17px;background:#151c25}
aside .row{justify-content:space-between}
#name{font-size:17px;margin:4px 0 0}
#status{font-size:12px;padding:3px 8px;color:var(--a);background:#23333b;border-radius:4px}
dl{display:grid;grid-template-columns:78px 1fr;gap:3px 8px;margin:10px 0 0;padding:9px 0 0;border-top:1px solid var(--line);font-size:13px}
dt,.sub,footer{color:var(--sub)}
dd{margin:0;text-align:right;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
dd.long{grid-column:1/-1;text-align:left;font:13px/1.45 Consolas,monospace;color:#c6d5e6;user-select:all}
.sub,footer{font-size:12px}
aside .actions{margin:10px 0 7px;display:flex;flex-wrap:wrap;gap:6px}
.actions button{flex:1;padding:0 5px;font-size:13px}
#spectrum{margin-top:10px;padding-top:9px;border-top:1px solid var(--line)}
#spectrum .row{font-size:13px;margin-bottom:6px}
#preview{width:100%;height:clamp(132px,calc(100dvh - 610px),218px);padding:0;cursor:zoom-in;overflow:hidden;background:#070b10}
#preview img{display:block;width:100%;height:100%;object-fit:contain}
#rfMessage{color:var(--sub)}
#instructions{margin-top:6px}
dialog{background:#151c25;color:var(--text);border:1px solid #45566b;border-radius:10px;padding:14px;width:min(94vw,84dvh,960px)}
dialog::backdrop{background:#03070be6}
dialog .row{justify-content:space-between;gap:5px;font-weight:600}
#rfLarge{display:block;margin:10px auto;width:100%;max-height:calc(94dvh - 135px);object-fit:contain}
#updated{color:#ffd08c}
footer{margin-top:12px}
@media(max-width:960px){.content{grid-template-columns:minmax(0,1fr) 264px;gap:10px}aside{padding:11px}.view{height:60vh}}
@media(max-width:800px){.content{display:block}.view{height:clamp(260px,72vw,65vh)}header{padding:12px 0}h1{font-size:17px}.filters input{width:100%}button,select{padding:0 8px}.tools,.nav{gap:5px}.space{display:none}.filters select{max-width:45%}.nav input{min-width:40px}.nav button{padding:0 6px}.nav #pos{min-width:70px}#count{font-size:12px}}
</style>
<main>
<header>
 <h1><span>DroneRFc-MM</span>全帧标注复核</h1>
 <div class="row"><span class="sub" id="updated"></span><button class="primary" id="export">导出完整 CSV</button></div>
</header>
<div class="filters">
 <input id="search" type="search" aria-label="查找样本" placeholder="查找样本 ID，如 A1_00001">
 <select id="model" aria-label="机型"><option value="">全部机型</option></select>
 <select id="filter" aria-label="原始标注状态"><option value="">全部标注状态</option></select>
 <select id="match" aria-label="匹配方式"><option value="">全部匹配方式</option></select>
 <button id="reset">清空筛选</button><span class="space"></span><span id="count" class="sub"></span>
</div>
<div class="content">
<section>
 <div class="tools">
  <button id="show" aria-pressed="true" title="H">显示框</button>
  <button id="fit">整帧</button><button id="focus" title="F">定位目标</button>
  <button id="minus" aria-label="缩小">−</button><button id="plus" aria-label="放大">＋</button>
  <span class="space"></span><button id="draw" aria-pressed="false" title="B">新画或替换框</button><button id="undo">还原此帧</button>
 </div>
 <div class="view"><canvas id="frame" aria-label="原图及标注框"></canvas><div id="notice"></div><span id="scale"></span></div>
 <div class="nav">
  <button id="prev">← 上一帧</button><input id="range" type="range" min="1" value="1" aria-label="定位样本">
  <span id="pos"></span><button id="next">下一帧 →</button>
 </div>
 <p id="tip" class="sub"></p>
</section>
<aside>
 <div class="row"><h2 id="id"></h2><span id="status"></span></div>
 <div id="name"></div>
 <dl>
  <dt>录制场次</dt><dd id="rec"></dd>
  <dt>视频帧号</dt><dd id="number"></dd>
  <dt>匹配方式</dt><dd id="method"></dd>
  <dt>配对依据</dt><dd id="basis"></dd>
  <dt>相机时间</dt><dd id="rgb"></dd>
  <dt>射频时间</dt><dd id="rf"></dd>
  <dt>相机 − RF</dt><dd id="delta"></dd>
 </dl>
 <dl>
  <dt>左上角</dt><dd id="lt"></dd>
  <dt>右下角</dt><dd id="rb"></dd>
  <dt>框宽 × 高</dt><dd id="size"></dd>
  <dt>模型得分</dt><dd id="conf"></dd>
  <dt>标注方法</dt><dd id="source"></dd>
  <dt>复核提示</dt><dd id="check"></dd>
 </dl>
 <div class="actions"><button id="confirm">确认此框</button><button id="clear">移除此框</button></div>
 <div id="spectrum" hidden>
  <div class="row"><strong>射频时频图</strong><span class="sub">时间向右 · 高频在上</span></div>
  <button id="preview" title="点击放大时频图" aria-label="放大时频图" aria-haspopup="dialog" hidden></button>
  <p class="sub" id="rfMessage"></p>
 </div>
 <p class="sub" id="instructions">模型得分不代表概率。框坐标使用原图像素，不含右边界和下边界。无框时请核对目标是否可见。</p>
 <dl>
  <dt>原图</dt><dd class="long" id="path"></dd>
  <dt>IQ 压缩包</dt><dd class="long" id="archive"></dd>
  <dt>包内文件</dt><dd class="long" id="member"></dd>
 </dl>
</aside>
</div>
<footer>本地离线查看 · 筛选依据原始记录。修改保留在当前页面，离开前请导出完整 CSV。原图和原始标注保持不变。时间差按记录的时钟计算，设备间存在约 0.3 秒的同步偏差。</footer>
</main>
<dialog id="rfDialog" aria-labelledby="rfTitle">
 <div class="row"><span id="rfTitle"></span><button id="rfClose">关闭</button></div>
 <img id="rfLarge" alt="射频时频图">
 <p class="sub">时间从左向右，频率越高越靠上。按 Esc 关闭。</p>
</dialog>
<script type="application/json" id="data">__DATA__</script>
<script>
"use strict";
const $ = id => document.getElementById(id);
const showText = (id,v) => { $(id).textContent = (v==null || v==="") ? "—" : v; };
const [columns, values] = JSON.parse($("data").textContent);
const rows = values.map(v => Object.fromEntries(columns.map((key,i)=>[key,v[i]])));
const statuses = {auto:"自动框",review:"待复核",unboxed:"无框",verified:"已确认"};
const matches = {timestamp:"按时间匹配",same_recording:"仅同场次",unmatched:"未配对"};
const reasons={nearest_pts:"时间最近帧",before_ptz_start:"IQ 早于视频开录",partial_only:"最近帧仅有局部",nearest_not_localized:"最近帧未能定位目标"};
const methods={multiscale:"多尺度定位","seed+multiscale":"参考框与多尺度定位",alternate_frame:"补配帧自动定位",visual_revision:"AI 目视修订",visual_estimate:"AI 目视估框",manual:"手动标注",manual_remove:"手动移除"};
const hints={proposal:"候选得分或尺度一致性偏低",relocalized:"重新定位",edge:"靠近画面边缘",tiny:"小目标",distant:"远距离",ghost:"疑似重影",blur:"清晰度有限",not_localized:"未定位"};
const canvas = $("frame"), ctx = canvas.getContext("2d");
const edits = new Map();
let list=[], pos=0, active=null, img=null, drag=null, showing=true, drawing=false, dirty=false;
let W=0,H=0,scale=1,base=1,tx=0,ty=0;
const current=()=>active && (edits.get(active.sample_id)||active);
const clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
const localURL=path=>path.replace(/\\/g,"/").split("/").map(encodeURIComponent).join("/");
function loadSpectrum(row){
 const preview=$("preview");
 preview.replaceChildren();preview.hidden=true;
 $("spectrum").hidden=!row || !columns.includes("rf_image");
 if($("spectrum").hidden)return;
 if(!row.rf_image){showText("rfMessage","此样本暂无时频图");return;}
 showText("rfMessage","正在读取时频图…");
 const picture=new Image();
 picture.alt="射频时频图，点击放大";
 picture.onload=()=>{
   if(active!==row)return;
   preview.replaceChildren(picture);preview.hidden=false;
   $("rfMessage").textContent="点击放大";
 };
 picture.onerror=()=>{
   if(active===row)showText("rfMessage","无法读取 "+row.rf_image);
 };
 picture.src=localURL(row.rf_image);
}
$("preview").onclick=()=>{
 if(!active?.rf_image)return;
 $("rfLarge").src=localURL(active.rf_image);
 showText("rfTitle",active.sample_id+" · 射频时频图");
 $("rfDialog").showModal();
};
$("rfClose").onclick=()=>$("rfDialog").close();
function box(r){
 if(!r || r.x1==="" || r.x1==null)return null;
 return [+r.x1,+r.y1,+r.x2,+r.y2];
}
function meta(){
 const row=current()||{}, b=box(row);
 showText("id",row.sample_id);
 showText("name",row.target);
 showText("status",statuses[row.status]||row.status);
 $("status").style.color=row.status==="review"?"#ffd28b":"";
 showText("rec",row.recording);
 showText("number",row.frame_id);
 showText("method",matches[row.match_type]||row.match_type);
 showText("basis",reasons[row.pair_reason]||row.pair_reason);
 $("method").style.color=row.match_type==="same_recording"?"#ffd28b":"";
 for(const [key,value] of [["rgb",row.rgb_time],["rf",row.rf_time]]){
   showText(key,value?.split("T").pop().replace(/\+.*$/,"")); $(key).title=value||"";
 }
 const d=row.nominal_delta_ms;
 showText("delta",d?((Number(d)>0?"+":"")+Number(d).toFixed(1)+" ms"):"");
 showText("lt",b ? b[0]+", "+b[1] : "");
 showText("rb",b ? b[2]+", "+b[3] : "");
 showText("size",b ? +(b[2]-b[0]).toFixed(1)+" × "+ +(b[3]-b[1]).toFixed(1) : "");
 showText("conf",row.confidence);
 showText("source",methods[row.method]||row.method);
 showText("check",(row.review_reason||"").split("|").map(k=>hints[k]||k).join(" · "));
 showText("path",row.rgb_image);
 showText("archive",row.iq_archive);
 showText("member",row.iq_member);
 $("focus").disabled=$("confirm").disabled=$("clear").disabled=!b || !img;
 $("undo").disabled=!edits.has(row.sample_id);
 $("draw").disabled=$("fit").disabled=$("plus").disabled=$("minus").disabled=!img;
 $("updated").textContent=edits.size?"已调整 "+edits.size+" 帧"+(dirty?"，请导出":"，已请求导出"):"";
}

function resize(){
 W=canvas.clientWidth; H=canvas.clientHeight;
 const k=devicePixelRatio||1;
 canvas.width=Math.round(W*k);canvas.height=Math.round(H*k);
 ctx.setTransform(k,0,0,k,0,0);fit();
}
function paint(){
 ctx.clearRect(0,0,W,H);
 if(!img){$("scale").textContent="";return;}
 ctx.drawImage(img,tx,ty,img.naturalWidth*scale,img.naturalHeight*scale);
 $("scale").textContent=Math.round(scale/base*100)+"%";
 const r=current(), b=drag?.type==="draw"?drag.box:box(r);
 if (!b || (!showing && !drawing))return;
 const x=tx+b[0]*scale,y=ty+b[1]*scale,w=(b[2]-b[0])*scale,h=(b[3]-b[1])*scale;
 ctx.strokeStyle="rgba(0,0,0,.65)";ctx.lineWidth=4;ctx.strokeRect(x,y,w,h);
 ctx.strokeStyle=drawing?"#7cd3ff":(r.status==="review"?"#ffca52":"#43f1ab");
 ctx.lineWidth=2;ctx.strokeRect(x,y,w,h);
}
function clampPan(){
 const dx=W-img.naturalWidth*scale,dy=H-img.naturalHeight*scale;
 tx=dx>=0?dx/2:clamp(tx,dx,0);
 ty=dy>=0?dy/2:clamp(ty,dy,0);
}
function fit(){
 drag=null;
 if(img){
   base=scale=Math.min(W/img.naturalWidth,H/img.naturalHeight);
   tx=(W-img.naturalWidth*scale)/2;
   ty=(H-img.naturalHeight*scale)/2;
 }
 paint();
}
function zoom(ratio,x=W/2,y=H/2){
 if(!img||drag)return;
 const next=clamp(scale*ratio,base,base*20);
 tx=x-(x-tx)*next/scale;ty=y-(y-ty)*next/scale;scale=next;
 clampPan();paint();
}
function focusBox(){
 const b=box(current());if(!img||!b)return;
 scale=clamp(.54*Math.min(W/(b[2]-b[0]),H/(b[3]-b[1])),base,base*20);
 tx=W/2-(b[0]+b[2])/2*scale;ty=H/2-(b[1]+b[3])/2*scale;
 clampPan();paint();
}
function mode(on){
 drawing=on;drag=null;
 canvas.classList.toggle("draw",drawing);
 $("draw").setAttribute("aria-pressed",drawing);
 $("draw").textContent=drawing?"取消画框":"新画或替换框";
 $("tip").textContent=drawing?"从目标一角拖到对角即可替换。按 Esc 取消。":"左右键切换 · 滚轮缩放 · 拖动画面平移 · F 定位目标 · H 切换框 · B 画框";
 paint();
}
function toggle(on){
 showing=on;
 $("show").setAttribute("aria-pressed",on);
 $("show").textContent=on?"框已显示":"框已隐藏";
 paint();
}
function choose(i){
 pos=clamp(i,0,Math.max(list.length-1,0));active=list[pos]||null;
 img=null; mode(false); meta();fit();loadSpectrum(active);
 $("range").max=Math.max(1,list.length);$("range").value=pos+1;
 $("range").disabled=list.length<2;
 $("prev").disabled=pos===0;$("next").disabled=pos+1>=list.length;
 $("pos").textContent=(active?pos+1:0)+" / "+list.length;
 $("count").textContent="筛选 "+list.length+" 帧，共 "+rows.length+" 帧";
 if(!active){$("notice").textContent="没有匹配的样本";return;}
 $("notice").textContent="正在读取原图…";
 const target=active,picture=new Image();
 picture.onload=()=>{
   if(active!==target)return;
   img=picture;$("notice").textContent="";meta();fit();
 };
 picture.onerror=()=>{
   if(active===target)$("notice").textContent="图像读取失败，请检查右侧的相对路径。";
 };
 picture.src=localURL(target.rgb_image);
}
function filter(){
 const q=$("search").value.trim().toLowerCase();
 list=rows.filter(r=>
   (!q||r.sample_id.toLowerCase().includes(q))&&
   (!$("model").value||r.target===$("model").value)&&
   (!$("filter").value||r.status===$("filter").value)&&
   (!$("match").value||r.match_type===$("match").value));
 choose(0);
}
for(const [id,key,names] of [["model","target",{}],["filter","status",statuses],["match","match_type",matches]]){
 for(const opt of new Set(rows.map(r=>r[key]).filter(Boolean))){
    $(id).add(new Option(names[opt]||opt,opt));
 }
 $(id).onchange=filter;
}
$("search").oninput=filter;
$("reset").onclick=()=>{for(const n of ["search","filter","model","match"])$(n).value="";filter();};
$("range").oninput=e=>choose(+e.target.value-1);
$("next").onclick=()=>choose(pos+1);
$("prev").onclick=()=>choose(pos-1);
$("show").onclick=()=>toggle(!showing);
$("fit").onclick=fit;
$("focus").onclick=focusBox;
$("minus").onclick=()=>zoom(1/1.5);
$("plus").onclick=()=>zoom(1.5);
$("draw").onclick=()=>{toggle(true);mode(!drawing);};
function edit(b,confirmed=false){
 if(!active)return;
 const [x1,y1,x2,y2]=(b||[]).map(String);
 const row={...current(),x1:x1??"",y1:y1??"",x2:x2??"",y2:y2??"",status:b?"verified":"unboxed"};
 row.review_reason=b?"":"not_localized";
 if(!confirmed){row.confidence="";row.method=b?"manual":"manual_remove";}
 edits.set(active.sample_id,row);dirty=true;
 mode(false);meta();paint();
}
$("clear").onclick=()=>edit(null);
$("confirm").onclick=()=>edit(box(current()),true);
$("undo").onclick=()=>{
 if(!active)return;
 edits.delete(active.sample_id);dirty=true;mode(false);meta();paint();
};
function point(e){
 const rect=canvas.getBoundingClientRect();
 return [e.clientX-rect.left,e.clientY-rect.top];
}
function coord(e){
 const [x,y]=point(e);
 return [clamp(Math.round((x-tx)/scale),0,img.naturalWidth),clamp(Math.round((y-ty)/scale),0,img.naturalHeight)];
}
canvas.addEventListener("wheel",e=>{
 if(!img)return;
 e.preventDefault();zoom(e.deltaY>0?1/1.22:1.22,...point(e));
},{passive:false});
canvas.onpointerdown=e=>{
 if(!img||drag||!e.isPrimary||e.button!==0)return;
 const [u,v]=point(e); if(u<tx||v<ty||u>tx+img.naturalWidth*scale||v>ty+img.naturalHeight*scale)return;
 canvas.setPointerCapture(e.pointerId);
 const [x,y]=coord(e);
 drag=drawing ? {type:"draw",x,y,box:[x,y,x,y]} : {type:"pan",x:u-tx,y:v-ty};
};
canvas.onpointermove=e=>{
 if(!drag||!img||!e.isPrimary)return;
 if(drag.type==="draw"){
   const [x,y]=coord(e);
   drag.box=[Math.min(x,drag.x),Math.min(y,drag.y),Math.max(x,drag.x),Math.max(y,drag.y)];
 }else{
   const [x,y]=point(e);
   tx=x-drag.x;ty=y-drag.y;clampPan();
 }
 paint();
};
canvas.onpointerup=e=>{
 if(!drag||!e.isPrimary)return;
 canvas.onpointermove(e);
 const b=drag.box;drag=null;
 if(b&&b[2]-b[0]>=3&&b[3]-b[1]>=3)edit(b);
 else paint();
};
canvas.onpointercancel=canvas.onlostpointercapture=()=>{drag=null;paint();};
document.addEventListener("keydown",e=>{
 if($("rfDialog").open)return;
 if(e.key==="Escape"){mode(false);return;}
 if(e.altKey||e.metaKey||e.ctrlKey||e.target.matches("select,input:not([type=range])"))return;
 if(e.key==="ArrowLeft"||e.key==="ArrowRight"){
   e.preventDefault(); const diff=e.key==="ArrowLeft"?-1:1;
   if(pos+diff>=0&&pos+diff<list.length)choose(pos+diff);
 }
 if(e.repeat)return;
 const id={f:"focus",b:"draw",h:"show"}[e.key.toLowerCase()];
 if(id)$(id).click();
});
$("export").onclick=()=>{
 const encode=s=>'"'+String(s??"").replace(/"/g,'""')+'"';
 const lines=[columns.map(encode).join(",")];
 for(const original of rows){
   const r=edits.get(original.sample_id)||original;
   lines.push(columns.map(k=>encode(r[k])).join(","));
 }
 const file=new Blob(["\ufeff",lines.join("\r\n"),"\r\n"],{type:"text/csv;charset=utf-8;"});
 const url=URL.createObjectURL(file), a=document.createElement("a");
 a.href=url;a.download="annotations_reviewed.csv";a.click();
 setTimeout(()=>URL.revokeObjectURL(url),30000);dirty=false;meta();
};
window.onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue="";}};
new ResizeObserver(resize).observe(canvas);
toggle(true);resize();filter();
</script>
</html>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=HERE / "annotations.csv")
    args = parser.parse_args()
    generate(args.input, args.input.with_name("index.html"))

