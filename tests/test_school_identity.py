"""Synthetic signatures only. No school credentials or signing material."""
from datetime import datetime, timezone
import json

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from integration_api import create_app
from integration_service import IntegrationService
from mateat.config import Settings
from tests.test_integration import recipes,Model


@pytest.fixture
def school(tmp_path):
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    public=json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    public.update(kid='fixture-key',use='sig',alg='RS256')
    config=Settings(auth_mode='miwork_jwt',jwt_cookie_name='fixture_identity',jwt_issuer='https://school.invalid',
                    jwt_audience='mateat-fixture',jwt_public_jwk=json.dumps(public),public_origin='https://mateat.invalid',
                    hub_origin='https://school.invalid',state_db=tmp_path/'state.db',review_registry_path=tmp_path/'reviews.db')
    service=IntegrationService(config,loader=recipes,model=Model())
    client=TestClient(create_app(config,service=service))
    now=int(datetime.now(timezone.utc).timestamp())
    claims=dict(iss='https://school.invalid',aud='mateat-fixture',sub='school-alice',jti='test-only',iat=now-1,nbf=now-1,exp=now+300,roles=['reviewer'])
    def sign(**changes): return jwt.encode({**claims,**changes},key,algorithm='RS256',headers={'kid':'fixture-key'})
    return client,sign,service


def test_school_cookie_owner_csrf_and_roles(school):
    client,sign,svc=school
    assert client.get('/api/session').status_code==401
    client.cookies.set('fixture_identity',sign())
    snapshot=client.get('/api/session').json()
    assert snapshot['session']['user_id']=='school-alice'
    assert client.post('/api/reset',json={'request_id':'new'}).status_code==403
    client.headers.update({'X-MATEAT-Request':'1','Origin':'https://mateat.invalid'})
    assert client.post('/api/reset',json={'request_id':'new'}).status_code==200
    client.headers['Origin']='https://attacker.invalid'
    assert client.post('/api/reset',json={'request_id':'bad'}).status_code==403
    client.headers['Origin']='https://mateat.invalid'
    recipe=svc.repository.get_recipe('R010')
    assert client.post('/api/reviews',json={'request_id':'role','packet':{'recipe':recipe,'source_review':None}}).status_code==403
    assert "frame-ancestors https://school.invalid" in client.get('/').headers['content-security-policy']
    assert client.post('/_vibehub/access/callback').status_code==404


@pytest.mark.parametrize('claims',[{'aud':'other-app'},{'iss':'https://elsewhere.invalid'},{'exp':1},{'nbf':9999999999},{'sub':' '},{'jti':''}])
def test_invalid_school_identity_rejected(school,claims):
    client,sign,_=school
    client.cookies.set('fixture_identity',sign(**claims))
    assert client.get('/api/session').status_code==401
