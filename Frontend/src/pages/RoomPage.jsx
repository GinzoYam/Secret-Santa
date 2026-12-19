import { useParams, Link, useNavigate } from 'react-router-dom';
import { useState, useEffect, useMemo } from 'react';
import * as api from '../api';
import './RoomPage.css';

const ClockIcon = () => (
  <svg viewBox="0 0 24 24">
    <path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10 10-4.5 10-10S17.5 2 12 2zm0 18c-4.41 0-8-3.59-8-8s3.59-8 8-8 8 3.59 8 8-3.59 8-8 8zm.5-13H11v6l5.2 3.2.8-1.3-4.5-2.7V7z" />
  </svg>
);

const UsersIcon = () => (
  <svg viewBox="0 0 24 24">
    <path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z" />
  </svg>
);

const GiftIcon = () => (
  <svg viewBox="0 0 24 24">
    <path d="M20 6h-2.18c.11-.31.18-.65.18-1 0-1.66-1.34-3-3-3-1.05 0-1.96.54-2.5 1.35l-.5.67-.5-.68C10.96 2.54 10.05 2 9 2 7.34 2 6 3.34 6 5c0 .35.07.69.18 1H4c-1.11 0-1.99.89-1.99 2L2 19c0 1.11.89 2 2 2h16c1.11 0 2-.89 2-2V8c0-1.11-.89-2-2-2zm-5-2c.55 0 1 .45 1 1s-.45 1-1 1-1-.45-1-1 .45-1 1-1zM9 4c.55 0 1 .45 1 1s-.45 1-1 1-1-.45-1-1 .45-1 1-1zm11 15H4v-2h16v2zm0-5H4V8h5.08L7 10.83 8.62 12 11 8.76l1-1.36 1 1.36L15.38 12 17 10.83 14.92 8H20v6z" />
  </svg>
);

const StarIcon = () => (
  <svg className="player-star" viewBox="0 0 24 24" fill="#ffcc00" stroke="#e6a800" strokeWidth="2">
    <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z" />
  </svg>
);

const Snowflake = ({ style, char }) => {
  return (
    <div className="snowflake" style={style}>
      {char}
    </div>
  );
};

