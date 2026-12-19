import logging
import sqlite3
import random
import secrets
import string
from contextlib import contextmanager
from datetime import datetime, timezone

from werkzeug.security import generate_password_hash, check_password_hash

DB_NAME = 'santa.db'  # файл базы создаётся рядом с местом запуска

logger = logging.getLogger(__name__)


# ---------- Исключения ----------
# Свои исключения — это «сигналы бизнес-ситуаций», а не технических сбоев.
# app.py ловит их и переводит в правильные HTTP-коды:
#   RoomNotFoundError -> 404 (человек ошибся ссылкой/кодом комнаты)
#   DuplicateError    -> 409 (дубль: уже существует, повторное действие)
# Всё остальное считается реальной поломкой -> 500

class RoomNotFoundError(Exception):
    """Бизнес-ситуация: комнаты с таким id не существует."""
    pass


class DuplicateError(Exception):
    """Бизнес-ситуация: нарушение уникальности (дубль room_code или email)."""
    pass


class ParticipantNotFoundError(Exception):
    """Бизнес-ситуация: участника с таким email нет в комнате."""
    pass


class ShuffleNotDoneError(Exception):
    """Бизнес-ситуация: жеребьёвка в комнате ещё не проводилась."""
    pass


class AdminCodeInvalidError(Exception):
    """Бизнес-ситуация: организатор указал неверный код комнаты."""
    pass


class ResultsNotAllowedError(Exception):
    """Бизнес-ситуация: организатор не поставил галочку показа результатов."""
    pass


class UserAlreadyExistsError(Exception):
    """Бизнес-ситуация: пользователь с таким email уже зарегистрирован."""
    pass


class InvalidCredentialsError(Exception):
    """Бизнес-ситуация: неверный email или пароль при входе."""
    pass


class UserNotFoundError(Exception):
    """Бизнес-ситуация: пользователя с таким id не существует."""
    pass


class WishlistItemNotFoundError(Exception):
    """Бизнес-ситуация: подарка с таким id нет в вишлисте пользователя."""
    pass


class NotRoomAdminError(Exception):
    """Бизнес-ситуация: действие доступно только организатору комнаты."""
    pass


class RoomAlreadyFinishedError(Exception):
    """Бизнес-ситуация: игра в комнате уже завершена (finished_at выставлен)."""
    pass


class CannotLeaveRoomError(Exception):
    """Бизнес-ситуация: нельзя покинуть комнату (жеребьёвка уже проведена,
    пары зафиксированы — уход участника сломал бы круг подарков)."""
    pass


# ---------- Контекстный менеджер с откатом транзакций ----------
# Бизнес-смысл: данные в базе всегда должны быть в «честном» состоянии.
# Если операция не выполнена целиком — ничего не должно измениться.
# Заменяет ручные conn.commit() / conn.close() в каждой функции.
# Гарантии:
#   1) успех  -> conn.commit() (изменения зафиксированы)
#   2) ошибка -> conn.rollback() (частично изменённые данные откатываются,
#                соединение не остаётся с незавершённой транзакцией)
#   3) в любом случае -> conn.close() (нет «зависших» соединений,
#                которые могли бы заблокировать базу для других запросов)

@contextmanager
def db_cursor():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row  # строки можно читать по имени колонки
    cursor = conn.cursor()
    try:
        yield cursor
        conn.commit()      # всё прошло хорошо — фиксируем изменения
    except Exception:
        conn.rollback()    # ошибка — откатываем незавершённые изменения
        raise              # пробрасываем исключение дальше (Flask его обработает)
    finally:
        conn.close()       # соединение закрывается при любом исходе


# ---------- Утилиты ----------

def get_db_connection():
    """Простое подключение (нужно для init_db; в остальном коде используем db_cursor)."""
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def generate_room_code(length=6):
    """Код комнаты: случайные заглавные буквы и цифры, например 'K3M9XQ'.
    Бизнес-смысл: участники вводят этот код, чтобы найти комнату организатора,
    поэтому код должен быть коротким, читаемым и сложноугадываемым."""
    chars = string.ascii_uppercase + string.digits
    return ''.join(random.choice(chars) for _ in range(length))


def generate_admin_code():
    """Секретный код организатора: то, что подтверждает право видеть все пары.
    В отличие от room_code, он НЕ показывается участникам — только создателю
    комнаты. secrets, а не random: код защищает конфиденциальность жеребьёвки."""
    return secrets.token_urlsafe(16)


# ---------- Инициализация базы ----------
# Структура данных «Тайного Санты»:
#   rooms        — комнаты (одна игра = одна комната)
#   participants — участники, привязанные к комнате
#   assignments  — пары «кто дарит -> кому дарит» (результат жеребьёвки)

