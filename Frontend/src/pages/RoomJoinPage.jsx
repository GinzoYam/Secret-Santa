import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import * as api from '../api';
import './RoomJoinPage.css';

function RoomJoinPage() {
  const [code, setCode] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');

    try {
      const result = await api.getRoomByCode(code);
      navigate(`/room/${result.data.id}`);
    } catch (err) {
      setError(err.message || 'Комната с таким кодом не найдена');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="room-join-page">
      <div className="room-join-card">
        <h1>Войти в игру</h1>
        <p>Введите код комнаты, который вам дал организатор</p>

        <form onSubmit={handleSubmit} className="room-join-form">
          <input
            type="text"
            placeholder="Например: K3M9XQ"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            required
          />
          <button type="submit" disabled={loading}>
            {loading ? 'Поиск...' : 'Найти комнату'}
          </button>
        </form>

        {error && <p className="room-join-error">{error}</p>}

        <Link to="/" className="room-join-back">← На главную</Link>
      </div>
    </div>
  );
}

export default RoomJoinPage;