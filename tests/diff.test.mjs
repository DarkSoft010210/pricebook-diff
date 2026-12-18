import test from "node:test";
import {strict as assert} from "node:assert";
import {readFileSync} from "node:fs";
import {cents,compare,toCSV} from "../docs/diff.mjs";
const read=name=>readFileSync(new URL("../docs/"+name+".csv",import.meta.url),"utf8");
const h="sku;price;stock\n";
const one=h+"a;1;2";
test("compare published example in both import modes",()=>{
  const report=compare(read("before"),read("after"));
  assert.deepEqual(report.summary,{changed:4,added:1,removed:1,review:2,unchanged:2,omitted:0});
  assert.equal(compare(read("before"),read("after"),"patch").summary.omitted,1);
  assert.deepEqual(report.rows[6].flags,["after_conflict"]);
  assert.deepEqual(report.rows[1].flags,["stock","sold_out"]);
  assert.deepEqual(report.rows[5].flags,["stock","restocked"]);
  assert.equal(toCSV(report).trimEnd().split("\n").length,11);
});

test("currency rules include grouped decimal prices without guessing lone thousands separators",()=>{
  for (const [raw,expected] of [["0.07",7],["1.234,56",123456],["1,234.56",123456],["12 345,6",1234560],
    ["1,234",null],["0",null],["1 23",null],["not available",null],["999999999999.99",99999999999999]]) {
    assert.equal(cents(raw),expected);
  }
});

test("multiline records and identical duplicates stay traceable",()=>{
  const old='\uFEFF"sku","stock","price","name"\r\n"A;""B",1,"1,20","First\nitem"\r\n\r\nC,2,12,test';
  const recent='артикул\tЦЕНА\tостаток\n"A;""B"\t1.20\t1\nC\t12\t3\nC\t12\t3';
  const report=compare(old,recent);
  assert.equal(report.rows[1].before[0].record,4);
  assert.deepEqual(report.rows[1].after.map(r=>r.record),[3,4]);
  assert.ok(toCSV(report).includes('"A;""B";unchanged;'));
});

test("malformed files do not silently become removals",()=>{
  for(const bad of ["",h,h+"1;2;3;4",h+";1;2",h+'a;"10;3',h+"x".repeat(301)+";2;1",
      "sku;stock;price;price_rub\na;1;2;2", "supplier;sku;stock;price\nA;a;1;2",h+"a;2;1\n".repeat(10001)]) {
    assert.throws(()=>compare(one,bad));
  }
});

test("case-sensitive compound keys and ambiguous groups",()=>{
  const old="sku,supplier,variant,stock,price\nZ,A,x,0,1\nZ,A,X,0,1\nZ,B,x,0,1";
  const report=compare(old,old+"\nZ,A,x,1,1");
  assert.equal(report.rows.length,3);
  assert.equal(report.summary.review,1);
  assert.equal(report.summary.unchanged,2);
  assert.ok(toCSV(report).includes("A;Z;x;review;after_conflict;2;1.00;0;2 5;;"));
});

test("preserves raw JSON but quotes spreadsheet-like IDs in CSV",()=>{
  const report=compare(one,h+"@sku;12;2\n=1+1;0;2");
  assert.equal(report.rows[2].key.sku,"=1+1");
  assert.ok(toCSV(report).includes("'=1+1;review;"));
});

test("enforces header width and Python's whitespace rules for product codes",()=>{
  assert.throws(()=>compare(one,"sku;stock;price;"+"z".repeat(301)+"\na;1;2;x"),/limits/);
  const old=h+" P\u0085\u00a0Q ;5;0\n\ufeffZ;1;2";
  const report=compare(old,h+"P Q;5;0\nZ;1;2");
  assert.deepEqual(report.rows.map(r=>r.kind),["unchanged","removed","added"]);
});

test("each locale covers the complete interface and the same error messages",()=>{
  const doc=name=>readFileSync(new URL("../docs/"+name,import.meta.url),"utf8");
  const [en,ru]=["en","ru"].map(lang=>JSON.parse(doc("locale/"+lang+".json")));
  assert.deepEqual(Object.keys(en).sort(),Object.keys(ru).sort());
  const keys=[...doc("index.html").matchAll(/data-text="([^"]+)"/g)].map(match=>match[1]);
  for(const lang of [en,ru]) {
    for(const key of keys) assert.ok(lang[key],key);
    for(const [key,value] of Object.entries(lang)) assert.ok(value.trim(),key);
  }
});
