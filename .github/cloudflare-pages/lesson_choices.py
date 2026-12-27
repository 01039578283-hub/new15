"""Use per-site learning tasks and resolve choices against the published catalogue."""
from html import escape, unescape
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
import json,re
from lesson_material import THEMES,EXERCISES,GROUPS

HERE=Path(__file__).parent
FIRST=re.compile(r'</h1>(?:\s*<p\b[^>]*>(?:(?!</p>).){0,2400}</p>)?',re.S)
ADV=re.compile(r'(<aside [^>]*data-study-advice=.*?</aside>)',re.S)
YEAR=re.compile('^([초중고][1-6등])')
FORMER=(
 '모르는 단어에 동그라미를 치고, 뜻을 알면서도 해석이 어려운 문장에는 주어와 동사를 표시하세요.',
 '학교 시험과 모의고사에서 처음 식을 잘못 세운 문제를 하나씩 고르세요. 조건과 식을 선으로 이어 보면 놓친 정보가 보입니다.',
 '서술형 답안의 각 식 옆에 사용한 조건을 써 보세요. 근거를 쓰기 어려운 줄이 질문할 부분입니다.',
 '국어는 지문 근거, 영어는 문장 구조, 수학은 첫 식을 기준으로 최근 답안을 세 칸에 정리해 보세요.')
def role(site,url):
    bits=url.strip('/').split('/')
    if bits[0]=='지점안내':
        if site==8 and bits[-1] in ('근처','전문','내신','중등내신','고등내신'):
            return {'근처':3,'전문':4}.get(bits[-1],5)
        if site==12 and '소수정예' in url:return 6
        if site==12 and '보습학원' in url:return 7
        if site==5 and bits[-1].endswith('와와학습코칭센터'):return 3
        return 0
    if site==4:return 2 if '학생학원' in bits[1] else 1
    if '소수정예학원' in url:return 6
    if '보습학원' in url:return 7
    if site==7 and '수학영어학원' in url:return 8
    if site==7 and '영어수학학원' in url:return 9
    return 1 if bits[0]=='과목별학원' else 2

# For special pages, keep the question local to that page's reason for existing.
CONTEXT={
 3:('통학 동선 비교','등원할 날의 실제 출발지에서 건물 입구까지 걸리는 시간을 재 보세요. 건물 층과 호수를 확인하고 귀가할 때 이용할 길도 따로 살펴보세요.'),
 4:('설명 방법 비교','학생의 풀이를 먼저 보는지, 다른 예시로 원리를 확인할 수 있는지 질문해 보세요. 배운 방법을 처음 보는 문제에 적용할 때 어떤 도움을 받는지도 확인합니다.'),
 5:('내신 자료 점검','시험 범위표에서 교과서와 학교 보충 자료가 겹치는 구간을 표시하세요. 채점된 서술형 답안을 함께 놓고 감점 기준부터 확인해 보세요.'),
 6:('질문 기회 확인','한 번에 함께 공부하는 인원과 개별 질문을 받는 방식을 물어보세요. 다른 학생이 설명을 듣는 동안 무엇을 연습하는지도 확인합니다.'),
 7:('보충할 내용 선택','수업에서 놓친 부분을 표시하고 그 이전에 풀었던 기본 문제를 한 번 더 풀어 보세요. 복습한 뒤에도 설명하기 어려운 부분부터 질문합니다.'),
 8:('수학 풀이 뒤 영어 읽기','계산을 마친 뒤 오답 확인에 걸리는 시간까지 재 보세요. 다음 영어 과제를 읽기 전에 쉬는 시간이 필요한지도 기록합니다.'),
 9:('영어 복습 뒤 수학 과제','지문을 읽고 어휘를 확인한 뒤 문장을 다시 쓰는 시간까지 합산하세요. 남는 시간에 수학 풀이를 채점까지 마칠 수 있는지 살펴보세요.')}
def split(intent):
    stage=YEAR.match(intent)
    return (stage[1] if stage else '',YEAR.sub('',intent).replace('내신','').strip())
def focus(intent):
    grade,subject=split(intent)
    if subject in ('수학','영어'):return EXERCISES[grade][int(subject=='영어')]
    if subject=='국어·영어·수학':
        return {'고':'국어와 영어는 선택지의 근거를, 수학은 첫 식의 조건을 찾는 데 걸린 시간을 나눠 보세요.',
                '중':'국어 요약, 영어 영작, 수학 서술형 중 채점 기준이 빠진 답안을 골라 보세요.',
                '초':'국어는 한 문단의 중심 내용, 영어는 읽을 수 있는 한 문장, 수학은 그림으로 옮길 한 문제를 골라 보세요.'}.get(grade[:1],
                '국어는 글의 요지, 영어는 문장의 뜻, 수학은 식을 세운 이유를 한 줄씩 써 보세요.')
    return GROUPS[grade[:1]][int(subject=='영어·수학')]

