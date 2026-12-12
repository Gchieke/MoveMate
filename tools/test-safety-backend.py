#!/usr/bin/env python3
"""Disposable production test: report, block, unblock, delete account.

Creates two temporary MoveMate users in a test neighborhood, exercises the
safety tables and delete-account Edge Function, then deletes both users.
Generated passwords are never printed or stored.
"""
import json
import re
import secrets
import string
import os
import time
import urllib.error
import urllib.request

app_js = open('/home/hatch/workspace/movemate/app.js').read()
URL = re.search(r'SUPABASE_URL = "([^"]+)"', app_js).group(1)
KEY = re.search(r'SUPABASE_ANON_KEY = "([^"]+)"', app_js).group(1)


def http(method, path, body=None, token=None, prefer=None):
    headers = {'apikey': KEY, 'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if prefer:
        headers['Prefer'] = prefer
    request = urllib.request.Request(
        URL + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers=headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            raw = response.read().decode()
            return response.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as error:
        raw = error.read().decode()
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            payload = {'raw': raw[:500]}
        return error.code, payload


def require(label, status, payload, ok=(200, 201, 204)):
    print(label, status, flush=True)
    if status not in ok:
        print(json.dumps(payload)[:1000])
        raise SystemExit(1)
    return payload


def main():
    users = []
    existing_file = os.environ.get('MOVEMATE_SAFETY_TEST_USERS')
    credentials = (
        json.load(open(existing_file))
        if existing_file
        else [
            {
                'email': f'geobobchieke+movemate-safety-{int(time.time())}-{index}@gmail.com',
                'password': 'Mm-' + ''.join(
                    secrets.choice(string.ascii_letters + string.digits)
                    for _ in range(24)
                ) + '!9',
            }
            for index in range(2)
        ]
    )
    for index, credential in enumerate(credentials):
        email = credential['email']
        password = credential['password']
        if existing_file:
            status, payload = http(
                'POST',
                '/auth/v1/token?grant_type=password',
                {'email': email, 'password': password},
            )
            require(f'signin {index}', status, payload)
        else:
            status, payload = http(
                'POST', '/auth/v1/signup', {'email': email, 'password': password}
            )
            require(f'signup {index}', status, payload)
            if not payload.get('access_token'):
                print('EMAIL_CONFIRMATION_REQUIRED')
                raise SystemExit(2)
        user_id = payload['user']['id']
        token = payload['access_token']
        users.append((email, password, user_id, token))
        status, payload = http(
            'POST',
            '/rest/v1/profiles',
            {'id': user_id, 'display_name': f'Safety Test {index}', 'zip': '99998'},
            token,
            'return=minimal',
        )
        require(f'profile {index}', status, payload)

    invite_code = ''.join(
        secrets.choice(string.ascii_uppercase + string.digits) for _ in range(6)
    )
    status, payload = http(
        'POST',
        '/rest/v1/neighborhoods',
        {'name': 'MoveMate Safety Test', 'invite_code': invite_code, 'zip': '99998'},
        users[0][3],
        'return=representation',
    )
    require('neighborhood', status, payload)
    neighborhood_id = payload[0]['id']

    for index, user in enumerate(users):
        status, payload = http(
            'PATCH',
            f'/rest/v1/profiles?id=eq.{user[2]}',
            {'neighborhood_id': neighborhood_id},
            user[3],
            'return=minimal',
        )
        require(f'join {index}', status, payload)

    status, payload = http(
        'POST',
        '/rest/v1/moves',
        {
            'created_by': users[0][2],
            'neighborhood_id': neighborhood_id,
            'title': 'Safety test move',
            'move_type': 'in',
            'move_date': '2026-12-20',
            'time_window': '10am',
            'area_label': 'Test area',
            'description': 'Disposable safety test',
            'needed': [{'role': 'hands', 'count': 1}],
            'status': 'open',
        },
        users[0][3],
        'return=representation',
    )
    require('move', status, payload)
    move_id = payload[0]['id']

    status, payload = http(
        'POST',
        '/rest/v1/content_reports',
        {
            'reporter_id': users[1][2],
            'reported_user_id': users[0][2],
            'move_id': move_id,
            'reason': 'Review demonstration',
            'details': 'Disposable test',
        },
        users[1][3],
        'return=representation',
    )
    require('report', status, payload)

    status, payload = http(
        'POST',
        '/rest/v1/user_blocks',
        {'blocker_id': users[1][2], 'blocked_id': users[0][2]},
        users[1][3],
        'return=representation',
    )
    require('block', status, payload)

    status, payload = http(
        'GET',
        f'/rest/v1/user_blocks?blocker_id=eq.{users[1][2]}&select=blocked_id',
        token=users[1][3],
    )
    require('read block', status, payload)
    print('blocked rows', len(payload))

    status, payload = http(
        'DELETE',
        f'/rest/v1/user_blocks?blocker_id=eq.{users[1][2]}&blocked_id=eq.{users[0][2]}',
        token=users[1][3],
        prefer='return=minimal',
    )
    require('unblock', status, payload)

    for index, user in enumerate(users):
        status, payload = http(
            'POST', '/functions/v1/delete-account', {}, user[3]
        )
        require(f'delete account {index}', status, payload)
        print('delete ok', payload.get('ok'))
        status, payload = http(
            'POST',
            '/auth/v1/token?grant_type=password',
            {'email': user[0], 'password': user[1]},
        )
        print(f'post-delete signin {index}', status, 'rejected', status != 200)

    print('SAFETY_BACKEND_TEST_OK')


if __name__ == '__main__':
    main()
