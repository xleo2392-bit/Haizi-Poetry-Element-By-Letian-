#!/usr/bin/env python3
"""Python stdlib only. Build public concordance + separate local-only text from the supplied EPUB edition."""
import argparse,zipfile,xml.etree.ElementTree as ET,re,json,hashlib,pathlib,collections
ROOT=pathlib.Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('epub');p.add_argument('--private',required=True,help='Output private JSON OUTSIDE the public repo');a=p.parse_args()
private=pathlib.Path(a.private).resolve()
if ROOT==private or ROOT in private.parents: raise SystemExit('Private corpus must be outside public repository')
lex=json.loads((ROOT/'tools/elements.json').read_text()); seen=set(); terms=[]
for cat,words in lex.items():
 for w in words.split():
  if w not in seen: terms.append((w,cat));seen.add(w)
# This edition: chapter files 5–148 inclusive. Preserve paragraph positions, including blanks.
raw=pathlib.Path(a.epub).read_bytes(); docs=[];texts={}; positions={w:[] for w,c in terms}
with zipfile.ZipFile(a.epub) as z:
 for i in range(5,149):
  path=f'text/part{i:04}.html'; root=ET.fromstring(z.read(path)); body=root.find('.//{*}body'); h=body.find('.//{*}h1'); title=''.join(h.itertext()).strip(); lines=[]; excluded=[]; dates=[]
  for el in body.iter():
   if el.tag.split('}')[-1]!='p': continue
   t=''.join(el.itertext()); lines.append(t); n=len(lines)
   if 'right' in el.get('class','').split() and re.match(r'^\s*19\d\d',t): excluded.append(n);dates.append(t.strip())
   elif i==148 and n in (1,2,3): excluded.append(n) # opening subtitle, epigraph, attribution
  date='；'.join(dates); years=sorted(set(map(int,re.findall(r'19(?:8[4-9])',date))))
  chars=0; blocks=[]; block=0; active=False
  for j,t in enumerate(lines,1):
   if j in excluded or not t.strip(): active=False; continue
   if not active: block+=1;active=True
   chars+=len(re.findall(r'[\u3400-\u9fff]',t));blocks.append([j,block])
   for w,c in terms:
    matches=list(re.finditer(re.escape(w),t))
    if matches: positions[w].append([i,j,block,len(matches)])
  docs.append(dict(id=i,title=title,path=path,date=date,years=years,chars=chars,paragraphs=len(lines),activeParagraphs=len(blocks),blocks=block));texts[str(i)]=dict(lines=lines,excluded=excluded,blocks=blocks)
# no full lines in public data. Curated literal index, including overlapping term definitions.
source=dict(title='海子的诗（蓝星诗库金版）',publisher='人民文学出版社',edition='用户提供 EPUB；OPF 日期 2012-07-31 UTC（不等同纸本出版日期）',sha256=hashlib.sha256(raw).hexdigest(),scope='text/part0005.html–part0148.html，143 个短诗/组诗篇章及《弥赛亚（节选）》；排除后记与非作品篇章')
public=dict(source=source,docs=docs,elements=[dict(word=w,category=c,hits=positions[w],count=sum(h[3] for h in positions[w])) for w,c in terms if positions[w]],unmatched=[w for w,c in terms if not positions[w]])
(ROOT/'data/index.json').write_text(json.dumps(public,ensure_ascii=False,separators=(',',':')),encoding='utf8')
private.write_text(json.dumps(dict(source=source,texts=texts),ensure_ascii=False),encoding='utf8')
print(len(docs),'docs',len(public['elements']),'matched elements',sum(x['count'] for x in public['elements']),'matches',sum(d['chars'] for d in docs),'Han chars')
