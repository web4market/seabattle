# api.py
import requests
import json
from config import API_BASE_URL

class APIError(Exception):
    pass

def _request(method, endpoint, token=None, data=None):
    url = API_BASE_URL + endpoint
    headers = {}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    try:
        if method == 'GET':
            resp = requests.get(url, headers=headers, params=data)
        else:
            resp = requests.post(url, headers=headers, json=data)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        raise APIError(f"Request failed: {e}")

def register(username, password):
    return _request('POST', 'register.php', data={'username': username, 'password': password})

def login(username, password):
    return _request('POST', 'login.php', data={'username': username, 'password': password})

def get_users(token):
    return _request('GET', 'users.php', token=token)

def create_game(token, opponent_id):
    return _request('POST', 'games.php?action=create', token=token, data={'opponent_id': opponent_id})

def set_ships(token, game_id, ships):
    return _request('POST', 'games.php?action=set_ships', token=token, data={'game_id': game_id, 'ships': ships})

def get_game_state(token, game_id):
    return _request('GET', 'games.php?action=state', token=token, data={'game_id': game_id})

def make_move(token, game_id, x, y):
    return _request('POST', 'moves.php', token=token, data={'game_id': game_id, 'x': x, 'y': y})

def get_active_games(token):
    """Получить активные игры пользователя"""
    return _request('GET', 'active_games.php', token=token)

def forfeit_game(token, game_id):
    """Сдаться в игре"""
    return _request('POST', 'forfeit.php', token=token, data={'game_id': game_id})