# Prefer an exercise tied to a topic the author actually discusses on this page.
SPECIFIC={
 '수학':[
 ('부호','부호가 달라진 줄에서 괄호를 풀기 전후에 같은 수를 대입하고 두 값이 맞는지 살펴보세요.'),
 ('인수분해','인수분해한 식을 다시 전개해 처음 식과 계수가 달라진 곳을 찾아보세요.'),
 ('수열','수열의 처음 세 항을 직접 쓰고, 항 사이의 규칙이 식과 일치하는지 확인하세요.'),
 ('그래프','그래프에서 읽은 한 점의 좌표를 식에 넣고 두 표현이 같은 값을 주는지 확인하세요.'),
 ('방정식','구한 값을 원래 식에 대입한 뒤 문제에서 요구한 범위에도 맞는지 확인하세요.'),
 ('서술형','서술형에서 생략한 한 줄을 다시 쓰고 어느 조건을 이용했는지 표시하세요.'),
 ('도형','그림에 주어진 조건을 표시한 뒤 표시되지 않은 길이나 각을 어떻게 구했는지 말해 보세요.'),
 ('분수','분수의 크기를 그림으로 예상한 뒤 계산한 값과 비교하세요.'),
 ('소수의','반올림하기 전과 후의 수를 적고 문제에서 요구한 자리까지 답했는지 확인하세요.'),
 ('문장제','문장제에서 구하려는 수를 빈칸으로 두고 조건을 하나씩 식에 옮겨 보세요.'),
 ('검산','계산한 답을 원래 문제에 넣고 직접 검산해 발견한 차이를 표시하세요.')],
 '영어':[
 ('시제','문장에서 시간을 나타내는 말을 바꾸고 함께 고쳐야 하는 동사에 밑줄을 그어 보세요.'),
 ('어순','본문의 낱말을 흩어 놓고 문장을 다시 만든 뒤 원문과 어순을 비교하세요.'),
 ('빈칸','빈칸 앞뒤 문장을 읽고 선택지 하나를 제외할 수 있는 단서를 적어 보세요.'),
 ('서술형','영어 서술형 답에서 필수 단어와 문장의 어순을 따로 점검하세요.'),
 ('문장 구조','문장의 뼈대만 남겨 읽고 수식어를 하나씩 붙이면서 의미가 어떻게 달라지는지 설명하세요.'),
 ('독해','글에서 정답을 지지하는 문장을 찾고 그 문장과 선택지에 다르게 쓰인 표현을 연결하세요.'),
 ('어휘','같은 단어가 들어간 문장을 두 개 고르고 뜻이 문맥에 따라 어떻게 달라지는지 말해 보세요.'),
 ('소리','문장을 듣고 따라 한 뒤 소리 없이 읽다가 멈추는 낱말을 표시하세요.')]}

