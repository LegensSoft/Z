"""Exact local exclusions for public Telegram names, chat IDs and HTTPS URLs."""
import re
from urllib.parse import urlsplit, urlunsplit

def normalize(value):
    value = str(value).strip()
    if not value or len(value) > 2048 or any(ord(c)<32 for c in value):
        raise ValueError('Укажи @канал, ID канала или HTTPS-ссылку.')
    if re.fullmatch(r'-[0-9]+', value): return 'id:' + value
    if value.startswith('@'): value='https://t.me/'+value[1:]
    if value.lower().startswith(('t.me/', 'telegram.me/')): value='https://'+value
    try:
        u=urlsplit(value); host=(u.hostname or '').lower(); port=u.port
        if u.scheme.lower()!='https' or not host or u.username or u.password or u.fragment: raise ValueError()
        if host in ('t.me','telegram.me'):
            parts=u.path.strip('/').split('/')
            name=parts[0]
            if name=='s' and len(parts)>1:name=parts[1]
            if name.lower() != 'joinchat' and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{3,31}',name):return 'tg:'+name.lower()
        netloc=host if port in (None,443) else host+':'+str(port)
        return 'url:'+urlunsplit(('https',netloc,u.path or '/',u.query,''))
    except ValueError:
        raise ValueError('Укажи @канал, ID канала или корректную HTTPS-ссылку.') from None

def blocked(db, value):
    try: identity=normalize(value)
    except (ValueError,TypeError):return False
    return db.one('SELECT 1 FROM blocked_channels WHERE identity=?',(identity,)) is not None
