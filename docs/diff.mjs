// Same contract as pricebook_diff. Monetary values never pass through floating-point fractions.
export const kinds=["changed","added","removed","review","unchanged","omitted"];
export const limit=2*1024*1024;
const aliases=new Map([
  ["артикул","sku"],["цена","price"],["цена_руб","price"],["price_rub","price"],
  ["остаток","stock"],["вариант","variant"],["поставщик","supplier"]
]);
export class InputError extends Error {
  constructor(code, record=0, side="") {
    super(code);
    this.record=record;
    this.side=side;
  }
}
// Match str.split() in the Python reader, including Unicode spaces inside product codes.
const clean=s=>s.replace(/[\p{White_Space}\u001c-\u001f]+/gu," ").replace(/^ | $/g,"");

export function cents(value) {
  let s=clean(value);
  if(!s || s.length>30) return null;
  if(/^\d{1,3}(?:\.\d{3})+,\d{1,2}$/.test(s)) s=s.replaceAll(".","");
  else if(/^\d{1,3}(?:,\d{3})+\.\d{1,2}$/.test(s)) s=s.replaceAll(",","");
  if(!/^(?:\d+|\d{1,3}(?: \d{3})+)(?:[.,]\d{1,2})?$/.test(s)) return null;
  const [whole,fraction=""]=s.replaceAll(" ","").replace(",",".").split(".");
  const result=Number(whole)*100+Number(fraction.padEnd(2,"0"));
  return result>0 && result<=99999999999999 ? result : null;
}

function* csvRecords(text,sep) {
  let row=[], cell="", quoted=false, ended=false, record=1;
  for(let i=0;i<text.length;i++) {
    const ch=text[i];
    if(quoted) {
      if(ch==='"' && text[i+1]==='"') { cell+='"'; i++; }
      else if(ch==='"') { quoted=false; ended=true; }
      else cell+=ch;
      continue;
    }
    if(ch===sep || ch==="\r" || ch==="\n") {
      row.push(cell);
      if(row.length>40) throw new InputError("columns",record);
      if(ch!==sep) {
        yield row;
        row=[];
        record++;
        if(ch==="\r" && text[i+1]==="\n") i++;
      }
      cell="";
      ended=false;
    } else if(ended) throw new InputError("quotes",record);
    else if(ch==='"' && cell==="") quoted=true;
    else cell+=ch;
  }
  if(quoted) throw new InputError("quotes",record);
  if(row.length || cell!=="" || ended) yield [...row,cell];
}

function header(text) {
  const match=[];
  const first=text.split(/[\n\r]/,1)[0];
  for(const sep of [",",";","\t"]) {
    let labels;
    try {
      labels=csvRecords(first,sep).next().value;
    } catch { continue; }
    if(!labels) continue;
    const columns=labels.map(v=>clean(v).toLowerCase()).map(v=>aliases.get(v)??v);
    if(["sku","price","stock"].every(k=>columns.includes(k))) match.push({sep,columns,labels});
  }
  if(match.length!==1) throw new InputError("header");
  const {columns,labels}=match[0];
  if(labels.some(cell=>[...cell].length>300)) throw new InputError("limits",1);
  if(columns.length>40 || columns.includes("") || new Set(columns).size!==columns.length) throw new InputError("columns");
  return match[0];
}

export function readSheet(input) {
  if(new TextEncoder().encode(input).length>limit || input.includes("\0")) throw new InputError("size");
  const text=input.replace(/^\uFEFF/,"");
  const {sep,columns}=header(text);
  const keys=["supplier","sku","variant"].filter(k=>columns.includes(k));
  const rows=new Map();
  let count=0,record=0;
  for (const fields of csvRecords(text,sep)) {
    record++;
    if(record===1 || fields.length===1 && clean(fields[0])==="") continue;
    if(fields.length!==columns.length) throw new InputError("width",record);
    if(count>=10000 || fields.some(cell=>[...cell].length>300)) throw new InputError("limits",record);
    const value=k=>clean(fields[columns.indexOf(k)]);
    const parts=keys.map(value);
    if(parts.some(v=>!v)) throw new InputError("key",record);
    const key=JSON.stringify(parts);
    const price=value("price"), stock=value("stock");
    if(!rows.has(key)) rows.set(key,[]);
    rows.get(key).push({record,price,stock,cents:cents(price),units:/^\d{1,9}$/.test(stock)?Number(stock):null});
    count++;
  }
  if(!count) throw new InputError("empty");
  return {keys,rows,count};
}

function problems(rows,side) {
  const flags=[];
  if(rows.some(r=>r.cents===null)) flags.push(side+"_invalid_price");
  if(rows.some(r=>r.units===null)) flags.push(side+"_invalid_stock");
  if(new Set(rows.map(r=>[r.cents,r.units].join("|"))).size>1) flags.push(side+"_conflict");
  return flags;
}

function classify(before,after,mode) {
  const flags=[...problems(before,"before"),...problems(after,"after")];
  if(flags.length) return {kind:"review",flags};
  if(!before.length) return {kind:"added",flags};
  if(!after.length) return {kind:mode==="full"?"removed":"omitted",flags};
  const [a]=before,[b]=after;
  if(a.cents!==b.cents) flags.push(b.cents>a.cents?"price_up":"price_down");
  if(a.units!==b.units) {
    flags.push("stock");
    if(!b.units) flags.push("sold_out");
    else if(!a.units) flags.push("restocked");
  }
  return {kind:flags.length?"changed":"unchanged",flags};
}

export function compare(before,after,mode="full") {
  if(!["full","patch"].includes(mode)) throw new InputError("mode");
  const [a,b]=[before,after].map((text,index)=>{
    try { return readSheet(text); }
    catch(error) {
      if (error instanceof InputError) error.side=index?"after":"before";
      throw error;
    }
  });
  if(a.keys.join("|")!==b.keys.join("|")) throw new InputError("schema");
  const rows=[],summary=Object.fromEntries(kinds.map(kind=>[kind,0]));
  for (const id of new Set([...a.rows.keys(),...b.rows.keys()])) {
    const parts=JSON.parse(id);
    const key=Object.fromEntries(a.keys.map((k,i)=>[k,parts[i]]));
    const left=a.rows.get(id)||[],right=b.rows.get(id)||[];
    const info=classify(left,right,mode);
    rows.push({key,...info,before:left,after:right});
    summary[info.kind]++;
  }
  return {schema:"pricebook-diff/v1",mode,keys:a.keys,inputs:{before:a.count,after:b.count},summary,rows};
}

export function resolved(items) {
  const first=items[0];
  if(!first || first.cents===null || first.units===null) return null;
  return items.every(r=>first.cents===r.cents && first.units===r.units)?first:null;
}

const csvCell=item=>{
  let value=String(item);
  if(/^[=+@-]/.test(value.trimStart())) value="'"+value;
  return /[";\r\n]/.test(value)?'"'+value.replaceAll('"','""')+'"':value;
};
function fields(group) {
  const row=resolved(group);
  const amount=row?Math.trunc(row.cents/100)+"."+String(row.cents%100).padStart(2,"0"):"";
  return [group.map(v=>v.record).join(" "),amount,row?.units??""];
}
export function toCSV(report) {
  const table=[[...report.keys,"kind","flags","before_records","before_price","before_stock",
    "after_records","after_price","after_stock"]];
  for(const row of report.rows) {
    table.push([...report.keys.map(k=>row.key[k]),row.kind,row.flags.join("|"),...fields(row.before),...fields(row.after)]);
  }
  return "\uFEFF"+table.map(r=>r.map(csvCell).join(";")).join("\n")+"\n";
}
