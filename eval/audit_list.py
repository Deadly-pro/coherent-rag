import json, sys
sys.path.insert(0,'src')
g=[json.loads(l) for l in open('eval/golden_real.jsonl')]
d=json.load(open('results/v12.json'))['arms']; raw={r['id']:r for r in json.load(open('results/audit_raw.json'))}
arms=['workhorse','mid','oracle','tiered']
for i,x in enumerate(g):
    ok=[d[a]['per_item'][i]['correct'] for a in arms]
    hit=all(c in raw[x['id']]['ctx'] for c in x['gold_chunk_ids']) if not x['unanswerable'] else None
    ans_unans = x['unanswerable'] and any(ok[j]==0 for j in range(4))
    if len(set(ok))>1 or sum(ok)==0 or ans_unans:
        print(f"## {x['id']} {x['kind']} hit={hit} ok={dict(zip(arms,ok))}\n Q: {x['question'][:170]}\n gold: {x['answer']}")
        for a in ['workhorse','oracle']: print(f"  {a[:4]}: {d[a]['per_item'][i]['answer'][:150]!r}")
