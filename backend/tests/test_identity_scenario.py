from copy import deepcopy

import pytest

from app.research.identity_scenario import conditional_coi


def fixture():
    graphs = {'s':{'s':['ANC-1',None],'ANC-1':[None,None]},
              'd':{'d':['ANC-1',None],'ANC-1':[None,None]}}
    slots = {h:{'S':{'Ancestor_ID':'ANC-1','Ancestor_Name':'Common sire'}} for h in graphs}
    refs = {h:{'Status':'PROVISIONAL_4GEN'} for h in graphs}
    return graphs, slots, refs, {'ANC-1':[{'Issue':'pending'}]}


def test_half_siblings_and_no_mutation():
    args = fixture(); before=deepcopy(args)
    row=conditional_coi('s','d',*args)
    assert row['coi']==pytest.approx(.125)
    assert row['tabular']==pytest.approx(.125)
    assert row['additive']==pytest.approx(.25)
    assert row['review_ids']==['ANC-1']
    assert row['status']=='CONDITIONAL_UNVERIFIED_IDENTITY_SCENARIO'
    assert args==before


def test_parent_role_conflict():
    args=fixture(); args[0]['d']['d']=[None,'ANC-1']
    assert conditional_coi('s','d',*args)['status']=='WITHHELD'


def test_name_conflict():
    args=fixture(); args[1]['d']['S']['Ancestor_Name']='Different'
    assert conditional_coi('s','d',*args)['status']=='WITHHELD'


def test_parent_conflict():
    args=fixture()
    for root,uid in [('s','ANC-2'),('d','ANC-3')]:
        args[0][root]['ANC-1']=[uid,None]; args[0][root][uid]=[None,None]
    assert conditional_coi('s','d',*args)['status']=='WITHHELD'


def test_no_shared_never_reports_zero():
    args=fixture(); args[0]['d']={'d':['ANC-2',None],'ANC-2':[None,None]}
    row=conditional_coi('s','d',*args)
    assert row['status']=='WITHHELD' and 'coi' not in row


@pytest.mark.parametrize('status',['BLOCKED_PARENT_OR_DUPLICATE','CERT_LOCAL_IDENTITY_SCENARIO'])
def test_excluded_roots(status):
    args=fixture(); args[2]['s']['Status']=status
    assert conditional_coi('s','d',*args)['status']=='WITHHELD'


def test_nonstandard_shared_id():
    args=fixture()
    for root in ('s','d'):
        args[0][root]={root:['CERT-1',None],'CERT-1':[None,None]}
    assert conditional_coi('s','d',*args)['status']=='WITHHELD'


def test_cycle():
    args=fixture(); args[0]['s']['ANC-1']=['s',None]
    assert conditional_coi('s','d',*args)['status']=='WITHHELD'
