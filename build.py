import roads
import subprocess, json, re, html, urllib.request as http, xml.etree.ElementTree as X
from pathlib import Path
from datetime import datetime as D, timezone, timedelta
from email.utils import parsedate_to_datetime, format_datetime
from concurrent.futures import ThreadPoolExecutor

sources={
 'OpenAI':('ai','https://openai.com/news/rss.xml','openai.com'),
 'Google AI':('ai','https://blog.google/technology/ai/rss/','blog.google'),
 'Hugging Face':('ai','https://huggingface.co/blog/feed.xml','huggingface.co'),
 'Ollama':('ai','https://github.com/ollama/ollama/releases.atom','github.com'),
 'Muğla Gazetesi':('yerel','https://www.muglagazetesi.com.tr/rss','muglagazetesi.com.tr'),
 'Muğla Yenigün':('yerel','https://www.muglayenigun.com/feed/','muglayenigun.com'),
 'Hamle':('yerel','https://www.hamlegazetesi.com.tr/rss','hamlegazetesi.com.tr')}
base='https://asterix4848.github.io/mira-news/'
out=Path('site')
out.mkdir(exist_ok=True)
cache=out/'state.json'
state=json.loads(cache.read_text()) if cache.exists() else {}
now=D.now(timezone(timedelta(hours=3)))
def fetch(name):
    cat,url,host=sources[name]
    try:
        root=X.fromstring(subprocess.check_output(["curl","-fsSL","--max-time","25","--max-filesize","12000000",url]))
        rows=[]
        for item in (root.findall('.//item') or root.findall('{*}entry'))[:60]:
            try:
                title=' '.join(html.unescape(item.findtext('{*}title')).split())[:260]
                if name=='Ollama': title='Ollama '+title
                link=(item.findtext('link') or item.find('{*}link').get('href')).strip()
                u=http.urlparse(link)
                if u.scheme not in ['http','https'] or u.hostname not in (host,'www.'+host) or not title: continue
                date=item.findtext('pubDate')
                dt=parsedate_to_datetime(date) if date else D.fromisoformat(item.findtext('{*}updated').replace('Z','+00:00'))
                if dt>now+timedelta(minutes=5): continue
                rows.append([int(dt.timestamp()),name,cat,title,link])
            except (ValueError,TypeError,AttributeError): continue
        if not rows: raise ValueError('Geçerli kayıt yok')
        print(name,len(rows))
        return name,dict(time=int(now.timestamp()),rows=rows)
    except Exception as e:
        print(name,str(e)[:100])
        return name,None
failed=[]
with ThreadPoolExecutor(7) as pool:
    for name,data in pool.map(fetch,sources):
        if data: state[name]=data
        else: failed.append(name)
if len(failed)==len(sources): raise SystemExit('Kaynaklara ulaşılamadı')
sources['KGM']=None
try:
    state['KGM']=dict(time=int(now.timestamp()),rows=roads.bulletin(now))
except Exception as error:
    print('KGM',error)
    failed.append('KGM')
    state.pop('KGM',None)
cache.write_text(json.dumps(state,ensure_ascii=False))
rows=[]
seen=set()
for row in sorted([r for n in sources for r in state.get(n,{}).get('rows',[])],reverse=True):
    keys={row[4] if row[1]=='KGM' else row[4].split('#')[0],re.sub(r'\W','',row[3].casefold())}
    if keys & seen: continue
    rows.append(row)
    seen.update(keys)
for row in rows:
    if row[2]=='yerel' and roads.traffic.search(row[3]) and now.timestamp()-row[0]<172800:
        row[2]='trafik'
for key,label in [('rss','Tümü'),('ai','Yapay zekâ'),('yerel','Yerel kaynaklar'),('yol','Yol durumu')]:
    root=X.Element('rss',version='2.0')
    ch=X.SubElement(root,'channel')
    for tag,val in [('title','MIRA News • '+label),('link',base+'#'+key),('description',label+' haberleri ve kaynak bağlantıları'),('lastBuildDate',format_datetime(now)),('ttl','15')]:
        X.SubElement(ch,tag).text=val
    for ts,name,cat,title,url in rows:
        if key!='rss' and key!=cat and not (cat=='trafik' and key in ('yerel','yol')): continue
        it=X.SubElement(ch,'item')
        for tag,val in [('title',name+' | '+title),('link',url),('guid',url),('category',cat),('pubDate',format_datetime(D.fromtimestamp(ts,now.tzinfo)))]:
            X.SubElement(it,tag).text=val
    X.ElementTree(root).write(out/(key+'.xml'),encoding='utf-8',xml_declaration=True)
payload=json.dumps([rows,int(now.timestamp()),failed,{n:d['time'] for n,d in state.items()}],ensure_ascii=False).replace('<',r'\u003c')
(out/'index.html').write_text(Path('page.html').read_text().replace('DATA_HERE',payload))