# Use a study task specific to this site when the page has no more precise heading.
PRACTICE = {
    '초5': ('어제 비교한 분수의 수를 바꿔 보고 그림 없이 크기를 판단할 수 있는지 확인하세요.', '지난번에 읽은 대화에서 한 낱말을 가리고 앞뒤 문장만으로 떠올려 보세요.'),
    '초6': ('여러 단계가 필요한 문제를 다음 날 다시 읽고 맨 먼저 구할 값만 적어 보세요.', '어제 읽은 글에서 기억나는 한 문장을 쓰고 원문과 어순을 비교해 보세요.'),
    '초등': ('어제 틀린 문제에서 수만 바꾸고 오늘은 그림 없이 식을 쓸 수 있는지 확인하세요.', '전에 읽은 짧은 대화를 다시 듣고 기억나는 표현으로 답해 보세요.'),
    '중1': ('전날 적은 식을 가리고 문장에 주어진 수와 미지수의 관계를 다시 표현해 보세요.', '지난 시간에 만든 의문문을 보지 않고 다시 쓴 뒤 단어 순서를 비교하세요.'),
    '중2': ('며칠 전에 푼 방정식의 풀이를 덮고 답을 대입해 검산하는 단계까지 다시 해 보세요.', '복습할 문장에서 시간 표현을 바꾸고 며칠 뒤에도 동사를 알맞게 고치는지 확인하세요.'),
    '중3': ('지난주에 고쳐 푼 문제를 새 종이에 풀고 당시 생략했던 근거까지 적어 보세요.', '지난주 지문의 연결어를 가리고 앞뒤 관계를 추론한 뒤 원문과 대조하세요.'),
    '중등': ('지난번 서술형 답안을 보지 않고 식마다 근거를 적은 뒤 빠진 단계를 대조하세요.', '본문을 처음 읽은 날과 다시 읽은 날에 각각 해석을 멈춘 문장에 표시하세요.'),
    '고1': ('지난번 서술형 문제에서 첫 식을 가리고 그 식이 성립하는 조건을 다시 적어 보세요.', '어제 판단한 오답 선택지를 다시 읽고 본문에서 제외 근거를 찾아보세요.'),
    '고2': ('전에 풀었던 선택과목 문제를 다시 풀기 전 공식이 적용되는 조건부터 떠올려 보세요.', '시간을 두고 같은 글을 읽은 뒤 첫 독해에서 놓친 문장 사이의 관계를 설명해 보세요.'),
    '고등': ('모의고사에서 해설을 보며 고친 문항을 며칠 뒤 빈 종이에 다시 풀고 혼자 쓴 첫 식을 비교하세요.', '모의고사 해설을 덮고 다음 날 가장 헷갈렸던 두 선택지의 차이를 설명해 보세요.'),
}
def detail(raw,intent):
    grade,subject=split(intent)
    if subject not in SPECIFIC:return focus(intent)
    titles=re.findall(r'<(?:title|h[23])\b[^>]*>([^<]{3,97})</(?:title|h[23])>',raw)
    for topic in titles:
        for word,exercise in SPECIFIC[subject]:
            if word in topic and not (grade.startswith('초') and word in ('부호','인수분해','수열','방정식','그래프','독해','서술형')):return exercise
    if grade in PRACTICE:return PRACTICE[grade][int(subject=='영어')]
    return focus(intent)


