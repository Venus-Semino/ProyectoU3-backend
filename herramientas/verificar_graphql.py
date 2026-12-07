import sys,json
from pathlib import Path
import httpx
sys.path.insert(0,str(Path.cwd()))
from tests.test_visible import SERIES,CREATE,transaction_input
phase=sys.argv[1]
base='http://127.0.0.1:8000'
def run(token,query,variables):
    headers={} if token is None else {'Authorization':f'Bearer {token}'}
    r=httpx.post(base+'/graphql',headers=headers,json={'query':query,'variables':variables})
    r.raise_for_status()
    return r.json()
def series(token,account='account-a-bank',start='2026-11-01'):
    return run(token,SERIES,{'accountId':account,'fromDate':start,'toDate':'2026-11-07'})
report={
 'banco':series('admin-empresa-a'),
 'banco_parcial':series('admin-empresa-a',start='2026-11-04'),
 'caja':series('admin-empresa-a','account-a-cash'),
 'ahorro':series('admin-empresa-a','account-a-savings'),
 'propietaria_b':series('admin-empresa-b','account-b-private'),
 'consulta_ajena':series('admin-empresa-a','account-b-private'),
 'cuenta_cerrada':series('admin-empresa-a','account-a-closed'),
 'sin_permisos':series('sin-lectura-empresa-a'),
 'token_invalido':series('invalido'),
 'token_ausente':series(None),
}
input=transaction_input(key=f'evidencia-{phase}',amount='100.0')
report['primer_envio']=run('admin-empresa-a',CREATE,{'input':input})
report['reintento_equivalente']=run('admin-empresa-a',CREATE,{'input':dict(input,amount='100.00')})
report['conflicto']=run('admin-empresa-a',CREATE,{'input':dict(input,amount='101.00')})
report['consulta_sin_escritura']=run('consulta-empresa-a',CREATE,{'input':dict(input,idempotencyKey='consulta')})
report['mutacion_ajena']=run('admin-empresa-a',CREATE,{'input':dict(input,accountId='account-b-private',idempotencyKey='ajena')})
if phase=='final':
    assert report['banco']['data']['accountFinancialSeries']['closingBalance']=='1450.00'
    for key in ['consulta_ajena','cuenta_cerrada','mutacion_ajena']:
        assert report[key]['errors'][0]['message']=='Cuenta no disponible'
    for key in ['sin_permisos','consulta_sin_escritura']:
        assert report[key]['errors'][0]['message']=='Permiso insuficiente'
    for key in ['token_invalido','token_ausente']:
        assert report[key]['errors'][0]['message']=='No autorizado'
    assert report['primer_envio']['data']['createTransaction']['id']==report['reintento_equivalente']['data']['createTransaction']['id']
    assert 'otros datos' in report['conflicto']['errors'][0]['message']
Path(f'evidencias/graphql-{phase}.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('GraphQL',phase,'registrado')
