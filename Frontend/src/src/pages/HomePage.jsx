import { useState, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import * as api from '../api';
import './HomePage.css';

const Snowflake = ({ style, char }) => {
  return (
    <div className="snowflake" style={style}>
      {char}
    </div>
  );
};

function HomePage() {
  const [title, setTitle] = useState('');
  const [budget, setBudget] = useState('');
  const [eventDate, setEventDate] = useState('');
  const [rules, setRules] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const navigate = useNavigate();

  const snowflakes = useMemo(() => {
    const symbols = ['❅', '❆', '★', '🎄', '🎁', '🔔', '❄️'];
    
    return Array.from({ length: 40 }).map((_, i) => {
      const size = Math.random() * 20 + 10; 
      const left = Math.random() * 100; 
      const duration = Math.random() * 10 + 5; 
      const delay = Math.random() * 10; 
      
      const colors = ['#ffffff', '#ff4c4c', '#ffd700', '#a3e4d7'];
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
          opacity: Math.random() * 0.5 + 0.3, 
        },
      };
    });
  }, []);

  async function handleSubmit(event) {
    event.preventDefault();
    setLoading(true);
    setError('');

    try {
      const result = await api.createRoom({
        title,
        budget: budget ? Number(budget) : null,
        event_date: eventDate || null,
        rules: rules || null,
      });

      const myGames = JSON.parse(localStorage.getItem('my_games') || '[]');
      myGames.push({
        id: result.data.id,
        title: title,
        date: eventDate || 'Не указана',
        budget: budget || 'Не указан',
        status: 'active',
      });
      localStorage.setItem('my_games', JSON.stringify(myGames));

      localStorage.setItem(`room_${result.data.id}_admin_code`, result.data.admin_code);
      navigate(`/room/${result.data.id}`);
    } catch (error) {
      setError(error.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="home-page">
      
      <div className="snow-container">
        {snowflakes.map((flake) => (
          <Snowflake key={flake.id} style={flake.style} char={flake.char} />
        ))}
      </div>

      <div className="snowdrift-container">
        <div className="snowdrift snow-back back-1"></div>
        <div className="snowdrift snow-back back-2"></div>
        <div className="snowdrift snow-mid mid-1"></div>
        <div className="snowdrift snow-mid mid-2"></div>
        <div className="snowdrift snow-front front-1"></div>
        <div className="snowdrift snow-front front-2"></div>
        <div className="snowdrift snow-front snow-center"></div>
      </div>

      <div className="home-card">
        <div className="home-card-header">
          <h1>ТАЙНЫЙ САНТА</h1>
        </div>
        
        <div className="home-card-body">
          <form onSubmit={handleSubmit} className="home-form">
            
            <div className="home-form-group">
              <label className="home-label">Название комнаты</label>
              <div className="home-input-wrapper">
                <input
                  type="text"
                  className="home-input"
                  placeholder="Введите название..."
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                  required
                />
              </div>
            </div>

            <div className="home-form-group">
              <label className="home-label">Бюджет (например, 700-1000)</label>
              <div className="home-input-wrapper">
                <input
                  type="number"
                  className="home-input"
                  placeholder="Введите сумму..."
                  value={budget}
                  onChange={(event) => setBudget(event.target.value)}
                />
              </div>
            </div>

            <div className="home-form-group">
              <label className="home-label">Дата обмена подарками</label>
              <div className="home-input-wrapper">
                <input
                  type="date"
                  className="home-input"
                  value={eventDate}
                  onChange={(event) => setEventDate(event.target.value)}
                />
              </div>
            </div>

            <div className="home-form-group">
              <label className="home-label">Правила / Место сбора</label>
              <div className="home-input-wrapper">
                <textarea
                  className="home-input home-textarea"
                  placeholder="Введите правила или комментарий..."
                  value={rules}
                  onChange={(event) => setRules(event.target.value)}
                  rows="3"
                />
              </div>
            </div>

            <div className="home-form-group">
              <button type="submit" className="home-btn-inline" disabled={loading}>
                {loading ? 'Создание...' : 'Создать комнату'}
              </button>
            </div>

            {error && <p className="home-error">{error}</p>}
          </form>
        </div>
      </div>
      
    </div>
  );
}

export default HomePage;