class Choices:
    def __init__(self,paths):
        self.meta=json.loads((HERE/'inquiry-topics.json').read_text('utf8'))
        self.site=json.loads((HERE/'local_facts.json').read_text('utf8'))['site']
        self.routes=self.meta['routes']
        self.by_area=defaultdict(list)
        for p,(key,n) in self.routes.items():
            assert p in paths and p.startswith('/') and '..' not in p.split('/')
            area,branch,hub=self.meta['areas'][key]
            assert (hub in paths and hub!=p) or (self.site==9 and not hub)
            intent=self.meta['topics'][n][-1]
            grade,subject=split(intent)
            self.by_area[key].append((p,role(self.site,p),intent,grade,subject))
    def theme(self,k):
        return CONTEXT[k] if k>=3 else THEMES[self.site][k]
    def links(self,p,key,kind,intent,name,hub,existing):
        grade,subject=split(intent)
        best=[]
        for dst,r,topic,g,s in self.by_area[key]:
            if dst==p or dst in existing:continue
            if grade and g and grade[0]!=g[0]:continue
            if len(grade)==2 and len(g)==2 and grade[1].isdigit() and g[1].isdigit() and grade!=g:continue
            branch=dst.startswith('/지점안내/')
            same=subject==s
            if subject and s and not same and not set(subject.split('·')).intersection(s.split('·')):continue
            if not s and not g and (subject or grade):continue
            if grade and not g and not same and not (s and '·'in s):continue
            # Prioritise the same subject and a complementary purpose.
            score=(16 if grade==g and grade else 8 if g and grade else 3 if not grade and not g else 0)
            score+=15 if same and s else 5 if s in ('수학','영어') else 1
            if kind!=r:score+=6
            if branch and kind!=0:score+=5
            if intent==topic and r==kind:continue
            if r>=3 and not same:score-=7
            purpose=self.theme(r)[0]
            label=((topic+' ') if topic else '')+purpose
            if branch and r==0 and g and g[-1].isdigit():label=topic+' 수강 안내'
            best.append((-score,dst,label.strip(),s,g,r))
        selected=[]
        for _,dst,label,s,g,r in sorted(best):
            if any(t[1]==label for t in selected):continue
            if grade==g and '·'in subject and s in ('수학','영어') and not any(x[2]==s and x[3]==g for x in selected):
                selected.append((dst,label,s,g))
            elif not selected or (not grade and not subject and len(selected)<2 and s and selected[0][2]!=s):
                selected.append((dst,label,s,g))
            if len(selected)>=2:break
        links=[(a,b)for a,b,_,_ in selected]
        if hub and hub not in existing:
            links.append((hub,name+(' 선생님 안내' if self.meta['teacher']else ' 지점 안내')))
        if not hub and self.site==9:
            for dst,_,_,_,_ in self.by_area[key]:
                if '/전국학원/와와학습코칭센터/' in dst and dst!=p and all(x[0]!=dst for x in links):
                    links.append((dst,self.meta['areas'][key][0]+' 센터 안내'))
        assert links,p
        return links
    def revise(self,raw,p):
        if p not in self.routes:return raw
        key,n=self.routes[p]
        area,name,hub=self.meta['areas'][key]
        q,ans,note,sms,intent=self.meta['topics'][n]
        grade,subject=split(intent)
        kind=role(self.site,p)
        label,tip=self.theme(kind)
        assert 'data-local-choice=' not in raw
        m=ADV.search(raw)
        assert m and raw.count('data-study-advice=')==1,p
        aside=m[1]
        title=label+'에 필요한 자료' if kind in (0,1,2) else label
        # This is an example, not a report of an actual class or an exam.
        school=re.match(r'([가-힣0-9·A-Za-z]{2,20}) 재학생이라면',ans)
        prefix=''
        if grade and school and school[1].endswith(grade[0]) and school[1] in aside and '오현초호매실중' not in school[1]:
            prefix=school[1]+' 재학생이라면 '
        grade_scope=re.search(re.escape(name)+r' (?:안내 학년|학년표에 기재된 범위) · ([^<>.]{2,66})\.',aside)
        work=detail(raw,intent)
        first=FIRST.search(raw)
        assert first and first.end()<=m.start(),p
        lead=first[0]
        replaced=False
        for sentence in FORMER:
            if sentence in lead:
                lead=lead.replace(sentence,prefix+work,1);replaced=True
                break
        text=tip if replaced else prefix+work+' '+tip
        # Replace only the exercise, not the separately reviewed grade/exception note or actions.
        def change(pattern,value,s):
            new,n=re.subn(pattern,lambda x:x[1]+escape(value)+x[2],s,count=1,flags=re.S)
            assert n==1,p
            return new
        revised=change(r'(<h2 id="advice-heading"[^>]*>).*?(</h2>)',title,aside)
        revised=change(r'(<p itemprop="text"[^>]*>).*?(</p>)',text,revised)
        existing={unquote(unescape(v))for v in re.findall(r'href="([^"<>]+)"',lead)}
        choices=self.links(p,key,kind,intent,name,hub,existing)
        scope=''
        if grade and grade_scope and grade_scope[1] not in lead and re.fullmatch(r'[국어영수학1-6~· /초중고,]+',grade_scope[1]):
            scope='학년표 기준 · '+grade_scope[1]
        if not scope:scope=label
        anchors=' '.join('<a href="'+escape(dst)+'" style="display:inline-block;padding:8px 0;font:inherit;color:inherit;text-decoration:underline;text-underline-offset:3px;white-space:normal">'+escape(t)+' →</a>'for dst,t in choices)
        bar='<div data-local-choice="'+escape(key)+'" style="display:flex;flex-wrap:wrap;gap:0 16px;align-items:center;margin:8px 0 12px;max-width:100%;font-size:15px;line-height:1.55;font-weight:600;word-break:keep-all;overflow-wrap:anywhere"><span style="font-weight:700">'+escape(scope)+'</span> '+anchors+'</div>'
        page=raw[:first.start()]+lead+bar+raw[first.end():m.start()]+revised+raw[m.end():]
        assert len(page.encode('utf8'))<25*1024**2 and page.count('data-local-choice=')==1
        return page

def publish(output):
    from local_facts import dates
    xml=output/'sitemap.xml'
    raw=xml.read_bytes().decode('utf8')
    urls=[x.text for x in ET.fromstring(raw).findall('{*}url/{*}loc')]
    guide=Choices({unquote(urlsplit(u).path)for u in urls})
    changed=set()
    for path in sorted(guide.routes):
        dest=output/path.lstrip('/')/'index.html'
        src=dest.read_bytes().decode('utf8')
        page=guide.revise(src,path)
        dest.write_bytes(page.encode('utf8'))
        changed.add(path)
    for sub in [xml,*sorted((output/'sitemaps').glob('*.xml'))]:
        old=sub.read_bytes().decode('utf8')
        new=dates(old,changed,'2026-12-27')
        assert re.findall('<loc>[^<]*</loc>',old)==re.findall('<loc>[^<]*</loc>',new)
        if old!=new:sub.write_bytes(new.encode('utf8'))
    print('Checked local lesson choices',len(changed))
