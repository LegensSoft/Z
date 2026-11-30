"""Yoto Files API; credentials are never included in errors."""
import aiohttp
from urllib.parse import urlsplit

API = 'https://yotofiles.com/api/v1'


class YotoError(Exception):
    pass


class Yoto:
    def __init__(self, key, session=None):
        self.key, self.session = key.strip(), session

    async def request(self, method, path, **kwargs):
        if not self.key:
            raise YotoError('API-ключ не задан')
        async def send(session):
            try:
                async with session.request(method, API + path, headers={'X-Api-Key': self.key}, **kwargs) as response:
                    if response.status != 200:
                        raise YotoError('HTTP ' + str(response.status))
                    obj = await response.json(content_type=None)
            except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
                raise YotoError('Ошибка сети или ответа') from exc
            if not isinstance(obj, dict) or obj.get('ok') is not True:
                raise YotoError('Некорректный ответ API')
            return obj
        if self.session is not None:
            return await send(self.session)
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12, connect=5)) as session:
            return await send(session)

    async def get_me(self):
        return await self.request('GET', '/me')

    async def tasks(self, user_id):
        return await self.request('GET', '/get_tasks', params={'user_id': user_id})

    async def check(self, user_id, ids):
        return await self.request('POST', '/check_task', json={'user_id': user_id, 'task_ids': ids})


def valid_url(url):
    if not isinstance(url, str) or len(url) > 2048:
        return False
    try:
        parsed = urlsplit(url)
        return parsed.scheme == 'https' and bool(parsed.hostname) and not parsed.username and not parsed.password
    except ValueError:
        return False


def captcha(data):
    obj = data.get('captcha')
    url = obj.get('link') if isinstance(obj, dict) else None
    if not valid_url(url):
        raise YotoError('Некорректная ссылка проверки')
    return False, [('Пройти проверку', url)], [], 'captcha'


async def check_yoto(client, user_id, shown_ids=None, verify=False):
    """Return (allowed, buttons, outstanding IDs, state), fail closed on errors."""
    ids = shown_ids or []
    if not isinstance(ids, list) or len(ids) > 20 or any(not isinstance(i, str) or not i for i in ids):
        raise YotoError('Некорректные сохранённые задания')
    if verify and ids:
        result = await client.check(user_id, ids)
        if result.get('status') == 'captcha_required':
            allowed, buttons, _, state = captcha(result)
            return allowed, buttons, ids, state
        entries = result.get('results')
        if result.get('status') != 'ok' or not isinstance(entries, list) or type(result.get('all_completed')) is not bool:
            raise YotoError('Некорректный результат проверки')
        if result['all_completed']:
            if (len(entries) != len(ids) or any(not isinstance(e, dict) or e.get('completed') is not True for e in entries)
                    or {e.get('id') for e in entries} != set(ids)):
                raise YotoError('Некорректный результат проверки')
            ids = []
    data = await client.tasks(user_id)
    if data.get('status') == 'captcha_required':
        allowed, buttons, _, state = captcha(data)
        return allowed, buttons, ids, state
    tasks = data.get('tasks')
    if data.get('status') != 'ok' or not isinstance(tasks, list) or len(tasks) > 20 or type(data.get('all_completed')) is not bool:
        raise YotoError('Некорректный список заданий')
    buttons, new_ids = [], []
    for task in tasks:
        if not isinstance(task, dict) or task.get('status') not in ('completed', 'not_completed'):
            raise YotoError('Некорректное задание')
        if task['status'] == 'completed':
            continue
        task_id, url = task.get('id'), task.get('link')
        if not isinstance(task_id, str) or not task_id or not valid_url(url):
            raise YotoError('Некорректное задание')
        new_ids.append(task_id)
        buttons.append(('Подписаться ' + str(len(buttons) + 1), url))
    if len(set(new_ids)) != len(new_ids):
        raise YotoError('Повторяющиеся задания')
    if data['all_completed'] and not new_ids and not ids:
        return True, [], [], 'ok'
    if not new_ids:
        raise YotoError('Невозможно подтвердить задания')
    outstanding = list(dict.fromkeys(ids + new_ids))
    if len(outstanding) > 20:
        raise YotoError('Слишком много незавершённых заданий')
    return False, buttons, outstanding, 'tasks'
