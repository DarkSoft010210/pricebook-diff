import {compare, InputError, kinds, limit, resolved, toCSV} from "./diff.mjs";

const el=id=>document.getElementById(id);
const set=(id,text)=>{el(id).textContent=text;};
const make=(tag,text)=>{
  const item=document.createElement(tag);
  item.textContent=text;
  return item;
};
const params=new URLSearchParams(location.search);
const pageSize=25;
let lang=params.get("lang")==="en"?"en":"ru", dictionaries;
let sources,report,example,actual=false,group=params.get("filter")??"all",page=0;
let csvUrl,jsonUrl;
const phrase=key=>dictionaries[lang][key];
const integer=value=>new Intl.NumberFormat(lang==="ru"?"ru-RU":"en-US").format(value).replace(/\u00a0|\u202f/g," ");
function quantity(key,count) {
  const form=new Intl.PluralRules(lang).select(count);
  return integer(count)+" "+(phrase(key+"."+form)||phrase(key));
}
const price=value=>{
  const whole=integer(Math.trunc(value/100));
  return value%100 ? whole+(lang==="ru"?",":".")+String(value%100).padStart(2,"0") : whole;
};
const labelFor=row=>{
  if(row.kind==="review") return "label."+row.flags[0].replace(/^(before|after)_/,"");
  if(row.kind!=="changed") return "flag."+row.kind;
  return "flag."+(row.flags.find(flag=>["restocked","sold_out"].includes(flag))||row.flags[0]);
};

function setLanguage() {
  document.documentElement.lang=lang;
  document.title=phrase("title")+" · Pricebook Diff";
  for(const item of document.querySelectorAll("[data-text]")) item.textContent=phrase(item.dataset.text);
  const target=lang==="ru"?"en":"ru";
  el("lang").lang=target;
  set("lang",target.toUpperCase());
  el("lang").setAttribute("aria-label",target==="en"?"English":"Русский");
  for(const [id,key] of [["query","query"],["switch","swap"],["filters","filters"],["results","results"]]) {
    el(id).setAttribute("aria-label",phrase(key));
  }
  el("query").placeholder=phrase("query");
  el("switch").title=phrase("swap");
  for(const button of document.querySelectorAll(".close")) button.setAttribute("aria-label",phrase("close"));
}

function syncUrl() {
  const values=new URLSearchParams();
  if(lang!=="ru") values.set("lang",lang);
  if(!actual && report?.mode==="patch") values.set("mode","patch");
  if(!actual && group!=="all") values.set("filter",group);
  const next=location.pathname+(values.size?"?"+values:"");
  if(location.pathname+location.search!==next) history.replaceState(null,"",next);
}

function modal(row) {
  set("detail-title",row.key.sku);
  set("detail-key",[row.key.supplier,row.key.variant].filter(Boolean).join(" · "));
  el("detail-key").hidden=!el("detail-key").textContent;
  const explanation=row.kind==="review" ? row.flags.map(flag=>{
    const [side,...reason]=flag.split("_");
    return phrase("note."+side)+" "+phrase("note."+reason.join("_"));
  }).join(" ") : phrase("note."+row.kind);
  set("explanation",explanation);
  const content=el("originals");
  content.replaceChildren();
  for(const [i,side] of ["before","after"].entries()) {
    const title=make("h3",phrase(side)+" · "+sources[i].name);
    content.append(title);
    if(!row[side].length) {
      content.append(make("p",phrase("unavailable")));
      continue;
    }
    const grid=document.createElement("table");
    const tr=grid.createTHead().insertRow();
    for(const key of ["record","price","qty"]) tr.append(make("th",phrase(key)));
    const body=grid.createTBody();
    for(const record of row[side]) {
      const result=body.insertRow();
      for(const field of ["record","price","stock"]) result.append(make("td",record[field]||"—"));
    }
    content.append(grid);
  }
  el("detail").showModal();
  el("detail").scrollTop=0;
}

function tableRow(row) {
  const tr=document.createElement("tr");
  tr.dataset.kind=row.kind;
  const identity=make("td","");
  const button=make("button",row.key.sku);
  button.type="button";
  button.setAttribute("aria-label",phrase("view")+" · "+row.key.sku);
  button.setAttribute("aria-haspopup","dialog");
  button.onclick=()=>modal(row);
  identity.append(button);
  const subtitle=[row.key.supplier,row.key.variant].filter(Boolean).join(" · ");
  if(subtitle) identity.append(make("small",subtitle));
  tr.onclick=event=>{if(!event.target.closest("button")) modal(row);};
  tr.append(identity);
  const a=resolved(row.before),b=resolved(row.after);
  const diff=a&&b?b.cents-a.cents:null;
  const increment=diff===null||diff===0?"—":(diff>0?"+":"−")+price(Math.abs(diff));
  const stock=(!a&&!b)?"—":(a?integer(a.units):"—")+" → "+(b?integer(b.units):"—");
  const values=[a?price(a.cents):"—",b?price(b.cents):"—",increment,stock];
  for(const [i,key] of ["oldPrice","newPrice","delta","stock"].entries()) {
    const td=make("td",values[i]);
    td.dataset.label=phrase(key);
    if(key==="delta" && diff) td.dataset.sign=diff>0?"up":"down";
    tr.append(td);
  }
  const last=make("td","");
  last.append(make("span",phrase(labelFor(row))),make("span","↗"));
  last.lastChild.setAttribute("aria-hidden","true");
  tr.append(last);
  return tr;
}

