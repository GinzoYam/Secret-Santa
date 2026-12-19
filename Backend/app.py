import hmac
import logging
import os
from datetime import datetime, timedelta, timezone

import jwt
from flask import Flask, jsonify, request
from flask_cors import CORS

from db import (init_db, create_room, get_room, get_room_by_code, add_participant,
                get_participants, perform_shuffle, get_assignment_result,
                set_show_results, get_room_results,
                get_all_rooms, get_all_results,
                register_user, authenticate_user,
                get_user_profile, update_user_profile,
                add_wishlist_item, get_wishlist, delete_wishlist_item,
                update_wishlist_item,
                require_room_admin, finish_room, get_room_stats,
                leave_room, get_my_games,
                RoomNotFoundError, DuplicateError, ParticipantNotFoundError,
                ShuffleNotDoneError, AdminCodeInvalidError,
                ResultsNotAllowedError, UserAlreadyExistsError,
                InvalidCredentialsError, UserNotFoundError,
                NotRoomAdminError, WishlistItemNotFoundError,
                RoomAlreadyFinishedError, CannotLeaveRoomError)
from notifications import notify_participants

app = Flask(__name__)
CORS(app)

logger = logging.getLogger(__name__)

# ---------- JWT ----------
# Секрет подписи токена. В реальном проекте задаётся переменной окружения,
# учебный дефолт — только для локального запуска (токены с ним подделываемы).
JWT_SECRET = os.environ.get('JWT_SECRET', 'dev-secret-change-me-0123456789abcdef')
JWT_ALGORITHM = 'HS256'
JWT_EXPIRES_HOURS = int(os.environ.get('JWT_EXPIRES_HOURS', '24'))


