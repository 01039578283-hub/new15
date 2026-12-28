"""Parent-facing worked examples and neighborhood shortcuts for existing HTML routes."""
import re
from collections import defaultdict
from html import escape, unescape
from pathlib import Path
from urllib.parse import unquote, urlsplit

# Keys identify the purpose of a page. Examples are home exercises, not course promises.
EXAMPLES = {
    '초5 수학': (
        '분수를 틀린 이유가 약분에 있을까요?',
        '6/8을 3/4로 바꿀 때 분자와 분모를 각각 무엇으로 나눴는지 적어 보세요. 같은 수로 나눈 까닭을 그림으로 보여 주면 값이 달라지는 실수를 찾기 쉽습니다.'),
    '초6 수학': (
        '소수점 위치를 잘못 찍었나요?',
        '3.6을 0.4로 나눈 답을 0.9라고 썼다면 0.4가 3.6 안에 몇 번 들어가는지 세어 보세요. 구한 몫에 0.4를 곱해 처음 수가 되는지도 확인합니다.'),
    '중1 수학': (
        '괄호를 풀고 부호가 달라졌나요?',
        '−2(x−3)을 전개한 식에 x 대신 0을 넣으세요. 원래 식의 값인 6과 다르면 괄호 속 두 항에 모두 −2를 곱했는지 살펴보세요.'),
    '중2 수학': (
        '그래프 두 개를 같은 기울기로 그렸나요?',
        '각 직선에서 두 점을 고르고 오른쪽으로 움직인 거리와 위아래로 변한 값을 적으세요. 가로 길이를 같게 맞춘 뒤 세로 변화량과 방향을 비교합니다.'),
    '중3 수학': (
        '제곱하면 맞는데 답이 하나 빠졌나요?',
        'x²=9의 해를 3만 적었다면 −3도 직접 제곱해 보세요. 방정식의 해를 묻는 문제와 √9의 값을 묻는 문제에서 답이 왜 다른지 구분합니다.'),
    '고1 수학': (
        '부등호 방향을 어느 줄에서 바꿨나요?',
        '−2x가 6보다 작다는 조건에서 양변을 −2로 나눈 줄에 표시하세요. x에 0과 −4를 넣어 원래 조건과 풀이의 범위가 서로 일치하는지 봅니다.'),
    '고2 수학': (
        '조건을 읽었는데 풀이에 쓰지 않았나요?',
        '문제의 조건에 번호를 붙이고 풀이에서 쓴 줄에 같은 번호를 적으세요. 짝이 없는 조건이 있다면 그 조건을 빼도 답이 같은지 따져 보세요.'),
    '초5 영어': (
        '자주 바뀌는 철자는 어느 부분인가요?',
        '틀린 낱말과 맞는 낱말을 위아래로 적고 다른 글자만 표시하세요. 단어를 덮고 소리 내어 읽은 뒤 그 낱말이 든 짧은 문장을 다시 써 보세요.'),
    '초6 영어': (
        '의문문에서 빠뜨린 말이 있나요?',
        '“She likes soccer.”를 질문으로 고쳐 보세요. “Does she like soccer?”와 비교하며 does의 위치와 like의 모양을 따로 점검합니다.'),
    '중1 영어': (
        '동사의 형태를 자주 틀리나요?',
        '틀린 문장에서 동사의 주어를 선으로 연결해 보세요. 같은 문장의 주어를 한 명과 여러 명으로 바꿔 쓰면서 동사가 어떻게 달라지는지 살펴봅니다.'),
    '중2 영어': (
        '어순 탓에 뜻이 달라졌나요?',
        '“I gave Mina a book.”에서 받은 사람과 받은 물건에 각각 표시하세요. “I gave a book to Mina.”로 바꾼 뒤 두 문장이 같은 상황인지 확인합니다.'),
    '중3 영어': (
        '서술형에서 꼭 필요한 단어를 빠뜨리나요?',
        '문제에서 반드시 써야 하는 표현과 요구하는 시제를 표시하세요. 답을 쓴 다음 조건마다 해당하는 낱말을 연결하고 남은 조건을 고쳐 씁니다.'),
    '고1 영어': (
        '지문에 있는 표현인데 왜 오답일까요?',
        '선택지와 본문에서 같은 단어를 먼저 가려 보세요. 누가 무엇을 했는지와 시점이 같은지 비교하면 일부 단어만 일치하는 보기를 가려낼 수 있습니다.'),
    '고2 영어': (
        '문장 삽입 위치를 두 곳에서 고민했나요?',
        '삽입할 문장 속 this나 these가 가리키는 말을 앞 문장에서 찾아보세요. 이어지는 문장도 읽고 주제가 자연스럽게 연결되는 위치를 고릅니다.'),
    '초등 수학': (
        '계산은 맞았는데 문장제 답이 틀렸다면?',
        '사과 14개를 한 봉지에 4개씩 담는 문제에서 가득 찬 봉지 수와 모두 담는 데 필요한 봉지 수를 따로 물어보세요. 나머지 2개를 어떻게 처리했는지 들어봅니다.'),
    '중등 수학': (
        '답을 보고 고친 문제가 다시 틀리는 이유는?',
        '틀린 줄을 가리고 바로 전 줄에서 다음에 쓸 규칙을 먼저 말해 보세요. 숫자를 바꾼 문제도 그 규칙으로 풀리는지 확인합니다.'),
    '고등 수학': (
        '풀이를 끝내고도 검산이 어려운가요?',
        '구한 값을 처음 식에 넣어 본 뒤 문제의 범위와 단위까지 점검하세요. 식은 만족하지만 처음 제시한 조건에 맞지 않는 값은 따로 표시합니다.'),
    '초등 영어': (
        '단어는 아는데 질문에 바로 답하지 못하나요?',
        '그림 한 장으로 색깔과 개수를 번갈아 물어보세요. 아이가 답을 고르기 전에 질문 속 color와 how many 중 어느 말을 들었는지 말해 보게 합니다.'),
    '중등 영어': (
        '본문 암기와 문장 이해를 어떻게 구별할까요?',
        '외운 문장의 인물이나 시간을 하나 바꿔 보세요. 달라진 뜻에 맞게 대명사와 동사를 직접 고칠 수 있는지 살펴봅니다.'),
    '고등 영어': (
        '긴 글을 읽다 흐름을 놓친다면?',
        '문단마다 앞 문장에 대한 예시인지 반론인지 한 단어로 적으세요. 틀린 보기와 같은 주장을 하는 문장이 실제로 있는지 원문에서 확인합니다.'),
    '수학': (
        '수학 오답은 어떻게 나눠서 가져갈까요?',
        '최근 오답을 읽기, 식 세우기, 계산, 답 확인 중 처음 막힌 단계에 따라 나눠 보세요. 가장 자주 표시한 단계의 문제 두 개에 풀이를 남겨 상담 때 보여 주세요.'),
    '영어': (
        '영어에서 무엇이 막히는지 어떻게 보여 줄까요?',
        '막힌 문장에 뜻을 모르는 단어는 동그라미로, 뜻은 알지만 연결하지 못한 부분은 밑줄로 표시하세요. 표시가 많은 쪽부터 어떤 연습이 필요한지 물어보세요.'),
}