def init_db():
    """Создаёт все таблицы, если их ещё нет. Безопасно запускать многократно."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            room_code TEXT NOT NULL UNIQUE,
            admin_code TEXT,
            admin_id INTEGER,   -- создатель комнаты (user_id авторизованного организатора)
            show_results INTEGER NOT NULL DEFAULT 0,
            budget REAL,        -- бюджет подарка (необязательный параметр игры)
            event_date TEXT,    -- дата события в формате YYYY-MM-DD
            rules TEXT,         -- правила игры (свободный текст)
            created_at TEXT DEFAULT (datetime('now')),  -- когда создана комната
            finished_at TEXT    -- когда игра завершена (NULL, пока идёт)
        )
    ''')

    # Миграции для баз, созданных до появления этих колонок:
    # CREATE TABLE IF NOT EXISTS не добавляет новые колонки к старой таблице.
    cursor.execute('PRAGMA table_info(rooms)')
    columns = {row['name'] for row in cursor.fetchall()}
    if 'admin_code' not in columns:
        cursor.execute('ALTER TABLE rooms ADD COLUMN admin_code TEXT')
    if 'admin_id' not in columns:
        cursor.execute('ALTER TABLE rooms ADD COLUMN admin_id INTEGER')
    if 'show_results' not in columns:
        cursor.execute(
            'ALTER TABLE rooms ADD COLUMN show_results INTEGER NOT NULL DEFAULT 0')
    if 'budget' not in columns:
        cursor.execute('ALTER TABLE rooms ADD COLUMN budget REAL')
    if 'event_date' not in columns:
        cursor.execute('ALTER TABLE rooms ADD COLUMN event_date TEXT')
    if 'rules' not in columns:
        cursor.execute('ALTER TABLE rooms ADD COLUMN rules TEXT')
    if 'created_at' not in columns:
        # ALTER TABLE в SQLite не принимает неконстантный DEFAULT
        # (datetime('now') разрешён только в CREATE TABLE). Поэтому добавляем
        # колонку без DEFAULT и заполняем её отдельным UPDATE.
        # Старым комнатам проставляем момент миграции как момент создания —
        # точного времени их создания у нас нет.
        cursor.execute('ALTER TABLE rooms ADD COLUMN created_at TEXT')
        cursor.execute("UPDATE rooms SET created_at = datetime('now') "
                       'WHERE created_at IS NULL')
    if 'finished_at' not in columns:
        cursor.execute('ALTER TABLE rooms ADD COLUMN finished_at TEXT')

    # У старых комнат кода организатора нет — выдаём его, иначе создатель
    # такой комнаты никогда не сможет подтвердить право видеть результаты.
    cursor.execute('SELECT id FROM rooms WHERE admin_code IS NULL')
    for row in cursor.fetchall():
        cursor.execute(
            'UPDATE rooms SET admin_code = ? WHERE id = ?',
            (generate_admin_code(), row['id'])
        )

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS participants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            wish TEXT,
            user_id INTEGER,           -- привязка к аккаунту, если участник авторизован
            UNIQUE (room_id, email),   -- бизнес-правило: один email не может войти в комнату дважды
            FOREIGN KEY (room_id) REFERENCES rooms (id)
        )
    ''')

    # Миграция для баз, созданных до появления user_id у участника
    cursor.execute('PRAGMA table_info(participants)')
    participant_columns = {row['name'] for row in cursor.fetchall()}
    if 'user_id' not in participant_columns:
        cursor.execute('ALTER TABLE participants ADD COLUMN user_id INTEGER')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_id INTEGER NOT NULL,
            giver_id INTEGER NOT NULL,      -- кто дарит
            receiver_id INTEGER NOT NULL,   -- кому дарит
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE (room_id, giver_id),     -- бизнес-правило: у каждого дарителя ровно один получатель
            CHECK (giver_id <> receiver_id), -- бизнес-правило: нельзя дарить самому себе
            FOREIGN KEY (room_id) REFERENCES rooms (id),
            FOREIGN KEY (giver_id) REFERENCES participants (id),
            FOREIGN KEY (receiver_id) REFERENCES participants (id)
        )
    ''')

    # ---------- Аккаунты пользователей и их вишлисты ----------
    # users     — зарегистрированные пользователи (email уникален, пароль — только хеш)
    # wishlists — пожелания пользователя (одна запись = один желанный подарок)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,     -- логин; один email = один аккаунт
            password_hash TEXT NOT NULL,    -- только хеш, открытый пароль не храним
            name TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS wishlists (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,            -- название желанного подарка
            description TEXT,
            url TEXT,                       -- ссылка на товар (необязательно)
            price REAL,                     -- стоимость подарка (необязательно)
            rating INTEGER,                 -- степень желанности 1..5 (необязательно)
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # Миграция для баз, созданных до появления price/rating у подарка:
    # CREATE TABLE IF NOT EXISTS не добавляет новые колонки к старой таблице.
    cursor.execute('PRAGMA table_info(wishlists)')
    wishlist_columns = {row['name'] for row in cursor.fetchall()}
    if 'price' not in wishlist_columns:
        cursor.execute('ALTER TABLE wishlists ADD COLUMN price REAL')
    if 'rating' not in wishlist_columns:
        cursor.execute('ALTER TABLE wishlists ADD COLUMN rating INTEGER')

    conn.commit()
    conn.close()


# ---------- Комнаты ----------

def _validate_budget(budget):
    """Бюджет подарка: необязательное неотрицательное число.
    Возвращает float или None. bool отсекаем отдельно (в Python bool — число)."""
    if budget is None or budget == '':
        return None
    if isinstance(budget, bool) or not isinstance(budget, (int, float)):
        raise ValueError("Бюджет должен быть числом")
    budget = float(budget)
    if budget < 0:
        raise ValueError("Бюджет не может быть отрицательным")
    return budget


def _validate_event_date(event_date):
    """Дата события: необязательная строка в формате YYYY-MM-DD.
    Возвращает строку или None. Храним как ISO-дату — она сортируется лексикографически."""
    if event_date is None or event_date == '':
        return None
    if not isinstance(event_date, str):
        raise ValueError("Дата события должна быть строкой в формате YYYY-MM-DD")
    try:
        return datetime.strptime(event_date.strip(), '%Y-%m-%d').date().isoformat()
    except ValueError:
        raise ValueError("Дата события должна быть в формате YYYY-MM-DD")


def _validate_rules(rules):
    """Правила игры: необязательный текст. Возвращает строку без крайних пробелов или None."""
    if rules is None:
        return None
    if not isinstance(rules, str):
        raise ValueError("Правила игры должны быть строкой")
    rules = rules.strip()
    return rules or None


def create_room(title, budget=None, event_date=None, rules=None, admin_id=None):
    """Создаёт комнату. Бросает ValueError при невалидных данных,
    DuplicateError при конфликте уникального room_code.

    admin_id — id авторизованного создателя комнаты (организатора).
    Именно он получает право проводить жеребьёвку.

    Параметры моделирования игры (все необязательные):
      budget     — бюджет подарка (неотрицательное число);
      event_date — дата события в формате YYYY-MM-DD;
      rules      — правила игры (текст)."""
    # Валидация: сначала тип, потом содержимое (строка из пробелов тоже «пустая»)
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Название комнаты обязательно и не может быть пустым")

    title = title.strip()          # сохраняем без лишних пробелов по краям
    budget = _validate_budget(budget)
    event_date = _validate_event_date(event_date)
    rules = _validate_rules(rules)
    room_code = generate_room_code()
    admin_code = generate_admin_code()

    with db_cursor() as cursor:
        try:
            # created_at задаём явно (datetime('now')), а не полагаемся на DEFAULT:
            # в базе, где колонка добавлена миграцией, DEFAULT отсутствует.
            cursor.execute(
                'INSERT INTO rooms (title, room_code, admin_code, admin_id, budget, event_date, rules, created_at) '
                "VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))",
                (title, room_code, admin_code, admin_id, budget, event_date, rules)
            )
        except sqlite3.IntegrityError:
            # Столкновение сгенерированного кода с существующим (очень редкий случай:
            # 36^6 вариантов). Клиент просто повторит попытку и получит новый код
            raise DuplicateError("Комната с таким кодом уже существует")
        new_id = cursor.lastrowid

        # created_at проставлен выше — читаем его, чтобы вернуть клиенту
        # ровно то время, что сохранено.
        cursor.execute('SELECT created_at FROM rooms WHERE id = ?', (new_id,))
        created_at = cursor.fetchone()['created_at']

    # admin_code возвращаем ТОЛЬКО создателю комнаты: это его «ключ»
    # к результатам жеребьёвки. Участникам он не показывается.
    return {"id": new_id, "title": title, "room_code": room_code,
            "admin_code": admin_code, "admin_id": admin_id, "budget": budget,
            "event_date": event_date, "rules": rules,
            "created_at": created_at, "finished_at": None}


def require_room_admin(room_id, user_id):
    """Проверяет, что user_id — организатор комнаты.
    Бросает RoomNotFoundError если комнаты нет,
    NotRoomAdminError если пользователь не создатель комнаты."""
    with db_cursor() as cursor:
        cursor.execute('SELECT admin_id FROM rooms WHERE id = ?', (room_id,))
        row = cursor.fetchone()
    if row is None:
        raise RoomNotFoundError(f"Комната {room_id} не найдена")
    if row['admin_id'] is None or row['admin_id'] != user_id:
        raise NotRoomAdminError("Действие доступно только организатору комнаты")


def get_room(room_id):
    """Возвращает комнату по id или бросает RoomNotFoundError.

    Дополнительно отдаёт производные флаги для интерфейса:
      is_finished  — игра завершена (finished_at выставлен);
      shuffle_done — жеребьёвка проведена (есть хотя бы одна пара).
    Без них фронт после перезагрузки страницы не знает статус игры и
    показывал «Ожидание жеребьёвки» даже у завершённой комнаты."""
    with db_cursor() as cursor:
        cursor.execute('SELECT * FROM rooms WHERE id = ?', (room_id,))
        row = cursor.fetchone()
        if row is None:
            raise RoomNotFoundError(f"Комната {room_id} не найдена")

        # Жеребьёвка проведена, если для комнаты есть хотя бы одна пара
        cursor.execute(
            'SELECT COUNT(*) FROM assignments WHERE room_id = ?', (room_id,)
        )
        shuffle_done = cursor.fetchone()[0] > 0

    room = dict(row)
    # admin_code — секрет организатора. Он не должен утекать через публичный
    # GET комнаты, иначе любой участник смог бы увидеть все пары.
    room.pop('admin_code', None)
    room['is_finished'] = room['finished_at'] is not None
    room['shuffle_done'] = shuffle_done
    return room


def get_room_by_code(room_code):
    """Находит комнату по публичному коду (room_code) и возвращает её так же,
    как get_room (без admin_code, с флагами is_finished / shuffle_done).

    Бизнес-смысл: код комнаты организатор раздаёт участникам, чтобы они могли
    присоединиться, не зная числового id. Бросает RoomNotFoundError, если кода
    нет. Код нормализуем: без пробелов и в верхнем регистре (room_code хранится
    заглавными)."""
    if not isinstance(room_code, str) or not room_code.strip():
        raise RoomNotFoundError("Комната с таким кодом не найдена")
    code = room_code.strip().upper()

    with db_cursor() as cursor:
        cursor.execute('SELECT id FROM rooms WHERE room_code = ?', (code,))
        row = cursor.fetchone()
    if row is None:
        raise RoomNotFoundError(f"Комната с кодом {code} не найдена")

    # Переиспользуем get_room: он сам скрывает admin_code и добавляет флаги
    return get_room(row['id'])


def finish_room(room_id):
    """Завершает игру в комнате: фиксирует время окончания (finished_at).

    Бросает RoomNotFoundError если комнаты нет,
    RoomAlreadyFinishedError если игра уже завершена (время не переписываем:
    первая фиксация — исторически верная).

    Возвращает обновлённую комнату (без admin_code)."""
    with db_cursor() as cursor:
        cursor.execute('SELECT id, finished_at FROM rooms WHERE id = ?', (room_id,))
        room = cursor.fetchone()
        if room is None:
            raise RoomNotFoundError(f"Комната {room_id} не найдена")
        if room['finished_at'] is not None:
            raise RoomAlreadyFinishedError("Игра в этой комнате уже завершена")

        # datetime('now') — UTC в формате 'YYYY-MM-DD HH:MM:SS'; формат тот же,
        # что у created_at, поэтому время игры считается простым вычитанием.
        cursor.execute(
            "UPDATE rooms SET finished_at = datetime('now') WHERE id = ?",
            (room_id,)
        )

        # Привязки аккаунтов СОХРАНЯЕМ: завершённая игра должна остаться
        # в списке «Мои игры» у участников (со статусом «завершённая»),
        # а не исчезать из профиля.

        cursor.execute('SELECT * FROM rooms WHERE id = ?', (room_id,))
        updated = cursor.fetchone()

    result = dict(updated)
    result.pop('admin_code', None)
    return result


def _game_duration_seconds(created_at, finished_at):
    """Длительность игры в секундах: от создания комнаты до её завершения.
    Если игра ещё идёт (finished_at пуст) — считаем до текущего момента.
    Возвращает int или None, если created_at нет/битый (старые базы)."""
    if not created_at:
        return None
    try:
        start = datetime.strptime(created_at, '%Y-%m-%d %H:%M:%S')
        if finished_at:
            end = datetime.strptime(finished_at, '%Y-%m-%d %H:%M:%S')
        else:
            # Оба времени хранятся в UTC (datetime('now') в SQLite — UTC),
            # поэтому «сейчас» тоже берём в UTC, иначе получим сдвиг на часовой пояс.
            end = datetime.now(timezone.utc).replace(tzinfo=None)
    except (TypeError, ValueError):
        return None
    return max(0, int((end - start).total_seconds()))


def get_room_stats(room_id, email=None, user_id=None):
    """Статистика игры для комнаты: время игры, число участников и
    «твой подопечный».

    Бросает RoomNotFoundError если комнаты нет,
    ParticipantNotFoundError если email передан, но такого участника в комнате нет.

    email / user_id — необязательная идентификация того, кто запрашивает
    статистику: чтобы показать ЕГО подопечного. email имеет приоритет
    (участник мог зайти без аккаунта), иначе ищем по привязанному user_id.
    Если идентифицировать не удалось — поле your_ward = None, остальная
    статистика всё равно отдаётся."""
    email = email.strip().lower() if isinstance(email, str) and email.strip() else None

    with db_cursor() as cursor:
        cursor.execute(
            'SELECT id, title, created_at, finished_at FROM rooms WHERE id = ?',
            (room_id,)
        )
        room = cursor.fetchone()
        if room is None:
            raise RoomNotFoundError(f"Комната {room_id} не найдена")

        cursor.execute(
            'SELECT COUNT(*) FROM participants WHERE room_id = ?', (room_id,)
        )
        participants_count = cursor.fetchone()[0]

        # Определяем участника, от чьего имени смотрим «подопечного»
        participant = None
        if email is not None:
            cursor.execute(
                'SELECT id FROM participants WHERE room_id = ? AND email = ?',
                (room_id, email)
            )
            participant = cursor.fetchone()
            if participant is None:
                raise ParticipantNotFoundError("Участник с таким email не найден")
        elif user_id is not None:
            cursor.execute(
                'SELECT id FROM participants WHERE room_id = ? AND user_id = ? '
                'ORDER BY id LIMIT 1',
                (room_id, user_id)
            )
            participant = cursor.fetchone()

        # «Твой подопечный» — только если жеребьёвка уже проведена
        your_ward = None
        if participant is not None:
            cursor.execute(
                'SELECT receiver.name AS name, receiver.wish AS wish '
                'FROM assignments AS a '
                'JOIN participants AS receiver ON receiver.id = a.receiver_id '
                'WHERE a.room_id = ? AND a.giver_id = ?',
                (room_id, participant['id'])
            )
            ward = cursor.fetchone()
            if ward is not None:
                your_ward = {"name": ward['name'], "wish": ward['wish']}

    return {
        "room_id": room['id'],
        "title": room['title'],
        "created_at": room['created_at'],
        "finished_at": room['finished_at'],
        "is_finished": room['finished_at'] is not None,
        "game_duration_seconds": _game_duration_seconds(
            room['created_at'], room['finished_at']),
        "participants_count": participants_count,
        "your_ward": your_ward,
    }


# ---------- Участники ----------

def add_participant(room_id, name, email, wish, user_id=None):
    """Добавляет участника в комнату.
    Бросает ValueError при невалидных данных,
    RoomNotFoundError если комнаты нет,
    DuplicateError если email уже есть в этой комнате.

    user_id — id авторизованного участника; если передан, привязывает
    запись к аккаунту, чтобы участник мог найти свою роль без ввода email."""
    # --- Валидация имени: без имени Санта не сможет подписать подарок ---
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Имя обязательно и не может быть пустым")
    name = name.strip()

    # --- Валидация email (базовая: есть @ и точка в домене) ---
    # email — главный идентификатор участника, по нему исключаются дубли
    if not isinstance(email, str) or '@' not in email or '.' not in email.split('@', 1)[1]:
        raise ValueError("Укажите корректный email")
    email = email.strip().lower()  # нормализация: Anya@mail.ru == anya@mail.ru

    # --- Пожелание: необязательно, но если есть — строка ---
    # Санта прочитает это пожелание, чтобы выбрать подарок
    if wish is not None and not isinstance(wish, str):
        raise ValueError("Пожелание должно быть строкой")
    wish = wish.strip() if isinstance(wish, str) else None

    with db_cursor() as cursor:
        # Сначала убеждаемся, что комната существует:
        # нельзя присоединиться к игре, которой нет
        cursor.execute('SELECT id FROM rooms WHERE id = ?', (room_id,))
        if cursor.fetchone() is None:
            raise RoomNotFoundError(f"Комната {room_id} не найдена")

        # Игра привязана только к тому, кто в неё вступил: один аккаунт —
        # одно участие в комнате. Иначе аккаунт мог бы «размножиться» в игре.
        if user_id is not None:
            cursor.execute(
                'SELECT id FROM participants WHERE room_id = ? AND user_id = ?',
                (room_id, user_id)
            )
            if cursor.fetchone() is not None:
                raise DuplicateError("Вы уже участвуете в этой комнате")

        # UNIQUE (room_id, email) в базе ловит дубликат, даже если два запроса
        # пришли одновременно (защита от race condition — без предварительного SELECT).
        # Бизнес-смысл: один человек не может зайти в одну игру дважды
        try:
            cursor.execute(
                'INSERT INTO participants (room_id, name, email, wish, user_id) '
                'VALUES (?, ?, ?, ?, ?)',
                (room_id, name, email, wish, user_id)
            )
        except sqlite3.IntegrityError:
            raise DuplicateError("Участник с таким email уже есть в этой комнате")
        new_id = cursor.lastrowid

    return {"id": new_id, "room_id": room_id, "name": name, "email": email,
            "wish": wish, "user_id": user_id}


def get_participants(room_id):
    """Возвращает список участников комнаты или бросает RoomNotFoundError.

    Email и пожелания НЕ возвращаются: это персональные данные. Пожелание
    должен видеть только тот, кому оно адресовано (его Санта), а email —
    только сам участник и организатор. Экран «Все игроки» показывает имена."""
    with db_cursor() as cursor:
        # Проверяем существование комнаты, чтобы отличить
        # «комнаты нет» (404) от «комната есть, но пока пустая» (пустой список)
        cursor.execute('SELECT id FROM rooms WHERE id = ?', (room_id,))
        if cursor.fetchone() is None:
            raise RoomNotFoundError(f"Комната {room_id} не найдена")

        # ORDER BY id — участники отображаются в порядке присоединения к игре
        cursor.execute(
            'SELECT id, room_id, name FROM participants WHERE room_id = ? ORDER BY id',
            (room_id,)
        )
        rows = cursor.fetchall()
    return [dict(row) for row in rows]


def leave_room(room_id, user_id):
    """Участник покидает комнату: его запись удаляется из игры, а значит
    привязка аккаунта к этой игре исчезает.

    Бросает RoomNotFoundError если комнаты нет,
    ParticipantNotFoundError если аккаунт не участвует в этой комнате,
    CannotLeaveRoomError если жеребьёвка уже проведена (пары зафиксированы —
    уход участника сломал бы круг подарков).

    Возвращает id покинутого участника."""
    with db_cursor() as cursor:
        cursor.execute('SELECT id FROM rooms WHERE id = ?', (room_id,))
        if cursor.fetchone() is None:
            raise RoomNotFoundError(f"Комната {room_id} не найдена")

        # Ищем участие ИМЕННО этого аккаунта в этой комнате
        cursor.execute(
            'SELECT id FROM participants WHERE room_id = ? AND user_id = ?',
            (room_id, user_id)
        )
        participant = cursor.fetchone()
        if participant is None:
            raise ParticipantNotFoundError("Вы не участвуете в этой комнате")

        # После жеребьёвки пары уже распределены — уходить нельзя
        cursor.execute(
            'SELECT COUNT(*) FROM assignments WHERE room_id = ?', (room_id,)
        )
        if cursor.fetchone()[0] > 0:
            raise CannotLeaveRoomError(
                "Нельзя покинуть комнату: жеребьёвка уже проведена")

        # Удаляем участника — привязка аккаунта к игре исчезает
        cursor.execute(
            'DELETE FROM participants WHERE id = ? AND room_id = ?',
            (participant['id'], room_id)
        )
        left_id = participant['id']

    return {"id": left_id, "room_id": room_id, "left": True}


def get_my_games(user_id):
    """Список игр (комнат), в которые вступил этот аккаунт.

    Игра привязана к аккаунту только пока он в ней участвует: после ухода
    или завершения игры привязка снимается, и комната пропадает из списка.
    Возвращает комнаты с числом участников, новые — первыми."""
    with db_cursor() as cursor:
        cursor.execute('''
            SELECT r.id, r.title, r.room_code, r.budget, r.event_date,
                   r.rules, r.created_at, r.finished_at,
                   (SELECT COUNT(*) FROM participants AS p2
                     WHERE p2.room_id = r.id) AS participants_count
            FROM participants AS p
            JOIN rooms AS r ON r.id = p.room_id
            WHERE p.user_id = ?
            ORDER BY r.id DESC
        ''', (user_id,))
        rows = cursor.fetchall()

    games = []
    for row in rows:
        game = dict(row)
        game['is_finished'] = game['finished_at'] is not None
        games.append(game)
    return games


# ---------- Жеребьёвка ----------
# Бизнес-логика: жеребьёвка проводится ОДИН раз на комнату. Каждый участник
# становится Тайным Сантой ровно одного человека. Пары замыкаются в круг:
# первый дарит второму, второй третьему, ..., последний дарит первому —
# так гарантированно нет «сам себе» и нет разорванных цепочек.

def perform_shuffle(room_id):
    """Проводит жеребьёвку в комнате и записывает пары в assignments.
    Бросает RoomNotFoundError если комнаты нет,
    DuplicateError если жеребьёвка уже проводилась (перемешивать дважды нельзя),
    ValueError если участников меньше трёх (на двух жеребьёвка теряет смысл)."""
    with db_cursor() as cursor:
        # 1. Комната должна существовать — иначе это не бизнес-ситуация, а 404
        cursor.execute('SELECT id FROM rooms WHERE id = ?', (room_id,))
        if cursor.fetchone() is None:
            raise RoomNotFoundError(f"Комната {room_id} не найдена")

        # 2. Защита от повторной жеребьёвки: если пары уже есть — нельзя.
        #    В противном случае у одного дарителя оказалось бы два получателя,
        #    что нарушает UNIQUE (room_id, giver_id)
        cursor.execute('SELECT COUNT(*) FROM assignments WHERE room_id = ?', (room_id,))
        if cursor.fetchone()[0] > 0:
            raise DuplicateError("Жеребьёвка в этой комнате уже проведена")

        # 3. Минимум 3 участника: на двух получаются пары «друг другу»,
        #    что раскрывает обоих — игра теряет смысл
        cursor.execute('SELECT id FROM participants WHERE room_id = ?', (room_id,))
        participant_ids = [row['id'] for row in cursor.fetchall()]
        if len(participant_ids) < 3:
            raise ValueError("Для жеребьёвки нужно минимум 3 участника")

        # 4. Перемешиваем и замыкаем в круг: ids[i] дарит ids[i+1],
        #    последний — первому. CHECK (giver_id <> receiver_id)
        #    в таблице не сработает никогда: у каждого ровно один сосед
        random.shuffle(participant_ids)
        pairs = [
            (participant_ids[i], participant_ids[(i + 1) % len(participant_ids)])
            for i in range(len(participant_ids))
        ]

        # 5. Все вставки в одной транзакции: либо все пары записаны,
        #    либо (при любой ошибке) откатится всё — полупустой жеребьёвки не будет
        for giver_id, receiver_id in pairs:
            cursor.execute(
                'INSERT INTO assignments (room_id, giver_id, receiver_id) VALUES (?, ?, ?)',
                (room_id, giver_id, receiver_id)
            )

    return len(pairs)


# ---------- Данные для писем участникам ----------
# Бизнес-логика из ТЗ: после жеребьёвки система отправляет каждому участнику
# письмо с именем его «подопечного» и пожеланиями. База отдаёт только данные,
# а фактическую «отправку» выполняет app.py (в учебной версии — запись в лог).

def get_notifications(room_id):
    """Возвращает данные для писем: email дарителя и имя/пожелание получателя.
    Бросает RoomNotFoundError если комнаты нет,
    ShuffleNotDoneError если жеребьёвка ещё не проводилась."""
    with db_cursor() as cursor:
        cursor.execute('SELECT id FROM rooms WHERE id = ?', (room_id,))
        if cursor.fetchone() is None:
            raise RoomNotFoundError(f"Комната {room_id} не найдена")

        cursor.execute('''
            SELECT giver.email AS email,
                   receiver.name AS receiver_name,
                   receiver.wish AS receiver_wish
            FROM assignments AS a
            JOIN participants AS giver ON giver.id = a.giver_id
            JOIN participants AS receiver ON receiver.id = a.receiver_id
            WHERE a.room_id = ?
            ORDER BY a.id
        ''', (room_id,))
        rows = cursor.fetchall()

    # Нет пар — значит жеребьёвка не проводилась: отправлять нечего
    if not rows:
        raise ShuffleNotDoneError("Жеребьевка еще не проведена")

    return [{"email": row['email'],
             "receiver_name": row['receiver_name'],
             "receiver_wish": row['receiver_wish']}
            for row in rows]


# ---------- Результат для участника ----------

def get_assignment_result(room_id, email):
    """Возвращает имя и пожелание того, кому должен дарить участник с email.
    Бросает RoomNotFoundError если комнаты нет,
    ParticipantNotFoundError если участника с таким email нет в комнате,
    ShuffleNotDoneError если жеребьёвка ещё не проводилась."""
    # email нормализуем так же, как при регистрации:
    # участник может ввести его в другом регистре
    email = email.strip().lower() if isinstance(email, str) else ''

    with db_cursor() as cursor:
        # 1. Комната должна существовать — иначе 404 на уровне комнаты
        cursor.execute('SELECT id FROM rooms WHERE id = ?', (room_id,))
        if cursor.fetchone() is None:
            raise RoomNotFoundError(f"Комната {room_id} не найдена")

        # 2. Находим участника по email ИМЕННО в этой комнате
        #    (один email может состоять в нескольких разных комнатах)
        cursor.execute(
            'SELECT id FROM participants WHERE room_id = ? AND email = ?',
            (room_id, email)
        )
        giver = cursor.fetchone()
        if giver is None:
            raise ParticipantNotFoundError("Участник с таким email не найден")

        # 3. Жеребьёвка проведена? Ищем пару именно для этого участника
        cursor.execute(
            'SELECT receiver_id FROM assignments WHERE room_id = ? AND giver_id = ?',
            (room_id, giver['id'])
        )
        assignment = cursor.fetchone()
        if assignment is None:
            raise ShuffleNotDoneError("Жеребьевка еще не проведена")

        # 4. Достаём имя и пожелание получателя — единственные данные,
        #    которые участнику положено видеть (email и id получателя не раскрываем)
        cursor.execute(
            'SELECT name, wish FROM participants WHERE id = ?',
            (assignment['receiver_id'],)
        )
        receiver = cursor.fetchone()

    return {"name": receiver['name'], "wish": receiver['wish']}


# ---------- Результаты жеребьёвки для организатора ----------
# Бизнес-логика из ТЗ: организатор может увидеть ВСЕ пары, но только если
# сам поставил специальную галочку. Доступ подтверждается admin_code —
# секретным кодом, который выдаётся только создателю комнаты.

def set_show_results(room_id, admin_code, show_results):
    """Ставит/снимает галочку «организатор видит результаты жеребьёвки».
    Бросает ValueError при невалидных данных,
    RoomNotFoundError если комнаты нет,
    AdminCodeInvalidError если admin_code не совпал."""
    if not isinstance(admin_code, str) or not admin_code.strip():
        raise ValueError("Поле admin_code обязательно и не может быть пустым")
    if not isinstance(show_results, bool):
        raise ValueError("Поле show_results должно быть true или false")

    with db_cursor() as cursor:
        cursor.execute(
            'SELECT admin_code FROM rooms WHERE id = ?',
            (room_id,)
        )
        room = cursor.fetchone()
        if room is None:
            raise RoomNotFoundError(f"Комната {room_id} не найдена")

        # compare_digest — сравнение за постоянное время: не даёт угадывать
        # admin_code по времени ответа (timing attack).
        # Кодируем в bytes: compare_digest не принимает не-ASCII str.
        if not room['admin_code'] or not secrets.compare_digest(
                room['admin_code'].encode('utf-8'),
                admin_code.strip().encode('utf-8')):
            raise AdminCodeInvalidError("Неверный код организатора")

        cursor.execute(
            'UPDATE rooms SET show_results = ? WHERE id = ?',
            (1 if show_results else 0, room_id)
        )

    return {"room_id": room_id, "show_results": show_results}


def get_room_results(room_id, admin_code):
    """Возвращает все пары жеребьёвки для организатора.
    Бросает ValueError при пустом admin_code,
    RoomNotFoundError если комнаты нет,
    AdminCodeInvalidError если admin_code не совпал,
    ResultsNotAllowedError если галочка «показывать результаты» не поставлена,
    ShuffleNotDoneError если жеребьёвка ещё не проводилась."""
    if not isinstance(admin_code, str) or not admin_code.strip():
        raise ValueError("Поле admin_code обязательно и не может быть пустым")

    with db_cursor() as cursor:
        cursor.execute(
            'SELECT admin_code, show_results FROM rooms WHERE id = ?',
            (room_id,)
        )
        room = cursor.fetchone()
        if room is None:
            raise RoomNotFoundError(f"Комната {room_id} не найдена")

        if not room['admin_code'] or not secrets.compare_digest(
                room['admin_code'].encode('utf-8'),
                admin_code.strip().encode('utf-8')):
            raise AdminCodeInvalidError("Неверный код организатора")

        # Главное правило ТЗ: без галочки организатор результатов не видит
        if not room['show_results']:
            raise ResultsNotAllowedError(
                "Результаты скрыты: организатор не поставил галочку")

        cursor.execute(
            'SELECT COUNT(*) FROM assignments WHERE room_id = ?',
            (room_id,)
        )
        if cursor.fetchone()[0] == 0:
            raise ShuffleNotDoneError("Жеребьевка еще не проведена")

        # Соединяем пару с именами дарителя и получателя. Email в ответ
        # не включаем: организатору нужны имена и пожелания, а не контакты.
        cursor.execute('''
            SELECT giver.name AS giver_name,
                   receiver.name AS receiver_name,
                   receiver.wish AS receiver_wish
            FROM assignments AS a
            JOIN participants AS giver ON giver.id = a.giver_id
            JOIN participants AS receiver ON receiver.id = a.receiver_id
            WHERE a.room_id = ?
            ORDER BY a.id
        ''', (room_id,))
        rows = cursor.fetchall()

    return [{"giver": row['giver_name'],
             "receiver": row['receiver_name'],
             "wish": row['receiver_wish']}
            for row in rows]


# ---------- Супер-админ ----------
# Бизнес-смысл: сквозной администратор видит все комнаты и все пары —
# в отличие от организатора, которого ограничивает его галочка.
# Это отдельная служебная функция, не связанная с admin_code комнат.

def get_all_rooms():
    """Список всех комнат для супер-админа (с числом участников).
    admin_code не отдаём: это секрет организатора, супер-админу он не нужен."""
    with db_cursor() as cursor:
        cursor.execute('''
            SELECT r.id, r.title, r.room_code, r.show_results,
                   COUNT(p.id) AS participants_count
            FROM rooms AS r
            LEFT JOIN participants AS p ON p.room_id = r.id
            GROUP BY r.id
            ORDER BY r.id
        ''')
        rows = cursor.fetchall()
    return [dict(row) for row in rows]


def get_all_results(room_id):
    """Все участники комнаты и их подопечные (SQL JOIN) для супер-админа.
    LEFT JOIN: участник без пары (жеребьёвка не проводилась) тоже попадает
    в список, а его receiver остаётся None.
    Бросает RoomNotFoundError если комнаты нет."""
    with db_cursor() as cursor:
        cursor.execute('SELECT id FROM rooms WHERE id = ?', (room_id,))
        if cursor.fetchone() is None:
            raise RoomNotFoundError(f"Комната {room_id} не найдена")

        cursor.execute('''
            SELECT giver.name AS giver_name,
                   receiver.name AS receiver_name,
                   receiver.wish AS receiver_wish
            FROM participants AS giver
            LEFT JOIN assignments AS a
                   ON a.room_id = giver.room_id AND a.giver_id = giver.id
            LEFT JOIN participants AS receiver ON receiver.id = a.receiver_id
            WHERE giver.room_id = ?
            ORDER BY giver.id
        ''', (room_id,))
        rows = cursor.fetchall()

    return [{"giver": row['giver_name'],
             "receiver": row['receiver_name'],
             "wish": row['receiver_wish']}
            for row in rows]


# ---------- Пользователи и вишлисты ----------

def _validate_email(email):
    """Базовая валидация email: есть @ и точка в домене. Возвращает нормализованный email."""
    if not isinstance(email, str) or '@' not in email or '.' not in email.split('@', 1)[1]:
        raise ValueError("Укажите корректный email")
    return email.strip().lower()


def _validate_password(password):
    """Пароль: непустая строка разумной длины. Открытый пароль нигде не сохраняем."""
    if not isinstance(password, str) or not password:
        raise ValueError("Пароль обязателен и не может быть пустым")
    if len(password) < 6:
        raise ValueError("Пароль должен содержать минимум 6 символов")
    return password


def register_user(email, password, name=None):
    """Регистрирует пользователя. Хранит только хеш пароля (werkzeug.security).
    Бросает ValueError при невалидных данных,
    UserAlreadyExistsError если email уже занят."""
    email = _validate_email(email)
    password = _validate_password(password)

    if name is not None and not isinstance(name, str):
        raise ValueError("Имя должно быть строкой")
    name = name.strip() if isinstance(name, str) else None
    name = name or None

    # generate_password_hash сам выбирает безопасный алгоритм (pbkdf2/scrypt)
    # и добавляет соль — одинаковые пароли дают разные хеши
    password_hash = generate_password_hash(password)

    with db_cursor() as cursor:
        # UNIQUE(email) в базе ловит дубликат, даже при одновременных запросах
        try:
            cursor.execute(
                'INSERT INTO users (email, password_hash, name) VALUES (?, ?, ?)',
                (email, password_hash, name)
            )
        except sqlite3.IntegrityError:
            raise UserAlreadyExistsError("Пользователь с таким email уже зарегистрирован")
        new_id = cursor.lastrowid

    # password_hash наружу не отдаём
    return {"id": new_id, "email": email, "name": name}


def authenticate_user(email, password):
    """Проверяет email/пароль и возвращает пользователя (без хеша).
    Бросает ValueError при невалидных данных,
    InvalidCredentialsError если email не найден или пароль неверный.

    Одинаковая ошибка для «нет пользователя» и «неверный пароль» — чтобы
    нельзя было перебором выяснить, какие email зарегистрированы."""
    if not isinstance(email, str) or not email.strip():
        raise ValueError("Поле email обязательно и не может быть пустым")
    if not isinstance(password, str) or not password:
        raise ValueError("Пароль обязателен и не может быть пустым")
    email = email.strip().lower()

    with db_cursor() as cursor:
        cursor.execute(
            'SELECT id, email, name, password_hash FROM users WHERE email = ?',
            (email,)
        )
        row = cursor.fetchone()

    # check_password_hash сравнивает пароль с хешем за постоянное время
    if row is None or not check_password_hash(row['password_hash'], password):
        raise InvalidCredentialsError("Неверный email или пароль")

    return {"id": row['id'], "email": row['email'], "name": row['name']}


# ---------- Профиль пользователя ----------

def get_user_profile(user_id):
    """Возвращает профиль пользователя по id (без хеша пароля).
    Бросает UserNotFoundError если пользователя нет."""
    with db_cursor() as cursor:
        cursor.execute(
            'SELECT id, email, name, created_at FROM users WHERE id = ?',
            (user_id,)
        )
        row = cursor.fetchone()
    if row is None:
        raise UserNotFoundError(f"Пользователь {user_id} не найден")
    return dict(row)


def update_user_profile(user_id, name=None, password=None):
    """Редактирует профиль: имя и/или пароль (оба необязательны).
    Бросает ValueError при невалидных данных,
    UserNotFoundError если пользователя нет.
    Возвращает обновлённый профиль без хеша пароля.

    Переданные поля меняются, непереданные (None) — остаются прежними."""
    if name is not None and not isinstance(name, str):
        raise ValueError("Имя должно быть строкой")
    if name is not None:
        name = name.strip() or None

    if password is not None:
        password = _validate_password(password)
        password_hash = generate_password_hash(password)
    else:
        password_hash = None

    with db_cursor() as cursor:
        cursor.execute('SELECT id FROM users WHERE id = ?', (user_id,))
        if cursor.fetchone() is None:
            raise UserNotFoundError(f"Пользователь {user_id} не найден")

        # Частичное обновление: COALESCE оставляет текущее значение,
        # если новое не передано (None). Так PUT не затирает поля нулём.
        cursor.execute(
            'UPDATE users SET name = COALESCE(?, name), '
            'password_hash = COALESCE(?, password_hash) WHERE id = ?',
            (name, password_hash, user_id)
        )
        cursor.execute(
            'SELECT id, email, name, created_at FROM users WHERE id = ?',
            (user_id,)
        )
        row = cursor.fetchone()
    return dict(row)


# ---------- Вишлист ----------

def _validate_wishlist_price(price):
    """Стоимость подарка: необязательное неотрицательное число.
    Возвращает float или None. bool отсекаем отдельно (в Python bool — число)."""
    if price is None or price == '':
        return None
    if isinstance(price, bool) or not isinstance(price, (int, float)):
        raise ValueError("Стоимость должна быть числом")
    price = float(price)
    if price < 0:
        raise ValueError("Стоимость не может быть отрицательной")
    return price


def _validate_wishlist_rating(rating):
    """Степень желанности: необязательное целое от 1 до 5.
    Возвращает int или None. bool отсекаем отдельно (в Python bool — число)."""
    if rating is None or rating == '':
        return None
    if isinstance(rating, bool) or not isinstance(rating, int):
        raise ValueError("Желательность должна быть целым числом от 1 до 5")
    if not 1 <= rating <= 5:
        raise ValueError("Желательность должна быть от 1 до 5")
    return rating


def add_wishlist_item(user_id, title, description=None, url=None,
                      price=None, rating=None):
    """Добавляет подарок в вишлист пользователя.
    Бросает ValueError при невалидных данных,
    UserNotFoundError если пользователя нет."""
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Название подарка обязательно и не может быть пустым")
    title = title.strip()

    if description is not None and not isinstance(description, str):
        raise ValueError("Описание должно быть строкой")
    description = description.strip() if isinstance(description, str) else None
    description = description or None

    if url is not None and not isinstance(url, str):
        raise ValueError("Ссылка должна быть строкой")
    url = url.strip() if isinstance(url, str) else None
    url = url or None

    price = _validate_wishlist_price(price)
    rating = _validate_wishlist_rating(rating)

    with db_cursor() as cursor:
        cursor.execute('SELECT id FROM users WHERE id = ?', (user_id,))
        if cursor.fetchone() is None:
            raise UserNotFoundError(f"Пользователь {user_id} не найден")

        cursor.execute(
            'INSERT INTO wishlists (user_id, title, description, url, price, rating) '
            'VALUES (?, ?, ?, ?, ?, ?)',
            (user_id, title, description, url, price, rating)
        )
        new_id = cursor.lastrowid

    return {"id": new_id, "user_id": user_id, "title": title,
            "description": description, "url": url,
            "price": price, "rating": rating}


def get_wishlist(user_id):
    """Список подарков пользователя (порядок добавления).
    Бросает UserNotFoundError если пользователя нет."""
    with db_cursor() as cursor:
        cursor.execute('SELECT id FROM users WHERE id = ?', (user_id,))
        if cursor.fetchone() is None:
            raise UserNotFoundError(f"Пользователь {user_id} не найден")

        cursor.execute(
            'SELECT id, user_id, title, description, url, price, rating, created_at '
            'FROM wishlists WHERE user_id = ? ORDER BY id',
            (user_id,)
        )
        rows = cursor.fetchall()
    return [dict(row) for row in rows]


def update_wishlist_item(user_id, item_id, title=None, description=None,
                         url=None, price=None, rating=None):
    """Редактирует подарок пользователя.
    Бросает ValueError при невалидных данных,
    UserNotFoundError если пользователя нет,
    WishlistItemNotFoundError если подарка нет ИЛИ он принадлежит другому
    пользователю (чужой подарок редактировать нельзя).

    Переданные поля меняются, непереданные (None) — остаются прежними.
    title нельзя очистить: если передан пустым — ошибка валидации."""
    with db_cursor() as cursor:
        cursor.execute('SELECT id FROM users WHERE id = ?', (user_id,))
        if cursor.fetchone() is None:
            raise UserNotFoundError(f"Пользователь {user_id} не найден")

        # Подарок должен существовать и принадлежать этому пользователю
        cursor.execute(
            'SELECT id FROM wishlists WHERE id = ? AND user_id = ?',
            (item_id, user_id)
        )
        if cursor.fetchone() is None:
            raise WishlistItemNotFoundError("Подарок не найден в вашем вишлисте")

        # Валидация только переданных полей (None = «не менять»)
        if title is not None:
            if not isinstance(title, str) or not title.strip():
                raise ValueError("Название подарка обязательно и не может быть пустым")
            title = title.strip()

        if description is not None:
            if not isinstance(description, str):
                raise ValueError("Описание должно быть строкой")
            description = description.strip() or None

        if url is not None:
            if not isinstance(url, str):
                raise ValueError("Ссылка должна быть строкой")
            url = url.strip() or None

        if price is not None:
            price = _validate_wishlist_price(price)

        if rating is not None:
            rating = _validate_wishlist_rating(rating)

        # COALESCE оставляет текущее значение, если новое не передано (None).
        # Так PUT не затирает поля, которых нет в запросе.
        cursor.execute(
            'UPDATE wishlists SET '
            'title = COALESCE(?, title), '
            'description = COALESCE(?, description), '
            'url = COALESCE(?, url), '
            'price = COALESCE(?, price), '
            'rating = COALESCE(?, rating) '
            'WHERE id = ? AND user_id = ?',
            (title, description, url, price, rating, item_id, user_id)
        )

        cursor.execute(
            'SELECT id, user_id, title, description, url, price, rating, created_at '
            'FROM wishlists WHERE id = ?',
            (item_id,)
        )
        row = cursor.fetchone()

    return dict(row)


def delete_wishlist_item(user_id, item_id):
    """Удаляет подарок пользователя по id.
    Бросает UserNotFoundError если пользователя нет,
    WishlistItemNotFoundError если подарка нет ИЛИ он принадлежит другому
    пользователю (чужой подарок удалить нельзя)."""
    with db_cursor() as cursor:
        cursor.execute('SELECT id FROM users WHERE id = ?', (user_id,))
        if cursor.fetchone() is None:
            raise UserNotFoundError(f"Пользователь {user_id} не найден")

        # Удаляем строго в рамках user_id — чужие записи недостижимы
        cursor.execute(
            'DELETE FROM wishlists WHERE id = ? AND user_id = ?',
            (item_id, user_id)
        )
        if cursor.rowcount == 0:
            raise WishlistItemNotFoundError("Подарок не найден в вашем вишлисте")
    return {"id": item_id, "deleted": True}


if __name__ == '__main__':
    # Возможность инициализировать базу отдельно: python db.py
    logging.basicConfig(level=logging.INFO)
    init_db()
    logger.info('База данных готова.')
