"""Explicit hypothetical identity matching; never an approved identity map."""
import re
import unicodedata
from collections import defaultdict

from app.research.science import coefficient
from app.services.pedigree import _check_graph

ASSUMPTION = (
    'Research scenario only: equal repeated ANC workbook IDs with matching names '
    'are assumed identical for this pair; every other identity is kept distinct. '
    'Compatible recorded parent links from both four-generation trees are combined; '
    'unrecorded founders are assumed unrelated and non-inbred. '
    'Neither these identities nor the coefficient are registry verified. '
    'Unmatched aliases, missing ancestry and incorrect IDs may change the result.'
)


def conditional_coi(sire, dam, graphs, slots, reference, reviews, documentary_keys=None, root_links=None):
    def withheld(reason):
        return {'status': 'WITHHELD', 'reason': reason, 'assumptions': ASSUMPTION}

    if sire == dam or any(reference.get(h, {}).get('Status') not in {
        'PROVISIONAL_4GEN', 'PARTIAL_PEDIGREE_UNRELATED_MISSING_FOUNDERS'
    } for h in (sire, dam)):
        return withheld('Blocked, special local certificate, or unsupported pedigree status.')
    a, b = graphs[sire], graphs[dam]
    for root, graph in ((sire,a),(dam,b)):
        if _check_graph(root,graph):
            return withheld('Invalid local pedigree.')
    shared = set(a) & set(b)
    if not shared and not root_links:
        return withheld('No repeated workbook ancestor IDs; no conditional match established.')
    if any(not re.fullmatch(r'ANC-\d+', x) and not (
            documentary_keys and x in documentary_keys and re.fullmatch(r'ANC-\d+@[12]', x)) for x in shared):
        return withheld('A repeated identity is not an ordinary ancestor ID.')

    def normalize(value):
        return ' '.join(unicodedata.normalize('NFKC', str(value or '')).casefold().split())

    for uid in shared:
        names = []
        for root in (sire, dam):
            matched = [r for r in slots[root].values() if r.get('Ancestor_ID') == uid]
            if not matched:
                return withheld('Repeated ID has no recorded occurrence in one tree.')
            names.extend(normalize(r.get('Ancestor_Name')) for r in matched)
        if not all(names) or len(set(names)) != 1:
            return withheld('Conflicting or missing names for repeated ID '+uid+'.')
    # Namespace unmatched nodes, including both roots. Never mutate source graphs.
    def key(root, uid):
        if root_links and uid==root and root in root_links:
            return documentary_keys[root_links[root]]
        if documentary_keys and uid in documentary_keys:
            return documentary_keys[uid]
        return ('shared:'+uid if uid in shared else root+':'+uid) if uid is not None else None

    merged = {}
    roles = defaultdict(set)
    for root, graph in ((sire,a),(dam,b)):
        for node, parents in graph.items():
            target = key(root,node)
            pair = merged.setdefault(target,[None,None])
            for side, parent in enumerate(parents):
                if parent is None:
                    continue
                p = key(root,parent)
                roles[p].add(side)
                if pair[side] is not None and pair[side] != p:
                    return withheld('Conflicting parent links under proposed identity '+node+'.')
                pair[side] = p
    if any(len(r)>1 for r in roles.values()):
        return withheld('Parent-role conflict under proposed identities.')
    root = '__hypothetical_offspring__'
    merged[root] = [key(sire,sire),key(dam,dam)]
    if _check_graph(root,merged):
        return withheld('Proposed identity merge produces an invalid pedigree.')
    try:
        result = coefficient(root,merged)
    except (ValueError, OverflowError, RecursionError) as exc:
        return withheld('Independent calculation could not be validated: '+str(exc))
    f = result['coi']
    if not 0 <= f <= 1:
        return withheld('Coefficient outside valid range.')
    return {'status':'CONDITIONAL_UNVERIFIED_IDENTITY_SCENARIO', 'coi':f,
            'tabular':result['tabular'], 'kinship':f, 'additive':2*f,
            'matched_ids':sorted(shared | set((root_links or {}).values())), 'review_ids':sorted(x for x in shared if reviews.get(x)),
            'paths':result['paths'], 'path_count':len(result['paths']), 'assumptions':ASSUMPTION}