TINT, INK = '#eaf3fa', '#164d7a'
CARD = re.compile(r'<a class="branch-center-card"[^>]*>.*?</a>', re.S)
HOME = [
    ('/과목별학원/' + level + '학생' + subject + '학원/', label + ' ' + subject)
    for level, label in [('초등', '초등'), ('중', '중등'), ('고등', '고등')]
    for subject in ('수학', '영어')
]


def _role(path, intent):
    return intent if intent in EXAMPLES else None


def _options(subjects):
    for subject in ('수학', '영어'):
        if subject in subjects:
            yield subject, subject + ' 공부법'


def _attach(raw, links):
    # Keep the original card clickable. The wrapper filters the card and
    # its sibling links together without nesting anchors or duplicating results.
    attr = re.search(r' data-branch-search="[^"]*"', raw)
    assert attr
    return ('<div' + attr[0] + ' style="min-width:0">' +
            raw[:attr.start()] + raw[attr.end():] + links + '</div>')


def _home(page, links):
    marker = '</section><!-- home-learning:hub:end -->'
    assert page.count(marker) == 1
    panel = ('<div style="margin:20px auto 0;max-width:1100px;padding:0 4px">'
             '<h3 style="font-size:18px;margin:0;color:#173753">학년과 과목을 고른 뒤 동네를 찾아보세요</h3>'
             + links + '</div>')
    return page.replace(marker, panel + marker)


