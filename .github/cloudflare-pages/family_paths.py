"""Connect published guides and local practice pages, without generating routes."""
from pathlib import Path
from html import escape, unescape
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
from collections import defaultdict
import json, re
from local_facts import dates

HERE = Path(__file__).parent
def load(filename):
    return json.loads((HERE/filename).read_text('utf-8-sig'))

PLANS = load('family-materials.json')
UNITS = {row['street']:row['unit'] for row in PLANS['address'].values()}
STREETS = re.compile('(?:'+'|'.join(r'\s+'.join(map(re.escape,row.split())) for row in UNITS)+r')(?![\d층호-]|\s*[층호])')
LINK = re.compile(r'<a\b[^>]*?\bhref=["\']([^"\']+)["\']',re.I)
PRACTICE = re.compile(r'(<p data-family-focus="practice"[^>]*>).*?(</p>)',re.S)
TAG = re.compile(r'<(?:style|script(?![^>]*application/ld\+json))\b[^>]*>.*?</(?:style|script)>|<[^>]+>',re.S|re.I)
META = re.compile(r'(<meta\b[^>]*(?:description|og:title|twitter:title)[^>]*\bcontent=")([^"]*)(")',re.I)

def units(s):
    def add(text):
        return STREETS.sub(lambda m:m[0]+UNITS[' '.join(m[0].split())],text)
    if not STREETS.search(s):
        return s
    # Leave media tags, text attributes, map payloads and executable scripts untouched.
    out=[]
    end=0
    for tag in TAG.finditer(s):
        out.append(add(s[end:tag.start()]))
        val=tag[0]
        if val[:5].lower()=='<meta':
            val=META.sub(lambda m:m[1]+add(m[2])+m[3],val)
        out.append(val)
        end=tag.end()
    return ''.join(out)+add(s[end:])

def link(p,label):
    return (f'<a href="{escape(p)}" style="display:inline-block;padding:8px 11px;'
            'border:1px solid #c3d7e3;border-radius:8px;background:#fff;color:#163e5e;'
            f'font-size:15px;font-weight:650;line-height:1.55;margin:3px 4px 3px 0">{escape(label)}</a>')

def block(title,content):
    return ('<section data-family-paths="1" style="max-width:920px;margin:20px auto;padding:16px;'
            'box-sizing:border-box;text-align:left;line-height:1.65;color:#17324a;'
            'border:1px solid #d3e3eb;border-radius:14px;background:#f6fafc;overflow-wrap:anywhere">'
            f'<h2 style="font-size:19px;color:#17324a;margin:0 0 8px">{escape(title)}</h2>{content}</section>')