def create_access_token(user):
    """Выпускает JWT-токен для пользователя. В payload — id и email (sub)."""
    now = datetime.now(timezone.utc)
    payload = {
        'sub': str(user['id']),
        'email': user['email'],
        'iat': now,
        'exp': now + timedelta(hours=JWT_EXPIRES_HOURS),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    # PyJWT < 2 возвращает bytes — приводим к str для JSON
    return token if isinstance(token, str) else token.decode('utf-8')


def current_user_id():
    """Достаёт id пользователя из JWT в заголовке Authorization: Bearer <token>.
    Возвращает id (int) либо None, если токена нет / он невалиден или истёк.
    Единая точка проверки подлинности для защищённых ручек профиля/вишлиста."""
    header = request.headers.get('Authorization', '')
    if not header.startswith('Bearer '):
        return None
    token = header[len('Bearer '):].strip()
    if not token:
        return None
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return int(payload['sub'])
    except (jwt.PyJWTError, KeyError, ValueError):
        # Невалидная подпись, истёкший срок, битый payload — все случаи 401
        return None


def require_user():
    """Проверяет JWT. Возвращает (user_id, None) если доступ разрешён,
    иначе (None, (ответ, статус)) с 401."""
    user_id = current_user_id()
    if user_id is None:
        return None, error_response("Требуется авторизация", 401)
    return user_id, None


# ---------- Супер-админ ----------
# Бизнес-смысл: служебный доступ ко всем комнатам и всем парам.
# Учебная реализация: пароль зашит в код, токен — фиксированный «фейковый».
# В реальном проекте пароль хранился бы в переменной окружения (хеш), а токен
# был бы подписанным (JWT) и с ограниченным сроком жизни.
SUPERADMIN_PASSWORD = 'admin123'
SUPERADMIN_TOKEN = 'superadmin-fake-token'

# Бизнес-смысл: это бэкенд приложения «Тайный Санта».
# Пользователь создаёт комнату, приглашённые участники присоединяются к ней,
# и каждому участнику потом назначается получатель подарка.
#
# init_db() вызывается при ИМПОРТЕ модуля, а не только в __main__.
# Благодаря CREATE TABLE IF NOT EXISTS повторный вызов безопасен.
# Плюс: тесты (и любой другой запуск сервера) получают готовую базу
# без необходимости лезть в код — принцип чёрного ящика.
init_db()


def error_response(message, status):
    """Единый формат ошибок для всего API: {'success': False, 'error': текст}.
    Фронтенд всегда знает, где искать текст ошибки, — единый контракт."""
    return jsonify({"success": False, "error": message}), status


def json_body():
    """Тело запроса как JSON-объект (безопасная замена request.get_json() or {}).

    Причина: если клиент прислал JSON-массив/строку/число, то `data.get(...)`
    падает с AttributeError и клиент получает HTML-страницу 500 вместо
    единого формата ошибки. Здесь такой случай сводится к пустому объекту —
    дальше сработает обычная валидация обязательных полей (400)."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def superadmin_token_from_request():
    """Достаёт токен супер-админа из заголовка Authorization: Bearer <token>.
    Дополнительно принимаем X-Superadmin-Token — удобно для curl и тестов."""
    header = request.headers.get('Authorization', '')
    if header.startswith('Bearer '):
        return header[len('Bearer '):].strip()
    return request.headers.get('X-Superadmin-Token', '').strip()


def require_superadmin():
    """Проверяет токен супер-админа.
    Возвращает (None, None) если доступ разрешён, иначе (ответ, статус)."""
    token = superadmin_token_from_request()
    if not token:
        return error_response("Требуется токен супер-админа", 401)
    # compare_digest — постоянное время сравнения (токен — секрет).
    # Кодируем в bytes: compare_digest не принимает не-ASCII str
    # (например, токен с кириллицей иначе дал бы TypeError -> 500).
    if not hmac.compare_digest(token.encode('utf-8'),
                               SUPERADMIN_TOKEN.encode('utf-8')):
        return error_response("Неверный токен супер-админа", 401)
    return None, None


@app.route('/')
def home():
    """Проверка живости сервера (health-check): фронт или разработчик
    могут убедиться, что бэкенд запущен, не трогая базу данных."""
    try:
        return "Backend is working!"
    except Exception:
        # Сюда теоретически попасть сложно, но по единому стандарту
        # каждый эндпоинт должен уметь отчитаться об ошибке в лог
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


# ---------- Аккаунты: регистрация и вход ----------
# Бизнес-логика: пользователь регистрируется (email + пароль), пароль хранится
# только в виде хеша. Вход выдаёт JWT-токен — им клиент подтверждает личность
# в защищённых запросах (заголовок Authorization: Bearer <token>).

@app.route('/api/register', methods=['POST'])
def register_endpoint():
    """Регистрация. Тело: {'email', 'password', 'name' (необязательно)}."""
    data = json_body()
    email = data.get('email')
    password = data.get('password')
    name = data.get('name')

    if not isinstance(email, str) or not email.strip():
        return error_response("Поле email обязательно и не может быть пустым", 400)
    if not isinstance(password, str) or not password:
        return error_response("Поле password обязательно и не может быть пустым", 400)

    try:
        user = register_user(email, password, name)
        # 201 Created: аккаунт создан. Пароль и его хеш не возвращаем.
        return jsonify({
            "success": True,
            "data": user,
            "message": "Пользователь зарегистрирован"
        }), 201
    except ValueError as e:              # невалидные email/пароль -> 400
        return error_response(str(e), 400)
    except UserAlreadyExistsError as e:  # email занят -> 409 Conflict
        return error_response(str(e), 409)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


@app.route('/api/login', methods=['POST'])
def login_endpoint():
    """Вход. Тело: {'email', 'password'}. Возвращает JWT-токен и данные пользователя."""
    data = json_body()
    email = data.get('email')
    password = data.get('password')

    if not isinstance(email, str) or not email.strip():
        return error_response("Поле email обязательно и не может быть пустым", 400)
    if not isinstance(password, str) or not password:
        return error_response("Поле password обязательно и не может быть пустым", 400)

    try:
        user = authenticate_user(email, password)
        token = create_access_token(user)
        return jsonify({
            "success": True,
            "data": {"token": token, "user": user},
            "message": "Вход выполнен"
        })
    except ValueError as e:              # невалидные данные -> 400
        return error_response(str(e), 400)
    except InvalidCredentialsError:      # email/пароль не совпали -> 401
        return error_response("Неверный email или пароль", 401)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


# ---------- Профиль пользователя (требует JWT) ----------
# Бизнес-логика: авторизованный пользователь смотрит и редактирует свой профиль.
# Личность определяется токеном (sub = user id), поэтому чужой профиль недоступен.

@app.route('/api/profile', methods=['GET'])
def get_profile_endpoint():
    """Профиль текущего пользователя. Требует заголовок Authorization: Bearer <token>."""
    user_id, denied = require_user()
    if denied is not None:
        return denied

    try:
        profile = get_user_profile(user_id)
        return jsonify({"success": True, "data": profile})
    except UserNotFoundError:
        return error_response("Пользователь не найден", 404)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


@app.route('/api/profile', methods=['PUT'])
def update_profile_endpoint():
    """Редактирование профиля. Тело: {'name', 'password'} — оба необязательны.
    Переданные поля обновляются, остальные остаются прежними."""
    user_id, denied = require_user()
    if denied is not None:
        return denied

    data = json_body()
    name = data.get('name')
    password = data.get('password')

    try:
        profile = update_user_profile(user_id, name=name, password=password)
        return jsonify({
            "success": True,
            "data": profile,
            "message": "Профиль обновлён"
        })
    except ValueError as e:              # невалидное имя/пароль -> 400
        return error_response(str(e), 400)
    except UserNotFoundError:
        return error_response("Пользователь не найден", 404)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


# ---------- Вишлист (требует JWT) ----------
# Бизнес-логика: пользователь ведёт список желанных подарков. Подарки привязаны
# к user_id из токена, поэтому чужой вишлист ни увидеть, ни изменить нельзя.

@app.route('/api/wishlist', methods=['GET'])
def get_wishlist_endpoint():
    """Список подарков текущего пользователя."""
    user_id, denied = require_user()
    if denied is not None:
        return denied

    try:
        items = get_wishlist(user_id)
        return jsonify({"success": True, "data": items})
    except UserNotFoundError:
        return error_response("Пользователь не найден", 404)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


@app.route('/api/wishlist', methods=['POST'])
def add_wishlist_item_endpoint():
    """Добавить подарок. Тело: {'title', 'description'?, 'url'?}."""
    user_id, denied = require_user()
    if denied is not None:
        return denied

    data = json_body()
    title = data.get('title')
    description = data.get('description')
    url = data.get('url')
    price = data.get('price')
    rating = data.get('rating')

    if not isinstance(title, str) or not title.strip():
        return error_response("Название подарка обязательно и не может быть пустым", 400)

    try:
        item = add_wishlist_item(user_id, title,
                                 description=description, url=url,
                                 price=price, rating=rating)
        return jsonify({
            "success": True,
            "data": item,
            "message": "Подарок добавлен"
        }), 201
    except ValueError as e:              # невалидные данные -> 400
        return error_response(str(e), 400)
    except UserNotFoundError:
        return error_response("Пользователь не найден", 404)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


@app.route('/api/wishlist/<int:item_id>', methods=['PUT'])
def update_wishlist_item_endpoint(item_id):
    """Редактировать подарок из своего вишлиста по id.
    Тело: {'title'?, 'description'?, 'url'?, 'price'?, 'rating'?} —
    все поля необязательны, переданные обновляются, остальные не меняются."""
    user_id, denied = require_user()
    if denied is not None:
        return denied

    data = json_body()
    title = data.get('title')
    description = data.get('description')
    url = data.get('url')
    price = data.get('price')
    rating = data.get('rating')

    try:
        item = update_wishlist_item(user_id, item_id, title=title,
                                    description=description, url=url,
                                    price=price, rating=rating)
        return jsonify({
            "success": True,
            "data": item,
            "message": "Подарок обновлён"
        })
    except ValueError as e:              # невалидные данные -> 400
        return error_response(str(e), 400)
    except UserNotFoundError:
        return error_response("Пользователь не найден", 404)
    except WishlistItemNotFoundError:    # нет подарка или он чужой -> 404
        return error_response("Подарок не найден в вашем вишлисте", 404)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


@app.route('/api/wishlist/<int:item_id>', methods=['DELETE'])
def delete_wishlist_item_endpoint(item_id):
    """Удалить подарок из своего вишлиста по id."""
    user_id, denied = require_user()
    if denied is not None:
        return denied

    try:
        result = delete_wishlist_item(user_id, item_id)
        return jsonify({
            "success": True,
            "data": result,
            "message": "Подарок удалён"
        })
    except UserNotFoundError:
        return error_response("Пользователь не найден", 404)
    except WishlistItemNotFoundError:    # нет подарка или он чужой -> 404
        return error_response("Подарок не найден в вашем вишлисте", 404)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)
# Бизнес-логика: комната — это «сессия Тайного Санты». У неё есть название
# для людей и уникальный код (room_code), по которому участники найдут её.

@app.route('/api/rooms', methods=['POST'])
def create_room_endpoint():
    """Создание комнаты. Требует JWT: создатель становится организатором
    (admin_id), только он сможет провести жеребьёвку."""
    user_id, denied = require_user()
    if denied is not None:
        return denied

    data = json_body()
    title = data.get('title')
    budget = data.get('budget')
    event_date = data.get('event_date')
    rules = data.get('rules')

    # Быстрая проверка на уровне эндпоинта: отсекаем явный мусор до похода в базу,
    # чтобы не тратить ресурсы на заведомо невалидный запрос
    if not isinstance(title, str) or not title.strip():
        return error_response("Название комнаты обязательно и не может быть пустым", 400)

    try:
        # admin_id берём из токена, а не из тела запроса: клиент не может
        # назначить организатором другого пользователя
        room = create_room(title, budget=budget, event_date=event_date,
                           rules=rules, admin_id=user_id)

        # Организатор автоматически становится участником своей игры:
        # созданная комната сразу привязана к его аккаунту и видна в «Мои игры».
        # Если добавить не удалось — комнату всё равно возвращаем (создание уже
        # состоялось), но фиксируем проблему в логе.
        try:
            profile = get_user_profile(user_id)
            # Имя участника: имя профиля, иначе — часть email до «@»
            name = (profile.get('name') or '').strip() or profile['email'].split('@')[0]
            add_participant(room['id'], name, profile['email'], None, user_id=user_id)
        except Exception:
            logger.exception("Не удалось добавить организатора участником комнаты")

        # 201 Created — REST-конвенция: «ресурс успешно создан»
        return jsonify({
            "success": True,
            "data": room,
            "message": "Комната создана"
        }), 201
    except ValueError as e:      # ошибка валидации -> 400 Bad Request
        return error_response(str(e), 400)
    except DuplicateError:       # конфликт уникальности -> 409 Conflict
        # Случай, когда сгенерированный код совпал с существующей комнатой
        return error_response(
            "Конфликт уникального кода (попробуйте создать комнату ещё раз)", 409)
    except Exception:
        # ВАЖНО: логируем ошибку, а не глотаем её.
        # Пользователь видит нейтральное сообщение, а разработчик — traceback в логе
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


@app.route('/api/rooms/<int:room_id>', methods=['GET'])
def get_room_endpoint(room_id):
    """Получение информации о комнате по её id.
    Используется, когда участник открыл комнату и нужно показать её название/код."""
    try:
        room = get_room(room_id)
        return jsonify({"success": True, "data": room})
    except RoomNotFoundError:    # 404, а не 500 — это ожидаемая ситуация,
        return error_response("Комната не найдена", 404)   # а не поломка сервера
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


@app.route('/api/rooms/by-code/<room_code>', methods=['GET'])
def get_room_by_code_endpoint(room_code):
    """Поиск комнаты по публичному коду (room_code) — чтобы участник мог войти
    в игру, зная только код, который дал организатор. Публичный эндпоинт:
    авторизация не нужна. admin_code не отдаётся (см. get_room)."""
    # Код комнаты — буквы/цифры, обычно 6 символов. Явный мусор отсекаем до базы.
    if not isinstance(room_code, str) or not room_code.strip() or len(room_code) > 32:
        return error_response("Некорректный код комнаты", 400)

    try:
        room = get_room_by_code(room_code)
        return jsonify({"success": True, "data": room})
    except RoomNotFoundError:
        return error_response("Комната с таким кодом не найдена", 404)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


# ---------- Завершение игры ----------
# Бизнес-логика: организатор вручную завершает игру. Момент завершения
# фиксируется один раз (finished_at) и дальше не меняется — это факт истории.

@app.route('/api/rooms/<int:room_id>/finish', methods=['POST'])
def finish_room_endpoint(room_id):
    """Завершение игры. Доступно только организатору комнаты (JWT организатора).
    Фиксирует время окончания (finished_at)."""
    user_id, denied = require_user()
    if denied is not None:
        return denied

    try:
        # Право на завершение — как и на жеребьёвку: только создатель комнаты
        require_room_admin(room_id, user_id)
        room = finish_room(room_id)
        return jsonify({
            "success": True,
            "data": room,
            "message": "Игра завершена"
        })
    except RoomNotFoundError:            # комнаты нет -> 404
        return error_response("Комната не найдена", 404)
    except NotRoomAdminError:            # не организатор -> 403
        return error_response("Завершить игру может только организатор комнаты", 403)
    except RoomAlreadyFinishedError:     # повторное завершение -> 409
        return error_response("Игра в этой комнате уже завершена", 409)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


# ---------- Статистика игры ----------
# Бизнес-логика: по итогам игры показываем время игры, число участников и
# «твой подопечный». Статистика доступна всем, но чтобы узнать своего
# подопечного, нужно представиться: email в query (?email=...) или JWT.

@app.route('/api/rooms/<int:room_id>/stats', methods=['GET'])
def get_room_stats_endpoint(room_id):
    """Статистика комнаты: время игры, число участников, твой подопечный.
    Тело не требуется. Кто я — определяем по ?email=... или по JWT (если он есть)."""
    # email можно передать в query, чтобы узнать подопечного без аккаунта.
    # Если email не задан — пробуем опознать пользователя по JWT (user_id).
    email = request.args.get('email')
    user_id = current_user_id()

    try:
        stats = get_room_stats(room_id, email=email, user_id=user_id)
        return jsonify({"success": True, "data": stats})
    except RoomNotFoundError:
        return error_response("Комната не найдена", 404)
    except ParticipantNotFoundError:
        return error_response("Участник с таким email не найден", 404)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


# ---------- Участники ----------
# Бизнес-логика: участник — человек, присоединившийся к комнате. Он указывает
# имя, email (идентификатор — один email = один вход в комнату) и пожелание
# к подарку, которое увидит его Тайный Санта.

@app.route('/api/rooms/<int:room_id>/users', methods=['POST'])
def add_participant_endpoint(room_id):
    """Регистрация участника в комнате — аналог формы «Присоединиться».

    Привязка к аккаунту происходит ТОЛЬКО если человек вступает сам: email
    в форме совпадает с email залогиненного пользователя. Если организатор
    добавляет другого человека, участие создаётся без привязки — иначе чужой
    аккаунт «прилип» бы к добавленной записи."""
    # Авторизация необязательна: участник может присоединиться и без аккаунта.
    # current_user_id() вернёт None, если токена нет или он невалиден.
    user_id = current_user_id()

    data = json_body()
    name = data.get('name')
    email = data.get('email')
    wish = data.get('wish')

    # Валидация на уровне эндпоинта (дублирует db.py — это нормально:
    # эндпоинт отсеивает мусор до похода в базу, db.py — последняя инстанция)
    if not isinstance(name, str) or not name.strip():
        return error_response("Поле name обязательно и не может быть пустым", 400)
    if not isinstance(email, str) or '@' not in email or '.' not in email.split('@', 1)[1]:
        return error_response("Укажите корректный email", 400)

    # Привязываем к аккаунту, только если вступающий — это сам залогиненный
    # пользователь (email формы = email его аккаунта). Иначе — без привязки.
    bind_user_id = None
    if user_id is not None:
        try:
            profile = get_user_profile(user_id)
            if profile['email'].strip().lower() == email.strip().lower():
                bind_user_id = user_id
        except UserNotFoundError:
            bind_user_id = None

    try:
        participant = add_participant(room_id, name, email, wish, user_id=bind_user_id)
        return jsonify({
            "success": True,
            "data": participant,
            "message": "Участник добавлен"
        }), 201
    except ValueError as e:          # невалидные данные -> 400
        return error_response(str(e), 400)
    except RoomNotFoundError:        # человек присоединяется к несуществующей комнате
        return error_response("Комната не найдена", 404)
    except DuplicateError as e:      # этот email уже участвует в комнате -> 409
        return error_response(str(e), 409)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


@app.route('/api/rooms/<int:room_id>/leave', methods=['POST'])
def leave_room_endpoint(room_id):
    """Выход из игры: участник покидает комнату, его привязка к аккаунту
    исчезает. Требует JWT (покинуть можно только собственное участие).
    После жеребьёвки выйти нельзя — пары уже зафиксированы."""
    user_id, denied = require_user()
    if denied is not None:
        return denied

    try:
        result = leave_room(room_id, user_id)
        return jsonify({
            "success": True,
            "data": result,
            "message": "Вы покинули игру"
        })
    except RoomNotFoundError:
        return error_response("Комната не найдена", 404)
    except ParticipantNotFoundError:
        return error_response("Вы не участвуете в этой комнате", 404)
    except CannotLeaveRoomError as e:    # жеребьёвка уже проведена -> 409
        return error_response(str(e), 409)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


@app.route('/api/my-games', methods=['GET'])
def my_games_endpoint():
    """Список игр, в которые вступил текущий аккаунт.
    Требует JWT. После ухода или завершения игры привязка снимается,
    и комната пропадает из списка."""
    user_id, denied = require_user()
    if denied is not None:
        return denied

    try:
        games = get_my_games(user_id)
        return jsonify({"success": True, "data": games})
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


@app.route('/api/rooms/<int:room_id>/users', methods=['GET'])
def get_participants_endpoint(room_id):
    """Список участников комнаты — экран «Кто уже в игре».
    Нужен организатору, чтобы видеть, сколько человек присоединилось."""
    try:
        participants = get_participants(room_id)
        return jsonify({"success": True, "data": participants})
    except RoomNotFoundError:
        return error_response("Комната не найдена", 404)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


# ---------- Жеребьёвка ----------
# Бизнес-логика: жеребьёвка проводится один раз по кнопке организатора.
# После неё каждый участник — Тайный Санта ровно одного человека.
# Повторное перемешивание запрещено, чтобы не ломать уже разосланные роли.

@app.route('/api/rooms/<int:room_id>/shuffle', methods=['POST'])
def shuffle_endpoint(room_id):
    """Проведение жеребьёвки — аналог кнопки «Провести жеребьёвку».
    Требует JWT организатора: жеребьёвку запускает только создатель комнаты.
    Пары в ответе НЕ отдаём: они секретны.
    Сразу после записи пар участникам «отправляются» письма (запись в лог)."""
    user_id, denied = require_user()
    if denied is not None:
        return denied

    try:
        # Право на жеребьёвку подтверждается токеном: только организатор
        # (создатель комнаты) может её запустить.
        require_room_admin(room_id, user_id)
        count = perform_shuffle(room_id)
    except RoomNotFoundError:        # жеребьёвка в несуществующей комнате
        return error_response("Комната не найдена", 404)
    except NotRoomAdminError:        # чужой не должен запускать жеребьёвку
        return error_response("Жеребьёвку может провести только организатор комнаты", 403)
    except DuplicateError:           # повторная жеребьёвка -> 409 Conflict
        return error_response("Жеребьёвка уже была проведена — перемешивать нельзя", 409)
    except ValueError as e:          # меньше 3 участников -> 400
        return error_response(str(e), 400)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)

    # Жеребьёвка уже зафиксирована в базе. Сбой рассылки не должен
    # превращать успешную жеребьёвку в ошибку 500 (повторный запрос
    # получил бы 409), поэтому письма отправляем отдельно и ловим ошибку.
    notified = 0
    notifications_error = None
    try:
        notified = notify_participants(room_id)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        notifications_error = "Письма не отправлены"

    response = {
        "success": True,
        "message": "Жеребьёвка проведена",
        "pairs_count": count,
        "notifications_sent": notified
    }
    if notifications_error:
        response["warning"] = notifications_error
    return jsonify(response)


# ---------- Результат участника ----------
# Бизнес-логика: после жеребьёвки участник узнаёт, кому дарить подарок.
# POST, а не GET, чтобы email не светился в URL-строке браузера и не попадал
# в историю браузера / логи сервера — это безопаснее для персональных данных.

@app.route('/api/rooms/<int:room_id>/result', methods=['POST'])
def get_result_endpoint(room_id):
    """Узнать, кому дарить подарок. Тело запроса: {'email': '...'}."""
    data = json_body()
    email = data.get('email')

    # Отсекаем явный мусор до похода в базу — email обязателен
    if not isinstance(email, str) or not email.strip():
        return error_response("Поле email обязательно и не может быть пустым", 400)

    try:
        receiver = get_assignment_result(room_id, email)
        return jsonify({
            "success": True,
            "data": receiver,
            "message": "Результат жеребьёвки получен"
        })
    except RoomNotFoundError:            # комнаты нет -> 404
        return error_response("Комната не найдена", 404)
    except ParticipantNotFoundError:     # email не в этой комнате -> 404
        return error_response("Участник с таким email не найден", 404)
    except ShuffleNotDoneError:          # пары ещё не разыграны -> 400
        return error_response("Жеребьевка еще не проведена", 400)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


# ---------- Результаты жеребьёвки для организатора ----------
# Бизнес-логика из ТЗ: организатор видит результаты жеребьёвки, ТОЛЬКО если
# поставил специальную галочку. Право организатора подтверждается admin_code,
# который выдаётся один раз при создании комнаты и больше нигде не светится.

@app.route('/api/rooms/<int:room_id>/results/settings', methods=['PUT'])
def update_results_settings_endpoint(room_id):
    """Галочка организатора: {'admin_code': '...', 'show_results': true/false}."""
    data = json_body()
    admin_code = data.get('admin_code')
    show_results = data.get('show_results')

    if not isinstance(admin_code, str) or not admin_code.strip():
        return error_response("Поле admin_code обязательно и не может быть пустым", 400)
    if not isinstance(show_results, bool):
        return error_response("Поле show_results должно быть true или false", 400)

    try:
        settings = set_show_results(room_id, admin_code, show_results)
        return jsonify({
            "success": True,
            "data": settings,
            "message": "Настройки показа результатов обновлены"
        })
    except RoomNotFoundError:
        return error_response("Комната не найдена", 404)
    except AdminCodeInvalidError:       # чужой не должен включать показ результатов
        return error_response("Неверный код организатора", 403)
    except ValueError as e:
        return error_response(str(e), 400)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


@app.route('/api/rooms/<int:room_id>/results', methods=['POST'])
def get_room_results_endpoint(room_id):
    """Все пары жеребьёвки для организатора. Тело: {'admin_code': '...'}.
    POST, как и /result, чтобы секретный код не попадал в URL и логи."""
    data = json_body()
    admin_code = data.get('admin_code')

    if not isinstance(admin_code, str) or not admin_code.strip():
        return error_response("Поле admin_code обязательно и не может быть пустым", 400)

    try:
        results = get_room_results(room_id, admin_code)
        return jsonify({
            "success": True,
            "data": results,
            "message": "Результаты жеребьёвки получены"
        })
    except RoomNotFoundError:
        return error_response("Комната не найдена", 404)
    except AdminCodeInvalidError:
        return error_response("Неверный код организатора", 403)
    except ResultsNotAllowedError:      # галочка не поставлена -> секретность важнее
        return error_response(
            "Результаты скрыты: организатор не поставил галочку", 403)
    except ShuffleNotDoneError:
        return error_response("Жеребьевка еще не проведена", 400)
    except ValueError as e:
        return error_response(str(e), 400)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


# ---------- Супер-админ: API ----------
# Пароль проверяется на входе, взамен выдаётся «фейковый» токен.
# Все остальные служебные ручки требуют этот токен в заголовке.

@app.route('/api/superadmin/login', methods=['POST'])
def superadmin_login_endpoint():
    """Вход супер-админа. Тело: {'password': '...'}.
    Возвращает фейковый токен, который принимают остальные ручки."""
    data = json_body()
    password = data.get('password')

    if not isinstance(password, str) or not password:
        return error_response("Поле password обязательно и не может быть пустым", 400)

    # compare_digest — постоянное время сравнения пароля.
    # Кодируем в bytes: не-ASCII пароль иначе дал бы TypeError -> 500.
    if not hmac.compare_digest(password.encode('utf-8'),
                               SUPERADMIN_PASSWORD.encode('utf-8')):
        return error_response("Неверный пароль супер-админа", 401)

    return jsonify({
        "success": True,
        "data": {"token": SUPERADMIN_TOKEN},
        "message": "Вход выполнен"
    })


@app.route('/api/superadmin/rooms', methods=['GET'])
def superadmin_rooms_endpoint():
    """Список всех комнат. Требует токен супер-админа."""
    denied, status = require_superadmin()
    if denied is not None:
        return denied, status

    try:
        rooms = get_all_rooms()
        return jsonify({"success": True, "data": rooms})
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


@app.route('/api/superadmin/rooms/<int:room_id>/results', methods=['GET'])
def superadmin_room_results_endpoint(room_id):
    """Все участники комнаты и их подопечные (SQL JOIN). Требует токен."""
    denied, status = require_superadmin()
    if denied is not None:
        return denied, status

    try:
        results = get_all_results(room_id)
        return jsonify({"success": True, "data": results})
    except RoomNotFoundError:
        return error_response("Комната не найдена", 404)
    except Exception:
        logger.exception("Необработанная ошибка запроса")
        return error_response("Внутренняя ошибка", 500)


if __name__ == '__main__':
    # Логи (в т.ч. «письма» из notifications.py) должны быть видны в консоли
    logging.basicConfig(level=logging.INFO)
    app.run(debug=True, use_reloader=False, port=5000)