def _path(tag):
    href = re.search(r'\bhref="([^"]+)"', tag)
    return unquote(urlsplit(unescape(href[1])).path) if href else None


def _links(pairs, label):
    items = ''.join(
        '<a data-study-route href="' + escape(path) + '" style="display:inline-flex;'
        'align-items:center;box-sizing:border-box;min-height:40px;padding:6px 10px;'
        'background:' + TINT + ';color:' + INK + ';border-radius:8px;font-size:14px;'
        'font-weight:600;line-height:1.45;word-break:keep-all;overflow-wrap:anywhere;'
        'text-underline-offset:3px;text-decoration:underline">' + escape(text) + '</a>'
        for path, text in pairs)
    if not items:
        return ''
    return ('<nav aria-label="' + escape(label) + '" data-study-routes '
            'style="display:flex;flex-wrap:wrap;align-items:center;gap:6px;'
            'margin:12px 0 0;padding:0;position:relative;min-width:0">' + items + '</nav>')


class LocalStudy:
    def __init__(self, info, grades):
        self.areas = info['areas']
        self.grades = grades
        self.questions = {}
        self.by_area = defaultdict(dict)
        self.centers = defaultdict(list)
        for key, (_, _, hub) in self.areas.items():
            self.centers[hub].append(key)
        for path, (key, index) in info['routes'].items():
            role = _role(path, info['topics'][index][-1])
            if role is None:  # Preserve an unfamiliar future route as authored.
                continue
            assert role not in self.by_area[key], (key, role)
            self.by_area[key][role] = path
            self.questions[path] = EXAMPLES[role]
        assert self.centers and self.questions

    def apply(self, path, page):
        if path not in self.questions:
            return page
        question, answer = self.questions[path]
        start = page.index('<h2 ', page.index('data-study-advice='))
        end = page.index('<section data-grade-source=', start)
        copy = page[start:end]
        for pattern, text in [(r'(<h2 [^>]+>)[^<]*(</h2>)', question),
                              (r'(<p itemprop="text"[^>]*>)[^<]*(</p>)', answer)]:
            copy, n = re.subn(pattern, lambda m: m[1] + escape(text) + m[2], copy)
            assert n == 1, path
        return page[:start] + copy + page[end:]

    def shortcuts(self, hub, urls):
        pairs = []
        for key in sorted(self.centers[hub]):
            area, branch, actual = self.areas[key]
            assert hub == actual
            subjects = {subject for subject, _, levels in self.grades.get(branch, []) if levels}
            for role, label in _options(subjects):
                target = self.by_area[key].get(role)
                if target:
                    assert target in urls and target in self.questions
                    pairs.append((target, area + ' ' + label))
        return _links(pairs, self.areas[self.centers[hub][0]][1] + ' 동네별 학습 자료')

    def region(self, page, region, urls):
        seen = set()
        def card(match):
            raw = match[0]
            hub = _path(raw)
            if hub not in self.centers:
                return raw
            assert hub.startswith(region) and hub not in seen, hub
            seen.add(hub)
            links = self.shortcuts(hub, urls)
            return _attach(raw, links) if links else raw
        assert 'data-study-routes' not in page
        result = CARD.sub(card, page)
        assert seen == {hub for hub in self.centers if hub.startswith(region)}, region
        return result

    def directories(self, output, urls):
        changed = set()
        regions = {hub.rstrip('/').rsplit('/', 1)[0] + '/' for hub in self.centers}
        for path in sorted(regions | ({'/'} if HOME else set())):
            assert path in urls and path.startswith('/') and '..' not in path.split('/')
            file = output / path.lstrip('/') / 'index.html'
            page = file.read_bytes().decode('utf8')
            if path == '/':
                assert all(dest in urls for dest, _ in HOME)
                updated = _home(page, _links(HOME, '학년·과목별 동네 찾기'))
            else:
                updated = self.region(page, path, urls)
            if updated != page:
                file.write_bytes(updated.encode('utf8'))
                changed.add(path)
        return changed