function RoomPage() {
  const { id } = useParams();
  const navigate = useNavigate();

  const snowflakes = useMemo(() => {
    const symbols = ['❅', '❆', '★', '🍬', '🍭', '🎄', '🎁', '🔔', '❄️'];
    
    return Array.from({ length: 50 }).map((_, i) => {
      const size = Math.random() * 20 + 10; 
      const left = Math.random() * 100; 
      const duration = Math.random() * 10 + 5; 
      const delay = Math.random() * 10; 
      
      const colors = ['#ffffff', '#ffd700', '#a3e4d7'];
      const color = colors[Math.floor(Math.random() * colors.length)];
      const char = symbols[Math.floor(Math.random() * symbols.length)];

      return {
        id: i,
        char: char,
        style: {
          left: `${left}%`,
          animationDuration: `${duration}s`,
          animationDelay: `${delay}s`,
          fontSize: `${size}px`,
          color: color,
          opacity: Math.random() * 0.6 + 0.3, 
        },
      };
    });
  }, []);

  const [shuffleLoading, setShuffleLoading] = useState(false);
  const [shuffleDone, setShuffleDone] = useState(false);
  const [shuffleError, setShuffleError] = useState('');

  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [wish, setWish] = useState('');

  const [participants, setParticipants] = useState([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const [roomInfo, setRoomInfo] = useState(null);
  const [isFinished, setIsFinished] = useState(false);

  const [activeTab, setActiveTab] = useState('players');

  const [resultEmail, setResultEmail] = useState('');
  const [resultLoading, setResultLoading] = useState(false);
  const [resultError, setResultError] = useState('');
  const [assignmentResult, setAssignmentResult] = useState(null);

  const [adminCode] = useState(() => localStorage.getItem(`room_${id}_admin_code`));
  const [showResults, setShowResults] = useState(() => localStorage.getItem(`room_${id}_show_results`) === 'true');
  const [settingsLoading, setSettingsLoading] = useState(false);
  const [settingsError, setSettingsError] = useState('');

  const [adminResults, setAdminResults] = useState([]);
  const [adminResultsLoading, setAdminResultsLoading] = useState(false);
  const [adminResultsError, setAdminResultsError] = useState('');

  const [leaveLoading, setLeaveLoading] = useState(false);
  const [finishLoading, setFinishLoading] = useState(false);
  const [actionError, setActionError] = useState('');

  const token = localStorage.getItem('token');

  const getParticipants = async () => {
    setLoading(true);
    setError('');
    try {
      const result = await api.getParticipants(id);
      setParticipants(result.data || []);
    } catch (error) {
      setError(error.message || 'Не удалось загрузить участников');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    getParticipants();
  }, [id]);

  // Загружаем информацию о комнате (включая is_finished)
  useEffect(() => {
    const fetchRoomInfo = async () => {
      try {
        const result = await api.getRoom(id);
        setRoomInfo(result.data);
        // is_finished приходит с бэкенда
        if (result.data.is_finished) {
          setIsFinished(true);
        }
        // Если жеребьёвка уже проведена (по флагу shuffle_done, если он есть)
        if (result.data.shuffle_done) {
          setShuffleDone(true);
        }
        if (result.data.show_results) {
          setShowResults(true);
        }
      } catch (error) {
        console.error('Ошибка загрузки информации о комнате:', error);
      }
    };
    fetchRoomInfo();
  }, [id]);

  const getAdminResults = async () => {
    setAdminResultsLoading(true);
    setAdminResultsError('');
    try {
      const result = await api.getAdminResults(id, adminCode);
      setAdminResults(result.data || []);
    } catch (error) {
      setAdminResultsError(error.message || 'Ошибка загрузки результатов');
    } finally {
      setAdminResultsLoading(false);
    }
  };

  const handleShowResultsChange = async (event) => {
    const checked = event.target.checked;
    setSettingsLoading(true);
    setSettingsError('');
    try {
      await api.updateShowResults(id, adminCode, checked);
      setShowResults(checked);
      localStorage.setItem(`room_${id}_show_results`, String(checked));
      if (checked && shuffleDone) await getAdminResults();
      else if (!checked) setAdminResults([]);
    } catch (error) {
      setSettingsError(error.message || 'Ошибка изменения настройки');
    } finally {
      setSettingsLoading(false);
    }
  };

  const handleShuffle = async () => {
    if (shuffleLoading || shuffleDone) return;
    setShuffleLoading(true);
    setShuffleError('');
    try {
      await api.shuffleRoom(id);
      setShuffleDone(true);
      if (showResults && adminCode) await getAdminResults();
    } catch (error) {
      setShuffleError(error.message || 'Ошибка соединения с сервером');
    } finally {
      setShuffleLoading(false);
    }
  };

  const handleGetResult = async (e) => {
    e.preventDefault();
    if (resultLoading) return;
    setResultLoading(true);
    setResultError('');
    try {
      const result = await api.getRoomResult(id, resultEmail);
      setAssignmentResult(result.data);
    } catch (error) {
      setResultError(error.message || 'Ошибка соединения с сервером');
    } finally {
      setResultLoading(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError('');
    try {
      await api.addParticipant(id, { name, email, wish });
      setName('');
      setEmail('');
      setWish('');
      await getParticipants();
    } catch (error) {
      setError(error.message || 'Не удалось связаться с сервером');
    } finally {
      setSubmitting(false);
    }
  };

  const handleLeaveRoom = async () => {
    if (!window.confirm('Покинуть игру?')) return;
    setLeaveLoading(true);
    setActionError('');
    try {
      await api.leaveRoom(id);
      navigate('/profile');
    } catch (error) {
      setActionError(error.message || 'Ошибка при выходе из игры');
    } finally {
      setLeaveLoading(false);
    }
  };

  const handleFinishRoom = async () => {
    if (!window.confirm('Завершить игру?')) return;
    setFinishLoading(true);
    setActionError('');
    try {
      await api.finishRoom(id);
      setIsFinished(true);
    } catch (error) {
      setActionError(error.message || 'Ошибка при завершении игры');
    } finally {
      setFinishLoading(false);
    }
  };

  // Статус для бейджа: приоритет у "завершено"
  const statusClass = isFinished || shuffleDone ? 'status-completed' : '';
  const statusText = isFinished
    ? '✓ Игра завершена'
    : shuffleDone
    ? '✓ Жеребьёвка проведена'
    : 'Ожидание жеребьёвки';

  return (
    <div className="room-page">
      
      <div className="snow-container">
        {snowflakes.map((flake) => (
          <Snowflake key={flake.id} style={flake.style} char={flake.char} />
        ))}
      </div>

      <div className="snowdrift-container">
        <div className="snowdrift snow-back back-1"></div>
        <div className="snowdrift snow-back back-2"></div>
        <div className="snowdrift snow-back back-3"></div>
        <div className="snowdrift snow-mid mid-1"></div>
        <div className="snowdrift snow-mid mid-2"></div>
        <div className="snowdrift snow-mid mid-3"></div>
        <div className="snowdrift snow-front front-1"></div>
        <div className="snowdrift snow-front front-2"></div>
        <div className="snowdrift snow-front front-3"></div>
        <div className="snowdrift snow-front snow-center"></div>
      </div>

      <header className="room-header">
        <img src="/logo.png" alt="Логотип" className="room-logo" />
        <Link to="/profile" className="room-account">
          <span>{localStorage.getItem('user_name')?.charAt(0).toUpperCase() || 'Б'}</span>
        </Link>
      </header>

      <div className="back-link-container">
        <Link to="/" className="back-link">На главную</Link>
      </div>

      <main className="main-card">
        <div className="room-info-header">
          <div className="room-info-text">
            <h2>{roomInfo ? roomInfo.title : 'Название комнаты'}</h2>
            
            {roomInfo && roomInfo.room_code && (
  <div className="room-code-block">
    <span className="room-code-label">Код комнаты:</span>
    <span className="room-code-value">{roomInfo.room_code}</span>
    <button 
      className="room-code-copy" 
      onClick={() => {
        navigator.clipboard.writeText(roomInfo.room_code);
        alert('Код скопирован!');
      }}
    >
      Скопировать
    </button>
  </div>
)}

            {roomInfo ? (
              <>
                <p><b>Организатор:</b> Имя пользователя</p>
                <p><b>Бюджет:</b> {roomInfo.budget ? `${roomInfo.budget} ₽` : 'Не указан'}</p>
                <p><b>Дата обмена подарками:</b> {roomInfo.event_date || 'Не указана'}</p>
                <p><b>Правила / Место сбора:</b> {roomInfo.rules || '-'}</p>
              </>
            ) : (
              <p>Загрузка информации...</p>
            )}
          </div>

          <div className={`status-badge ${statusClass}`}>
            {statusText}
          </div>
        </div>

        <div className="room-actions">
          {token && (
            <button 
              className="leave-room-btn" 
              onClick={handleLeaveRoom} 
              disabled={leaveLoading}
            >
              {leaveLoading ? 'Выход...' : 'Покинуть игру'}
            </button>
          )}
          {adminCode && !isFinished && (
            <button 
              className="finish-room-btn" 
              onClick={handleFinishRoom} 
              disabled={finishLoading}
            >
              {finishLoading ? 'Завершение...' : 'Завершить игру'}
            </button>
          )}
          {actionError && <p className="room-error">{actionError}</p>}
        </div>

        <div className="room-tabs">
          <button
            className={`tab-btn ${activeTab === 'players' ? 'active' : 'inactive'}`}
            onClick={() => setActiveTab('players')}
          >
            <UsersIcon />
            Все игроки
          </button>

          <button
            className={`tab-btn ${activeTab === 'ward' ? 'active' : 'inactive'}`}
            onClick={() => setActiveTab('ward')}
          >
            <GiftIcon />
            Мой подопечный
          </button>
        </div>

        {activeTab === 'players' && (
          <>
            <h2 className="players-title">
              Игроки({participants.length})
            </h2>

            {loading ? (
              <p className="room-loading">Загрузка...</p>
            ) : (
              <div className="players-grid">
                {participants.map((participant, index) => (
                  <div className="player-card" key={participant.id}>
                    {index === 0 && <StarIcon />}
                    <div className="player-avatar"></div>
                    <span className="player-name">
                      {participant.name} {index === 0 && '(Организатор)'}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </>
        )}

        {activeTab === 'players' && (
          <form className="join-form" onSubmit={handleSubmit}>
            <h2>Присоединиться к игре</h2>
            <input
              type="text"
              placeholder="Имя"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
            <input
              type="email"
              placeholder="Email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
            <textarea
              placeholder="Пожелания"
              value={wish}
              onChange={(e) => setWish(e.target.value)}
            />
            <button type="submit" disabled={submitting}>
              {submitting ? 'Добавление...' : 'Присоединиться'}
            </button>
            {error && <p className="room-error">{error}</p>}
          </form>
        )}

        {activeTab === 'ward' && (
          <div className="result-section">
            {assignmentResult ? (
              <div className="result-card">
                <div className="result-icon">🎁</div>
                <h2>Вы — Тайный Санта для {assignmentResult.name}!</h2>
                <div className="result-wish">
                  <h3>Пожелания подопечного:</h3>
                  <p>{assignmentResult.wish || 'Пожелания не указаны'}</p>
                </div>
              </div>
            ) : (
              <form className="result-form" onSubmit={handleGetResult}>
                <h2>Узнать результат жеребьёвки</h2>
                <p>Введите email, который вы указали при регистрации.</p>
                <input
                  type="email"
                  placeholder="Ваш Email"
                  value={resultEmail}
                  onChange={(e) => setResultEmail(e.target.value)}
                  required
                />
                <button type="submit" disabled={resultLoading}>
                  {resultLoading ? (
                    <><span className="shuffle-spinner"></span>Проверяем...</>
                  ) : (
                    'Узнать результат'
                  )}
                </button>
                {resultError && <p className="room-error">{resultError}</p>}
              </form>
            )}
          </div>
        )}

        <section className="admin-panel">
          <h2>Панель администратора</h2>

          {adminCode && (
            <div className="admin-settings">
              <label>
                <input
                  type="checkbox"
                  checked={showResults}
                  onChange={handleShowResultsChange}
                  disabled={settingsLoading}
                />
                Показывать мне результаты жеребьёвки
              </label>
              {settingsLoading && <p>Сохранение настройки...</p>}
              {settingsError && <p className="room-error">{settingsError}</p>}
            </div>
          )}

          {shuffleDone ? (
            <div className="shuffle-success">✓ Жеребьёвка завершена</div>
          ) : (
            <button className="draw-button" onClick={handleShuffle} disabled={shuffleLoading}>
              {shuffleLoading ? (
                <><span className="shuffle-spinner"></span>Жеребьёвка проводится...</>
              ) : (
                'Запустить жеребьёвку'
              )}
            </button>
          )}
          
          {shuffleError && <p className="room-error">{shuffleError}</p>}

          {showResults && shuffleDone && adminCode && (
            <div className="admin-results">
              <h3>Результаты жеребьёвки</h3>
              {adminResultsLoading ? (
                <p>Загрузка результатов...</p>
              ) : adminResultsError ? (
                <p className="room-error">{adminResultsError}</p>
              ) : (
                <div className="admin-results-table-wrapper">
                  <table>
                    <thead>
                      <tr><th>Тайный Санта</th><th>Получатель подарка</th><th>Пожелания</th></tr>
                    </thead>
                    <tbody>
                      {adminResults.map((pair, index) => (
                        <tr key={index}>
                          <td>{pair.giver}</td>
                          <td>{pair.receiver}</td>
                          <td>{pair.wish || 'Не указаны'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

export default RoomPage;