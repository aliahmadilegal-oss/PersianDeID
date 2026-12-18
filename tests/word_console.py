"""Plain console for PersianDeID_Word_Score.cmd. No private filename in the console output."""
from pathlib import Path
import sys, os, json
from word_score import read_marked, score, HERE
sys.path.insert(0,str(HERE.parent))

def display(name, row):
    print(f"{name:<22} {row['whole_target_words_removed']:>7} {row['target_words_not_fully_removed']:>7} {row['other_words_touched']:>8} {row['review_spans']:>9}")
def main():
    arg=os.environ.get('PERSIANDEID_WORD_LABELS')
    if arg:
        path=Path(arg)
        if path.suffix.lower() not in ('.txt','.json'):raise ValueError()
        items=list(read_marked(path))
        if not any('[[' in item for item in items):
            raise ValueError()
        print('LOCAL MARKED TEXTS | Compare against the labels only')
        result=score(items)
    else:
        print('SYNTHETIC CHECK | No documents from your archive are read')
        result=score(read_marked(HERE/'word_final.txt'))
        data=json.loads((HERE/'expected.json').read_bytes())
        if result!=data['words']:raise ValueError()
    r=result['automatic_only']
    print('Examples',r['samples'],'  Target words',r['target_words'],' Other words',r['other_words'])
    print('                       Correct  Missed    Extra   Reviews')
    display('0.11.0 RC4 auto',r)
    display('RC4 accept reviews',result['accept_all_text_reviews'])
    print('Extra = non-target words touched. Reviews = proposed spans.')
    print('Accept reviews is a simulation. Check all proposed spans individually.')
if __name__=='__main__':
    try:main()
    except Exception:
        print('Check the input format and program version. Read docs/BENCHMARK.md.')
        sys.exit(1)
