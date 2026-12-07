"""Yoto Files API: server-side task retrieval and verification."""
import asyncio
import aiohttp

API = 'https://yotofiles.com/api/v1'

class YotoError(Exception):
    pass

class Yoto:
    def __init__(self, key, session=None):
        self.key = key.strip()
        self.session = session

    async def request(self, method, path, **kwargs):
        if not self.key:
            raise YotoError('Не задан YOTO_API_KEY')
        async def send(session):
            try:
                async with session.request(method, API + path, headers={'X-Api-Key': self.key}, **kwargs) as response:
                    if response.status != 200:
                        raise YotoError(f'Yoto: HTTP {response.status}')
                    result = await response.json(content_type=None)
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as exc:
                raise YotoError('Ошибка сети или ответа Yoto') from exc
            if not isinstance(result, dict) or result.get('ok') is not True:
                raise YotoError('Yoto отклонил запрос или вернул неверный ответ')
            return result
        if self.session is not None:
            return await send(self.session)
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12, connect=5)) as session:
            return await send(session)

    async def tasks(self, user_id):
        return await self.request('GET', '/get_tasks', params={'user_id': user_id})

    async def check(self, user_id, ids):
        if not ids or len(ids) > 20:
            raise YotoError('Некорректное количество заданий Yoto')
        return await self.request('POST', '/check_task', json={'user_id': user_id, 'task_ids': ids})

    async def get_me(self):
        return await self.request('GET', '/me')