class Reading:
    def __init__(self,urls):
        self.urls=urls
        self.site=PLANS['site']
        self.info=load('inquiry-topics.json')
        self.pages=defaultdict(dict)
        self.hubs=defaultdict(list)
        self.grades=defaultdict(list)
        self.links=defaultdict(list)
        for key,(area,branch,hub) in self.info['areas'].items():
            self.hubs[hub].append(key)
        for p,(k,n) in self.info['routes'].items():
            role=self.info['topics'][n][4]
            if re.fullmatch(r'[초중고][1-6] (영어|수학)',role):
                self.grades[k].append((p,role))
            self.pages[k][p]=role
        for p,q,label in PLANS['reading']:
            if p not in urls or q not in urls or p==q:
                raise ValueError((p,q))
            self.links[p].append((q,label))
        for k,rows in self.grades.items():
            rows.sort(key=lambda v:('초중고'.index(v[1][0]),v[1][1:]))
        if not (set(self.hubs) | set(self.info['routes'])) <= urls:
            raise ValueError('Missing branch or practice page')

    def apply(self,p,s):
        s=units(s)
        if 'data-family-paths=' in s:
            raise ValueError(('Already published',p))
        if p not in self.hubs and p not in self.info['routes'] and p not in self.links:
            return s
        used={unquote(urlsplit(unescape(h)).path) for h in LINK.findall(s)}
        used.add(p)
        def add(q,label):
            if q in used:
                return ''
            if q not in self.urls:
                raise ValueError((p,q))
            used.add(q)
            return link(q,label)
        def attach(content):
            if not content:
                return s
            if s.count('</main>')!=1:
                raise ValueError(('missing main',p))
            return s.replace('</main>',content+'</main>',1)
        if p in self.hubs:
            groups=''
            for k in self.hubs[p]:
                area,branch,_=self.info['areas'][k]
                values=self.grades[k]
                if self.site==6:
                    values=[(q,PLANS['hubs'][role]) for q,role in self.pages[k].items()
                            if role in PLANS['hubs'] and ('/전국센터/' in q or '등 영' in role)]
                rows=''.join(add(q,label)for q,label in values)
                if rows:
                    groups+=('<details style="padding:7px 0;border-top:1px solid #d6e4eb">'
                             '<summary style="font-size:16px;font-weight:700;cursor:pointer;padding:7px 0">'
                             +escape(area)+' · '+escape(PLANS['action'])+'</summary>'+rows+'</details>')
            return attach(block(PLANS['headline'],groups) if groups else '')
        if p in self.links:
            links=''.join(add(q,label) for q,label in self.links[p])
            return attach(block('이어서 해 볼 활동',links) if links else '')
        k,n=self.info['routes'][p]
        role=self.pages[k][p]
        variants=PLANS['practice']
        key=next((a for a in variants if a.startswith('/') and p.endswith(a)),role)
        # Some subjects appear both under a neighborhood and under a course listing.
        for suffix,tag in PLANS.get('suffix',{}).items():
            if p.endswith(suffix):
                key=tag
        if self.site==12 and '/전국학원/' in p:
            key='학교 '+role
        if self.site==6 and p.startswith('/전국센터/'):
            key='방문 '+role
        extra=''
        title=''
        if self.site in (12,15):
            if role and '등' in role:
                stage=role[0]
                subject=role.split(' ')[-1] if ' ' in role else ''
                extra=''.join(add(q,x) for q,x in self.grades[k] if x[0]==stage and x.endswith(subject))
                title='학년별로 다른 연습 문제'
            elif self.site==15 and re.fullmatch(r'[초중고][1-6] (영어|수학)',role):
                extra=''.join(add(q,x+' 연습') for q,x in self.grades[k] if x[0]==role[0]
                              and x[2:]==role[2:] and abs(int(x[1])-int(role[1]))==1)
                title='앞뒤 학년과 이어서 풀기'
        if self.site==6:
            if role=='영어·수학':
                extra=''.join(add(q,'이동 시간과 수업 간격 확인' if '/전국센터/' in q else '영어와 수학의 과제량 비교')
                              for q,x in self.pages[k].items() if x=='영어·수학')
                title='함께 확인할 내용'
            elif role in ('초등','중등','고등'):
                extra=''.join(add(q,role+' 영어·수학 복습 순서') for q,x in self.pages[k].items() if x==role+' 영어·수학')
                title='두 과목을 함께 볼 때'
        if self.site==6 and key=='방문 영어·수학':
            s=s.replace('두 과목 수업을 한날에 잡아도 될까요?', '영어와 수학을 같은 날 수강할 수 있을까요?')
        if key not in variants and not extra:
            return s
        if len(PRACTICE.findall(s))!=1:
            raise ValueError(('practice',p))
        def update(m):
            body=m[0]
            if key in variants:
                question,tip=variants[key]
                body=m[1]+'<b>'+escape(question)+'</b> '+escape(tip)+m[2]
            if extra:
                body+=('<div data-family-paths="1" style="line-height:1.6;margin:10px 0 12px">'
                       f'<strong style="display:block;color:#24445d;font-size:15px">{escape(title)}</strong>'
                       +extra+'</div>')
            return body
        return PRACTICE.sub(update,s)

def publish(output):
    sitemap=output/'sitemap.xml'
    raw=sitemap.read_text('utf-8')
    urls={unquote(urlsplit(el.text).path) for el in ET.fromstring(raw).findall('{*}url/{*}loc')}
    reading=Reading(urls)
    changed=set()
    for p in urls:
        if not p.startswith('/') or '..' in p.split('/'):
            raise ValueError(p)
        file=output/p.lstrip('/')/'index.html'
        old=file.read_bytes().decode()
        current=reading.apply(p,old)
        if current!=old:
            changed.add(p)
            file.write_bytes(current.encode())
    updated=dates(raw,changed,PLANS['updated'])
    if re.findall(r'<loc>(.*?)</loc>',updated)!=re.findall(r'<loc>(.*?)</loc>',raw):
        raise ValueError('Published addresses changed')
    if updated!=raw:
        sitemap.write_bytes(updated.encode())
    print('Verified family reading paths:',len(changed))