function draw() {
  const text=el("query").value.trim().toLowerCase();
  const matches=report.rows.filter(row=>(group==="all"||row.kind===group)
    && Object.values(row.key).some(field=>field.toLowerCase().includes(text)));
  const start=page*pageSize,end=Math.min(start+pageSize,matches.length);
  el("rows").replaceChildren(...matches.slice(start,end).map(tableRow));
  el("results").hidden=!matches.length;
  el("empty").hidden=Boolean(matches.length);
  el("pages").hidden=matches.length<=pageSize;
  el("prev").disabled=!page;
  el("next").disabled=end>=matches.length;
  set("shown",matches.length?phrase("summary")+" "+(start+1)+"–"+end+" "+phrase("of")+" "+matches.length:"");
  for(const button of el("filters").children) button.setAttribute("aria-pressed",String(button.dataset.kind===group));
  syncUrl();
}

function filters() {
  const groups=["all",...kinds.filter(key=>key!==(report.mode==="patch"?"removed":"omitted"))];
  if(!groups.includes(group)) group="all";
  el("filters").replaceChildren(...groups.map(key=>{
    const button=make("button",phrase(key));
    button.dataset.kind=key;
    button.type="button";
    button.append(make("span",key==="all"?report.rows.length:report.summary[key]));
    button.onclick=()=>{group=key;page=0;draw();};
    return button;
  }));
}

function describe() {
  for(const [i,key] of ["before","after"].entries()) {
    set("file-"+key,sources[i].name);
    el("file-"+key).title=sources[i].name;
    set("size-"+key,quantity("recordCount",report.inputs[key]));
  }
  el("mode").value=report.mode;
  el("reset").hidden=!actual;
  set("coverage",(actual?phrase("local"):phrase("sample"))+" · "+quantity("positions",report.rows.length));
  set("mode-hint",phrase(report.mode==="full"?"hintFull":"hintPatch"));
  filters();
  draw();
}

function accept(pair,mode,local,initial=false) {
  const next=compare(pair[0].text,pair[1].text,mode);
  sources=pair;
  report=next;
  actual=local;
  page=0;
  if(!initial) { group="all"; el("query").value=""; }
  if(csvUrl) URL.revokeObjectURL(csvUrl);
  if(jsonUrl) URL.revokeObjectURL(jsonUrl);
  const file=(data,type)=>URL.createObjectURL(new Blob([data],{type:type+";charset=utf-8"}));
  el("csv").href=csvUrl=file(toCSV(report),"text/csv");
  el("json").href=jsonUrl=file(JSON.stringify(report,null,2)+"\n","application/json");
  el("status").hidden=true;
  el("workspace").hidden=false;
  describe();
}

const read=async (file,encoding,side)=>{
  if(file.size>limit) throw new InputError("size",0,side);
  const data=await file.arrayBuffer();
  // Windows-1251 leaves 0x98 undefined. Some browsers decode it as a control character.
  if(encoding==="windows-1251" && new Uint8Array(data).includes(0x98)) throw new InputError("encoding",0,side);
  try { return {name:file.name,text:new TextDecoder(encoding,{fatal:true}).decode(data)}; }
  catch { throw new InputError("encoding",0,side); }
};

function errorText(error) {
  if(!(error instanceof InputError)) return phrase("fallback");
  return [error.side?phrase(error.side):"",error.record?phrase("record")+" "+error.record:"",
          phrase("error."+error.message)??phrase("fallback")].filter(Boolean).join(" · ");
}

function controls() {
  let picker=0;
  el("open").onclick=()=>{
    picker++;
    el("submit").disabled=false;
    el("pair-form").reset();
    el("input-mode").value=report?.mode??"full";
    set("error","");
    el("upload").showModal();
  };
  el("guide").onclick=()=>el("help").showModal();
  for(const button of document.querySelectorAll(".close")) button.onclick=()=>button.closest("dialog").close();
  el("pair-form").onsubmit=async event=>{
    event.preventDefault();
    const request=++picker;
    const current=()=>request===picker && el("upload").open;
    const mode=el("input-mode").value;
    const encoding=el("encoding").value;
    set("error","");
    el("submit").disabled=true;
    try {
      const pair=await Promise.all([read(el("left").files[0],encoding,"before"),read(el("right").files[0],encoding,"after")]);
      if(!current()) return;
      accept(pair,mode,true);
      el("upload").close();
      el("pair-form").reset();
    } catch (error) { if(current()) set("error",errorText(error)); }
    finally { if(request===picker) el("submit").disabled=false; }
  };
  el("mode").onchange=()=>accept(sources,el("mode").value,actual);
  el("switch").onclick=()=>accept([...sources].reverse(),report.mode,actual);
  el("reset").onclick=()=>{
    if(example) accept(example,"full",false);
    else location.reload();
  };
  el("query").oninput=()=>{page=0;draw();};
  el("lang").onclick=()=>{
    lang=lang==="ru"?"en":"ru";
    setLanguage();
    if(report) describe();
    else { set("status",phrase("openGuide"));syncUrl(); }
  };
  el("clear").onclick=()=>{el("query").value="";group="all";page=0;draw();el("query").focus();};
  const turn=offset=>{page+=offset;draw();el("filters").scrollIntoView({block:"start"});};
  el("prev").onclick=()=>turn(-1);
  el("next").onclick=()=>turn(1);
}

async function fetchFile(path) {
  const response=await fetch("./"+path);
  if(!response.ok) throw new Error("Missing file");
  return response;
}
try {
  const [ru,en]=await Promise.all(["ru","en"].map(async key=>(await fetchFile("locale/"+key+".json")).json()));
  dictionaries={ru,en};
  setLanguage();
  controls();
  example=await Promise.all(["before.csv","after.csv"].map(async name=>({name,text:await (await fetchFile(name)).text()})));
  if(!actual) accept(example,params.get("mode")==="patch"?"patch":"full",false,true);
} catch {
  if(!actual) set("status",dictionaries?phrase("openGuide"):"Не удалось открыть интерфейс. Reload to try again.");
}
