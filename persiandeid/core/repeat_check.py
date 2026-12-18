"""Count removed values that also appear in the draft. Never log document content."""
from collections import deque
import re
from persiandeid.core.patterns import DIGITS

IGNORABLE=re.compile(r'[\u061c\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]')
def norm(s):
    value=IGNORABLE.sub('',s.translate(DIGITS)).casefold()
    value=re.sub(r'(?<=\d)[ \t.\-‐‑–—−]+(?=\d)','',value)
    return ' '.join(value.split())
def repeated_count(source,hits,draft):
    values={norm(source[h.a:h.b]) for h in hits}
    values.discard('')
    if not values or not draft:return 0
    text=norm(draft)
    if len(values)<80 or max(map(len,values))>2048:
        # Pool only short patterns in the index. Long, manual selections are unusual.
        long={w for w in values if len(w)>2048 or len(values)<80}
        n=sum(word in text for word in long)
        values-=long
        if not values:return n
    else:n=0
    # Aho-Corasick with a reverse pass over visited failure links.
    trie=[{}];fallback=[0];terminals=[]
    for word in values:
        cur=0
        for c in word:
            if c not in trie[cur]:
                trie[cur][c]=len(trie);trie.append({});fallback.append(0)
            cur=trie[cur][c]
        terminals.append(cur)
    q=deque(trie[0].values());order=[]
    while q:
        node=q.popleft();order.append(node)
        for c,child in trie[node].items():
            f=fallback[node]
            while f and c not in trie[f]:f=fallback[f]
            fallback[child]=trie[f].get(c,0)
            q.append(child)
    seen=bytearray(len(trie));state=0
    for c in text:
        while state and c not in trie[state]:state=fallback[state]
        state=trie[state].get(c,0);seen[state]=1
    for node in reversed(order):
        if seen[node]:seen[fallback[node]]=1
    return n+sum(seen[node] for node in terminals)


# For text, a substring of another word is not a repeated identity. Keep
# numeric and non-text checks separate. Return offsets only for the local UI.
_WORD=re.compile(r'[\w\u064b-\u065f]+(?:[\u200c\u200d][\w\u064b-\u065f]+)*')
_MARKS=re.compile(r'[\u0640\u064b-\u065f\u200b-\u200f\ufeff]+')
def _key(word):
    return _MARKS.sub('',word.translate(DIGITS).casefold())

def word_repeats(source, hits, draft):
    """Compare whole words in a line. Keep original offsets and respect joined compounds."""
    from collections import deque
    targets={}
    other=[]
    max_length=0
    for hit in hits:
        value=source[hit.a:hit.b]
        if (hit.field not in ('person','org','project','address','manual') or len(value)>256
                or not any(c.isalpha() for c in value)):
            other.append(hit)
            continue
        key=''.join(_key(m[0]) for m in _WORD.finditer(value))
        if not key:
            other.append(hit)
            continue
        targets[key]=hit.field
        max_length=max(max_length,len(key))
    if not targets:
        return repeated_count(source,other,draft),[]
    # Walk whole-token suffixes, bounded by the longest stored phrase.
    found=set()
    spans=[]
    window=deque()
    length=0
    last=0
    for m in _WORD.finditer(draft):
        if not window or not re.fullmatch(r'[ \t\u200b-\u200f،,.-]*',draft[last:m.start()]):
            window.clear()
            length=0
        word=_key(m[0])
        last=m.end()
        if not word:continue
        window.append((word,m.start()))
        length+=len(word)
        while length>max_length:
            length-=len(window.popleft()[0])
        fragment=''
        for token,start in reversed(window):
            fragment=token+fragment
            if fragment in targets:
                found.add(fragment)
                if len(spans)<20000:spans.append([start,m.end(),targets[fragment]])
    return len(found)+repeated_count(source,other,draft),spans


def merge_marks(primary, repeats):
    """Show overlapping highlights only once, without changing detection metrics."""
    merged=[]
    for a,b,k in sorted(primary+repeats,key=lambda x:(x[0],-x[1])):
        if merged and a<merged[-1][1]:
            merged[-1][1]=max(b,merged[-1][1])
        else:merged.append([a,b,k])
    return merged
