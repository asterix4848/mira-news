import re, html, subprocess, hashlib
from datetime import datetime
URL='https://www.kgm.gov.tr/Sayfalar/KGM/SiteTr/YolDanisma/GunlukYolDurumuBulteni.aspx'
region=re.compile(r'\b(muğla|ula|gökova|akyaka|menteşe|marmaris|fethiye|milas|bodrum|datça|ortaca|dalaman|köyceğiz|seydikemer|yatağan|kavaklıdere|sakartepe|sakar geçidi)\b',re.I)
traffic=re.compile(r'\b((?<!iş )(?<!ev )kaza(?:sı\w*|da\w*|ya|yla|lar\w*)?\b|trafik\w*|karayolu\w*|asfalt\w*|yol(?:u|da|lar\w*)?\s+(?:yapım|kapa|çalış|bakım|onarım|açıl|geniş|düzen|çökt|ulaşım)|ulaşıma|heyelan\w*)',re.I)
def bulletin(now):
    doc=subprocess.check_output(['curl','-fsSL','--max-time','25',URL]).decode()
    day,table=re.search(r'Yol Durum Bülteni</h2>\s*<h5>([\d.]+)</h5>.*?<table[^>]*>(.*?)</table>',doc,re.S|re.I).groups()
    date=datetime.strptime(day,'%d.%m.%Y').replace(tzinfo=now.tzinfo)
    cells=re.findall(r'<td[^>]*>(.*?)</td>',table,re.S|re.I)
    if not cells or date.date()!=now.date(): raise ValueError('Güncel bülten yok')
    rows=[]
    for cell in cells:
        title=' '.join(html.unescape(re.sub('<[^>]*>',' ',cell)).split())
        if region.search(title):
            uid=hashlib.sha256((day+title).encode()).hexdigest()[:16]
            rows.append([int(date.timestamp()),'KGM','yol',title,URL+'#'+uid])
    return rows
