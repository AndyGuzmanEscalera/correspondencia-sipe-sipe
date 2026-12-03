from datetime import datetime, timedelta, timezone
from uuid import UUID

from app.core.security import decode_access_token, hash_password
from app.modules.auth.models import AuthSession
from app.modules.auth.service import revoke_user_sessions
from app.modules.identity.user import User


def test_browser_slots_isolate_cookies_rotation_and_revocation(client, db):
    user = User(username='slot-fixture', password_hash=hash_password('slot-test-only-password'), is_active=True)
    db.add(user)
    db.commit()

    first, second, fresh = (f'/auth/tab/{char * 32}' for char in 'abc')
    credentials = {'username': user.username, 'password': 'slot-test-only-password'}

    def sign_in(scope):
        response = client.post(scope + '/login', json=credentials)
        assert response.status_code == 200, response.text
        cookie = response.headers['set-cookie']
        assert 'HttpOnly' in cookie and f'Path={scope}' in cookie
        assert 'refresh_token' not in response.json()
        return response.json()['access_token']

    def status(token):
        return client.get('/auth/me', headers={'Authorization': f'Bearer {token}'}).status_code

    first_token = sign_in(first)
    second_token = sign_in(second)
    assert decode_access_token(first_token)['sid'] != decode_access_token(second_token)['sid']
    assert client.post(fresh + '/refresh').status_code == 401
    rotated = client.post(first + '/refresh')
    assert rotated.status_code == 200
    first_rotated = rotated.json()['access_token']
    assert decode_access_token(first_rotated)['sid'] == decode_access_token(first_token)['sid']
    assert status(second_token) == 200
    assert client.post(first + '/logout').status_code == 204
    assert status(first_token) == status(first_rotated) == 401
    assert status(second_token) == 200

    second_id = UUID(decode_access_token(second_token)['sid'])
    db.get(AuthSession, second_id).expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.commit()
    assert client.post(second + '/refresh').status_code == 401
    assert status(second_token) == 401

    global_one = sign_in(first)
    global_two = sign_in(second)
    revoke_user_sessions(db, user.id)
    db.commit()
    assert status(global_one) == status(global_two) == 401
    assert client.post(first + '/refresh').status_code == client.post(second + '/refresh').status_code == 401
