from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app
from app.agents.tools.claims import get_claim_case

def account(client, label):
    response=client.post('/api/v1/auth/register',json={'display_name':label,'email':f'{label.lower()}-{uuid4().hex[:8]}@example.com','password':'Correct Horse Battery 12'})
    assert response.status_code==201
    return response.json()['csrf_token']

def test_auth_session_rotation_csrf_and_logout():
    client=TestClient(app); csrf=account(client,'Auth User')
    assert client.get('/api/v1/auth/me').status_code==200
    assert client.post('/api/v1/auth/logout').status_code==403
    assert client.post('/api/v1/auth/logout',headers={'X-CSRF-Token':csrf}).status_code==200
    assert client.get('/api/v1/auth/me').status_code==401

def test_cross_user_claim_isolation():
    alice=TestClient(app); account(alice,'Alice')
    claim=alice.post('/api/v1/claims',json={'title':'Private case'}).json()
    bob=TestClient(app); account(bob,'Bob')
    assert bob.get(f"/api/v1/claims/{claim['claim_id']}").status_code==403
    assert alice.get(f"/api/v1/claims/{claim['claim_id']}").status_code==200

def test_password_change_and_preferences():
    client=TestClient(app); csrf=account(client,'Settings User')
    assert client.patch('/api/v1/auth/preferences',headers={'X-CSRF-Token':csrf},json={'theme_preference':'dark','preferred_language':'te'}).status_code==200
    assert client.get('/api/v1/auth/me').json()['user']['theme_preference']=='dark'
    response=client.post('/api/v1/auth/change-password',headers={'X-CSRF-Token':csrf},json={'current_password':'Correct Horse Battery 12','new_password':'A Different Secure 12'})
    assert response.status_code==200
    assert client.post('/api/v1/auth/login',json={'email':'settings user@example.com','password':'A Different Secure 12'}).status_code in {401,422}

def test_cross_user_conversation_isolation():
    alice=TestClient(app); account(alice,'Conversation Alice')
    created=alice.post('/api/v1/ai/conversations',json={'title':'Private chat','context':{'language':'en'}})
    assert created.status_code==200
    conversation_id=created.json()['conversation_id']
    bob=TestClient(app); account(bob,'Conversation Bob')
    assert bob.get(f'/api/v1/ai/conversations/{conversation_id}').status_code==403
    assert alice.get(f'/api/v1/ai/conversations/{conversation_id}').status_code==200

def test_unscoped_agent_tool_rejects_private_claim():
    alice=TestClient(app); account(alice,'Agent Alice')
    claim=alice.post('/api/v1/claims',json={'title':'Agent-private'}).json()['claim_id']
    try:
        get_claim_case(claim)
        assert False, 'private claim was exposed to an unscoped agent tool'
    except ValueError as exc:
        assert 'authenticated agent context' in str(exc)
